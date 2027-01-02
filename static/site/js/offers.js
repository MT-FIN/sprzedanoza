/* Porównywarka ofert: dane z wklejonych ogłoszeń (ad-tools.js) + ocena z aktów (/porownaj-oferty/wynik)
   + koszty (calc-tools.js). Oferty są tylko w localStorage „sz-oferty”; oszczędności i kredyt bierzemy z „sz-plan”. */
(function () {
  'use strict';
  function autoReno(o, C) {
    return o.cond === 'remont' || o.cond === 'deweloperski' ? Math.round(o.m2 * C.finish) : o.cond === 'odswiezenie' ? C.reno : 0;
  }
  // P: {down, rate, years, agent, first, have, cap}; have/cap = null, gdy nie ma planu
  function cost(o, P, env) {
    var sec = o.market === 'wtorny', want = o.price * (1 - P.down / 100), rate = P.rate, lim = P.cap === null ? Infinity : P.cap;
    // kredyt powyżej 80% ceny jest droższy o conf.low, tak jak w plan.js
    var loan = Math.min(want, lim, o.price * 0.8), more = want > o.price * 0.8 ? Math.min(want, P.cap === null ? Infinity : P.capLow) : 0;
    if (more > loan) { loan = more; rate += env.conf.low; }
    loan = Math.floor(loan);
    if (loan < 1) loan = 0;
    var fees = env.buy(o.price, o.market, sec && !!P.first, loan > 0, sec && !o.noagent ? P.agent : 0, 0).total + (loan ? env.conf.bank : 0);
    var reno = o.reno === null || o.reno === undefined ? autoReno(o, env.conf) : o.reno, cash = o.price - loan + fees + reno;
    var inst = loan ? env.credit.annuity(loan, rate, P.years * 12) : 0;
    return { loan: loan, fees: fees, reno: reno, total: o.price + fees + reno, cash: cash, inst: inst, month: inst + (o.rent || 0), miss: P.have === null ? null : cash - P.have };
  }
  function copy(o, x) { var r = {}, k; for (k in o) r[k] = o[k]; for (k in x) r[k] = x[k]; return r; }
  // różnica wobec mediany podobnych transakcji; res.median zawiera już kwotę za garaż lub komórkę
  function toMedian(o, price) { var e = o.extras || 0; return ((price - e) / (o.res.median - e) - 1) * 100; }
  // start suwaka: mediana, ale od 2% do 10% poniżej ceny z ogłoszenia
  function firstBid(o) { return Math.round(Math.min(o.price * 0.98, Math.max(o.price * 0.9, o.res ? o.res.median : 0)) / 1000) * 1000; }
  // co zmienia propozycja: pełny koszt, rata, gotówka i położenie wobec mediany
  function deal(o, bid, P, env) {
    var a = cost(copy(o, { reno: o.reno === null || o.reno === undefined ? autoReno(o, env.conf) : o.reno }), P, env), b = cost(copy(o, { price: bid, reno: a.reno }), P, env);
    return { off: (1 - bid / o.price) * 100, save: a.total - b.total, inst: a.inst - b.inst, cash: a.cash - b.cash, miss: b.miss, med: toMedian(o, bid) };
  }
  if (typeof module !== 'undefined' && module.exports) { module.exports = { cost: cost, autoReno: autoReno, deal: deal, firstBid: firstBid }; return; }

  var root = document.querySelector('[data-offers]'), A = window.adTools;
  if (!root || !A || !window.purchaseCosts || !window.creditCapacity) return;
  function $(s, el) { return (el || root).querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || root).querySelectorAll(s)); }
  var C = JSON.parse(document.getElementById('po-conf').textContent), ENV = { conf: C, buy: window.purchaseCosts, credit: window.creditCapacity };
  var KEY = 'sz-oferty', MAX = 4, NB = '\u00a0', L = 'ABCD';
  function esc(t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function fmt(n) { n = Math.round(n); var s = String(Math.abs(n)); if (s.length > 4) s = s.replace(/\B(?=(\d{3})+(?!\d))/g, NB); return (n < 0 ? '−' : '') + s; }
  function zl(n) { return fmt(n) + NB + 'zł'; }
  function ok100(n) { return zl(Math.round(n / 100) * 100); }  // kwoty z szacunkami bez fałszywej dokładności
  function dot(n) { return String(n).replace('.', ','); }
  function pct(n) { n = Math.round(n); return (n > 0 ? '+' : n < 0 ? '−' : '') + Math.abs(n) + '%'; }
  function read(k) { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { return null; } }
  function okNum(v, lo, hi) { return typeof v === 'number' && isFinite(v) && v >= lo && v <= hi; }

  /* --- dane --- */
  var LIM = { price: [50000, 30000000], m2: [10, 300], floor: [0, 40], rooms: [1, 20], rent: [0, 10000], reno: [0, 5000000], extras: [0, 1000000] };
  var CONDS = { wtorny: ['remont', 'odswiezenie', 'dobry', 'po-remoncie', 'wysoki'], pierwotny: ['deweloperski', 'pod-klucz'] };
  function safeLink(u) { try { var x = new URL(u); return x.protocol === 'https:' || x.protocol === 'http:' ? x.href : ''; } catch (e) { return ''; } }
  function clean(o) {
    if (!o || typeof o !== 'object' || !okNum(o.price, 50000, 30000000) || !okNum(o.m2, 10, 300) || typeof o.path !== 'string' || !/^\/[a-z0-9/-]+\/$/.test(o.path)) return null;
    var r = { name: String(o.name || '').slice(0, 120), path: o.path, price: o.price, m2: o.m2, market: o.market === 'pierwotny' ? 'pierwotny' : 'wtorny', noagent: !!o.noagent, link: safeLink(o.link || ''), res: o.res && typeof o.res === 'object' ? o.res : null };
    r.cond = CONDS[r.market].indexOf(o.cond) >= 0 ? o.cond : r.market === 'wtorny' ? 'dobry' : 'deweloperski';
    ['floor', 'rooms', 'rent', 'reno', 'extras'].forEach(function (k) { r[k] = okNum(o[k], LIM[k][0], LIM[k][1]) ? o[k] : null; });
    r.bid = okNum(o.bid, o.price * 0.5, o.price) ? o.bid : null;
    return r;
  }
  var saved = read(KEY) || {}, offers = (Array.isArray(saved.list) ? saved.list : []).map(clean).filter(Boolean).slice(0, MAX);
  var plan = read('sz-plan'), edit = -1, demo = false;
  var OPT = { down: [0, 100], rate: [0.1, 25], years: [5, 35], agent: [0, 10] };
  var opt = { down: C.down, rate: C.rate, years: C.years, agent: C.agent, first: 0 };
  [plan, saved.opt].forEach(function (src) {
    if (!src || typeof src !== 'object') return;
    Object.keys(OPT).forEach(function (k) { if (okNum(src[k], OPT[k][0], OPT[k][1])) opt[k] = src[k]; });
    if (src.first !== undefined) opt.first = src.first ? 1 : 0;
  });
  var own = saved.opt && typeof saved.opt === 'object' ? saved.opt : {};
  function save() {
    if (demo) return;
    try { if (offers.length) localStorage.setItem(KEY, JSON.stringify({ list: offers, opt: own })); else localStorage.removeItem(KEY); } catch (e) { /* bez zapisu też działa */ }
  }
  function params() {
    var P = { down: opt.down, rate: opt.rate, years: opt.years, agent: opt.agent, first: opt.first, have: null, cap: null, capLow: null };
    if (plan && !demo && okNum(plan.savings, 0, 2e7)) {
      P.have = Math.max(0, plan.savings - (okNum(plan.reserve, 0, 2e7) ? plan.reserve : 0));
      if (okNum(plan.income, 1, 1e6)) {
        var rules = JSON.parse(document.getElementById('cap-rules').textContent), capAt = function (rate) {
          var c = window.creditCapacity.capacity({ income: plan.income, adults: plan.adults === 1 ? 1 : 2, kids: okNum(plan.kids, 0, 4) ? plan.kids : 0, debts: okNum(plan.debts, 0, 1e6) ? plan.debts : 0, limits: 0, rate: rate, years: opt.years, share: C.share, buffer: C.buffer, live: 0 }, rules).loan;
          return okNum(plan.inst, 1, 1e6) ? Math.min(c, plan.inst / window.creditCapacity.annuity(1, rate, opt.years * 12)) : c;
        };
        P.cap = capAt(opt.rate); P.capLow = capAt(opt.rate + C.low);
      } else P.cap = P.capLow = 0;
    }
    return P;
  }

  /* --- ocena z aktów --- */
  function rate(o) {
    var q = new URLSearchParams({ gdzie: o.path, rynek: o.market, cena: Math.round(o.price), metraz: o.m2, stan: o.cond });
    if (o.floor !== null) q.set('pietro', o.floor);
    if (o.extras) q.set('parking', o.extras);
    o.wait = true; o.err = '';
    return fetch('/porownaj-oferty/wynik?' + q, { headers: { 'Accept': 'application/json' } }).then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (d) {
      if (d.errors) { o.res = null; o.err = d.errors[0]; } else { o.res = d; if (d.name) o.name = d.name; }
    }).catch(function () { o.err = 'Nie udało się pobrać porównania. Odśwież stronę, żeby spróbować ponownie.'; }).then(function () { delete o.wait; render(); });
  }

  /* --- tabela --- */
  function best(vals, skip) {  // indeksy najniższej wartości; puste, gdy nie ma czego porównać
    var v = vals.filter(function (x) { return x !== null; });
    if (skip || v.length < 2) return [];
    var m = Math.min.apply(null, v), i = [];
    vals.forEach(function (x, j) { if (x !== null && Math.round(x) === Math.round(m)) i.push(j); });
    return i.length === v.length ? [] : i;
  }
  function pos(d) { return Math.min(100, Math.max(0, 50 + d / 40 * 50)); }  // skala od −40% do +40% względem mediany
  function scale(r) {
    var mid = r.median, lo = pos((r.lo / mid - 1) * 100), hi = pos((r.hi / mid - 1) * 100);
    return '<span class="po-sc" aria-hidden="true"><i class="r" style="left:' + lo.toFixed(1) + '%;width:' + (hi - lo).toFixed(1) + '%"></i><i class="m"></i><i class="d" style="left:' + pos(r.diff).toFixed(1) + '%"></i></span>';
  }
  function cond(o) { var i = $('[name="po-cond"][value="' + o.cond + '"]'); return i ? i.nextElementSibling.textContent : ''; }
  function floorTxt(f) { return f === null ? '' : f === 0 ? 'parter' : f + '. piętro'; }
  function rooms(n) { return n === null ? '' : n + NB + (n === 1 ? 'pokój' : n < 5 ? 'pokoje' : 'pokoi'); }
  function render() {
    var n = offers.length, P = params(), K = offers.map(function (o) { return cost(o, P, ENV); });
    $('[data-cmp]').hidden = !n;
    $('[data-how]').hidden = n > 0;
    $('[data-add]').classList.toggle('solo', n > 0);
    $('[data-add]').hidden = n > 0 && edit === -1;
    $('[data-new]').hidden = n >= MAX || edit !== -1 || demo;
    if (!n) { $('[data-neg]').hidden = true; return; }
    function row(label, note, vals, cell, tag) {
      var b = vals && tag !== '' ? best(vals) : [];
      return '<tr><th scope="row">' + label + (note ? '<small>' + note + '</small>' : '') + '</th>' + offers.map(function (o, i) {
        return '<td' + (b.indexOf(i) >= 0 ? ' class="best"' : '') + '>' + cell(o, K[i], i) + (b.indexOf(i) >= 0 ? '<em>' + (tag || 'najmniej') + '</em>' : '') + '</td>';
      }).join('') + '</tr>';
    }
    function col(f) { return offers.map(function (o, i) { return f(o, K[i]); }); }
    var h = '<thead><tr><td></td>' + offers.map(function (o, i) {
      return '<th scope="col"><div class="po-tag"><i>' + L[i] + '</i><b>' + esc(o.name) + '</b><span>' + (o.res ? esc(o.res.city) : '') + '</span></div><div class="po-lnk">' + (o.link ? '<a href="' + esc(o.link) + '" target="_blank" rel="noopener noreferrer nofollow">Ogłoszenie</a>' : '') + (demo ? '' : '<button type="button" data-edit="' + i + '" aria-label="Popraw ofertę ' + L[i] + '">Popraw</button><button type="button" data-del="' + i + '" aria-label="Usuń ofertę ' + L[i] + '"><i aria-hidden="true">×</i>Usuń</button>') + '</div></th>';
    }).join('') + '</tr></thead><tbody>';
    h += row('Mieszkanie', '', null, function (o) { return '<b>' + dot(o.m2) + NB + 'm²</b><small>' + [rooms(o.rooms), floorTxt(o.floor), cond(o).toLowerCase()].filter(Boolean).join(', ') + '</small>'; });
    h += row('Cena', '', col(function (o) { return o.price; }), function (o) { return '<b>' + zl(o.price) + '</b><small>' + zl((o.price - (o.extras || 0)) / o.m2) + '/m²</small>'; });
    var diffs = col(function (o) { return o.res ? o.res.diff : null; }), near = best(diffs);
    h += row('Na tle aktów', 'podobne mieszkania w okolicy', diffs, function (o) {
      if (o.wait && !o.res) return '<small>Porównujemy…</small>';
      if (!o.res) return '<small>' + esc(o.err || 'brak danych') + '</small>';
      return '<b class="' + (o.res.diff >= 1 ? 'up' : o.res.diff <= -1 ? 'dn' : '') + '">' + (Math.abs(o.res.diff) < 1 ? 'jak mediana' : pct(o.res.diff) + ' od mediany') + '</b>' + scale(o.res) + '<small>' + esc(o.res.verdict_txt) + '. Podstawa: ' + esc(o.res.n_txt) + ' ' + esc(o.res.where) + '.</small>';
    }, near.length && diffs[near[0]] < 1 ? 'najtaniej' : '');
    h += row('Typowo płacono', 'połowa podobnych transakcji', null, function (o) { return o.res ? '<b>' + fmt(o.res.lo / 1000) + '–' + fmt(o.res.hi / 1000) + NB + 'tys.' + NB + 'zł</b><small>' + (o.price > o.res.median ? 'oferta o ' + fmt((o.price - o.res.median) / 1000) + NB + 'tys. zł powyżej mediany' : o.price < o.res.median ? 'oferta o ' + fmt((o.res.median - o.price) / 1000) + NB + 'tys. zł poniżej mediany' : '') + '</small>' : '–'; });
    h += row('Rozmowa o cenie', '', null, function (o, k, i) { return o.res ? '<button type="button" class="po-deal" data-deal="' + i + '" aria-label="Przygotuj rozmowę o cenie oferty ' + L[i] + '">Przygotuj</button>' + (o.bid ? '<small>propozycja ' + zl(o.bid) + '</small>' : '') : '–'; });
    h += row('Koszty zakupu', 'podatek, notariusz, sąd, pośrednik, bank', col(function (o, k) { return k.fees; }), function (o, k) { return '<b>' + ok100(k.fees) + '</b>' + (o.noagent && o.market === 'wtorny' ? '<small>bez prowizji</small>' : ''); });
    h += row('Remont i meble', '', col(function (o, k) { return k.reno; }), function (o, k) { return '<b>' + ok100(k.reno) + '</b><small>' + (o.reno === null ? 'nasz szacunek' : 'Twoja kwota') + '</small>'; });
    h += row('Pełny koszt', 'cena, koszty i remont', col(function (o, k) { return k.total; }), function (o, k) { return '<b class="big">' + ok100(k.total) + '</b><small>' + ok100(k.total / o.m2) + '/m²</small>'; }).replace('<tr>', '<tr class="sum">');
    h += row('Gotówka na start', P.have === null ? 'wkład, koszty i remont' : 'masz ' + zl(P.have) + ' według planu', col(function (o, k) { return k.cash; }), function (o, k) { return '<b>' + ok100(k.cash) + '</b>' + (k.miss === null ? '' : k.miss > 0 ? '<small class="up">brakuje ' + ok100(Math.max(100, k.miss)) + '</small>' : '<small class="dn">wystarczy</small>'); });
    h += row('Miesięcznie', 'rata i czynsz administracyjny', col(function (o, k) { return offers.some(function (x) { return x.rent === null; }) ? null : k.month; }), function (o, k) { return '<b>' + zl(Math.round(k.month / 10) * 10) + '</b><small>' + (k.loan ? 'rata ' + zl(Math.round(k.inst / 10) * 10) : 'bez kredytu') + (o.rent === null ? ', czynsz nieznany' : ', czynsz ' + zl(o.rent)) + '</small>'; });
    $('[data-table]').innerHTML = h + '</tbody>';
    $('[data-table]').style.setProperty('--n', n);

    var say;
    if (n === 1) say = 'Dodaj drugą ofertę, żeby je porównać.';
    else {
      var t = best(col(function (o, k) { return k.total; }));
      say = (t.length === 1 ? 'Najniższy pełny koszt ma oferta ' + L[t[0]] + '. ' : '') + (near.length !== 1 ? '' : diffs[near[0]] < 1 ? 'Na tle aktów najtańsza jest oferta ' + L[near[0]] + '.' : 'Wszystkie ceny są wyższe od mediany z aktów, najmniej w ofercie ' + L[near[0]] + '.');
    }
    $('[data-say]').textContent = (demo ? 'To przykład z wymyślonymi ofertami. ' : '') + say;
    $('[data-opts-say]').textContent = 'wkład ' + dot(opt.down) + '%, ' + opt.years + ' lat, ' + dot(opt.rate) + '%' + (opt.down < 20 ? ' + ' + dot(C.low) + ' pkt proc.' : '');
    $('[data-notes]').textContent = 'Niższa cena na tle aktów nie znaczy, że mieszkanie jest lepsze. Rejestr nie zna widoku, układu ani wykończenia.' + (P.cap !== null ? ' Kredyt ograniczamy do zdolności z Twojego planu.' : '');
    $('[data-plan-link]').textContent = plan ? 'Wróć do planu zakupu' : 'Ułóż plan zakupu';
    $('[data-wipe]').hidden = !demo;
    $('[data-rm]').hidden = demo || !offers.length;
    $('[data-rm]').innerHTML = demo ? '' : '<span id="po-rm-t">Usuń z porównania</span>' + offers.map(function (o, i) { return '<button type="button" data-del="' + i + '"><i aria-hidden="true">×</i>' + L[i] + ': ' + esc(o.name) + '</button>'; }).join('') + (offers.length > 1 ? '<button type="button" class="all" data-del="all">Wszystkie</button>' : '');
    renderNeg();
    $$('[data-opt]').forEach(function (e) { var k = e.dataset.opt; if (e.type === 'checkbox') e.checked = !!opt[k]; else if (e !== document.activeElement) e.value = opt[k]; });
  }

  /* --- rozmowa o cenie --- */
  var cur = 0, own_txt = false;
  function tysr(n) { return fmt(n / 1000) + NB + 'tys.' + NB + 'zł'; }
  function args(o) {
    var r = o.res, d = toMedian(o, o.price), e = o.extras || 0, out = [], g = o.price - r.median, base = r.n_txt + ' ' + r.where + ', akty do ' + r.until;
    if (d >= 1) out.push('<b>Cena jest o ' + tysr(Math.max(1000, g)) + ' wyższa od mediany podobnych mieszkań.</b> Podstawa: ' + esc(base) + '.');
    if (o.price > r.hi) out.push('<b>Trzy czwarte podobnych mieszkań sprzedano za mniej niż ' + tysr(r.hi) + '.</b> Zapytaj, co uzasadnia wyższą cenę.');
    else if (d >= 1) out.push('<b>Typowy przedział to ' + fmt(r.lo / 1000) + '–' + tysr(r.hi) + '.</b> Oferta mieści się w jego górnej części.');
    else out.push('<b>Cena nie przekracza mediany, więc dane dają mniej argumentów.</b> Ustal, skąd taka cena, i licz raczej na niewielką obniżkę.');
    if (o.cond === 'remont' || o.cond === 'odswiezenie') out.push('<b>Remont to ok. ' + tysr(o.reno === null ? autoReno(o, C) : o.reno) + '.</b> Wycena od fachowca wzmocni rozmowę. Pamiętaj, że porównanie z aktami uwzględnia już stan mieszkania.');
    if (o.market === 'pierwotny') out.push('<b>Deweloper może ustąpić w czymś innym niż cena metra.</b> Zapytaj o garaż lub komórkę w cenie, rabat i harmonogram wpłat.');
    else out.push('<b>Szybki i pewny zakup też ma wartość.</b> Powiedz o sprawdzonej zdolności kredytowej i elastycznym terminie, jeśli to prawda.');
    if (e) out.push('Od ceny odejmujemy ' + tysr(e) + ' za garaż lub komórkę. Sprawdź, czy ta kwota jest realna.');
    return out;
  }
  function asks(o) {
    return o.market === 'pierwotny' ? ['Jak zmieniała się cena tego lokalu? Deweloper publikuje historię cen.', 'Co dokładnie obejmuje cena: garaż, komórkę, balkon?', 'Ile podobnych lokali jest jeszcze wolnych?', 'Kiedy odbiór i co, jeśli się opóźni?']
      : ['Od kiedy mieszkanie jest na sprzedaż i czy cena się zmieniała?', 'Dlaczego właściciel sprzedaje i na kiedy mu zależy?', 'Jaki remont czeka budynek i ile wynosi fundusz remontowy?', 'Czy na mieszkaniu jest kredyt, lokator albo inna osoba z prawem do niego?'];
  }
  function message(o, bid) {
    var r = o.res, over = toMedian(o, bid) > 1;
    return 'Dzień dobry,\n\ndziękuję za informacje o mieszkaniu ' + dot(o.m2) + ' m² (' + o.name + ', ' + r.city + '). Chcę je kupić i proponuję ' + zl(bid) + '.\n\n'
      + (o.price > r.median ? 'Podobne mieszkania w okolicy sprzedawano zwykle za ' + fmt(r.lo / 1000) + '–' + tysr(r.hi) + '. To dane z Rejestru Cen Nieruchomości (' + r.n_txt + ', akty do ' + r.until + ').' + (over ? ' Moja propozycja jest nadal powyżej mediany.' : '') + '\n\n' : '')
      + 'Chętnie porozmawiam o terminie i warunkach umowy. Czy taka cena jest do przyjęcia?\n\nPozdrawiam';
  }
  function renderNeg(keep) {
    var box = $('[data-neg]'); box.hidden = !offers.length || edit !== -1;
    if (box.hidden) return;
    if (cur >= offers.length) cur = 0;
    var o = offers[cur], none = $('[data-neg-none]');
    $('[data-neg-tabs]').hidden = offers.length < 2;
    $('[data-neg-tabs]').innerHTML = offers.map(function (x, i) { return '<button type="button" data-neg-tab="' + i + '" aria-pressed="' + (i === cur) + '" aria-label="Oferta ' + L[i] + ': ' + esc(x.name) + '">' + (offers.length > 2 ? '' : 'Oferta ') + L[i] + '</button>'; }).join('');
    none.hidden = !!o.res; $('[data-neg-body]').hidden = !o.res;
    if (!o.res) { none.textContent = o.wait ? 'Porównujemy z aktami…' : 'Dla tej oferty nie mamy porównania z aktami, więc nie podpowiemy kwoty.'; return; }
    var bid = o.bid || firstBid(o), lo = Math.floor(o.price * 0.75 / 1000) * 1000, r = o.res, P = params(), D = deal(o, bid, P, ENV), rg = $('[data-bid-range]');
    rg.min = lo; rg.max = o.price; rg.value = bid; rg.setAttribute('aria-valuetext', zl(bid));
    if (keep !== 'text') $('[data-bid]').value = fmt(bid);
    function at(v) { return ((v - lo) / (o.price - lo) * 100).toFixed(2); }
    var a = Math.max(lo, r.lo), b = Math.min(o.price, r.hi), m = r.median;
    $('[data-neg-scale]').innerHTML = (b > a ? '<i class="r" style="left:' + at(a) + '%;width:' + (at(b) - at(a)).toFixed(2) + '%"></i>' : '') + (m >= lo && m <= o.price ? '<i class="m" style="left:' + at(m) + '%"><span' + (at(m) > 50 ? ' class="l"' : '') + '>mediana ' + tysr(m) + '</span></i>' : '');
    $('[data-neg-eff]').innerHTML = [
      ['Obniżka', bid < o.price ? tysr(o.price - bid) + ', czyli ' + dot(Math.round(D.off * 10) / 10) + '%' : 'bez obniżki'],
      ['Na tle aktów', Math.abs(D.med) < 1 ? 'jak mediana' : pct(D.med) + ' od mediany'],
      ['Pełny koszt niższy o', ok100(D.save)],
      P.cap === 0 || opt.down >= 100 ? null : ['Rata niższa o', zl(Math.round(D.inst / 10) * 10)],
      ['Gotówka na start niższa o', ok100(D.cash) + (D.miss === null ? '' : D.miss > 0 ? ', nadal brakuje ' + ok100(D.miss) : ', oszczędności wystarczą')]
    ].filter(Boolean).map(function (x) { return '<div><dt>' + x[0] + '</dt><dd>' + x[1] + '</dd></div>'; }).join('');
    $('[data-neg-args]').innerHTML = args(o).map(function (x) { return '<li>' + x + '</li>'; }).join('');
    $('[data-neg-ask]').innerHTML = asks(o).map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('');
    if (!own_txt) $('[data-neg-txt]').value = message(o, bid);
  }
  function setBid(v, src) { var o = offers[cur]; o.bid = Math.min(o.price, Math.max(Math.ceil(o.price * 0.5), Math.round(v))); own_txt = false; save(); renderNeg(src); }
  $('[data-bid-range]').addEventListener('input', function () { var o = offers[cur], v = +this.value; setBid(o.price - v < 1000 ? o.price : v); });
  $('[data-bid]').addEventListener('input', function () { var v = Number(this.value.replace(/[\s\u00a0]/g, '').replace(',', '.')), o = offers[cur]; if (okNum(v, o.price * 0.5, o.price)) setBid(v, 'text'); });
  $('[data-bid]').addEventListener('change', function () { renderNeg(); });
  $('[data-neg-tabs]').addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; cur = +b.dataset.negTab; own_txt = false; renderNeg(); $('[data-neg-tab="' + cur + '"]').focus({ preventScroll: true }); });
  $('[data-neg-txt]').addEventListener('input', function () { own_txt = true; });
  $('[data-neg-copy]').addEventListener('click', function () {
    var t = $('[data-neg-txt]'), say = $('[data-neg-copied]');
    function manual() { t.focus(); t.select(); say.textContent = 'Zaznaczyliśmy tekst, skopiuj go.'; }
    if (!navigator.clipboard) return manual();
    navigator.clipboard.writeText(t.value).then(function () { say.textContent = 'Skopiowano.'; }, manual);
  });

  /* --- formularz --- */
  var form = $('[data-form]'), F = {};
  $$('[data-f]', form).forEach(function (e) { F[e.dataset.f] = e; });
  var place = A.picker(F.name, F.path, $('#po-sugg'));
  function radio(name, v) { var e = $('[name="' + name + '"][value="' + v + '"]', form); if (e) e.checked = true; }
  function market() { return $('[name="po-market"]:checked', form).value; }
  function syncCond() {
    var m = market(), cur = ($('[name="po-cond"]:checked', form) || {}).value;
    $$('[data-cond]', form).forEach(function (g) { g.hidden = g.dataset.cond !== m; });
    if (CONDS[m].indexOf(cur) < 0) radio('po-cond', m === 'wtorny' ? 'dobry' : 'deweloperski');
  }
  function errs(list) { var e = $('[data-errs]'); e.hidden = !list.length; e.innerHTML = list.map(function (x) { return '<p>' + esc(x) + '</p>'; }).join(''); }
  function open(i) {
    edit = i;  // −2 = nowa oferta
    var o = i >= 0 ? offers[i] : null;
    form.reset(); errs([]); $('#po-ad').value = '';
    $('[data-read-msg]').textContent = 'Treść zostaje w Twojej przeglądarce. Możesz też od razu wypełnić pola.';
    radio('po-market', o ? o.market : 'wtorny'); radio('po-cond', o ? o.cond : 'dobry');
    F.path.value = o ? o.path : ''; F.name.value = o ? o.name : '';
    ['price', 'm2', 'floor', 'rooms', 'rent', 'reno', 'extras'].forEach(function (k) { F[k].value = o && o[k] !== null ? (k === 'm2' ? dot(o[k]) : o[k]) : ''; });
    F.link.value = o ? o.link : ''; F.noagent.checked = !!(o && o.noagent);
    $('[data-more]').open = !!o;
    syncCond();
    $('[data-form-title]').textContent = o ? 'Popraw ofertę ' + L[i] : offers.length ? 'Dodaj kolejną ofertę' : 'Dodaj pierwszą ofertę';
    $('[data-save]').textContent = o ? 'Zapisz zmiany' : 'Dodaj do porównania';
    $('[data-cancel]').hidden = !offers.length;
    render();
  }
  function focus(sel) { var e = $(sel); e.focus({ preventScroll: true }); e.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); }
  $$('[name="po-market"]', form).forEach(function (e) { e.addEventListener('change', syncCond); });
  var job = 0;
  $('[data-read]').addEventListener('click', function () {
    var t = $('#po-ad').value, ad = A.parse(t), msg = $('[data-read-msg]'), got = [], my = ++job;
    function put(k, v, name) { if (v === undefined) return; F[k].value = v; got.push(name); }
    if (!t.trim()) { msg.textContent = 'Najpierw wklej treść ogłoszenia.'; return; }
    if (ad.link && t.trim().replace(ad.link, '').trim().length < 15) {
      F.link.value = ad.link; $('[data-more]').open = true;
      msg.textContent = 'Zapisaliśmy link, ale samego linku nie odczytamy, bo portale na to nie pozwalają. Skopiuj treść strony i wklej ją tutaj.'; return;
    }
    put('price', ad.cena, 'cenę'); put('m2', ad.metraz, 'metraż'); put('floor', ad.pietro, 'piętro'); put('rooms', ad.pokoje, 'liczbę pokoi'); put('rent', ad.czynsz, 'czynsz'); put('link', ad.link, 'link');
    if (ad.rynek) { radio('po-market', ad.rynek); got.push('rynek'); }
    syncCond();
    if (ad.stan && CONDS[market()].indexOf(ad.stan) >= 0) { radio('po-cond', ad.stan); got.push('stan'); }
    if (ad.bezprow) { F.noagent.checked = true; got.push('brak prowizji'); }
    if (ad.pietro !== undefined || ad.czynsz || ad.pokoje || ad.link || ad.bezprow) $('[data-more]').open = true;
    function say(noPlace) {
      msg.textContent = (got.length ? 'Odczytaliśmy: ' + got.join(', ') + '. Sprawdź, czy się zgadza.' : 'Nie znaleźliśmy danych w tym tekście. Wypełnij pola ręcznie.') + (noPlace && got.length ? ' Miejsce wpisz ręcznie.' : '');
    }
    say(false);
    A.findPlace(t, ad).then(function (r) { if (my !== job) return; if (r) { place.choose(r); got.push('miejsce'); } say(!r && !F.path.value); });
  });
  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var o = { name: F.name.value.trim(), path: F.path.value, market: market(), cond: $('[name="po-cond"]:checked', form).value, noagent: F.noagent.checked, link: '', res: null }, bad = [];
    var NAMES = { price: 'Cena', m2: 'Metraż', floor: 'Piętro', rooms: 'Liczba pokoi', rent: 'Czynsz', reno: 'Remont', extras: 'Garaż lub komórka' };
    if (!o.path) bad.push('Wybierz miejsce z listy podpowiedzi: ulicę, osiedle albo dzielnicę.');
    Object.keys(NAMES).forEach(function (k) {
      var raw = F[k].value.replace(/[\s\u00a0]/g, '').replace(',', '.'), v = raw === '' ? null : Number(raw);
      if (v === null) { o[k] = null; if (k === 'price' || k === 'm2') bad.push('Podaj ' + (k === 'price' ? 'cenę.' : 'metraż.')); }
      else if (!okNum(v, LIM[k][0], LIM[k][1])) bad.push(NAMES[k] + ': wpisz liczbę od ' + fmt(LIM[k][0]) + ' do ' + fmt(LIM[k][1]) + '.');
      else o[k] = k === 'm2' ? v : Math.round(v);
    });
    if (o.extras && o.price && o.extras >= o.price) bad.push('Kwota za garaż lub komórkę musi być niższa od ceny.');
    if (F.link.value.trim()) { o.link = safeLink(F.link.value.trim()); if (!o.link) bad.push('Link musi zaczynać się od https://.'); }
    errs(bad);
    if (bad.length) { $('[data-errs]').scrollIntoView({ block: 'center' }); return; }
    o.err = '';
    gone = null; undoBar('');  // po zmianie listy cofnięcie skasowałoby nową ofertę
    if (edit >= 0) offers[edit] = o; else offers.push(o);
    own_txt = false; edit = -1; rate(o).then(save); save(); render(); focus('#po-h');
  });
  $('[data-cancel]').addEventListener('click', function () { edit = -1; render(); focus('#po-h'); });
  $('[data-new]').addEventListener('click', function () { open(-2); focus('#po-fh'); });
  $('[data-table]').addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    if (b.dataset.deal) { cur = +b.dataset.deal; own_txt = false; renderNeg(); focus('#ng-h'); }
    else if (b.dataset.edit) { open(+b.dataset.edit); focus('#po-fh'); }
    else if (b.dataset.del) remove(b.dataset.del);
  });
  $('[data-rm]').addEventListener('click', function (e) { var b = e.target.closest('button'); if (b) remove(b.dataset.del); });
  // usuwa jedną ofertę albo wszystkie; do następnej zmiany można to cofnąć
  var gone = null;
  function undoBar(t) { $('[data-undo-box]').hidden = !t; $('[data-undo-say]').textContent = t || ''; }
  function remove(k) {
    gone = offers.slice();
    undoBar(k === 'all' ? 'Usunęliśmy wszystkie oferty.' : 'Usunęliśmy ofertę ' + L[+k] + ': ' + offers[+k].name + '.');
    if (k === 'all') offers = []; else offers.splice(+k, 1);
    cur = 0; own_txt = false; save();
    if (offers.length) { edit = -1; render(); } else open(-1);
    focus('[data-undo]');
  }
  $('[data-undo]').addEventListener('click', function () {
    if (!gone) return;
    offers = gone; gone = null; undoBar(''); cur = 0; own_txt = false; edit = -1; save(); render(); focus('#po-h');
  });
  $('[data-wipe]').addEventListener('click', function () {
    cur = 0; own_txt = false;
    demo = false; offers = (Array.isArray((read(KEY) || {}).list) ? read(KEY).list : []).map(clean).filter(Boolean).slice(0, MAX);
    open(-1); focus(offers.length ? '#po-h' : '#po-fh');
  });
  $('[data-demo]').addEventListener('click', function () {
    demo = true; gone = null; undoBar(''); cur = 0; own_txt = false;
    offers = [{ name: 'Dębniki', path: '/krakow/dzielnica/debniki/', price: 865000, m2: 52, market: 'wtorny', cond: 'po-remoncie', floor: 2, rooms: 3, rent: 820 },
      { name: 'Prądnik Biały', path: '/krakow/dzielnica/pradnik-bialy/', price: 729000, m2: 50, market: 'wtorny', cond: 'remont', floor: 4, rooms: 2, rent: 690, noagent: true },
      { name: 'Bieżanów-Prokocim', path: '/krakow/dzielnica/biezanow-prokocim/', price: 698000, m2: 54, market: 'pierwotny', cond: 'deweloperski', floor: 1, rooms: 3, rent: 560 }].map(clean);
    edit = -1; render(); Promise.all(offers.map(rate)); focus('#po-h');
  });
  $$('[data-opt]').forEach(function (e) {
    e.addEventListener(e.type === 'checkbox' ? 'change' : 'input', function () {
      var k = e.dataset.opt, v = e.type === 'checkbox' ? +e.checked : parseFloat(e.value);
      if (e.type !== 'checkbox' && !okNum(v, OPT[k][0], OPT[k][1])) return;
      if (k === 'years') v = Math.round(v);
      opt[k] = own[k] = v; save(); render();
    });
    e.addEventListener('blur', function () { if (e.type !== 'checkbox') e.value = opt[e.dataset.opt]; });
  });

  open(-1);
  offers.forEach(function (o) { rate(o).then(save); });  // dane z aktów mogły się zmienić od ostatniej wizyty
})();
