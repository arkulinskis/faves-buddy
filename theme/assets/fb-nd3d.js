/* fb-nd3d.js: the landing page's messy desk (needs nd-stage.js). FB.desk(host) wires one element:
     [data-scene]  gets the 3D scene; the HTML inside it is the still version (kept without WebGL)
     [data-tidy]   button: Tidy it / Mess it up again     [data-say]  a role="status" line in plain words
     [data-drawer] buttons, one per drawer: the same as pulling that drawer in the scene
   Tab cards, pins and screenshots float about; tidying flies them into labelled drawers, the ones used last stand on top.
   Dragging or tapping a card files it and says why it belongs there; putting it in another drawer is fine too, as in the app.
   It draws only while something moves (and at most 10 s of drifting), never off screen; reduced motion jumps to the end. */
(function () {
  'use strict';
  var FB = window.FB = window.FB || {};
  var DRAWERS = [['recipes', '🧑‍🍳', 'Recipes', '#E6A15C'], ['cafes', '☕', 'Cafés', '#C49A78'], ['read', '📖', 'To read', '#8AB4F8'],
    ['trips', '🧳', 'Trips', '#7BC8A4'], ['gifts', '🎁', 'Gifts', '#EF9AB5'], ['watch', '🎬', 'To watch', '#B39DDB']];
  // [drawer, emoji, title, kind, used last, why]
  var THINGS = [
    ['recipes', '🍣', 'Maple miso salmon', 'tab', 1, 'the page itself says it is a recipe'],
    ['recipes', '🥞', 'Fluffy pancakes', 'tab', 0, 'the page itself says it is a recipe'],
    ['recipes', '🍜', 'Ramen at home', 'shot', 0, 'the words “ingredients” and “minutes” are in the picture'],
    ['recipes', '🥧', 'Grandma’s apple pie', 'shot', 1, 'the words “flour” and “oven” are in the picture'],
    ['cafes', '☕', 'Café Lumière', 'pin', 1, 'OpenStreetMap lists this place as a café'],
    ['cafes', '🥐', 'The croissant place', 'pin', 0, 'OpenStreetMap lists this place as a bakery café'],
    ['cafes', '🫖', 'Tea room, hidden yard', 'tab', 1, 'you filed two other pages from this site under Cafés'],
    ['cafes', '🍰', 'Cake on Sunday?', 'shot', 0, 'the word “café” is in the picture'],
    ['read', '🐋', 'How whales sleep', 'tab', 1, 'it is an article, about 6 minutes long'],
    ['read', '📰', 'The slow web', 'tab', 0, 'it is an article, about 9 minutes long'],
    ['read', '🏛️', 'A museum of lost things', 'tab', 0, 'it is an article, about 4 minutes long'],
    ['read', '🌱', 'Why moss matters', 'tab', 1, 'it is an article, about 12 minutes long'],
    ['trips', '🏝️', 'Ferry timetable', 'tab', 1, 'the page is about a ferry line'],
    ['trips', '⛺', 'Quiet campsite', 'pin', 0, 'OpenStreetMap lists this place as a campsite'],
    ['trips', '🗼', 'View from the tower', 'pin', 1, 'OpenStreetMap lists this place as a viewpoint'],
    ['trips', '🚲', 'Bike route, 24 km', 'shot', 0, 'the words “route” and “km” are in the picture'],
    ['gifts', '🧣', 'Scarf for Sam', 'tab', 1, 'it is a shop page and your note says “for Sam”'],
    ['gifts', '🪴', 'Tiny plant pots', 'tab', 0, 'you filed this shop under Gifts before'],
    ['gifts', '🎲', 'Board game, 2 players', 'shot', 0, 'the words “for ages” and a price are in the picture'],
    ['watch', '🎥', 'That film with the train', 'tab', 1, 'the page is about a film'],
    ['watch', '🐧', 'Penguins, live', 'tab', 0, 'it is a video page'],
    ['watch', '🎸', 'Concert poster', 'shot', 0, 'there is a date and a stage in the picture']
  ];
  var NAME = {};
  DRAWERS.forEach(function (d) { NAME[d[0]] = d[2]; });

  function paper(T, g, thing, w, h) {
    var c = document.createElement('canvas'), k = 260; c.width = Math.round(w * k); c.height = Math.round(h * k);
    var x = c.getContext('2d'), W = c.width, H = c.height, col = DRAWERS.filter(function (d) { return d[0] === thing[0]; })[0][3];
    x.fillStyle = '#FBF8FF'; x.fillRect(0, 0, W, H);
    if (thing[3] === 'tab') {
      x.fillStyle = '#DDD5EA'; x.fillRect(0, 0, W, H * .2);
      x.fillStyle = '#FBF8FF'; x.beginPath(); x.roundRect(W * .05, H * .05, W * .46, H * .3, 12); x.fill();
      x.fillStyle = col; x.beginPath(); x.arc(W * .12, H * .125, H * .045, 0, 7); x.fill();
      x.fillStyle = '#6F6680'; x.beginPath(); x.roundRect(W * .18, H * .1, W * .26, H * .05, 4); x.fill();
    } else { x.fillStyle = col; x.globalAlpha = .55; x.fillRect(0, 0, W, H * .56); x.globalAlpha = 1; }
    x.textAlign = 'center'; x.textBaseline = 'middle';
    x.font = Math.round(H * (thing[3] === 'tab' ? .3 : .26)) + 'px "Segoe UI Emoji","Apple Color Emoji","Noto Color Emoji",sans-serif';
    x.fillStyle = '#1D1B20'; x.fillText(thing[1], W / 2, H * (thing[3] === 'tab' ? .44 : .3));
    var size = Math.round(k * (thing[3] === 'tab' ? .115 : .1)); x.font = '600 ' + size + 'px Roboto, Arial, sans-serif';
    var words = thing[2].split(' '), lines = [''], i;
    for (i = 0; i < words.length; i++) { var t = (lines[lines.length - 1] + ' ' + words[i]).trim(); if (x.measureText(t).width > W * .88 && lines[lines.length - 1]) lines.push(words[i]); else lines[lines.length - 1] = t; }
    lines.slice(0, 3).forEach(function (l, n) { x.fillText(l, W / 2, H * (thing[3] === 'tab' ? .74 : .68) + n * size * 1.15); });
    var tx = new T.CanvasTexture(c); tx.colorSpace = T.SRGBColorSpace; tx.anisotropy = 4;
    return tx;
  }
  function rounded(T, w, h, r) {
    var s = new T.Shape(), x = -w / 2, y = -h / 2;
    s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r); s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y);
    return s;
  }
  function face(T, w, h, r) {   // a flat rounded rectangle whose texture fills it
    var g = new T.ShapeGeometry(rounded(T, w, h, r), 5), p = g.attributes.position, uv = g.attributes.uv;
    for (var i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / w + .5, p.getY(i) / h + .5);
    return g;
  }
  function slab(T, w, h, d, r) { var g = new T.ExtrudeGeometry(rounded(T, w, h, r), { depth: d, bevelEnabled: false, curveSegments: 5 }); g.translate(0, 0, -d); return g; }
  var ease = function (t) { return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };

  FB.desk = function (host) {
    if (!host || host.__desk) return;
    host.__desk = true;
    var box = host.querySelector('[data-scene]'), btn = host.querySelector('[data-tidy]'), say = host.querySelector('[data-say]');
    var drawerBtns = [].slice.call(host.querySelectorAll('[data-drawer]')), tidy = false, scene = null;
    var speak = function (t) { say.textContent = t; };
    function label() { btn.querySelector('span').textContent = tidy ? 'Mess it up again' : 'Tidy it'; host.classList.toggle('is-tidy', tidy); }
    btn.addEventListener('click', function () {
      tidy = !tidy; label();
      if (scene) scene.all(tidy);
      speak(tidy ? 'Done: ' + THINGS.length + ' things in ' + DRAWERS.length + ' drawers, and the ten you used last on top.' : 'And loose again.');
    });
    drawerBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        var k = b.getAttribute('data-drawer');
        if (scene) scene.drawer(k); else speak(NAME[k] + ': ' + THINGS.filter(function (t) { return t[0] === k; }).map(function (t) { return t[2]; }).join(', ') + '.');
      });
    });
    label();
    if (!window.ND || !box) return;
    var opt = { still: true, fov: 32, camera: [0, 1.5, 15], look: [0, .55, 0], build: build }, stage = ND.stage(box, opt), alive = true, seen = true;
    var io = new IntersectionObserver(function (e) { seen = e[e.length - 1].isIntersecting; if (seen && scene) scene.wake(); }); io.observe(box);

    function build(ctx) {
      var T = ctx.THREE, S = ctx.scene, cam = ctx.camera, calm = ND.calm(), R = Math.random, now = 0, awake = 0, raf = 0, held = null, hover = null, items = [], drawers = {};
      S.add(new T.HemisphereLight(0xffffff, 0x6b5a8e, 2.1));
      var sun = new T.DirectionalLight(0xffffff, 2); sun.position.set(-4, 8, 9); S.add(sun);
      var wood = new T.MeshLambertMaterial({ color: '#5B4691' }), side = new T.MeshLambertMaterial({ color: '#4A3879' }), edge = new T.MeshLambertMaterial({ color: '#E9E2F3' });
      var desk = new T.Group(); desk.position.y = -3.25; S.add(desk);
      var CW = 6.3, CH = 2.9, CD = 2.1, dw = 1.96, dh = 1.28;
      var body = new T.Mesh(slab(T, CW, CH, CD, .16), wood); body.position.set(0, CH / 2, 0); desk.add(body);
      var top = new T.Mesh(slab(T, CW + .3, .16, CD + .3, .07), new T.MeshLambertMaterial({ color: '#7A62B8' })); top.position.set(0, CH + .07, .15); desk.add(top);
      var shelf = new T.Mesh(slab(T, CW, .1, .7, .04), new T.MeshLambertMaterial({ color: '#7A62B8' })); shelf.position.set(0, CH + 1.2, -.95); desk.add(shelf);
      [-1, 1].forEach(function (s) { var p = new T.Mesh(new T.BoxGeometry(.12, 1.1, .5), wood); p.position.set(s * (CW / 2 - .2), CH + .65, -1.3); desk.add(p); });
      var floor = new T.Mesh(new T.CircleGeometry(4.1, 48), new T.MeshBasicMaterial({ color: '#2B2636' })); floor.rotation.x = -Math.PI / 2; floor.scale.y = .4; floor.position.set(0, -.02, -.4); desk.add(floor);
      DRAWERS.forEach(function (d, i) {
        var g = new T.Group(), col = i % 3, row = i < 3 ? 1 : 0;
        g.position.set((col - 1) * (dw + .08), .13 + dh / 2 + row * (dh + .08), 0); desk.add(g);
        var front = new T.Mesh(slab(T, dw, dh, .1, .12), new T.MeshLambertMaterial({ color: '#CFC0F0' })); front.position.z = .1; g.add(front);
        var c = document.createElement('canvas'); c.width = 440; c.height = 280; var x = c.getContext('2d');
        x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = '#24163F';
        x.font = '92px "Segoe UI Emoji","Apple Color Emoji","Noto Color Emoji",sans-serif'; x.fillText(d[1], 220, 78);
        x.font = '600 58px Roboto, Arial, sans-serif'; x.fillText(d[2], 220, 174);
        x.fillStyle = '#5B4691'; x.beginPath(); x.roundRect(160, 226, 120, 20, 10); x.fill();
        var tx = new T.CanvasTexture(c); tx.colorSpace = T.SRGBColorSpace; tx.anisotropy = 4;
        var f = new T.Mesh(face(T, dw, dh, .12), new T.MeshBasicMaterial({ map: tx, transparent: true })); f.position.z = .106; g.add(f);
        var bin = new T.Mesh(new T.BoxGeometry(dw - .2, .06, 1.5), side); bin.position.set(0, -dh / 2 + .1, -.75); g.add(bin);
        [-1, 1].forEach(function (s) { var w = new T.Mesh(new T.BoxGeometry(.06, dh * .62, 1.5), side); w.position.set(s * (dw / 2 - .1), -dh * .17, -.75); g.add(w); });
        front.userData.drawer = f.userData.drawer = d[0]; ctx.pickables.push(front, f);
        drawers[d[0]] = { g: g, open: 0, want: 0, until: 0, n: 0, z: 0 };
      });
      var tops = 0;
      THINGS.forEach(function (t, i) {
        var g = new T.Group(), w = t[3] === 'shot' ? .72 : 1.12, h = t[3] === 'shot' ? 1.02 : .8, hit;
        if (t[3] === 'pin') {
          var m = new T.MeshLambertMaterial({ color: DRAWERS.filter(function (d) { return d[0] === t[0]; })[0][3] });
          hit = new T.Mesh(new T.SphereGeometry(.36, 24, 16), m); hit.position.y = .22; g.add(hit);
          var cone = new T.Mesh(new T.ConeGeometry(.29, .56, 24), m); cone.rotation.x = Math.PI; cone.position.y = -.2; g.add(cone);
          var c = document.createElement('canvas'); c.width = c.height = 128; var x = c.getContext('2d'); x.fillStyle = '#FBF8FF'; x.beginPath(); x.arc(64, 64, 62, 0, 7); x.fill();
          x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillStyle = '#1D1B20'; x.font = '72px "Segoe UI Emoji","Apple Color Emoji","Noto Color Emoji",sans-serif'; x.fillText(t[1], 64, 70);
          var tx = new T.CanvasTexture(c); tx.colorSpace = T.SRGBColorSpace;
          var disc = new T.Mesh(new T.CircleGeometry(.27, 28), new T.MeshBasicMaterial({ map: tx, transparent: true })); disc.position.set(0, .22, .365); g.add(disc);
          w = .72; h = .9;
        } else {
          hit = new T.Mesh(slab(T, w, h, .05, .08), edge); g.add(hit);
          var f = new T.Mesh(face(T, w, h, .08), new T.MeshBasicMaterial({ map: paper(T, null, t, w, h) })); f.position.z = .004; g.add(f); f.userData.item = i; ctx.pickables.push(f);
        }
        hit.userData.item = i; ctx.pickables.push(hit); S.add(g);
        var it = { g: g, t: t, i: i, w: w, h: h, top: t[4] ? tops++ : -1, state: 'mess', from: null, to: null, k: 1, wait: 0, dur: 1, phase: R() * 6.28, slot: 0 };
        it.slot = drawers[t[0]].n++; items.push(it);
      });
      // scattered: a loose spiral, so nothing hides everything else; narrower screens pile higher
      var order = items.map(function (_, i) { return i * 7 % items.length; });
      function messy(it) {
        var n = order[it.i], a = n * 2.4 + .6, r = Math.sqrt((n + .6) / items.length), wide = Math.min(1.25, Math.max(.8, cam.aspect));
        return { p: [Math.cos(a) * r * 3.35 * wide, 1.15 + Math.sin(a) * r * 2.65, .6 + (n % 5) * .42], r: [Math.sin(n * 5.1) * .18, Math.cos(n * 3.7) * .3, Math.sin(n * 2.3) * .5], s: 1 };
      }
      function place(it) {
        if (it.state === 'mess') return messy(it);
        if (it.state === 'top') { var up = it.top >= tops / 2, a = it.top % (tops / 2) - (tops / 2 - 1) / 2; return { p: [a * 1.24, -3.25 + CH + (up ? 1.25 : .15) + it.h * .5, up ? -1.1 : .45], r: [-.05, 0, 0], s: 1.02 }; }
        var d = drawers[it.state]; return { p: [d.g.position.x + (it.slot % 2 - .5) * .5, -3.25 + d.g.position.y - .06, d.g.position.z - .35 - it.slot * .26], r: [-.12, 0, 0], s: .72 };
      }
      function put(it, o) { it.g.position.fromArray(o.p); it.g.rotation.set(o.r[0], o.r[1], o.r[2]); it.g.scale.setScalar(o.s); }
      function move(it, state, wait) {
        it.from = { p: it.g.position.toArray(), r: [it.g.rotation.x, it.g.rotation.y, it.g.rotation.z], s: it.g.scale.x };
        it.state = state; it.k = calm ? 1 : 0; it.wait = calm ? 0 : wait || 0; it.dur = .75 + R() * .25;
      }
      function openFor(key, secs) { drawers[key].until = Math.max(drawers[key].until, now + secs); }
      function frame(_, dt) {
        now += dt; var busy = false;
        Object.keys(drawers).forEach(function (k) {
          var d = drawers[k], want = now < d.until ? 1 : 0;
          d.open += (want - d.open) * (calm ? 1 : Math.min(1, dt * 7)); if (Math.abs(want - d.open) < .002) d.open = want; if (d.open !== want || want) busy = true;
          d.g.position.z = d.open * 1.35;
        });
        items.forEach(function (it) {
          if (it === held) { busy = true; return; }
          if (it.wait > 0) { it.wait -= dt; busy = true; return; }
          var o = place(it);
          if (it.k < 1) {
            it.k = Math.min(1, it.k + dt / it.dur); busy = true;
            var e = ease(it.k), f = it.from, up = Math.sin(Math.PI * e), m = function (a, b) { return a + (b - a) * e; };
            put(it, { p: [m(f.p[0], o.p[0]), m(f.p[1], o.p[1]) + up * .55, m(f.p[2], o.p[2]) + up * 1.6], r: [m(f.r[0], o.r[0]), m(f.r[1], o.r[1]), m(f.r[2], o.r[2])], s: m(f.s, o.s) });
          } else {
            if (it.state === 'mess' && !calm) { o.p[1] += Math.sin(now * .9 + it.phase) * .07; o.r[2] += Math.sin(now * .6 + it.phase) * .04; }
            if (it === hover) { o.s *= 1.12; o.p[2] += .35; }
            put(it, o);
          }
          it.g.visible = !(DRAWERS.some(function (d) { return d[0] === it.state; }) && it.k >= 1 && drawers[it.state].open < .02);
        });
        return busy;
      }
      function tick() {
        raf = 0; if (!alive || !seen) return;
        busyNow = false; stage.redraw();
        if (busyNow || now < awake) raf = requestAnimationFrame(tick);
      }
      var busyNow = false;
      function wake(secs) { awake = Math.max(awake, now + (calm ? 0 : secs || 10)); if (!raf) raf = requestAnimationFrame(tick); if (calm) setTimeout(function () { stage.redraw(); }, 30); }
      function home(it) { return it.top >= 0 ? 'top' : it.t[0]; }
      function count() {
        var out = items.filter(function (it) { return it.state === 'mess'; }).length;
        if (!out !== tidy) { tidy = !out; label(); }
      }
      function file(it, where) {
        var own = it.t[0], key = where || own;
        if (where && where !== own) { speak('“' + it.t[2] + '” goes in ' + NAME[where] + ', because you said so. It would have picked ' + NAME[own] + ': ' + it.t[5] + '.'); move(it, where); openFor(where, 1.1); }
        else { speak('“' + it.t[2] + '” belongs in ' + NAME[own] + ': ' + it.t[5] + '.' + (it.top >= 0 && !where ? ' You used it lately, so it also stands on top.' : '')); move(it, where ? own : home(it)); if (it.state !== 'top') openFor(key, 1.1); }
        count(); wake(3);
      }
      function drawer(k) {
        var inside = items.filter(function (it) { return it.state === k || (it.t[0] === k && it.state === 'top'); }), out = items.filter(function (it) { return it.t[0] === k && it.state === 'mess'; });
        if (out.length) { out.forEach(function (it, i) { move(it, home(it), i * .08); }); openFor(k, 1.2 + out.length * .08); speak(NAME[k] + ' is tidy again.'); }
        else { openFor(k, 1.3); inside.forEach(function (it, i) { move(it, 'mess', .25 + i * .1); }); speak('Out of ' + NAME[k] + ': ' + inside.map(function (it) { return it.t[2]; }).join(', ') + '.'); }
        count(); wake(4);
      }
      scene = {
        wake: wake, drawer: drawer, items: items, drawers: drawers, camera: cam,
        all: function (yes) {
          items.forEach(function (it, i) { var s = yes ? home(it) : 'mess'; if (it.state !== s) move(it, s, i * .045); });
          DRAWERS.forEach(function (d) { openFor(d[0], yes ? 2.1 : 1.2); });
          wake(yes ? 3 : 10);
        }
      };
      // ---- drag, tap, hover
      var ray = new T.Raycaster(), v2 = new T.Vector2(), plane = new T.Plane(new T.Vector3(0, 0, 1), -3), v3 = new T.Vector3(), down = null;
      function aim(e) { var b = box.getBoundingClientRect(); v2.set((e.clientX - b.left) / b.width * 2 - 1, -(e.clientY - b.top) / b.height * 2 + 1); ray.setFromCamera(v2, cam); }
      function hitOf(e, only) {
        aim(e);
        var hs = ray.intersectObjects(ctx.pickables, false).filter(function (h) { return h.object.parent.visible !== false && (!only || h.object.userData.drawer); });
        return hs[0] && hs[0].object.userData;
      }
      function onDown(e) {
        if (e.button) return;
        var u = hitOf(e); if (!u) return;
        down = { x: e.clientX, y: e.clientY, u: u, id: e.pointerId, moved: false };
      }
      function onMove(e) {
        if (!down) {
          if (e.pointerType === 'touch') return;
          var u = hitOf(e), it = u && u.item != null ? items[u.item] : null;
          box.style.cursor = u ? (it ? 'grab' : 'pointer') : '';
          if (it !== hover) { hover = it; wake(1); }
          return;
        }
        if (!down.moved && Math.hypot(e.clientX - down.x, e.clientY - down.y) > 6 && down.u.item != null) {
          down.moved = true; held = items[down.u.item]; hover = null; box.style.cursor = 'grabbing'; try { box.setPointerCapture(e.pointerId); } catch (x) { /* the pointer already left */ }
        }
        if (held) { aim(e); if (ray.ray.intersectPlane(plane, v3)) { held.g.position.copy(v3); held.g.rotation.set(0, 0, 0); held.g.scale.setScalar(1.1); } wake(1); if (calm) stage.redraw(); }
      }
      function onUp(e) {
        var d = down; down = null; if (!d) return;
        box.style.cursor = '';
        if (e.type === 'pointercancel') { if (held) { var h = held; held = null; move(h, h.state); wake(2); } return; }
        if (held) { var it = held; held = null; var u = hitOf(e, true); file(it, u && u.drawer); return; }
        if (d.u.drawer) return drawer(d.u.drawer);
        var t = items[d.u.item];
        if (t.state === 'mess') file(t); else speak('“' + t.t[2] + '” is in ' + NAME[t.t[0]] + ': ' + t.t[5] + '.');
      }
      box.addEventListener('pointerdown', onDown); box.addEventListener('pointermove', onMove); box.addEventListener('pointerup', onUp); box.addEventListener('pointercancel', onUp);
      box.addEventListener('pointerleave', function () { if (hover) { hover = null; wake(1); } });
      items.forEach(function (it) { if (tidy) it.state = home(it); put(it, place(it)); });
      setTimeout(function () { wake(10); }, 0);
      return {
        frame: function (t, dt) { busyNow = frame(t, dt) || busyNow; },
        resize: function (w, h) {   // keep the whole desk and the pile in view on every shape of screen
          var a = w / h, need = Math.max(3.95, 3.75 / a) / Math.tan(16 * Math.PI / 180);
          cam.position.set(0, 1.5, need + .9); cam.lookAt(0, .35, 0);
        },
        dispose: function () { alive = false; scene = null; cancelAnimationFrame(raf); io.disconnect(); }
      };
    }
    host.__scene = function () { return scene; };
  };
})();
