/* Faves Buddy extension: background service worker.
   - Talks to the app: POST <api>/clip with JSON as text/plain (no CORS preflight); the token is in the body.
     The connection code (FAVES1.<base64 {a: api origin, t: token}>) comes from Faves Buddy -> Tools -> Browser extension.
   - Right-click menus: save this page, a link, a picture, or selected text (as a note).
   - Shortcuts: Alt+Shift+S saves this tab, Alt+Shift+W saves the whole window as a tab set.
   - Save and close all my tabs (bankrupt): keep a copy in this browser, save in pieces (save_set), ask the server what it
     really holds (check_set), and only then close those tabs. Pinned tabs, tabs playing sound, browser pages, and tabs
     whose address changed meanwhile stay. With the optional permission it also leaves half-filled forms alone.
   - Reads the page the person is on (title, description, picture, schema.org types, place, event date) with
     chrome.scripting on their click (activeTab), so the app doesn't need to fetch it again. */
'use strict';

const get = (k) => new Promise((res) => chrome.storage.local.get(k, (v) => res(v[k])));
const set = (o) => new Promise((res) => chrome.storage.local.set(o, res));

function parseCode(code) {
  const m = String(code || '').trim().match(/^FAVES1\.([A-Za-z0-9_-]+)$/);
  if (!m) return null;
  try {
    const b64 = m[1].replace(/-/g, '+').replace(/_/g, '/');
    const j = JSON.parse(atob(b64 + '==='.slice((b64.length + 3) % 4)));
    if (!/^https?:\/\//.test(j.a) || !j.t) return null;
    return { api: j.a.replace(/\/$/, ''), token: j.t };
  } catch (e) { return null; }
}

async function call(action, payload) {
  const conn = await get('conn');
  if (!conn) return { ok: false, error: 'Not connected yet. Open the extension and paste your code.', notConnected: true };
  try {
    const r = await fetch(conn.api + '/clip', { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=UTF-8' },
                                                body: JSON.stringify(Object.assign({ token: conn.token, action }, payload || {})) });
    const j = await r.json().catch(() => ({ ok: false, error: 'Faves Buddy answered strangely (HTTP ' + r.status + ').' }));
    if (r.status === 401) j.notConnected = true;
    return j;
  } catch (e) {
    return { ok: false, error: 'Couldn\'t reach Faves Buddy. Check your connection.' };
  }
}

/* Runs inside the page (chrome.scripting). Plain function: no outside variables. */
function readPage() {
  const meta = (n) => { const el = document.querySelector('meta[property="' + n + '"],meta[name="' + n + '"]'); return el ? (el.getAttribute('content') || '').trim() : ''; };
  const out = { description: meta('og:description') || meta('description') || meta('twitter:description'), image: meta('og:image') || meta('twitter:image'),
                site_name: meta('og:site_name'), published: meta('article:published_time') || meta('citation_publication_date') || meta('date'), og_type: (meta('og:type') || '').toLowerCase(), lang: (document.documentElement.lang || '').slice(0, 8), schema: [] };
  const title = meta('og:title') || document.title || '';
  try { if (out.image) out.image = new URL(out.image, location.href).href; } catch (e) { out.image = ''; }
  const names = Array.from(document.querySelectorAll('meta[name="citation_author"]')).map((e) => (e.content || '').trim()).filter(Boolean);
  const by = names.length ? names.join('; ') : meta('author') || meta('article:author');
  if (by && !/^https?:|^@/.test(by)) out.author = by.slice(0, 200);
  const walk = (n) => {
    if (Array.isArray(n)) return n.forEach(walk);
    if (!n || typeof n !== 'object') return;
    const t = n['@type']; (Array.isArray(t) ? t : t ? [t] : []).forEach((x) => { if (typeof x === 'string') out.schema.push(x.split('/').pop()); });
    if (n.geo && n.geo.latitude && out.lat == null) { out.lat = +n.geo.latitude; out.lng = +n.geo.longitude; }
    if (n.datePublished && !out.published) out.published = String(n.datePublished);
    if (n.author && !out.author) {
      const a = (Array.isArray(n.author) ? n.author : [n.author]).map((x) => (typeof x === 'string' ? x : x && x.name) || '').filter((x) => x && !/^https?:/.test(x));
      if (a.length) { out.author = a.join('; ').slice(0, 200); out.author_org = [].concat(n.author).some((x) => x && x['@type'] === 'Organization'); }
    }
    if (n.startDate && !out.startDate) out.startDate = String(n.startDate);
    if (n.address && !out.address) { const a = n.address; out.address = typeof a === 'string' ? a : [a.streetAddress, a.addressLocality, a.addressRegion].filter(Boolean).join(', '); }
    ['@graph', 'mainEntity', 'location'].forEach((k) => n[k] && walk(n[k]));
  };
  document.querySelectorAll('script[type="application/ld+json"]').forEach((s) => { try { walk(JSON.parse(s.textContent)); } catch (e) {} });
  out.schema = Array.from(new Set(out.schema)).slice(0, 12);
  const words = (document.body && document.body.innerText || '').split(/\s+/).length;
  if (words > 350) out.read_min = Math.max(1, Math.round(words / 230));
  const sel = String(window.getSelection ? window.getSelection() : '').trim();
  if (sel) out.selection = sel.slice(0, 600);
  Object.keys(out).forEach((k) => { if (out[k] === '' || out[k] == null || (Array.isArray(out[k]) && !out[k].length)) delete out[k]; });
  return { title: title.slice(0, 200), meta: out };
}

async function pageInfo(tab) {
  if (!tab || !/^https?:/.test(tab.url || '')) return { title: tab && tab.title || '', meta: {} };
  try {
    const [r] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: readPage });
    return r && r.result || { title: tab.title, meta: {} };
  } catch (e) {
    return { title: tab.title || '', meta: {} };  // some pages (the Web Store, PDFs) can't be read
  }
}

