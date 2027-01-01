/* Kalkulator raty: raty równe i malejące, zmiana oprocentowania, nadpłaty, RRSO, harmonogram.
   Silnik (plan, rrso) liczy tak samo jak costs.loan_plan i costs.rrso w Pythonie – przy zmianie poprawić oba miejsca. */
(function () {
  'use strict';

  /* ---------- silnik ---------- */
  function annuity(L, i, n) { return n <= 0 ? L : (i > 0 ? L * i / (1 - Math.pow(1 + i, -n)) : L / n); }

  // p: loan, n (miesiące), rate, kind 'rowne'|'malejace', fix (lata stałej stopy, 0 = bez zmiany), rate2,
  //    over (co miesiąc), once, onceYear, keep 'okres'|'rata'
  function plan(p) {
    var rows = [], bal = p.loan, base = p.loan, basePay = 0, last = null, total = 0, interest = 0, over = 0;
    for (var m = 1; m <= p.n && bal > 0.005; m++) {
      var r = (p.fix && m > p.fix * 12 ? p.rate2 : p.rate) / 1200, left = p.n - m + 1;
      if (r !== last) { basePay = annuity(base, r, left); last = r; }
      var it = bal * r, cap;
      if (p.keep === 'rata') cap = p.kind === 'malejace' ? bal / left : annuity(bal, r, left) - it;
      else cap = p.kind === 'malejace' ? p.loan / p.n : basePay - it;
      if (m === p.n || cap > bal) cap = bal;
      var ov = Math.min(bal - cap, (p.over || 0) + (p.once && m === p.onceYear * 12 ? p.once : 0));
      // saldo bez nadpłat – z niego wynika rata z umowy przy strategii „skróć okres”
      base -= p.kind === 'malejace' ? p.loan / p.n : basePay - base * r;
      bal -= cap + ov;
      if (bal < 0.005) bal = 0;
      total += it + cap + ov; interest += it; over += ov;
      rows.push({ m: m, pay: it + cap, cap: cap, int: it, over: ov, bal: bal, rate: r * 1200 });
    }
    return { rows: rows, total: total, interest: interest, over: over, months: rows.length };
  }

  // RRSO: stopa, przy której wszystkie płatności są warte tyle, ile kredyt pomniejszony o prowizję
  function rrso(rows, loan, feePct, monthly) {
    var get = loan * (1 - feePct / 100), lo = 0, hi = 1;
    function pv(x) {
      var d = Math.pow(1 + x, -1 / 12), f = 1, s = 0;
      for (var k = 0; k < rows.length; k++) { f *= d; s += (rows[k].pay + monthly) * f; }
      return s;
    }
    if (!rows.length || get <= 0) return 0;
    for (var j = 0; j < 50; j++) { var mid = (lo + hi) / 2; if (pv(mid) > get) lo = mid; else hi = mid; }
    return lo * 100;
  }
  if (typeof module !== 'undefined' && module.exports) { module.exports = { plan: plan, rrso: rrso }; return; }

  /* ---------- strona ---------- */
  var root = document.querySelector('[data-loan]');
  if (!root) return;
  // dawne linki do zdolności (#zdolnosc) – zdolność ma własną stronę
  if (location.hash === '#zdolnosc') { location.replace('/kalkulatory/zdolnosc-kredytowa/'); return; }

  var NB = '\u00a0', CAP = '#8FB0FF', INT = '#F0A35E';
  function $(s, el) { return (el || document).querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); }
  function fmt(n) {
    n = Math.round(n);
    var s = String(Math.abs(n));
    if (s.length > 4) s = s.replace(/\B(?=(\d{3})+(?!\d))/g, NB);
    return (n < 0 ? '−' : '') + s;
  }
  function dec(n, d) { return n.toFixed(d).replace('.', ',').replace('-', '−'); }
  function pct(n) { return dec(n, Math.abs(n * 10 - Math.round(n * 10)) > 0.001 ? 2 : 1) + '%'; }
  function form(n, a, b, c) { var d = n % 10, h = n % 100; return n === 1 ? a : (d >= 2 && d <= 4 && (h < 12 || h > 14) ? b : c); }
  function lata(n) { return n + NB + form(n, 'rok', 'lata', 'lat'); }
  function span(m) {  // „4 lata i 2 miesiące”
    var y = Math.floor(m / 12), r = m % 12, a = [];
    if (y) a.push(lata(y));
    if (r || !y) a.push(r + NB + form(r, 'miesiąc', 'miesiące', 'miesięcy'));
    return a.join(' i ');
  }
  function out(k, v) { $$('[data-out="' + k + '"]').forEach(function (e) { e.textContent = v; }); }
  function show(k, on) { $$('[data-show="' + k + '"]').forEach(function (e) { e.hidden = !on; }); }

  // liczby: klucz, granice, nazwa w linku
  var NUM = { price: [50000, 10000000, 'cena'], loan: [10000, 10000000, 'kwota'], down: [0, 90, 'wklad'],
    years: [1, 35, 'lata'], rate: [0, 25, 'opr'], fix: [1, 30, 'stale'], rate2: [0, 25, 'opr2'], over: [0, 1000000, 'nadplata'],
    once: [0, 10000000, 'jednorazowo'], onceYear: [1, 35, 'rok'], fee: [0, 10, 'prowizja'], ins: [0, 10000, 'ubezp'], test: [0, 25, 'stopa'] };
  var PICK = { mode: ['mieszkanie', 'kredyt'], kind: ['rowne', 'malejace'], keep: ['okres', 'rata'], change: ['0', '1'] };
  var s = {}, start = {}, month = 1, cur = null, base = null, openYear = 0, touched = false;

  $$('[data-in]', root).forEach(function (el) { if (!(el.dataset.in in s)) s[el.dataset.in] = +el.value; });
  s.mode = 'mieszkanie'; s.kind = 'rowne'; s.keep = 'okres'; s.change = '0';
  Object.keys(s).forEach(function (k) { start[k] = s[k]; });

  (function fromLink() {
    if (location.hash.indexOf('=') < 0) return;
    var q = new URLSearchParams(location.hash.slice(1));
    Object.keys(NUM).forEach(function (k) {
      var v = parseFloat(q.get(NUM[k][2]));
      if (!isNaN(v) && v >= NUM[k][0] && v <= NUM[k][1]) s[k] = v;
    });
    Object.keys(PICK).forEach(function (k) { if (PICK[k].indexOf(q.get(k)) >= 0) s[k] = q.get(k); });
    touched = true;
  })();

  function link() {
    var q = new URLSearchParams();
    Object.keys(PICK).forEach(function (k) { if (s[k] !== start[k]) q.set(k, s[k]); });
    Object.keys(NUM).forEach(function (k) {
      if (k === (s.mode === 'kredyt' ? 'price' : 'loan')) return;
      if (s[k] !== start[k] || k === 'price' || k === 'loan' || k === 'rate') q.set(NUM[k][2], s[k]);
    });
    return location.pathname + '#' + q.toString();
  }

  function params(extra) {
    var L = s.mode === 'kredyt' ? s.loan : s.price * (1 - s.down / 100);
    var p = { loan: L, n: Math.round(s.years * 12), rate: s.rate, kind: s.kind, keep: s.keep,
      fix: s.change === '1' && s.fix < s.years ? s.fix : 0, rate2: s.rate2,
      over: s.over, once: s.once, onceYear: Math.min(s.onceYear, s.years) };
    for (var k in extra || {}) p[k] = extra[k];
    return p;
  }

  function fill(except) {
    $$('[data-in]', root).forEach(function (o) { if (o !== except) o.value = o.dataset.in === 'test' && !s.test ? '' : s[o.dataset.in]; });
    $$('[data-pick]', root).forEach(function (b) { b.setAttribute('aria-pressed', s[b.dataset.pick] === b.dataset.val ? 'true' : 'false'); });
    $$('[data-set]', root).forEach(function (b) { b.setAttribute('aria-pressed', s[b.dataset.set] === +b.dataset.val ? 'true' : 'false'); });
    var c = $('[data-check="change"]', root);
    if (c) c.checked = s.change === '1';
  }

  function render() {
    var p = params();
    cur = plan(p);
    base = (p.over || p.once) ? plan(params({ over: 0, once: 0 })) : cur;
    var A = cur.rows, first = A[0], dn = s.kind === 'malejace';
    if (!first) return;
    show('mieszkanie', s.mode === 'mieszkanie'); show('kredyt', s.mode === 'kredyt'); show('change', s.change === '1');
    out('down', s.down); out('downAmt', fmt(s.price * s.down / 100));
    out('yearsTxt', lata(s.years));
    out('kind', dn ? 'Pierwsza rata · raty malejące' : 'Miesięczna rata · raty równe');
    out('inst', fmt(first.pay)); out('loan', fmt(p.loan)); out('loanK', fmt(p.loan / 1000)); out('years', s.years);
    out('interest', fmt(cur.interest)); out('total', fmt(cur.total));
    out('rrso', dec(rrso(base.rows, p.loan, s.fee, s.ins), 2) + '%');

    // uwagi pod ratą: po zmianie oprocentowania, ostatnia rata malejąca
    var notes = [], f = p.fix && base.rows[p.fix * 12], before = p.fix && base.rows[p.fix * 12 - 1];
    if (f) notes.push('Po ' + p.fix + (p.fix === 1 ? ' roku' : ' latach') + ': ' + fmt(f.pay) + ' zł (' + (f.pay >= before.pay ? '+' : '−') + fmt(Math.abs(f.pay - before.pay)) + ' zł)');
    if (dn) notes.push('Ostatnia rata: ' + fmt(base.rows[base.rows.length - 1].pay) + ' zł');
    if (s.ins) notes.push('Z ubezpieczeniem: ' + fmt(first.pay + s.ins) + ' zł miesięcznie');
    if (s.change === '1' && !p.fix) notes.push('Okres stałej stopy jest dłuższy niż kredyt – liczymy jedno oprocentowanie');
    out('notes', notes.join(' · ')); show('notes', notes.length > 0);

    var share = cur.total > 0 ? cur.interest / cur.total : 0, donut = $('[data-donut]');
    out('intPct', Math.round(share * 100) + '%');
    donut.style.background = 'conic-gradient(' + INT + ' 0deg ' + (share * 360).toFixed(1) + 'deg, ' + CAP + ' ' + (share * 360).toFixed(1) + 'deg 360deg)';
    donut.setAttribute('aria-label', 'Odsetki to ' + Math.round(share * 100) + '% kwoty do spłaty');

    // nadpłaty
    var saved = base.interest - cur.interest, sooner = base.months - cur.months;
    show('saved', cur !== base); show('nosaved', cur === base);
    if (cur !== base) {
      out('saved', fmt(saved));
      // po ilu latach porównać ratę: po 10 (i po jednorazowej wpłacie), ale zanim kredyt się skończy
      var yy = Math.min(Math.max(10, p.once ? p.onceYear : 0), Math.floor((cur.months - 1) / 12));
      var early = sooner > 0 ? ', a kredyt spłacisz ' + span(sooner) + ' wcześniej' : '';
      out('savedTxt', 'mniej odsetek' + early + '. ' + (s.keep === 'rata' && yy > 0
        ? 'Po ' + yy + (yy === 1 ? ' roku' : ' latach') + ' rata wyniesie ' + fmt(A[yy * 12].pay) + ' zł zamiast ' + fmt(base.rows[yy * 12].pay) + ' zł. ' : '') +
        'Łącznie nadpłacisz ' + fmt(cur.over) + ' zł.');
    }
    out('ovSum', s.over || s.once ? [s.over ? fmt(s.over) + ' zł co miesiąc' : '', s.once ? fmt(s.once) + ' zł raz' : ''].filter(Boolean).join(' + ') : 'bez nadpłat');
    out('chSum', p.fix ? 'po ' + p.fix + (p.fix === 1 ? ' roku ' : ' latach ') + pct(s.rate2) : 'bez zmiany');
    out('feeSum', s.fee || s.ins ? [s.fee ? pct(s.fee) : '', s.ins ? fmt(s.ins) + ' zł/mies.' : ''].filter(Boolean).join(' + ') : 'bez kosztów');

    bars(); what(p); table();
    var sl = $('[data-month]');
    sl.max = cur.months; month = Math.min(month, cur.months); sl.value = month;
    chart(); readout();

    // ile m² za tę cenę
    var buy = s.mode === 'kredyt' ? s.loan / 0.8 : s.price;
    out('buyTxt', fmt(buy / 1000) + NB + 'tys.' + NB + 'zł' + (s.mode === 'kredyt' ? ' (kredyt i 20% wkładu)' : ''));
    $$('[data-m2]').forEach(function (e) { e.textContent = fmt(buy / +e.dataset.m2); });
    var to = Math.round(buy / 1000) * 1000;
    if (to >= 50000) $$('a[data-link]').forEach(function (a) { a.href = a.pathname + '?cena=' + to; });
    if (touched) history.replaceState(null, '', link());
  }

  function years(rows) {  // sumy roczne
    var y = [];
    rows.forEach(function (r) {
      var k = Math.floor((r.m - 1) / 12), t = y[k] || (y[k] = { pay: 0, cap: 0, int: 0, over: 0, bal: 0 });
      t.pay += r.pay; t.cap += r.cap; t.int += r.int; t.over += r.over; t.bal = r.bal;
    });
    return y;
  }

  function bars() {
    var y = years(cur.rows), top = Math.max.apply(null, y.map(function (t) { return t.cap + t.int + t.over; }));
    var h = '';
    for (var k = 0; k < Math.ceil(s.years); k++) {
      var t = y[k] || { cap: 0, int: 0, over: 0 };
      h += '<div title="' + (k + 1) + '. rok: kapitał ' + fmt(t.cap + t.over) + ' zł, odsetki ' + fmt(t.int) + ' zł"><i class="c" style="height:' + ((t.cap + t.over) / top * 100).toFixed(1) +
        '%"></i><i class="o" style="height:' + (t.int / top * 100).toFixed(1) + '%"></i></div>';
    }
    $('[data-bars]').innerHTML = h;
  }

  /* wykres salda: pole = zostało do spłaty, linia przerywana = bez nadpłat */
  var box = $('[data-chart]'), W = 0, H = 230, P = { l: 58, r: 12, t: 14, b: 26 };
  function X(m) { return P.l + (W - P.l - P.r) * m / params().n; }
  function chart() {
    W = Math.max(280, box.clientWidth);
    var p = params(), L = p.loan, hh = H - P.t - P.b;
    function Y(v) { return P.t + hh * (1 - v / L); }
    function path(rows) { var d = 'M' + X(0).toFixed(1) + ' ' + Y(L).toFixed(1); rows.forEach(function (r) { if (r.m % 3 === 0 || r.m === rows.length) d += 'L' + X(r.m).toFixed(1) + ' ' + Y(r.bal).toFixed(1); }); return d; }
    var g = '', step = s.years > 20 ? 5 : (s.years > 8 ? 2 : 1);
    [0, 0.5, 1].forEach(function (q) {
      g += '<line x1="' + P.l + '" x2="' + (W - P.r) + '" y1="' + Y(L * q) + '" y2="' + Y(L * q) + '" stroke="#E1E6EE"/><text x="' + (P.l - 8) + '" y="' + (Y(L * q) + 4) + '" text-anchor="end">' + (q ? fmt(L * q / 1000) + ' tys.' : '0') + '</text>';
    });
    for (var y = step; y <= s.years; y += step) g += '<text x="' + X(y * 12) + '" y="' + (H - 6) + '" text-anchor="' + (y * 12 >= p.n ? 'end' : 'middle') + '">' + y + (y === step ? '. rok' : '') + '</text>';
    var d = path(cur.rows);
    g += '<path d="' + d + 'L' + X(0) + ' ' + Y(0) + 'Z" fill="#1F4FD1" fill-opacity=".12"/><path d="' + d + '" fill="none" stroke="#1F4FD1" stroke-width="2.5" stroke-linejoin="round"/>';
    if (cur !== base) g += '<path d="' + path(base.rows) + '" fill="none" stroke="#5A6474" stroke-width="1.5" stroke-dasharray="5 4"/>';
    if (p.fix) g += '<line x1="' + X(p.fix * 12) + '" x2="' + X(p.fix * 12) + '" y1="' + P.t + '" y2="' + Y(0) + '" stroke="#B45309" stroke-dasharray="2 3"/><text x="' + (X(p.fix * 12) + 6) + '" y="' + (Y(0) - 8) + '" style="fill:#B45309">nowe oprocentowanie</text>';
    g += '<g data-cur><line y1="' + P.t + '" y2="' + Y(0) + '" stroke="#0F1B2D"/><circle r="6" fill="#1F4FD1" stroke="#fff" stroke-width="2"/></g>';
    box.innerHTML = '<svg width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '" aria-hidden="true">' + g + '</svg>';
    box._y = Y;
    show('dash', cur !== base);
    mark();
  }
  function mark() {
    var c = $('[data-cur]', box), r = cur.rows[month - 1];
    if (!c || !r) return;
    c.firstChild.setAttribute('x1', X(month)); c.firstChild.setAttribute('x2', X(month));
    c.lastChild.setAttribute('cx', X(month)); c.lastChild.setAttribute('cy', box._y(r.bal));
  }
  function readout() {
    var r = cur.rows[month - 1], paid = 0;
    if (!r) return;
    for (var k = 0; k < month; k++) paid += cur.rows[k].int;
    var when = Math.ceil(month / 12) + '. rok, ' + ((month - 1) % 12 + 1) + '. miesiąc';
    out('mWhen', when); out('mPay', fmt(r.pay + r.over)); out('mCap', fmt(r.cap + r.over)); out('mInt', fmt(r.int));
    out('mBal', fmt(r.bal)); out('mPaid', fmt(paid));
    $('[data-month]').setAttribute('aria-valuetext', when + ', zostało ' + fmt(r.bal) + ' zł');
    var w = r.cap + r.over + r.int;
    $('[data-split]').style.width = (w ? (r.cap + r.over) / w * 100 : 0).toFixed(1) + '%';
  }

  /* co, jeśli oprocentowanie się zmieni */
  function what(p) {
    var key = p.fix ? 'rate2' : 'rate', now = p[key], at = p.fix ? p.fix * 12 : 0, ref = null, h = '';
    function one(d) { var e = {}; e[key] = now + d; e.over = 0; e.once = 0; var r = plan(params(e)); return { pay: r.rows[at].pay, int: r.interest }; }
    ref = one(0);
    var list = [-1, 0, 1, 2, 3].filter(function (d) { return now + d >= 0; }), own = s.test ? s.test - now : null;
    if (own !== null && !list.some(function (d) { return Math.abs(d - own) < 0.0001; })) list.push(own);
    list.sort(function (a, b) { return a - b; }).forEach(function (d) {
      var mine = own !== null && Math.abs(d - own) < 0.0001;
      var r = d ? one(d) : ref, df = r.pay - ref.pay;
      h += '<tr' + (mine ? ' class="mine"' : d ? '' : ' class="on"') + '><th scope="row">' + pct(now + d) + (d ? (mine ? ' <small>Twoja</small>' : '') : ' <small>teraz</small>') + '</th><td><b>' + fmt(r.pay) + ' zł</b></td><td>' + (d ? (df > 0 ? '+' : '−') + fmt(Math.abs(df)) + ' zł' : '–') + '</td><td>' + fmt(r.int) + '<span class="u"> zł</span></td></tr>';
    });
    $('[data-what]').innerHTML = h;
    out('whatTxt', (p.fix ? 'Rata po ' + p.fix + (p.fix === 1 ? ' roku' : ' latach') + ', gdy skończy się stała stopa' : (s.kind === 'malejace' ? 'Pierwsza rata' : 'Rata') + ' przy innym oprocentowaniu') + '. Bez nadpłat.');
  }

  /* harmonogram: lata, a po rozwinięciu miesiące */
  function cells(t) {
    return '<td>' + fmt(t.pay) + '</td><td>' + fmt(t.cap) + '</td><td>' + fmt(t.int) + '</td>' + (cur !== base ? '<td>' + fmt(t.over) + '</td>' : '') + '<td><b>' + fmt(t.bal) + '</b></td>';
  }
  function table() {
    var h = '';
    years(cur.rows).forEach(function (t, k) {
      var on = openYear === k + 1;
      h += '<tr class="y"><th scope="row"><button type="button" data-year="' + (k + 1) + '" aria-expanded="' + on + '">' + (k + 1) + '. rok</button></th>' + cells(t) + '</tr>';
      if (on) cur.rows.slice(k * 12, k * 12 + 12).forEach(function (r) { h += '<tr class="m"><th scope="row">' + ((r.m - 1) % 12 + 1) + '. mies.</th>' + cells(r) + '</tr>'; });
    });
    show('ovCol', cur !== base);
    $('.ln-sched').classList.toggle('has-ov', cur !== base);
    $('[data-sched]').innerHTML = h;
  }

  /* ---------- zdarzenia ---------- */
  function change(except) { touched = true; fill(except); render(); }
  $$('[data-in]', root).forEach(function (el) {
    var k = el.dataset.in;
    el.addEventListener('input', function () {
      var v = parseFloat(el.value);
      if (el.value === '' && NUM[k][0] === 0) v = 0;
      if (isNaN(v) || v < NUM[k][0] || v > NUM[k][1]) return;  // w trakcie pisania czekamy na poprawną liczbę
      s[k] = k === 'test' && v < 0.1 ? 0 : v;  // własna stopa od 0,1%; mniej = brak
      change(el);
    });
    el.addEventListener('change', function () {
      var v = parseFloat(el.value);
      if (!isNaN(v)) { s[k] = Math.min(NUM[k][1], Math.max(NUM[k][0], v)); if (k === 'test' && v < 0.1) s[k] = 0; change(); } else fill();
    });
  });
  root.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.pick) { s[b.dataset.pick] = b.dataset.val; if (b.dataset.pick === 'mode' && b.dataset.val === 'kredyt') s.loan = Math.round(s.price * (1 - s.down / 100)); change(); }
    else if (b.dataset.set) { s[b.dataset.set] = +b.dataset.val; change(); }
    else if (b.dataset.year) {
      openYear = openYear === +b.dataset.year ? 0 : +b.dataset.year; table();
      var again = $('[data-year="' + b.dataset.year + '"]'); if (again) again.focus();
    }
    else if (b.hasAttribute('data-reset')) { Object.keys(start).forEach(function (k) { s[k] = start[k]; }); month = 1; openYear = 0; touched = false; history.replaceState(null, '', location.pathname); fill(); render(); }
    else if (b.hasAttribute('data-copy')) share(b);
    else if (b.hasAttribute('data-csv')) csv();
  });
  $('[data-check="change"]', root).addEventListener('change', function (e) { s.change = e.target.checked ? '1' : '0'; change(); });
  $('[data-month]').addEventListener('input', function (e) { month = +e.target.value; mark(); readout(); });
  // miesiąc wybiera kliknięcie lub przeciągnięcie – sam ruch myszy niczego nie zmienia
  var held = false;
  box.addEventListener('pointerdown', function (e) {
    if (e.button) return;
    held = true;
    try { box.setPointerCapture(e.pointerId); } catch (err) { /* bez przechwycenia też działa */ }
    drag(e);
  });
  box.addEventListener('pointermove', function (e) { if (held) drag(e); });
  ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(function (n) { box.addEventListener(n, function () { held = false; }); });
  function drag(e) {
    var x = e.clientX - box.getBoundingClientRect().left;
    month = Math.max(1, Math.min(cur.months, Math.round((x - P.l) / (W - P.l - P.r) * params().n)));
    $('[data-month]').value = month; mark(); readout();
  }
  // „Zobacz wynik” bez zmiany adresu, bo po # są zapisane obliczenia; wklejony link z obliczeniami wczytuje stronę od nowa
  $('.ln-stick a').addEventListener('click', function (e) { e.preventDefault(); $('#wynik').scrollIntoView({ behavior: 'smooth' }); });
  window.addEventListener('hashchange', function () { if (location.hash.indexOf('=') > 0) location.reload(); });
  var wait;
  window.addEventListener('resize', function () { clearTimeout(wait); wait = setTimeout(function () { if (box.clientWidth !== W) chart(); }, 120); });

  function share(b) {
    var url = location.origin + link(), lab = $('span', b), old = b._t || (b._t = lab.textContent);
    function ok(t) { lab.textContent = t; setTimeout(function () { lab.textContent = old; }, 2200); }
    if (navigator.share && matchMedia('(pointer: coarse)').matches) { navigator.share({ title: document.title, url: url }).catch(function () {}); return; }
    if (navigator.clipboard) navigator.clipboard.writeText(url).then(function () { ok('Link skopiowany'); }, function () { ok('Skopiuj adres z paska'); });
    else { touched = true; render(); ok('Skopiuj adres z paska'); }
  }
  function csv() {  // średnik i przecinek dziesiętny – otwiera się od razu w polskim Excelu
    var t = ['Miesiąc;Rata;Kapitał;Odsetki;Nadpłata;Pozostało do spłaty;Oprocentowanie (%)'];
    cur.rows.forEach(function (r) { t.push([r.m].concat([r.pay, r.cap, r.int, r.over, r.bal, r.rate].map(function (v) { return v.toFixed(2).replace('.', ','); })).join(';')); });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['\ufeff' + t.join('\r\n')], { type: 'text/csv;charset=utf-8' }));
    a.download = 'harmonogram-kredytu.csv';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000);
  }

  // rozwiń sekcje, które coś wnoszą w otwartym linku
  if (touched) { if (s.change === '1') $('#d-zmiana').open = true; if (s.over || s.once) $('#d-nadplaty').open = true; if (s.fee || s.ins) $('#d-koszty').open = true; }
  fill();
  render();
})();
