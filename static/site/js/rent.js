/* Kalkulator opłacalności najmu: 1. rok, przebieg po latach, porównanie z obligacjami, co-jeśli i próg czynszu.
   Silnik (plan, needed) liczy tak samo jak costs.rent_plan i costs.rent_needed – przy zmianie poprawić oba miejsca. */
(function () {
  'use strict';

  var BELKA = 0.19;
  function tax(x, R) { return Math.min(x, R.rent_tax_limit) * R.rent_tax_low + Math.max(x - R.rent_tax_limit, 0) * R.rent_tax_high; }
  function annuity(L, pct, years) { var i = pct / 1200, n = years * 12; return i > 0 ? L * i / (1 - Math.pow(1 + i, -n)) : L / n; }
  function debtAfter(L, pct, years, m) {
    var i = pct / 1200, n = years * 12;
    if (m >= n) return 0;
    return i > 0 ? L * (Math.pow(1 + i, n) - Math.pow(1 + i, m)) / (Math.pow(1 + i, n) - 1) : L * (1 - m / n);
  }
  function plan(p, R) {
    var loan = p.mortgage ? p.price * (1 - p.down / 100) : 0, own = p.price - loan + p.buy + p.reno;
    var inst = loan ? annuity(loan, p.rate, p.years) : 0, a = p.alt * (1 - BELKA) / 100;
    var side = 0, bonds = own, paid = own, rows = [], flows = [-own];
    for (var y = 1; y <= p.horizon; y++) {
      var k = Math.pow(1 + p.grow_rent / 100, y - 1), income = p.rent * (12 - p.vacancy) * k;
      var t = tax(income, R), cost = (p.admin * p.vacancy + p.other) * k, noi = income - t - cost;
      var pay = y <= p.years ? inst * 12 : 0, cash = noi - pay;
      side = side * (1 + a) + Math.max(cash, 0);
      bonds = bonds * (1 + a) + Math.max(-cash, 0);
      paid += Math.max(-cash, 0);
      var value = p.price * Math.pow(1 + p.grow_price / 100, y), debt = loan ? debtAfter(loan, p.rate, p.years, y * 12) : 0;
      rows.push({ y: y, income: income, tax: t, cost: cost, noi: noi, pay: pay, cash: cash, value: value, debt: debt, side: side, flat: value - debt + side, bonds: bonds, paid: paid });
      flows.push(cash);
    }
    var last = rows[rows.length - 1], lo = -0.9, hi = 1;
    flows[flows.length - 1] += last.value - last.debt;
    for (var n = 0; n < 60; n++) {
      var mid = (lo + hi) / 2, sum = 0;
      for (var j = 0; j < flows.length; j++) sum += flows[j] / Math.pow(1 + mid, j);
      if (sum > 0) lo = mid; else hi = mid;
    }
    return { rows: rows, own: own, loan: loan, inst: inst, irr: lo * 100, altNet: a * 100, flatGain: last.flat - last.paid, bondsGain: last.bonds - last.paid };
  }
  function needed(p, goal, R) {
    function ok(rent) {
      var q = {}; for (var k in p) q[k] = p[k]; q.rent = rent;
      var r = plan(q, R);
      return goal === 'zero' ? r.rows[0].cash >= 0 : r.flatGain >= r.bondsGain;
    }
    var lo = 0, hi = p.price * 0.05;
    if (!ok(hi)) return null;
    for (var n = 0; n < 40; n++) { var mid = (lo + hi) / 2; if (ok(mid)) hi = mid; else lo = mid; }
    return hi;
  }
  if (typeof module !== 'undefined' && module.exports) { module.exports = { plan: plan, needed: needed }; return; }

  var root = document.querySelector('[data-rent-plan]');
  if (!root) return;
  var R = JSON.parse(document.getElementById('calc-rules').textContent), NB = '\u00a0';
  function $(s, el) { return (el || document).querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); }
  function fmt(n) {
    n = Math.round(n);
    var s = String(Math.abs(n));
    if (s.length > 4) s = s.replace(/\B(?=(\d{3})+(?!\d))/g, NB);
    return (n < 0 ? '−' : '') + s;
  }
  function r1000(n) { return Math.round(n / 1000) * 1000; }  // prognoza – bez udawanej dokładności
  function plus(n) { n = Math.round(n); return (n > 0 ? '+' : '') + fmt(n); }
  function dec(n, d) { var t = Math.abs(n).toFixed(d === undefined ? 1 : d); return (n < 0 && +t ? '−' : '') + t.replace('.', ','); }
  function tys(n) { return fmt(n / 1000) + NB + 'tys.' + NB + 'zł'; }
  function num(n) { return String(+n.toFixed(2)).replace('.', ',').replace('-', '−'); }
  function lata(n) { var d = n % 10, h = n % 100; return n + NB + (n === 1 ? 'rok' : (d >= 2 && d <= 4 && (h < 12 || h > 14) ? 'lata' : 'lat')); }
  function out(k, v) { $$('[data-out="' + k + '"]').forEach(function (e) { e.textContent = v; }); }
  function show(k, on) { $$('[data-show="' + k + '"]').forEach(function (e) { e.hidden = !on; }); }

  // zakres i nazwa w adresie strony
  var NUM = { price: [50000, 10000000, 'cena'], m2: [10, 300, 'm2'], buy: [0, 2000000, 'zakup'], reno: [0, 2000000, 'remont'], rent: [0, 100000, 'czynsz'],
    admin: [0, 20000, 'admin'], vacancy: [0, 11, 'pusto'], other: [0, 500000, 'inne'], mortgage: [0, 1, 'kredyt'], down: [10, 90, 'wklad'], rate: [0.1, 25, 'opr'],
    years: [5, 35, 'lata'], horizon: [10, 25, 'okres'], grow_rent: [-10, 15, 'wzrost'], grow_price: [-10, 15, 'ceny'], alt: [0, 20, 'oblig'] };
  var ROUND = { horizon: 1, years: 1, vacancy: 1, mortgage: 1 };
  var s = {}, start = {}, touched = false, buyOwn = false, year = 10, cur = null;
  $$('[data-in]', root).forEach(function (e) { if (!(e.dataset.in in s)) s[e.dataset.in] = +e.value || 0; });
  s.mortgage = 0; s.horizon = +root.dataset.horizon;
  Object.keys(s).forEach(function (k) { start[k] = s[k]; });
  if (location.hash.indexOf('=') > 0) {
    var q = new URLSearchParams(location.hash.slice(1));
    Object.keys(NUM).forEach(function (k) { var v = parseFloat(q.get(NUM[k][2])); if (!isNaN(v) && v >= NUM[k][0] && v <= NUM[k][1]) s[k] = ROUND[k] ? Math.round(v) : v; });
    touched = true; buyOwn = q.has('zakup');
  }
  year = s.horizon;
  function autoBuy() { if (!buyOwn) s.buy = window.purchaseCosts(s.price, 'wtorny', false, !!s.mortgage, 0).total; }
  function hash() {
    var q = new URLSearchParams();
    Object.keys(NUM).forEach(function (k) { if (k === 'buy' ? buyOwn : (s[k] !== start[k] || k === 'price' || k === 'rent')) q.set(NUM[k][2], s[k]); });
    return '#' + q.toString();
  }
  function calc(extra) { var p = {}; for (var k in s) p[k] = s[k]; for (k in extra || {}) p[k] = extra[k]; return plan(p, R); }
  function fill(except) {
    $$('[data-in]', root).forEach(function (o) { if (o !== except) o.value = s[o.dataset.in]; });
    $$('[data-set]', root).forEach(function (b) { b.setAttribute('aria-pressed', s[b.dataset.set] === +b.dataset.val ? 'true' : 'false'); });
    $$('[data-city]', root).forEach(function (b) { b.setAttribute('aria-pressed', cityPrice(b) === s.price && cityRent(b) === s.rent ? 'true' : 'false'); });
  }
  function cityPrice(b) { return Math.round(+b.dataset.median * s.m2 / 1000) * 1000; }
  function cityRent(b) { return Math.round(+b.dataset.ppm * s.m2 / 50) * 50; }

  function render() {
    cur = calc();
    var f = cur.rows[0], all = s.price + s.buy + s.reno, H = s.horizon, last = cur.rows[H - 1], loan = !!s.mortgage;
    out('net', dec(f.noi / all * 100)); out('gross', dec(s.rent * 12 / s.price * 100));
    out('payback', f.noi > 0 && all / f.noi < 1000 ? dec(all / f.noi) + ' lat' : 'brak');
    out('cashK', loan ? 'Co miesiąc po racie' : 'Zysk co miesiąc'); out('cash', plus(f.cash / 12));
    out('cashNote', !loan ? 'po podatku i kosztach' : f.cash < 0 ? 'tyle dopłacasz z własnej kieszeni' : 'tyle zostaje w kieszeni');
    out('own', fmt(cur.own)); out('ownNote', loan ? 'wkład własny, zakup i remont' : 'cena, zakup i remont');
    out('income', fmt(f.income)); out('tax', fmt(f.tax)); out('costs', fmt(f.cost)); out('noi', fmt(f.noi)); out('pay', fmt(f.pay)); out('cashY', fmt(f.cash));
    out('vacancyTxt', s.vacancy + ' mies.'); out('downTxt', num(s.down) + '%'); out('yearsTxt', lata(s.years)); out('inst', fmt(cur.inst));
    out('optSum', 'czynsz ' + (s.grow_rent >= 0 ? '+' : '') + num(s.grow_rent) + '%, ceny ' + (s.grow_price >= 0 ? '+' : '') + num(s.grow_price) + '%');
    $$('[data-show="loan"]').forEach(function (e) { e.hidden = !loan; });

    // mieszkanie czy obligacje
    var a = cur.flatGain, b = cur.bondsGain, top = Math.max(Math.abs(a), Math.abs(b), 1), d = a - b;
    out('hTxt', lata(H)); out('hIn', 'Po ' + H + ' latach'); out('flatGain', (a > 0 ? '+' : '') + tys(a)); out('bondsGain', (b > 0 ? '+' : '') + tys(b));
    $('[data-w="flat"]').style.width = (Math.abs(a) / top * 100).toFixed(1) + '%'; $('[data-w="bonds"]').style.width = (Math.abs(b) / top * 100).toFixed(1) + '%';
    $('[data-w="flat"]').classList.toggle('neg', a < 0);
    out('verdict', Math.abs(d) < Math.max(5000, top * 0.03) ? 'Przy tych założeniach obie drogi dają prawie to samo.'
      : d > 0 ? 'Przy tych założeniach mieszkanie daje o ' + tys(d) + ' więcej.' : 'Przy tych założeniach obligacje dają o ' + tys(-d) + ' więcej.');
    out('irr', dec(cur.irr)); out('altNet', dec(cur.altNet));

    out('priceNote', s.grow_price ? 'Zakładamy, że ceny mieszkań ' + (s.grow_price > 0 ? 'rosną' : 'spadają') + ' o ' + num(Math.abs(s.grow_price)) + '% rocznie. Gdyby stały w miejscu, mieszkanie dałoby ' + dec(calc({ grow_price: 0 }).irr) + '%.' : 'Zakładamy, że ceny mieszkań stoją w miejscu.');

    what(); edge(); table();
    var sl = $('[data-year]'); year = Math.min(year, H); sl.max = H; sl.value = year;
    chart(); readout();

    $$('a[data-link]').forEach(function (x) { x.href = x.pathname + '?cena=' + Math.round(s.price); });
    if (touched) history.replaceState(null, '', location.pathname + location.search + hash());
  }

  function what() {
    var list = [['Twoje założenia', null], ['Czynsz niższy o 10%', { rent: s.rent * 0.9 }]];
    if (s.vacancy <= 9) list.push([(s.vacancy + 2) + (s.vacancy + 2 < 5 ? ' miesiące' : ' miesięcy') + ' w roku bez najemcy', { vacancy: s.vacancy + 2 }]);
    if (s.mortgage) list.push(['Oprocentowanie wyższe o 2 p.p.', { rate: s.rate + 2 }]);
    list.push(['Zakup o 5% taniej', { price: s.price * 0.95 }]);
    if (s.grow_price !== 0) list.push(['Ceny mieszkań stoją w miejscu', { grow_price: 0 }]);
    list.push(['Ceny mieszkań spadają o 1% rocznie', { grow_price: -1 }]);
    list.push(['Ceny mieszkań rosną o 5% rocznie', { grow_price: 5 }]);
    $('[data-what]').innerHTML = list.map(function (x) {
      var r = x[1] ? calc(x[1]) : cur, v = r.irr, d = v - cur.altNet;
      return '<tr' + (x[1] ? '' : ' class="on"') + '><th scope="row">' + x[0] + '</th><td>' + plus(r.rows[0].cash / 12) + NB + 'zł</td><td><b class="' + (d > 0.05 ? 'up' : d < -0.05 ? 'down' : '') + '">' + dec(v) + '%</b></td></tr>';
    }).join('');
  }

  function edge() {
    function row(k, v) {
      var d = v === null ? 0 : v - s.rent;
      out(k, v === null ? 'za mało' : v < 1 ? '0 zł' : fmt(Math.ceil(v / 10) * 10) + NB + 'zł');
      out(k + 'Note', v === null ? 'nie wystarczy żaden realny czynsz' : d > 10 ? 'o ' + fmt(Math.ceil(d / 10) * 10) + NB + 'zł więcej niż Twój czynsz' : d < -10 ? 'Twój czynsz jest o ' + fmt(-d) + NB + 'zł wyższy' : 'tyle co Twój czynsz');
    }
    if (s.mortgage) row('zero', needed(s, 'zero', R));
    row('even', needed(s, 'bonds', R));
  }

  function table() {
    $('[data-years]').innerHTML = cur.rows.map(function (r) {
      return '<tr><th scope="row">' + r.y + '</th><td class="u">' + fmt(r.income) + '</td><td>' + fmt(r.noi) + '</td>' + (s.mortgage ? '<td>' + fmt(r.cash) + '</td><td class="u">' + fmt(r.debt) + '</td>' : '') + '<td class="u">' + fmt(r.value) + '</td><td><b>' + fmt(r.flat) + '</b></td><td>' + fmt(r.bonds) + '</td></tr>';
    }).join('');
  }

  /* wykres: majątek z mieszkania i z obligacji na koniec roku */
  var box = $('[data-chart]'), W = 0, HH = 250, P = { l: 62, r: 12, t: 14, b: 26 }, Y = null;
  function X(y) { return P.l + (W - P.l - P.r) * y / s.horizon; }
  function pts() { return [{ y: 0, flat: s.price - cur.loan, bonds: cur.own }].concat(cur.rows); }
  function chart() {
    W = Math.max(280, box.clientWidth);
    var all = pts(), vals = [];
    all.forEach(function (r) { vals.push(r.flat, r.bonds); });
    var hi = Math.max.apply(null, vals), lo = Math.min(0, Math.min.apply(null, vals)), raw = (hi - lo) / 4, mag = Math.pow(10, Math.floor(Math.log10(raw)));
    var st = [1, 2, 2.5, 5, 10].map(function (k) { return k * mag; }).filter(function (k) { return k >= raw; })[0];
    hi = Math.ceil(hi / st) * st; lo = Math.floor(lo / st) * st;
    Y = function (v) { return P.t + (HH - P.t - P.b) * (1 - (v - lo) / (hi - lo)); };
    var g = '';
    for (var v = lo; v <= hi + 1; v += st) g += '<line x1="' + P.l + '" x2="' + (W - P.r) + '" y1="' + Y(v) + '" y2="' + Y(v) + '" stroke="' + (Math.abs(v) < 1 ? '#9AA5B5' : '#E1E6EE') + '"/><text x="' + (P.l - 8) + '" y="' + (Y(v) + 4) + '" text-anchor="end">' + (Math.abs(v) < 1 ? '0' : hi >= 2e6 ? num(v / 1e6) + ' mln' : fmt(v / 1000) + ' tys.') + '</text>';
    var step = s.horizon > 10 ? 5 : 2;
    for (var y = step; y <= s.horizon; y += step) g += '<text x="' + X(y) + '" y="' + (HH - 6) + '" text-anchor="' + (y === s.horizon ? 'end' : 'middle') + '">' + y + (y === step ? '. rok' : '') + '</text>';
    ['bonds', 'flat'].forEach(function (k) {
      g += '<path d="' + all.map(function (r, i) { return (i ? 'L' : 'M') + X(r.y).toFixed(1) + ' ' + Y(r[k]).toFixed(1); }).join('') + '" fill="none" stroke="' + (k === 'flat' ? '#1F4FD1' : '#E08A3C') + '" stroke-width="2.5" stroke-linejoin="round"' + (k === 'bonds' ? ' stroke-dasharray="7 4"' : '') + '/>';
    });
    g += '<g data-cur><line y1="' + P.t + '" y2="' + (HH - P.b) + '" stroke="#0F1B2D"/><circle r="6" fill="#E08A3C" stroke="#fff" stroke-width="2"/><circle r="6" fill="#1F4FD1" stroke="#fff" stroke-width="2"/></g>';
    box.innerHTML = '<svg width="' + W + '" height="' + HH + '" viewBox="0 0 ' + W + ' ' + HH + '" aria-hidden="true">' + g + '</svg>';
    mark();
  }
  function mark() {
    var c = $('[data-cur]', box), r = cur.rows[year - 1], n = c.childNodes;
    n[0].setAttribute('x1', X(year)); n[0].setAttribute('x2', X(year));
    n[1].setAttribute('cx', X(year)); n[1].setAttribute('cy', Y(r.bonds));
    n[2].setAttribute('cx', X(year)); n[2].setAttribute('cy', Y(r.flat));
  }
  function readout() {
    var r = cur.rows[year - 1];
    out('yWhen', 'Po ' + year + (year === 1 ? ' roku' : ' latach')); out('yFlat', fmt(r1000(r.flat))); out('yBonds', fmt(r1000(r.bonds)));
    out('yValue', fmt(r1000(r.value))); out('yDebt', fmt(r1000(-r.debt))); out('ySide', fmt(r1000(r.side))); out('yPaid', fmt(r1000(r.paid)));
    $('[data-year]').setAttribute('aria-valuetext', 'rok ' + year + ', mieszkanie ' + fmt(r.flat) + ' zł, obligacje ' + fmt(r.bonds) + ' zł');
  }
  function pick(y) { year = Math.min(s.horizon, Math.max(1, Math.round(y))); $('[data-year]').value = year; mark(); readout(); }
  function at(e) { pick((e.clientX - box.getBoundingClientRect().left - P.l) / (W - P.l - P.r) * s.horizon); }
  var drag = false, wait;
  box.addEventListener('pointerdown', function (e) { drag = true; if (e.pointerType === 'mouse') box.setPointerCapture(e.pointerId); at(e); });
  box.addEventListener('pointermove', function (e) { if (drag) at(e); });
  ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(function (n) { box.addEventListener(n, function () { drag = false; }); });
  $('[data-year]').addEventListener('input', function (e) { pick(+e.target.value); });
  window.addEventListener('resize', function () { clearTimeout(wait); wait = setTimeout(function () { if (box.clientWidth !== W) chart(); }, 120); });

  function change(k, except) {
    touched = true;
    if (k === 'buy') buyOwn = true;
    if (k === 'price' || k === 'mortgage') autoBuy();
    if (k === 'horizon') year = s.horizon;
    fill(except); render();
  }
  $$('[data-in]', root).forEach(function (e) {
    var k = e.dataset.in, lim = NUM[k];
    function put(v, except) {
      var b = k === 'm2' && $('[data-city][aria-pressed="true"]', root);  // metraż przy wybranym mieście zmienia też cenę i czynsz
      s[k] = ROUND[k] ? Math.round(v) : v;
      if (b) { s.price = cityPrice(b); s.rent = cityRent(b); autoBuy(); }
      change(k, except);
    }
    e.addEventListener('input', function () { var v = parseFloat(e.value); if (!isNaN(v) && v >= lim[0] && v <= lim[1]) put(v, e); });
    e.addEventListener('change', function () { var v = parseFloat(e.value); if (isNaN(v)) fill(); else if (v < lim[0] || v > lim[1]) put(Math.min(lim[1], Math.max(lim[0], v))); });
  });
  root.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.set) { s[b.dataset.set] = +b.dataset.val; change(b.dataset.set); }
    else if (b.dataset.city) { s.price = cityPrice(b); s.rent = cityRent(b); change('price'); }
    else if (b.hasAttribute('data-reset')) { Object.keys(start).forEach(function (k) { s[k] = start[k]; }); touched = buyOwn = false; year = s.horizon; history.replaceState(null, '', location.pathname + location.search); fill(); render(); }
    else if (b.hasAttribute('data-copy')) share(b);
  });
  $('.ln-stick a').addEventListener('click', function (e) { e.preventDefault(); $('#wynik').scrollIntoView({ behavior: 'smooth' }); });
  window.addEventListener('hashchange', function () { if (location.hash.indexOf('=') > 0) location.reload(); });

  function share(b) {
    var url = location.origin + location.pathname + location.search + hash(), lab = $('span', b), old = b._t || (b._t = lab.textContent);
    function ok(t) { lab.textContent = t; setTimeout(function () { lab.textContent = old; }, 2200); }
    if (navigator.share && matchMedia('(pointer: coarse)').matches) { navigator.share({ title: document.title, url: url }).catch(function () {}); return; }
    if (navigator.clipboard) navigator.clipboard.writeText(url).then(function () { ok('Link skopiowany'); }, function () { ok('Skopiuj adres z paska'); });
    else { touched = true; render(); ok('Skopiuj adres z paska'); }
  }

  autoBuy();
  fill();
  render();
})();