async function saveTab(tab, extra) {
  const info = await pageInfo(tab);
  const item = Object.assign({ url: tab.url, title: info.title || tab.title, meta: info.meta }, extra || {});
  return call('save', { item });
}

async function saveWindow(windowId) {
  const tabs = await chrome.tabs.query({ windowId });
  const items = tabs.filter((t) => /^https?:/.test(t.url || '')).map((t) => ({ url: t.url, title: t.title, favicon: t.favIconUrl && /^https:/.test(t.favIconUrl) ? t.favIconUrl : undefined }));
  if (!items.length) return { ok: false, error: 'No web pages in this window.' };
  const d = new Date();
  const r = await call('save_many', { items, group: 'Window · ' + d.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' }) + ' ' + d.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' }) });
  return r;
}

/* ---- save and close all my tabs ---- */
const isPage = (t) => /^https?:/.test(t.url || '') && t.url.length <= 1000;
const pause = (ms) => new Promise((r) => setTimeout(r, ms));
const appUrl = async (hash) => (await get('conn')).api.replace(/\/_\/api$/, '') + '/' + hash;

/* Runs inside a page: is there something typed that was never sent? */
function halfFilled() {
  const typed = Array.from(document.querySelectorAll('textarea, input')).some((e) =>
    !e.disabled && !e.readOnly && !/^(hidden|submit|button|reset|image|checkbox|radio|range|color|search|file)$/.test(e.type) && e.value.trim() && e.value !== e.defaultValue);
  return typed || Array.from(document.querySelectorAll('input[type=file]')).some((e) => e.files && e.files.length);
}
async function hasForm(tab) {
  if (tab.discarded || tab.status === 'unloaded') return false;
  try {
    const got = await Promise.race([chrome.scripting.executeScript({ target: { tabId: tab.id, allFrames: true }, func: halfFilled }), pause(1500)]);
    return !!got && got.some((r) => r && r.result);
  } catch (e) { return false; }
}

/* What would close and what stays open, and why. */
async function plan(scope, forms) {
  const opts = scope === 'window' ? { currentWindow: true } : { windowType: 'normal' };
  const tabs = (await chrome.tabs.query(opts)).filter((t) => !t.incognito);
  const conn = await get('conn'), app = conn ? conn.api.replace(/\/_\/api$/, '') + '/' : null;
  const out = { go: [], stay: { pinned: 0, sound: 0, browser: 0, form: 0 }, app: [], windows: new Set(tabs.map((t) => t.windowId)).size };
  for (const t of tabs) {
    if (t.pinned) out.stay.pinned++;
    else if (app && (t.url || '').startsWith(app)) out.app.push(t.id);
    else if (t.audible) out.stay.sound++;
    else if (!isPage(t)) out.stay.browser++;
    else out.go.push(t);
  }
  if (forms && await chrome.permissions.contains({ origins: ['<all_urls>'] })) {
    const bad = new Set();
    for (let i = 0; i < out.go.length; i += 10) await Promise.all(out.go.slice(i, i + 10).map(async (t) => { if (await hasForm(t)) bad.add(t.id); }));
    out.stay.form = bad.size; out.go = out.go.filter((t) => !bad.has(t.id));
  }
  return out;
}

