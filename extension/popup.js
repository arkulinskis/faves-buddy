/* Faves Buddy popup: connect with a code, save this tab (with a reason, a note, a list or a category), save and close all
   tabs (or only save them), re-file what was just saved, and bring a saved set back. Work happens in background.js. */
'use strict';
const $ = (s) => document.querySelector(s);
const send = (m) => new Promise((res) => chrome.runtime.sendMessage(m, (r) => res(chrome.runtime.lastError ? { ok: false, error: chrome.runtime.lastError.message } : (r || {}))));
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
let st = null, tab = null, cats = [], lists = [], chosenCat = null, scope = 'all', pl = null;
const nt = (n) => n + (n === 1 ? ' tab' : ' tabs');

function connectView(error) {
  $('#open').hidden = true;
  $('#app').innerHTML = (error ? '<div class="err">' + esc(error) + '</div>' : '') +
    '<h2>Connect to your Faves Buddy</h2><p class="muted">In Faves Buddy, open <b>Tools → Browser extension</b> and copy your connection code. Paste it here.</p>' +
    '<textarea id="code" placeholder="FAVES1.…" spellcheck="false"></textarea><button class="primary big" id="connect">Connect</button>';
}

function mainView(msg) {
  $('#open').hidden = false;
  const web = tab && /^https?:/.test(tab.url || '');
  $('#app').innerHTML = (msg || '') +
    (web ? '<div class="card"><div class="page">' + (tab.favIconUrl && /^https:/.test(tab.favIconUrl) ? '<img src="' + esc(tab.favIconUrl) + '" alt="">' : '') +
      '<div style="min-width:0"><div class="t">' + esc(tab.title) + '</div><div class="d">' + esc(new URL(tab.url).hostname) + '</div></div></div>' +
      '<input id="reason" maxlength="140" placeholder="Why keep it? One line, optional" aria-label="Why keep it?">' +
      (lists.length ? '<select id="list"><option value="">No list</option>' + lists.map((l) => '<option value="' + esc(l.id) + '">' + esc(l.emoji + ' ' + l.name) + '</option>').join('') + '</select>' : '') +
      '<details><summary>Add a note, or pick the category yourself</summary><textarea id="note" placeholder="Note" aria-label="Note" style="margin-top:8px"></textarea><div class="chips" style="margin-top:8px">' +
      cats.filter((c) => c.id !== 'other').map((c) => '<button class="chip" data-cat="' + c.id + '">' + c.emoji + ' ' + esc(c.name) + '</button>').join('') + '</div></details>' +
      '<div class="row"><button class="primary" id="save">Save tab</button><button id="saveclose">Save &amp; close</button></div></div>'
      : '<p class="muted">This page can\'t be saved (browser pages and the Web Store are off-limits). You can still save your other tabs.</p>') + '<div class="card" id="all"></div>' +
    '<details id="devbox"><summary>Tabs on your other devices (your phone…)</summary><div class="sets" id="devs"><p class="muted">Loading…</p></div></details>' +
    '<details id="setsbox"><summary>Bring a set back</summary><div class="sets" id="sets"><p class="muted">Loading…</p></div></details>' +
    '<p class="muted" style="text-align:center">Connected as <b>' + esc(st.ping.name) + '</b> · <button class="link" id="disconnect">Disconnect</button></p>';
}

