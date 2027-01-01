/* SprzedanoZa.pl – quiz „Zgadnij cenę”, według docs/design/quiz/HANDOFF-quiz.md. Dane: /zgadnij-cene/dane?miasto=…
   Link z wyzwaniem: ?miasto=krakow&gra=12-55-78-90-11&wynik=346 (te same okolice, wynik znajomego).
   Pojedynek (#qz-duel): okolice i mediany przychodzą z serwera, wynik wraca do niego po ostatniej rundzie. Zapis: duel.js. */
(function () {
  'use strict';
  var root = document.querySelector('[data-quiz]');
  if (!root) return;
  var MIX = 'piec-miast', NBSP = '\u00a0', SVG = 'http://www.w3.org/2000/svg';
  var ROUNDS = +root.dataset.rounds, FULL = ROUNDS * 100, MIN = 5000, MAX = 30000;
  var RANKS = JSON.parse(document.getElementById('qz-ranks').textContent);
  function $(s) { return root.querySelector(s); }
  function $$(s) { return Array.prototype.slice.call(root.querySelectorAll(s)); }
  function text(s, t) { $$(s).forEach(function (e) { e.textContent = t; }); }
  function fmt(n) { var s = String(Math.round(n)); return s.length > 4 ? s.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP) : s; }
  function plural(n, one, few, many) {
    var d = n % 10, h = n % 100;
    return n === 1 ? one : d > 1 && d < 5 && (h < 12 || h > 14) ? few : many;
  }
  function el(tag, cls, t) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (t != null) e.textContent = t;
    return e;
  }
  function svg(tag, attrs, t) {
    var e = document.createElementNS(SVG, tag);
    Object.keys(attrs).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    if (t != null) e.textContent = t;
    return e;
  }
  function shuffle(a) {
    a = a.slice();
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)), t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }
  /* każdy 1% różnicy to 4 punkty mniej, od 25% – 0 */
  function points(g, a) { return Math.max(0, Math.round(100 * (1 - Math.abs(g / a - 1) * 100 / 25))); }
  function diff(g, a) {
    var d = (g / a - 1) * 100;
    if (Math.abs(d) < .05) return g === a ? 'co do złotówki!' : 'prawie idealnie!';
    return (d > 0 ? 'za wysoko o ' : 'za nisko o ') + Math.abs(d).toFixed(1).replace('.', ',') + '%';
  }
  function verdict(p) { return p >= 95 ? 'Strzał w dziesiątkę!' : p >= 75 ? 'Bardzo blisko' : p >= 50 ? 'Nieźle' : p > 0 ? 'Daleko, ale punktuje' : 'Pudło'; }

  var radios = $$('[name=qz-miasto]'), slugs = radios.map(function (r) { return r.value; });
  var cities = slugs.filter(function (s) { return s !== MIX; });
  var card = $('[data-card]'), start = $('[data-start]'), play = $('[data-play]'), end = $('[data-end]');
  var go = $('[data-go]'), err = $('[data-err]'), form = $('[data-form]'), num = $('#qz-n'), range = $('[data-range]'), res = $('[data-res-in]');
  function json(id) { var e = document.getElementById(id); return e ? JSON.parse(e.textContent) : null; }
  var D = window.SZDuel, duel = json('qz-duel'), rematch = json('qz-rematch');
  if (duel && D.role(duel.code) === 'a') { start.hidden = true; return; }  // autor pojedynku czeka na rywala (duel.js)
  var store = {}, seen = {}, mode, rounds = [], at = 0, turn = 0, friend = null;
  var nameB = $('[data-name-b]'), make = $('[data-make]'), makeErr = $('[data-make-err]');
  var side = rematch && D.role(rematch.code), rival = side ? rematch[side === 'a' ? 'b' : 'a'] : '';  // przeciwnik w rewanżu
  var inMatch = side === 'b' && rematch.match;  // następne starcie trwającego meczu
  var label = duel ? root.dataset.match ? 'Mecz · starcie ' + root.dataset.match : 'Pojedynek' : inMatch ? 'Mecz · starcie ' + inMatch.next_leg : 'Quiz';

  function load(slug) {
    if (!store[slug]) {
      store[slug] = fetch('/zgadnij-cene/dane?miasto=' + encodeURIComponent(slug)).then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      }).catch(function (e) { delete store[slug]; throw e; });
    }
    return store[slug];
  }
  function show(part, head) {
    [start, play, end].forEach(function (s) { s.hidden = s !== part; });
    $('[data-bar]').hidden = part === start;
    document.querySelector('[data-lead]').hidden = part !== start;
    if (!head) return;
    head.focus({ preventScroll: true });
    var b = card.getBoundingClientRect();
    if (b.top < 0 || b.bottom > window.innerHeight) card.scrollIntoView({ block: 'start' });
  }
  function modeName() { return radios[slugs.indexOf(mode)].dataset.name; }

  /* --- losowanie: najwyżej jedna okolica z ceną bliską medianie miasta (inaczej wygrywałby ten, kto nie rusza suwaka);
     dzielnice na zmianę z osiedlami; okolice już pokazane wracają, gdy zabraknie nowych --- */
  var EASY = 1;
  function near(c, p) { return Math.abs(p.median / c.median - 1) < .08; }
  function mixKinds(list) {
    var a = [], b = [], out = [];
    shuffle(list).forEach(function (p) { (p.d ? b : a).push(p); });
    while (a.length || b.length) { if (a.length) out.push(a.pop()); if (b.length) out.push(b.pop()); }
    return out;
  }
  function draw(sets, m) {
    var easy = 0;
    function pick(c, n) {
      var fresh = c.places.filter(function (p) { return !seen[p.id]; });
      if (fresh.length < n) { c.places.forEach(function (p) { delete seen[p.id]; }); fresh = c.places; }
      var hard = mixKinds(fresh.filter(function (p) { return !near(c, p); })), soft = mixKinds(fresh.filter(function (p) { return near(c, p); }));
      var k = Math.max(Math.min(EASY - easy, soft.length, Math.random() < n / ROUNDS ? 1 : 0), Math.min(n, soft.length, n - hard.length));
      easy += k;
      return shuffle(soft.slice(0, k).concat(hard.slice(0, n - k))).map(function (p) { return { c: c, p: p }; });
    }
    if (m !== MIX) return pick(sets[0], ROUNDS);
    return shuffle(sets).slice(0, ROUNDS).map(function (c) { return pick(c, 1)[0]; });
  }
  function fromLink(sets, ids) {
    var out = [];
    ids.forEach(function (id) {
      sets.forEach(function (c) {
        c.places.forEach(function (p) { if (p.id === id && !out.some(function (r) { return r.p === p; })) out.push({ c: c, p: p }); });
      });
    });
    return out.length === ROUNDS ? out : null;
  }

  /* pojedynek: nazwy i mediany z chwili utworzenia, mapa miasta bieżąca */
  function fromDuel(sets) {
    return duel.rounds.map(function (r) {
      return { c: sets.filter(function (c) { return c.slug === r.city; })[0], rival: { guess: r.guess, pts: r.pts },
        p: { id: r.id, name: r.name, type: r.type, loc: r.loc, median: r.median, n: r.n, url: r.url, bg: r.bg, d: r.own ? r.d : null, outline: r.d } };
    });
  }

  /* --- mapa: 'teaser' (okolice z tej gry jako „?”), 'ask' (tylko pytana), 'show' (ceny; kolejne rundy nadal „?”) --- */
  function shape(c, p) { return p.d || p.outline || c.shapes.filter(function (s) { return s.id === p.id; })[0].d; }
  function $$l(g) { return Array.prototype.slice.call(g.childNodes); }
  function map(box, c, state, target, label) {
    var s = svg('svg', { viewBox: '-8 -8 ' + (c.w + 16) + ' ' + (c.h + 16), 'class': 'amap', role: 'img', 'aria-label': label });
    var later = rounds.filter(function (r, i) { return r.c === c && (state === 'teaser' || state === 'show' && i > at); }).map(function (r) { return r.p; });
    function isLater(id) { return later.some(function (p) { return p.id === id; }); }
    var lbl = svg('g', { 'class': 'lbl', 'aria-hidden': 'true' }), marks = [];
    box.textContent = '';
    box.appendChild(s);
    s.appendChild(svg('path', { 'class': 'ol', d: c.outline }));
    c.shapes.forEach(function (a) {
      var open = state === 'show' && !isLater(a.id);
      s.appendChild(svg('path', { 'class': 'sh', d: a.d, fill: open ? a.bg : '#EDF0F4' }));
      if (open && a.lx && a.val) lbl.appendChild(svg('text', { x: a.lx, y: a.ly, fill: a.fg, 'class': a.sm ? 'sm' : '' }, a.val));
    });
    later.forEach(function (p) {
      var e = svg('path', { 'class': 'qz-later', d: shape(c, p) });
      s.appendChild(e);
      marks.push([e, '#1F4FD1']);
    });
    if (target) {
      var d = shape(c, target), fill = state === 'show' ? target.bg : '#1F4FD1';
      s.appendChild(svg('path', { 'class': 'qz-r1', d: d }));
      s.appendChild(svg('path', { 'class': 'qz-r2', d: d }));
      var t = svg('path', { d: d, fill: fill });
      s.appendChild(t);
      if (state === 'ask') marks.push([t, '#fff']);
      var b = t.getBBox();
      if (target.d) $$l(lbl).forEach(function (l) {  // cena dzielnicy nie może zasłaniać obrysu osiedla
        var x = +l.getAttribute('x'), y = +l.getAttribute('y') - 5;
        if (x > b.x - 22 && x < b.x + b.width + 22 && y > b.y - 14 && y < b.y + b.height + 14) l.remove();
      });
      if (state === 'ask' && Math.min(b.width, b.height) < c.w * .08) {  // mały obszar łatwo przeoczyć na telefonie
        s.appendChild(svg('circle', { 'class': 'qz-ring', cx: b.x + b.width / 2, cy: b.y + b.height / 2, r: Math.max(b.width, b.height) / 2 + 18 }));
      }
    }
    s.appendChild(lbl);
    marks.forEach(function (m) {
      var b = m[0].getBBox();
      if (Math.min(b.width, b.height) >= 24) lbl.appendChild(svg('text', { x: b.x + b.width / 2, y: b.y + b.height / 2 + 6, fill: m[1], 'class': 'qm' }, '?'));
    });
  }

  /* --- ekran startowy: losujemy od razu, żeby pokazać okolice na mapie --- */
  function prepare(m, ids) {
    var my = ++turn;
    mode = m;
    go.disabled = true; err.hidden = true;
    var r = radios[slugs.indexOf(m)];
    r.checked = true;
    document.querySelectorAll('[data-eyebrow]').forEach(function (e) { e.textContent = label + ' · ' + r.dataset.name; });
    if (!duel) $('[data-start-h]').textContent = 'Myślisz, że znasz ceny ' + r.dataset.loc + '?';
    return Promise.all((m === MIX ? cities : [m]).map(load)).then(function (sets) {
      if (my !== turn) return;  // w międzyczasie wybrano inne miasto
      rounds = duel ? fromDuel(sets) : ids && fromLink(sets, ids);
      if (!rounds) { friend = null; rounds = draw(sets, m); }  // okolice ze starego linku mogły zniknąć
      at = 0;
      challenge();
      var box = $('[data-teaser]');
      box.textContent = '';
      box.className = m === MIX ? 'qz-five' : '';
      (m === MIX ? rounds.map(function (x) { return x.c; }) : sets).forEach(function (c) {
        var cell = el('div');
        box.appendChild(cell);
        map(cell, c, 'teaser', null, 'Mapa: ' + c.name + ', z zaznaczonymi okolicami do zgadywania');
        if (m === MIX) cell.appendChild(el('span', '', c.name));
      });
      $('[data-teaser-cap]').textContent = ROUNDS + ' okolic czeka na Twoją wycenę' + (m === MIX ? '' : ' · Granice: ' + sets[0].source);
      go.disabled = false;
    }).catch(function () {
      if (my !== turn) return;
      err.textContent = 'Nie udało się wczytać mapy. Sprawdź połączenie i wybierz miasto jeszcze raz.';
      err.hidden = false;
    });
  }
  function challenge() {
    var f = $('[data-friend]');
    if (rival) {
      f.hidden = false;
      f.textContent = inMatch ? rematch.match.text + ', gracie do ' + inMatch.target + ' wygranych. Zagraj nowe okolice i wyślij link: ' + rival + ' dostanie te same.' :
        'Rewanż. Zagraj nowe okolice, a potem wyślij link: ' + rival + ' dostanie te same.';
      return;
    }
    f.hidden = !friend;
    if (friend) f.textContent = 'Twój znajomy ma ' + friend.score + NBSP + 'pkt w tych samych okolicach. Pobijesz?';
  }
  radios.forEach(function (r) { r.addEventListener('change', function () { friend = null; prepare(r.value); }); r.addEventListener('click', function () { if (!err.hidden) prepare(r.value); }); });
  function begin() {
    rounds.forEach(function (r) { seen[r.p.id] = 1; });
    ask();
  }
  function fail(box, e) { box.textContent = e.message; box.hidden = false; }
  go.addEventListener('click', function () {
    if (!nameB) return begin();  // zwykła gra albo kolejne starcie z ustalonym pseudonimem
    err.hidden = true; go.disabled = true;
    D.post('/zgadnij-cene/pseudonim', { imie: nameB.value }).then(function (j) { nameB.value = D.name(j.imie); begin(); }, function (e) { fail(err, e); nameB.focus(); })
      .then(function () { go.disabled = false; });
  });
  if (nameB) nameB.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !go.disabled) go.click(); });

  /* --- pytanie --- */
  function sum() { return rounds.reduce(function (s, r) { return s + (r.pts || 0); }, 0); }
  function bar(done) {
    $('[data-round]').textContent = done ? 'Koniec · ' + ROUNDS + ' z ' + ROUNDS : 'Runda ' + (at + 1) + ' z ' + ROUNDS;
    var o = $('[data-segs]');
    o.textContent = '';
    rounds.forEach(function (r, i) { o.appendChild(el('i', r.pts != null ? 'done' : i === at ? 'now' : '')); });
    $('[data-total]').textContent = sum();
    if (duel) $('[data-rival]').textContent = rounds.reduce(function (s, r) { return s + (r.pts != null ? r.rival.pts : 0); }, 0);
  }
  function value() { return +num.value.replace(/\D/g, ''); }
  function clamp(v) { var c = rounds[at].c; return Math.max(Math.min(MIN, c.lo), Math.min(Math.max(MAX, c.hi), v)); }
  function set(v) { v = clamp(v); num.value = fmt(v); range.value = v; }
  function ask() {
    var r = rounds[at], c = r.c;
    $('[data-q]').textContent = 'Ile kosztuje m²: ' + r.p.name + '?';
    $('[data-q-sub]').textContent = r.p.type + ' · ' + c.name;
    range.min = c.lo; range.max = c.hi;
    set(c.start);
    text('[data-lo]', fmt(c.lo)); text('[data-hi]', fmt(c.hi) + NBSP + 'zł/m²');
    $('[data-hint]').textContent = 'Podpowiedź: mediana ' + c.loc + ' to ' + fmt(c.median) + NBSP + 'zł/m².';
    form.hidden = false; res.hidden = true;
    $('[data-legend]').hidden = true;
    $('[data-map-cap]').textContent = 'Granice: ' + c.source;
    bar();
    show(play);
    map($('[data-map]'), c, 'ask', r.p, 'Mapa: ' + c.name + ', podświetlona okolica: ' + r.p.name);
    show(play, $('[data-q]'));
  }
  range.addEventListener('input', function () { num.value = fmt(range.value); });
  num.addEventListener('input', function () { if (value()) range.value = value(); });
  num.addEventListener('focus', function () { num.select(); });
  num.addEventListener('blur', function () { if (value()) num.value = fmt(value()); });
  $$('[data-by]').forEach(function (b) { b.addEventListener('click', function () { set((value() || rounds[at].c.start) + +b.dataset.by); }); });

  /* --- wynik rundy --- */
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var r = rounds[at], c = r.c, a = r.p.median;
    if (r.pts != null) return;
    var g = clamp(value() || c.start);
    r.guess = g; r.pts = points(g, a);
    function pos(v) { return Math.max(0, Math.min(100, (v - c.lo) / (c.hi - c.lo) * 100)); }
    $('[data-pts]').textContent = '+' + r.pts;
    $('[data-verdict]').textContent = verdict(r.pts);
    if (duel) {
      var v = $('[data-vs]'), q = r.rival;
      v.className = 'dl-vs' + (r.pts > q.pts ? ' up' : r.pts < q.pts ? ' down' : '');
      v.textContent = (r.pts > q.pts ? 'Ta runda jest Twoja. ' : r.pts < q.pts ? 'Ta runda dla rywala. ' : 'Remis w tej rundzie. ') + duel.name + ': ' + fmt(q.guess) + NBSP + 'zł/m², ' + q.pts + NBSP + 'pkt.';
      v.hidden = false;
    }
    $('[data-real]').textContent = fmt(a);
    $('[data-mine]').textContent = fmt(g);
    $('[data-diff]').textContent = diff(g, a);
    $('[data-tru]').style.left = pos(a) + '%';
    $('[data-me]').style.left = pos(g) + '%';
    $('[data-zone]').style.left = pos(a * .75) + '%';
    $('[data-zone]').style.width = pos(a * 1.25) - pos(a * .75) + '%';
    $('[data-src]').textContent = fmt(r.p.n) + ' ' + plural(r.p.n, 'transakcja', 'transakcje', 'transakcji') + ' · Dane do ' + date(c.until);
    $('[data-next-t]').textContent = at + 1 < ROUNDS ? 'Następna runda' : 'Zobacz wynik';
    var l = $('[data-link]');
    l.href = r.p.url; l.textContent = 'Ceny ' + r.p.loc;
    l.appendChild(el('span', 'sr-only', ' (nowa karta)'));
    form.hidden = true; res.hidden = false;
    bar();
    var leg = $('[data-legend]');
    leg.textContent = '';
    c.legend.forEach(function (x) { var d = el('div'), i = el('i'); i.style.background = x.bg; d.appendChild(i); d.appendChild(el('span', '', x.label)); leg.appendChild(d); });
    leg.hidden = false;
    var more = rounds.some(function (x, i) { return i > at && x.c === c; });
    $('[data-map-cap]').textContent = 'Mediany ' + (c.kind === 'dzielnica' ? 'dzielnic' : 'osiedli') + ', tys. zł/m².' + (more ? ' „?” – okolice z kolejnych rund.' : '') + ' Granice: ' + c.source;
    map($('[data-map]'), c, 'show', r.p, 'Mapa median: ' + c.name + ', zaznaczona okolica: ' + r.p.name);
    show(play, $('[data-q]'));
  });
  function date(iso) { return iso.split('-').reverse().join('.'); }
  var nextB = $('[data-next]');
  nextB.addEventListener('click', function () {
    if (duel && at === ROUNDS - 1) return send();
    at += 1;
    if (at < ROUNDS) ask(); else finish();
  });
  function guesses() { return rounds.map(function (r) { return r.guess; }); }
  function send() {
    var box = $('[data-send-err]');
    nextB.disabled = true; box.hidden = true;
    D.post(D.base + duel.code + '/wynik', { imie: nameB ? nameB.value : '', odpowiedzi: guesses() }).then(function (j) {
      if (j.przyjete) { D.add(duel.code, 'b'); location.replace(j.url); return; }
      fail(box, new Error('Ktoś rozegrał ten pojedynek przed Tobą, więc Twój wynik się nie zapisał. '));
      var l = el('a', '', 'Zobacz tamten wynik');
      l.href = j.url; box.appendChild(l);
    }).catch(function (e) { fail(box, e); nextB.disabled = false; });
  }

  /* --- podsumowanie --- */
  function finish() {
    var s = sum(), i = RANKS.findIndex(function (r) { return s >= r[0]; });
    bar(true);
    $('[data-score]').textContent = s;
    $('[data-title]').textContent = RANKS[i][1];
    $('[data-score-w]').style.width = s / FULL * 100 + '%';
    $('[data-more]').textContent = i ? 'Brakuje ' + (RANKS[i - 1][0] - s) + ' pkt do tytułu „' + RANKS[i - 1][1] + '”. Zagrasz jeszcze raz?' : 'Najwyższy tytuł. Znasz rynek lepiej niż ogłoszenia.';
    var duel = $('[data-duel]');
    duel.hidden = !friend;
    if (friend) {
      var d = s - friend.score, a = Math.abs(d);
      duel.textContent = d ? (d > 0 ? 'Wygrywasz ze znajomym o ' : 'Znajomy wygrywa o ') + a + ' ' + plural(a, 'punkt', 'punkty', 'punktów') + ' (' + s + ' : ' + friend.score + ').' : 'Remis ze znajomym: ' + s + ' : ' + s + '.';
    }
    var ok = $('[data-okol]');  // kształty okolic wypełnione tym bardziej, im bliżej była odpowiedź (jak w inc/duel_side.html)
    ok.textContent = '';
    rounds.forEach(function (r, n) {
      var v = svg('svg', {}), g = svg('linearGradient', { id: 'ok-q' + n, x1: 0, y1: 1, x2: 0, y2: 0 }), p = svg('path', { d: shape(r.c, r.p), fill: 'url(#ok-q' + n + ')' });
      g.appendChild(svg('stop', { offset: r.pts + '%', 'class': 'on' })); g.appendChild(svg('stop', { offset: r.pts + '%', 'class': 'off' }));
      v.appendChild(g); v.appendChild(p); ok.appendChild(v);
    });
    var body = $('[data-rows]');
    body.textContent = '';
    rounds.forEach(function (r) {
      var tr = el('tr'), th = el('th'), l = el('a', '', r.p.name), p = el('td'), b = el('span', 'pb'), w = el('i');
      th.scope = 'row'; l.href = r.p.url;
      th.appendChild(l);
      th.appendChild(el('small', '', (mode === MIX ? r.c.name + ' · ' : '') + diff(r.guess, r.p.median)));
      w.style.width = r.pts + '%';
      b.setAttribute('aria-hidden', 'true');
      b.appendChild(w); p.appendChild(el('b', '', r.pts)); p.appendChild(b);
      [th, el('td', 'me', fmt(r.guess)), el('td', 'tr', fmt(r.p.median)), p].forEach(function (x) { tr.appendChild(x); });
      body.appendChild(tr);
    });
    var c = rounds[0].c;
    $('[data-end-src]').textContent = 'zł/m² · mediany z 12 miesięcy' + (mode === MIX ? '' : ' do ' + date(c.until)) + ' · Rejestr Cen Nieruchomości';
    $('[data-city-link]').href = mode === MIX ? '/#miasta' : c.url || '/#miasta';
    $('[data-city-t]').textContent = mode === MIX ? 'Ceny we wszystkich miastach' : 'Ceny we wszystkich ' + (c.kind === 'dzielnica' ? 'dzielnicach' : 'osiedlach');
    $('[data-city-d]').textContent = mode === MIX ? 'Mediany z aktów notarialnych' : c.name + ' · ' + fmt(c.n) + ' ' + plural(c.n, 'transakcja', 'transakcje', 'transakcji');
    var mine = $('[data-name-a]');
    if (!mine.value) mine.value = D.name();
    makeErr.hidden = true;
    $('[data-make-h]').textContent = inMatch ? 'Starcie ' + inMatch.next_leg + ': przekaż link' : rival ? 'Wyślij rewanż: ' + rival : 'Wyzwij znajomego na pojedynek';
    if (inMatch) {  // pseudonim i długość meczu są już ustalone, a powtórka starcia byłaby nie fair
      mine.value = rematch[side];
      [mine, $('[data-name-l]'), $('.qz-end-l > .qz-act'), $('[data-share-cap]')].forEach(function (x) { x.hidden = true; });
      $('[data-more]').textContent = '';
      make.querySelector('button').textContent = 'Zapisz i pokaż link';
    }
    menu(false);
    $('[data-manual]').hidden = true;
    show(end, $('[data-end-h]'));
    Array.prototype.forEach.call(ok.childNodes, function (v) {  // getBBox działa dopiero na widocznym elemencie
      var b = v.lastChild.getBBox(), w = Math.max(b.width, b.height, 1) * 1.08;
      v.setAttribute('viewBox', [b.x + (b.width - w) / 2, b.y + (b.height - w) / 2, w, w].join(' '));
    });
  }

  /* --- pojedynek: tworzy go pierwszy gracz po swojej grze --- */
  make.addEventListener('submit', function (e) {
    e.preventDefault();
    var b = $('[data-make] button'), input = $('[data-name-a]'), body = { miasto: mode, gra: rounds.map(function (r) { return r.p.id; }), odpowiedzi: guesses(), imie: input.value };
    if (rival) { body.rewanz = rematch.code; body.strona = D.role(rematch.code); }
    var len = $('[data-len] input:checked');
    if (len) body.do = +len.value;
    b.disabled = true; makeErr.hidden = true;
    D.post('/zgadnij-cene/pojedynek', body).then(function (j) { D.name(input.value.trim()); D.add(j.kod, 'a'); location.href = j.url; })
      .catch(function (x) { fail(makeErr, x); b.disabled = false; input.focus(); });
  });

  /* --- udostępnianie: na telefonie systemowe, na komputerze menu --- */
  var share = $('[data-share]'), copy = $('[data-copy-res]');
  function link() { return root.dataset.url + '?miasto=' + mode + '&gra=' + rounds.map(function (r) { return r.p.id; }).join('-') + '&wynik=' + sum(); }
  function shareText() { return 'Mam ' + sum() + '/' + FULL + ' w quizie „Zgadnij cenę mieszkania” (' + modeName() + ') ' + rounds.map(function (r) { return r.pts >= 75 ? '🟩' : r.pts >= 50 ? '🟨' : r.pts > 0 ? '🟧' : '⬜'; }).join('') + ' A Ty?'; }
  function menu(open) { $('#qz-menu').hidden = !open; share.setAttribute('aria-expanded', open); }
  share.addEventListener('click', function () {
    if (navigator.share && window.matchMedia('(pointer: coarse)').matches) {
      navigator.share({ text: shareText(), url: link() }).catch(function () { /* zamknięte okno udostępniania */ });
      return;
    }
    var u = encodeURIComponent(link()), t = encodeURIComponent(shareText());
    $('[data-to=fb]').href = 'https://www.facebook.com/sharer/sharer.php?u=' + u;
    $('[data-to=x]').href = 'https://x.com/intent/post?text=' + t + '&url=' + u;
    $('[data-to=wa]').href = 'https://wa.me/?text=' + t + '%20' + u;
    menu($('#qz-menu').hidden);
  });
  document.addEventListener('click', function (e) { if (!e.target.closest('.qz-share')) menu(false); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !$('#qz-menu').hidden) { menu(false); share.focus(); } });
  function manual() { $('#qz-link').value = link(); $('[data-manual]').hidden = false; menu(false); $('#qz-link').focus(); $('#qz-link').select(); }
  copy.addEventListener('click', function () {
    if (!navigator.clipboard) return manual();
    navigator.clipboard.writeText(link()).then(function () {
      copy.textContent = 'Skopiowano'; $('[data-copied]').textContent = 'Skopiowano link';
      setTimeout(function () { copy.textContent = 'Kopiuj link'; $('[data-copied]').textContent = ''; menu(false); }, 1500);
    }).catch(manual);
  });
  $('[data-again]').addEventListener('click', function () { friend = null; rival = ''; prepare(mode); show(start, $('[data-start-h]')); });

  /* --- początek --- */
  if (nameB) nameB.value = D.name();
  var q = new URLSearchParams(location.search), ids = (q.get('gra') || '').split('-').map(Number).filter(function (n) { return n > 0; });
  var first = radios.filter(function (r) { return r.defaultChecked; })[0] || radios[0];
  if (ids.length === ROUNDS && slugs.indexOf(q.get('miasto')) >= 0 && /^\d{1,3}$/.test(q.get('wynik') || '')) friend = { score: Math.min(+q.get('wynik'), FULL) };
  else ids = null;
  prepare(first.value, ids);
})();