let working = false;
async function bankrupt(scope, close) {
  if (working) return { ok: false, error: 'Already saving. Give it a moment.' };
  working = true;
  const step = (job) => set({ job });
  try {
    await step({ phase: 'look' });
    const p = await plan(scope, close);
    if (!p.go.length) return { ok: false, error: 'No tabs to save here.' };
    const later = Math.max(0, p.go.length - 1500);  // one set holds 1,500 tabs; the rest stay open for the next click
    p.go = p.go.slice(0, 1500);
    const d = new Date(), wins = [...new Set(p.go.map((t) => t.windowId))];
    const name = (scope === 'window' ? 'Window' : 'All my tabs') + ' · ' + d.toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' }) + ' ' + d.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
    const items = p.go.map((t) => ({ url: t.url, title: t.title, last: Math.round(t.active ? Date.now() : t.lastAccessed || 0), win: wins.indexOf(t.windowId),
      favicon: t.favIconUrl && /^https:/.test(t.favIconUrl) && t.favIconUrl.length < 400 ? t.favIconUrl : undefined }));
    // a copy in this browser first: whatever happens next, the addresses are not lost
    await set({ lastset: { at: Date.now(), name, tabs: items.map((i) => ({ url: i.url, win: i.win, last: i.last })) } });
    let id = null, added = 0, again = 0;
    for (let i = 0; i < items.length; i += 50) {
      await step({ phase: 'save', done: i, total: items.length });
      let r = null;
      for (let go = 0; go < 3 && !(r && r.ok); go++) { if (go) await pause(1500); r = await call('save_set', { items: items.slice(i, i + 50), group: name, id }); if (r.notConnected) break; }
      if (!r.ok) return { ok: false, error: r.error + (i ? ' ' + i + ' tabs were saved.' : '') + ' Nothing was closed.' };
      id = r.id; added += r.added || 0; again += r.again || 0;
    }
    await step({ phase: 'check', total: items.length });
    const sure = await call('check_set', { id });
    if (!sure.ok) return { ok: false, error: 'Saved, but Faves Buddy didn\'t confirm it. Nothing was closed.' };
    const there = new Set(sure.urls);
    const out = { ok: true, id, name, added, again, total: items.length, confirmed: items.filter((i) => there.has(i.url)).length, closed: 0, later, stay: p.stay };
    if (close) {
      const was = new Map(p.go.map((t) => [t.id, t.url])), now = await chrome.tabs.query({});
      const ids = now.filter((t) => was.get(t.id) === t.url && there.has(t.url) && !t.pinned && !t.audible).map((t) => t.id);
      await chrome.tabs.create({ url: await appUrl('#tabs/' + encodeURIComponent(id)), active: true });
      for (let i = 0; i < ids.length; i += 50) await chrome.tabs.remove(ids.slice(i, i + 50)).catch(() => {});
      await pause(400);
      const left = new Set((await chrome.tabs.query({})).map((t) => t.id));
      out.closed = ids.filter((x) => !left.has(x)).length;
      if (p.app.length) await chrome.tabs.remove(p.app).catch(() => {});  // older Faves Buddy tabs: the new one replaces them
    }
    return out;
  } finally { working = false; await chrome.storage.local.remove('job'); }
}

/* Bring a set back, window by window, a few tabs at a time. how: 'all' or 'ten' (the ten used last). */
async function bringBack(id, how) {
  let list = [], local = false;
  const r = id ? await call('tabset_urls', { id, all: true }) : { ok: false };
  if (r.ok) list = r.urls.map((url, i) => ({ url, win: (r.windows || [])[i] || 0, last: (r.last || [])[i] || 0 }));
  else {
    const copy = await get('lastset');
    if (id || !copy) return r.error ? r : { ok: false, error: 'There is no copy in this browser.' };
    list = copy.tabs; local = true;
  }
  list = list.filter((t) => /^https?:/.test(t.url || ''));
  if (how === 'ten') list = list.slice().sort((a, b) => b.last - a.last).slice(0, 10).map((t) => Object.assign({}, t, { win: 0 }));
  if (!list.length) return { ok: false, error: 'There is nothing in it.' };
  const wins = new Map();
  let n = 0;
  for (const t of list) {
    try {
      if (!wins.has(t.win)) wins.set(t.win, (await chrome.windows.create({ url: t.url, focused: !wins.size })).id);
      else await chrome.tabs.create({ windowId: wins.get(t.win), url: t.url, active: false });
      if (++n % 10 === 0) await pause(700);
    } catch (e) { console.warn('could not open a tab', e); }
  }
  return { ok: true, opened: n, local };
}