/* Save and close all my tabs: says exactly what closes and what stays before anything happens. */
async function drawAll(msg) {
  pl = await send({ t: 'plan', scope });
  const box = $('#all'); if (!box) return;
  const s = pl.stay || {}, stay = [s.pinned && s.pinned + ' pinned', s.sound && s.sound + ' playing sound', s.browser && s.browser + ' browser ' + (s.browser === 1 ? 'page' : 'pages')].filter(Boolean);
  box.innerHTML = '<b>' + (pl.n ? nt(pl.n) + (scope === 'all' && pl.windows > 1 ? ' in ' + pl.windows + ' windows' : '') : 'No tabs to close here') + '</b>' + (msg || '') +
    '<p class="muted">Saves them, checks that Faves Buddy has every one, then closes them. They come back in one click.' + (stay.length ? ' These stay open: ' + stay.join(', ') + '.' : '') + '</p>' +
    (pl.windows > 1 || scope === 'window' ? '<label class="chk"><input type="checkbox" id="onlywin"' + (scope === 'window' ? ' checked' : '') + '> Only this window</label>' : '') +
    '<label class="chk"><input type="checkbox" id="forms"' + (pl.forms ? ' checked' : '') + '><span>Leave tabs with half-filled forms open (Chrome asks you for permission to look)</span></label>' +
    '<button class="primary big" id="bankrupt"' + (pl.n && !pl.working ? '' : ' disabled') + '>' + (pl.working ? 'Saving…' : 'Save and close ' + nt(pl.n || 0)) + '</button>' +
    '<button class="link" id="onlysave"' + (pl.n && !pl.working ? '' : ' disabled') + '>Only save them, keep them open</button>';
}
async function runAll(close) {
  document.querySelectorAll('#all button, #all input').forEach((x) => { x.disabled = true; });
  const b = $(close ? '#bankrupt' : '#onlysave');
  const watch = setInterval(async () => {
    const { job } = await chrome.storage.local.get('job'); if (!job) return;
    b.textContent = job.phase === 'save' ? 'Saving ' + job.done + ' of ' + job.total + '…' : job.phase === 'check' ? 'Checking that all ' + job.total + ' arrived…' : 'Looking at your tabs…';
  }, 250);
  const r = await send({ t: 'bankrupt', scope, close });
  clearInterval(watch);
  if (!r.ok) return drawAll('<div class="err">' + esc(r.error || 'That didn\'t work.') + '</div>');
  $('#all').innerHTML = '<div class="ok">✓ ' + nt(r.confirmed) + ' saved' + (close ? ', ' + r.closed + ' closed' : '') + '</div><p class="muted">' +
    (r.again ? r.again + ' of them you had already. ' : '') + (r.later ? 'One set holds 1,500 tabs, so ' + nt(r.later) + ' stayed open. Click again for those. ' : '') + 'They are in “' + esc(r.name) + '”, sorted in your inbox.</p><button class="big" data-set="' + esc(r.id) + '" data-how="all">Bring them back</button>';
}

function savedView(r, what) {
  const f = r.fave;
  return '<div class="card"><div class="ok">✓ ' + esc(what) + '</div>' +
    (f ? '<div><b>' + esc(f.title) + '</b></div><div>' + (r.created ? 'Filed under' : 'Already saved, in') + ' <b>' + f.emoji + ' ' + esc(f.cat_name) + '</b>' + (f.status === 'inbox' ? ' · in your inbox' : '') + '</div>' +
      (f.reasons && f.reasons.length ? '<div class="why">Because: ' + f.reasons.map((x) => '<span>' + esc(x) + '</span>').join('') + '</div>' : '') +
      '<details><summary>Wrong? Move it</summary><div class="chips" style="margin-top:8px">' + cats.filter((c) => c.id !== 'other').map((c) =>
        '<button class="chip' + (c.id === f.cat ? ' on' : '') + '" data-refile="' + c.id + '" data-id="' + esc(f.id) + '">' + c.emoji + ' ' + esc(c.name) + '</button>').join('') + '</div></details>'
      : '<div>' + r.added + ' new tabs saved' + (r.again ? ', ' + r.again + ' were already there' : '') + '. They\'re in your inbox as “' + esc(r.name || 'a tab set') + '”.</div>') + '</div>';
}

