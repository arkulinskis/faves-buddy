/* fb-nd.js: the engines behind the ten board ideas.
     FB.hitCover(el, fave)            a picture found by its words: zoomed to where the words are, each one marked
     FB.readPhoto(src, onProgress)    text + where every word sits, read on this device: JSON {text, words, found}
     FB.nearby(places, here, km)      which saved places are close, nearest first (worked out here, nothing is sent)
     FB.localNow()                    {"day", "dow", "hour"} by this device's clock, for Sunday reads
     FB.zip(files)                    [{name, data}] -> a .zip Blob (stored, not compressed: pictures already are)
     FB.exportMore(kind, data, cb)    'md' (Markdown) and 'zip' (every format + pictures); the rest is FB.exportAs
     FB.packHtml / packText / packFile    a source list on screen, to copy, as .docx, .bib, .ris, or printed */
(function () {
  'use strict';
  var FB = window.FB = window.FB || {}, esc = UI.esc;
  var parse = function (x) { return typeof x === 'string' ? JSON.parse(x) : x; };

  /* ------------------------------------------------------------ search inside pictures */
  FB.hitCover = function (el, f) {
    f = parse(f);
    var h = f.hits;
    if (!el || !h || !h.b || !h.b.length || !f.image) return false;
    var W = h.w, H = h.h, x0 = W, y0 = H, x1 = 0, y1 = 0;
    h.b.slice(0, 1).forEach(function (b) { x0 = Math.min(x0, b[0]); y0 = Math.min(y0, b[1]); x1 = Math.max(x1, b[0] + b[2]); y1 = Math.max(y1, b[1] + b[3]); });
    var ratio = 1.6, bw = Math.min(W, Math.max((x1 - x0) * 1.8, (y1 - y0) * ratio * 3.4, W * 0.4)), bh = Math.min(H, bw / ratio);
    bw = Math.min(W, bh * ratio);
    var cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, vx = Math.max(0, Math.min(W - bw, cx - bw / 2)), vy = Math.max(0, Math.min(H - bh, cy - bh / 2));
    var box = f.whole ? '0 0 ' + W + ' ' + H : [vx, vy, bw, bh].map(Math.round).join(' '), pad = Math.max(2, H / 250);
    el.innerHTML = '<svg class="nd-fb-hit" viewBox="' + box + '" preserveAspectRatio="xMidYMid ' + (f.whole ? 'meet' : 'slice') + '" role="img" aria-label="' + esc(f.title || 'Picture') + ', with the words you searched for marked">' +
      '<image href="' + esc(f.image) + '" width="' + W + '" height="' + H + '" preserveAspectRatio="none"></image>' +
      h.b.map(function (b) { return '<rect x="' + (b[0] - pad) + '" y="' + (b[1] - pad) + '" width="' + (b[2] + 2 * pad) + '" height="' + (b[3] + 2 * pad) + '" rx="' + pad + '"></rect>'; }).join('') + '</svg>';
    return true;
  };
  FB.readPhoto = function (src, onProgress) {
    return FB.media.read(src, onProgress).then(function (r) {
      return JSON.stringify({ text: r.text, words: r.words, found: FB.media.extract(r.text) });
    });
  };

  /* ------------------------------------------------------------ right place, right time */
  FB.localNow = function () {
    var d = new Date(), p = function (n) { return (n < 10 ? '0' : '') + n; };
    return JSON.stringify({ day: d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()), dow: d.getDay(), hour: d.getHours() });
  };
  FB.isoOf = function (ms) { return new Date(ms).toISOString(); };
  FB.nearby = function (placesJson, hereJson, km) {
    var here = parse(hereJson), out = parse(placesJson).map(function (p) { p.km = FB.dist(here, p); return p; });
    out = out.filter(function (p) { return p.km != null && p.km <= km; });
    out.sort(function (a, b) { return (b.back === 'near') - (a.back === 'near') || a.km - b.km; });
    return JSON.stringify(out.slice(0, 30));
  };

  /* A random key this browser keeps, so a guest on a trip list can take back what they added. */
  FB.guestKey = function () {
    var k = null;
    try { k = localStorage.getItem('favesbuddy.guest'); } catch (e) { /* private mode: a key for this visit */ }
    if (!/^[a-z0-9]{32}$/.test(k || '')) {
      k = Array.prototype.map.call(crypto.getRandomValues(new Uint8Array(32)), function (b) { return (b % 36).toString(36); }).join('');
      try { localStorage.setItem('favesbuddy.guest', k); } catch (e) { FB._guest = FB._guest || k; k = FB._guest; }
    }
    return k;
  };

  /* ------------------------------------------------------------ zip */
  var CRC = null;
  function crc32(u8) {
    if (!CRC) { CRC = []; for (var n = 0; n < 256; n++) { var c = n; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; CRC[n] = c >>> 0; } }
    var r = 0xFFFFFFFF;
    for (var i = 0; i < u8.length; i++) r = CRC[(r ^ u8[i]) & 255] ^ (r >>> 8);
    return (r ^ 0xFFFFFFFF) >>> 0;
  }
  FB.zip = function (files, type) {
    var enc = new TextEncoder(), parts = [], dir = [], at = 0, now = new Date();
    var time = now.getHours() << 11 | now.getMinutes() << 5 | now.getSeconds() >> 1, date = (now.getFullYear() - 1980) << 9 | (now.getMonth() + 1) << 5 | now.getDate();
    files.forEach(function (f) {
      var name = enc.encode(f.name), data = typeof f.data === 'string' ? enc.encode(f.data) : f.data, crc = crc32(data);
      var h = new DataView(new ArrayBuffer(30));
      h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true); h.setUint16(10, time, true); h.setUint16(12, date, true);
      h.setUint32(14, crc, true); h.setUint32(18, data.length, true); h.setUint32(22, data.length, true); h.setUint16(26, name.length, true);
      parts.push(new Uint8Array(h.buffer), name, data);
      var d = new DataView(new ArrayBuffer(46));
      d.setUint32(0, 0x02014b50, true); d.setUint16(4, 20, true); d.setUint16(6, 20, true); d.setUint16(8, 0x0800, true); d.setUint16(12, time, true); d.setUint16(14, date, true);
      d.setUint32(16, crc, true); d.setUint32(20, data.length, true); d.setUint32(24, data.length, true); d.setUint16(28, name.length, true); d.setUint32(42, at, true);
      dir.push(new Uint8Array(d.buffer), name);
      at += 30 + name.length + data.length;
    });
    var size = dir.reduce(function (n, x) { return n + x.length; }, 0), e = new DataView(new ArrayBuffer(22));
    e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true); e.setUint32(12, size, true); e.setUint32(16, at, true);
    return new Blob(parts.concat(dir, [new Uint8Array(e.buffer)]), { type: type || 'application/zip' });
  };
  FB.saveBlob = function (name, blob) {
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
  };

  /* ------------------------------------------------------------ full export */
  var day = function () { return new Date().toISOString().slice(0, 10); };
  var md = function (s) { return String(s == null ? '' : s).replace(/([\\`*_\[\]<>#|])/g, '\\$1').replace(/\s+/g, ' ').trim(); };
  FB.markdown = function (d) {
    d = parse(d);
    var by = {}, lists = {}, out = ['# Faves Buddy', '', d.faves.length + ' saves, exported ' + day() + '.', ''];
    (d.lists || []).forEach(function (l) { lists[l.id] = l.name; });
    d.faves.forEach(function (f) { (by[f.category_name || 'Unsorted'] = by[f.category_name || 'Unsorted'] || []).push(f); });
    Object.keys(by).sort().forEach(function (k) {
      out.push('## ' + md(k), '');
      by[k].forEach(function (f) {
        out.push('- ' + (f.url ? '[' + md(f.title) + '](' + f.url.replace(/[()\s]/g, encodeURIComponent) + ')' : '**' + md(f.title) + '**') + (f.reason ? ' (' + md(f.reason) + ')' : '') + (f.status !== 'kept' ? ' _' + f.status + '_' : ''));
        var bits = ['Saved ' + (f.created || '').slice(0, 10)];
        if (f.tags && f.tags.length) bits.push(f.tags.map(function (t) { return '#' + md(t).replace(/ /g, '-'); }).join(' '));
        if (f.address) bits.push(md(f.address)); else if (f.lat != null) bits.push(f.lat + ', ' + f.lng);
        if (f.rating) bits.push(f.rating + '/5');
        if ((f.lists || []).length) bits.push('Lists: ' + f.lists.map(function (i) { return md(lists[i] || ''); }).filter(Boolean).join(', '));
        out.push('  ' + bits.join(' · '));
        if (f.file) out.push('  ![' + md(f.title) + '](' + f.file + ')');
        if (f.note) out.push.apply(out, f.note.split('\n').map(function (n) { return '  > ' + md(n); }));
        if (f.meta && f.meta.ocr && f.meta.ocr.length > 1) out.push('  Text in the picture: ' + md(f.meta.ocr));
      });
      out.push('');
    });
    return out.join('\n');
  };
  /* The three text formats come from FB.exportAs; catch what it would download. */
  function textOf(kind, d) {
    var keep = FB.download, got = '';
    FB.download = function (n, t) { got = t; };
    try { FB.exportAs(kind, d); } finally { FB.download = keep; }
    return got;
  }
  FB.exportMore = function (kind, dataJson, progress) {
    var d = parse(dataJson);
    if (kind === 'md') { FB.download('faves-buddy-' + day() + '.md', FB.markdown(d), 'text/markdown'); return Promise.resolve(JSON.stringify({ pictures: 0, missing: 0 })); }
    var photos = d.faves.filter(function (f) { return f.photo && f.image; }), files = [], missing = 0, used = {};
    var one = function (i) {
      if (i >= photos.length) return Promise.resolve();
      var f = photos[i];
      if (progress) progress(i, photos.length);
      return fetch(f.image).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.blob(); }).then(function (b) {
        return b.arrayBuffer().then(function (a) {
          var ext = { 'image/png': 'png', 'image/webp': 'webp' }[b.type] || 'jpg';
          var n = (f.title || 'picture').normalize('NFKD').replace(/[^\w -]+/g, '').trim().replace(/\s+/g, '-').slice(0, 50).toLowerCase() || 'picture';
          used[n] = (used[n] || 0) + 1;
          f.file = 'pictures/' + n + (used[n] > 1 ? '-' + used[n] : '') + '.' + ext;
          files.push({ name: f.file, data: new Uint8Array(a) });
        });
      }).catch(function (e) { missing++; console.log('export: a picture is missing: ' + e.message); }).then(function () { return one(i + 1); });
    };
    return one(0).then(function () {
      var texts = [{ name: 'faves.md', data: FB.markdown(d) }, { name: 'faves.csv', data: textOf('csv', d) }, { name: 'bookmarks.html', data: textOf('html', d) },
        { name: 'places.geojson', data: textOf('geojson', d) }, { name: 'faves.json', data: JSON.stringify(d, null, 1) },
        { name: 'read-me.txt', data: 'Your Faves Buddy, exported ' + day() + '.\r\n\r\nfaves.md: everything as text you can read (pictures included).\r\nfaves.csv: a spreadsheet.\r\nbookmarks.html: import it in any browser.\r\nplaces.geojson: import it in Google My Maps or QGIS.\r\nfaves.json: everything, and Faves Buddy can read it back.\r\npictures: ' + (files.length) + ' of your own pictures' + (missing ? ' (' + missing + ' could not be fetched)' : '') + '.\r\n' }];
      FB.saveBlob('faves-buddy-' + day() + '.zip', FB.zip(texts.concat(files)));
      return JSON.stringify({ pictures: files.length, missing: missing });
    });
  };

  /* ------------------------------------------------------------ research pack */
  var TITLES = { apa: 'References', mla: 'Works Cited', plain: 'Sources' };
  function entry(e) { return e.map(function (p) { return p[1] ? '<i>' + esc(p[0]) + '</i>' : esc(p[0]); }).join(''); }
  FB.entryHtml = function (el, e) { el.innerHTML = entry(parse(e)); };
  FB.packText = function (d) { d = parse(d); return TITLES[d.style] + '\n\n' + d.sources.map(function (s) { return s.entry.map(function (p) { return p[0]; }).join(''); }).join('\n\n') + '\n'; };
  FB.packHtml = function (d) {
    d = parse(d);
    return '<h1>' + TITLES[d.style] + '</h1>' + d.sources.map(function (s) { return '<p style="margin:0 0 12pt 36pt;text-indent:-36pt;line-height:2">' + entry(s.entry) + '</p>'; }).join('');
  };
  /* Copies with italics where the program it is pasted into understands them. */
  FB.packCopy = function (d) {
    var html = FB.packHtml(d), text = FB.packText(d);
    if (!navigator.clipboard || !window.ClipboardItem) return FB.copy(text);
    return navigator.clipboard.write([new ClipboardItem({ 'text/html': new Blob([html], { type: 'text/html' }), 'text/plain': new Blob([text], { type: 'text/plain' }) })])
      .then(function () { return true; }, function () { return FB.copy(text); });
  };
  FB.docx = function (d) {
    var x = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, ''); };
    var run = function (t, i, b) { return '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>' + (b ? '<w:b/>' : '') + (i ? '<w:i/>' : '') + '<w:sz w:val="24"/></w:rPr><w:t xml:space="preserve">' + x(t) + '</w:t></w:r>'; };
    var body = '<w:p><w:pPr><w:spacing w:line="480" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr>' + run(TITLES[d.style], false, d.style === 'apa') + '</w:p>' +
      d.sources.map(function (s) { return '<w:p><w:pPr><w:spacing w:line="480" w:lineRule="auto"/><w:ind w:left="720" w:hanging="720"/></w:pPr>' + s.entry.map(function (p) { return run(p[0], p[1]); }).join('') + '</w:p>'; }).join('');
    var head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n';
    return FB.zip([
      { name: '[Content_Types].xml', data: head + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>' },
      { name: '_rels/.rels', data: head + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>' },
      { name: 'word/document.xml', data: head + '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' + body + '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr></w:body></w:document>' }
    ], 'application/vnd.openxmlformats-officedocument.wordprocessingml.document');
  };
  FB.packFile = function (kind, dataJson) {
    var d = parse(dataJson), n = 'sources-' + (d.name || 'faves').normalize('NFKD').replace(/[^\w]+/g, '-').replace(/^-|-$/g, '').toLowerCase().slice(0, 40) + '-' + d.style;
    if (kind === 'docx') FB.saveBlob(n + '.docx', FB.docx(d));
    if (kind === 'bib') FB.download(n + '.bib', d.bibtex, 'application/x-bibtex');
    if (kind === 'ris') FB.download(n + '.ris', d.ris, 'application/x-research-info-systems');
  };
  /* Prints only the source list, black on white, whatever the app looks like. */
  FB.packPrint = function (dataJson) {
    var f = document.createElement('iframe');
    f.setAttribute('aria-hidden', 'true'); f.style.cssText = 'position:fixed;width:0;height:0;border:0;right:0;bottom:0';
    document.body.appendChild(f);
    var doc = f.contentDocument;
    doc.open();
    doc.write('<!doctype html><meta charset="utf-8"><title>Sources</title><style>:root{color-scheme:light}body{font:12pt "Times New Roman",serif;color:#000;background:#fff;margin:0}h1{font-size:12pt;text-align:center;font-weight:bold}p{overflow-wrap:anywhere;break-inside:avoid}</style>' + FB.packHtml(dataJson));
    doc.close();
    setTimeout(function () { f.contentWindow.focus(); f.contentWindow.print(); setTimeout(function () { f.remove(); }, 60000); }, 150);
  };
})();