function notify(title, message) {
  try { chrome.notifications.create({ type: 'basic', iconUrl: 'icons/icon-128.png', title, message: message || '' }); } catch (e) {}
}
function told(r, what) {
  if (r.ok) {
    const f = r.fave;
    if (f) notify((r.created ? 'Saved ' : 'Already saved: ') + f.emoji + ' ' + f.cat_name, f.title + (f.status === 'inbox' ? ' · in your inbox' : ''));
    else notify('Saved ' + r.added + ' tabs', (r.again ? r.again + ' were already saved. ' : '') + 'They\'re in your inbox, as a tab set.');
  } else notify('Couldn\'t save ' + what, r.error);
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({ id: 'fb-page', title: 'Save this page to Faves Buddy', contexts: ['page'] });
    chrome.contextMenus.create({ id: 'fb-link', title: 'Save this link to Faves Buddy', contexts: ['link'] });
    chrome.contextMenus.create({ id: 'fb-image', title: 'Save this picture to Faves Buddy', contexts: ['image'] });
    chrome.contextMenus.create({ id: 'fb-note', title: 'Save “%s” as a note', contexts: ['selection'] });
  });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  let r;
  if (info.menuItemId === 'fb-page') r = await saveTab(tab);
  else if (info.menuItemId === 'fb-link') r = await call('save', { item: { url: info.linkUrl, title: info.selectionText || '', meta: {} } });
  else if (info.menuItemId === 'fb-image') r = await call('save', { item: { kind: 'image', url: info.srcUrl, page_url: tab && tab.url, title: (tab && tab.title ? 'Picture from ' + tab.title : 'Picture'), meta: {} } });
  else if (info.menuItemId === 'fb-note') r = await call('note', { text: info.selectionText, page_url: tab && tab.url, page_title: tab && tab.title });
  if (r) told(r, 'that');
});

chrome.commands.onCommand.addListener(async (cmd, tab) => {
  if (!tab) [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (cmd === 'save-tab') told(await saveTab(tab), 'this tab');
  if (cmd === 'save-window') told(await saveWindow(tab.windowId), 'this window');
});

/* The popup asks the worker to do things (it closes when it loses focus; the worker keeps going). */
chrome.runtime.onMessage.addListener((m, sender, reply) => {
  (async () => {
    if (m.t === 'state') {
      const conn = await get('conn');
      reply({ connected: !!conn, api: conn && conn.api, ping: conn ? await call('ping') : null });
    } else if (m.t === 'connect') {
      const c = parseCode(m.code);
      if (!c) return reply({ ok: false, error: 'That doesn\'t look like a Faves Buddy code. It starts with FAVES1.' });
      await set({ conn: c });
      const p = await call('ping');
      if (!p.ok) { await chrome.storage.local.remove('conn'); return reply(p); }
      reply(p);
    } else if (m.t === 'disconnect') {
      await chrome.storage.local.remove('conn'); reply({ ok: true });
    } else if (m.t === 'save-tab') {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      const r = await saveTab(tab, { note: m.note || '', reason: m.reason || '', list_id: m.list_id || null, category: m.category || null });
      if (r.ok && m.close) chrome.tabs.remove(tab.id);
      reply(r);
    } else if (m.t === 'save-window') {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      reply(await saveWindow(tab.windowId));
    } else if (m.t === 'plan') {
      const p = await plan(m.scope), copy = await get('lastset');
      reply({ ok: true, n: p.go.length, stay: p.stay, windows: p.windows, working, forms: await chrome.permissions.contains({ origins: ['<all_urls>'] }), copy: copy && { at: copy.at, n: copy.tabs.length, name: copy.name } });
    } else if (m.t === 'bankrupt') {
      const r = await bankrupt(m.scope, !!m.close);
      if (!r.ok) notify('Your tabs are still open', r.error);
      reply(r);
    } else if (m.t === 'call') {
      reply(await call(m.action, m.payload));
    } else if (m.t === 'reopen') {
      reply(await bringBack(m.id, m.how || 'all'));
    } else if (m.t === 'open-app') {
      const conn = await get('conn');
      if (conn) chrome.tabs.create({ url: conn.api.replace(/\/_\/api$/, '') + '/' + (m.hash || '') });
      reply({ ok: true });
    }
  })();
  return true;
});