async function refresh(msg) {
  [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  st = await send({ t: 'state' });
  if (!st.connected) return connectView();
  if (!st.ping || !st.ping.ok) return connectView(st.ping && st.ping.error || 'Couldn\'t reach Faves Buddy.');
  cats = st.ping.cats || []; lists = st.ping.lists || [];
  mainView(msg); drawAll();
}

document.addEventListener('click', async (e) => {
  const b = e.target.closest('button, a'); if (!b) return;
  if (b.id === 'shortcuts') { e.preventDefault(); chrome.tabs.create({ url: 'chrome://extensions/shortcuts' }); return; }
  if (b.id === 'open') { await send({ t: 'open-app', hash: '#inbox' }); window.close(); return; }
  if (b.id === 'connect') {
    b.disabled = true; b.textContent = 'Connecting…';
    const r = await send({ t: 'connect', code: $('#code').value });
    if (!r.ok) return connectView(r.error);
    return refresh('<div class="card"><div class="ok">✓ Connected. Hello ' + esc(r.name) + '!</div></div>');
  }
  if (b.id === 'disconnect') { await send({ t: 'disconnect' }); return connectView(); }
  if (b.dataset.cat) { chosenCat = chosenCat === b.dataset.cat ? null : b.dataset.cat; document.querySelectorAll('[data-cat]').forEach((x) => x.classList.toggle('on', x.dataset.cat === chosenCat)); return; }
  if (b.id === 'save' || b.id === 'saveclose') {
    b.disabled = true; b.textContent = 'Saving…';
    const r = await send({ t: 'save-tab', reason: ($('#reason') || {}).value, note: ($('#note') || {}).value, list_id: ($('#list') || {}).value, category: chosenCat, close: b.id === 'saveclose' });
    if (!r.ok) return r.notConnected ? connectView(r.error) : (mainView('<div class="err">' + esc(r.error) + '</div>'), drawAll());
    $('#app').innerHTML = savedView(r, 'Saved');
    return;
  }
  if (b.dataset.refile) {
    const r = await send({ t: 'call', action: 'set_category', payload: { id: b.dataset.id, category: b.dataset.refile } });
    if (r.ok) $('#app').innerHTML = savedView(Object.assign(r, { created: true }), 'Moved and kept. Faves Buddy will remember.');
    return;
  }
  if (b.id === 'bankrupt' || b.id === 'onlysave') return runAll(b.id === 'bankrupt');
  if (b.dataset.set != null) {
    b.disabled = true; b.textContent = 'Opening…';
    const r = await send({ t: 'reopen', id: b.dataset.set, how: b.dataset.how });
    if (r.ok) window.close(); else b.textContent = r.error || 'That didn\'t work.';
    return;
  }
  if (b.dataset.dev != null) {
    const d = devices[+b.dataset.dev]; if (!d) return;
    b.disabled = true; b.textContent = 'Sending ' + d.tabs.length + ' tabs…';
    const r = await send({ t: 'call', action: 'drop_links', payload: { items: d.tabs, group: 'Tabs from ' + d.name } });
    if (!r.ok) { $('#devs').innerHTML = '<div class="err">' + esc(r.error || "That didn't work.") + '</div>'; return; }
    await send({ t: 'open-app', hash: '#share/' + r.code }); window.close();
  }
});
/* Tabs open on this person's other devices (Chrome sync). Sent to the app's tab sorter as one pile per device. */
let devices = [];
async function loadDevices() {
  let list = [];
  try { list = await chrome.sessions.getDevices({ maxResults: 25 }); } catch (e) { list = []; }
  devices = list.map((dev) => {
    const tabs = [];
    (dev.sessions || []).forEach((s) => ((s.window && s.window.tabs) || (s.tab ? [s.tab] : [])).forEach((t) => {
      if (/^https?:/.test(t.url || '') && !tabs.some((x) => x.url === t.url)) tabs.push({ url: t.url, title: t.title || '' });
    }));
    return { name: dev.deviceName || 'another device', tabs, when: Math.max(0, ...(dev.sessions || []).map((s) => s.lastModified || 0)) };
  }).filter((d) => d.tabs.length);
  $('#devs').innerHTML = devices.length ? devices.map((d, i) => '<button data-dev="' + i + '"><span>' + esc(d.name) + '</span><span class="muted">Sort ' + d.tabs.length + ' tabs →</span></button>').join('') +
    '<p class="muted">Opens Faves Buddy with them as a pile to swipe through: keep, move or skip. Close them on the device afterwards.</p>'
    : '<p class="muted">No other devices found. Sign in to Chrome on your phone with the same Google account and turn on sync for open tabs (Settings → You and Google → Sync). Tabs show up here a minute later.</p>';
}
document.addEventListener('change', async (e) => {
  if (e.target.id === 'onlywin') { scope = e.target.checked ? 'window' : 'all'; drawAll(); }
  if (e.target.id === 'forms') {
    const o = { origins: ['<all_urls>'] };
    e.target.checked = e.target.checked ? await chrome.permissions.request(o) : (await chrome.permissions.remove(o), false);
  }
});
document.addEventListener('toggle', async (e) => {
  if (e.target.id === 'devbox' && e.target.open) { loadDevices(); return; }
  if (e.target.id !== 'setsbox' || !e.target.open) return;
  const r = await send({ t: 'call', action: 'tabsets' });
  $('#sets').innerHTML = r.ok && r.tabsets.length ? r.tabsets.map((s) => '<div class="set"><span>' + esc(s.name) + '</span><button data-set="' + esc(s.id) + '" data-how="all">All ' + s.count + '</button>' + (s.recent && s.count > 10 ? '<button data-set="' + esc(s.id) + '" data-how="ten">Ten used last</button>' : '') + '</div>').join('')
    : '<p class="muted">' + (r.ok ? 'No tab sets yet.' : esc(r.error)) + '</p>';
  if (pl && pl.copy) $('#sets').innerHTML += '<p class="muted">This browser also keeps a copy of the last set (' + nt(pl.copy.n) + ', ' + new Date(pl.copy.at).toLocaleString() + '). <button class="link" data-set="" data-how="all">Open the copy</button></p>';
}, true);

$('#ver').textContent = 'v' + chrome.runtime.getManifest().version;
refresh();
