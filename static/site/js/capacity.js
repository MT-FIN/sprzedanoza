/* Kalkulator zdolności kredytowej: dwa testy banku, wpływ zmian, cena mieszkania i m² w dzielnicach.
   Silnik (capacity) liczy tak samo jak costs.credit_capacity w Pythonie – przy zmianie poprawić oba miejsca. */
(function () {
  'use strict';

  function annuity(L, pct, n) { var i = pct / 1200; return i > 0 ? L * i / (1 - Math.pow(1 + i, -n)) : L / n; }
  function living(adults, kids, C) {
    var two = C.couple, k = Math.min(kids, two.length - 1);
    return (adults === 1 ? C.single + two[k] - two[0] : two[k]) + Math.max(0, kids - k) * C.extra;
  }
  // p: income, adults, kids, debts, limits, rate, years, share (%), buffer (p.p.), live (0 = z tabeli); C: stałe z serwera
  function capacity(p, C) {
    var live = p.live || living(p.adults, p.kids, C), owed = p.debts + p.limits * C.limit_share;
    var n = Math.min(p.years, C.max_years) * 12;
    function loan(pay, pct) { return Math.max(0, pay) / annuity(1, pct, n); }
    var a = loan(p.income * p.share / 100 - owed, p.rate), b = loan(p.income - live - owed, p.rate + p.buffer);
    var L = Math.min(a, b);
    return { loan: L, by: a <= b ? 'share' : 'living', living: live, owed: owed, inst: annuity(L, p.rate, p.years * 12) };
  }
  // cena mieszkania: bez podanego wkładu przyjmujemy 20%; podany wkład musi dać co najmniej 10% ceny
  function budget(loan, own, C) {
    if (!own) return { price: loan / (1 - C.down), own: loan / (1 - C.down) * C.down, capped: false };
    var top = own / C.min_down, price = Math.min(loan + own, top);
    return { price: price, own: own, capped: loan + own > top };
  }
  if (typeof module !== 'undefined' && module.exports) { module.exports = { capacity: capacity, budget: budget }; return; }

  window.creditCapacity = { capacity: capacity, annuity: annuity };  // korzysta z tego plan.js
  var root = document.querySelector('[data-cap]');
  if (!root) return;
  var C = JSON.parse(document.getElementById('cap-rules').textContent), cityMedian = +root.dataset.cityMedian || 0, NB = '\u00a0';
  function $(s, el) { return (el || document).querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); }
  function fmt(n) {
    n = Math.round(n);
    var s = String(Math.abs(n));
    if (s.length > 4) s = s.replace(/\B(?=(\d{3})+(?!\d))/g, NB);
    return (n < 0 ? '−' : '') + s;
  }
  function r1000(n) { return Math.round(n / 1000) * 1000; }  // szacunek – bez udawanej dokładności co do złotówki
  function tys(n) { return fmt(n / 1000) + NB + 'tys.' + NB + 'zł'; }
  function lata(n) { var d = n % 10, h = n % 100; return n + NB + (n === 1 ? 'rok' : (d >= 2 && d <= 4 && (h < 12 || h > 14) ? 'lata' : 'lat')); }
  function out(k, v) { $$('[data-out="' + k + '"]').forEach(function (e) { e.textContent = v; }); }
  function show(k, on) { $$('[data-show="' + k + '"]').forEach(function (e) { e.hidden = !on; }); }

  var NUM = { income: [0, 1000000, 'dochod'], adults: [1, 2, 'osoby'], kids: [0, 6, 'dzieci'], debts: [0, 1000000, 'raty'], limits: [0, 1000000, 'limity'],
    own: [0, 10000000, 'wklad'], years: [5, 35, 'lata'], rate: [0.1, 25, 'opr'], share: [20, 70, 'udzial'], buffer: [0, 10, 'bufor'], live: [0, 100000, 'koszty'] };
  var ZERO = { debts: 1, limits: 1, own: 1, live: 1 };  // zero pokazujemy jako puste pole
  var s = {}, start = {}, touched = false, place = false;
  $$('[data-in]', root).forEach(function (e) { if (!(e.dataset.in in s)) s[e.dataset.in] = +e.value || 0; });
  s.adults = +root.dataset.adults; s.kids = +root.dataset.kids;
  Object.keys(s).forEach(function (k) { start[k] = s[k]; });
  if (location.hash.indexOf('=') > 0) {
    var q = new URLSearchParams(location.hash.slice(1));
    Object.keys(NUM).forEach(function (k) { var v = parseFloat(q.get(NUM[k][2])); if (!isNaN(v) && v >= NUM[k][0] && v <= NUM[k][1]) s[k] = v; });
    touched = true; place = q.get('tabela') === '1';
  }
  function hash() {
    var q = new URLSearchParams();
    Object.keys(NUM).forEach(function (k) { if (s[k] !== start[k] || k === 'income') q.set(NUM[k][2], s[k]); });
    return '#' + q.toString();
  }
  function calc(extra) { var p = {}; for (var k in s) p[k] = s[k]; for (k in extra || {}) p[k] = extra[k]; return capacity(p, C); }

  function fill(except) {
    $$('[data-in]', root).forEach(function (o) { if (o !== except) o.value = ZERO[o.dataset.in] && !s[o.dataset.in] ? '' : s[o.dataset.in]; });
    $$('[data-set]', root).forEach(function (b) { b.setAttribute('aria-pressed', s[b.dataset.set] === +b.dataset.val ? 'true' : 'false'); });
  }

  function render() {
    var r = calc(), b = budget(r.loan, s.own, C), left = Math.max(0, s.income - r.living - r.owed - r.inst), none = r.loan < 1;
    out('yearsTxt', lata(s.years)); out('loan', fmt(r1000(r.loan))); out('inst', fmt(r.inst));
    out('range', none ? '' : 'W bankach zwykle od ' + tys(Math.round(r.loan * C.low / 1e4) * 1e4) + ' do ' + tys(Math.round(r.loan * C.high / 1e4) * 1e4));
    out('why', none ? (s.income ? 'Przy tym dochodzie po odjęciu kosztów utrzymania i zobowiązań nie zostaje nic na ratę.' : 'Wpisz dochód, żeby zobaczyć wynik.')
      : r.by === 'share' ? 'Ogranicza Cię udział raty w dochodzie: wszystkie raty razem do ' + fmt(s.share) + '% dochodu.'
        : 'Ograniczają Cię koszty utrzymania: po ich odjęciu rata musi się zmieścić nawet przy oprocentowaniu wyższym o ' + String(s.buffer).replace('.', ',') + ' p.p.');
    out('price', fmt(r1000(b.price))); out('ownTxt', fmt(r1000(b.own))); show('assumed', !s.own && !none);
    var pct = b.price ? b.own / b.price * 100 : 0;
    var note = !s.own || none ? '' : b.capped ? 'Ogranicza Cię wkład własny: banki wymagają co najmniej 10% ceny, więc kredyt wykorzystasz tylko w części.'
      : pct < 20 ? 'Wkład to ' + fmt(pct) + '% ceny. Część banków wymaga 20%.' : '';
    out('ownNote', note); show('ownNote', !!note);
    if (cityMedian) out('m2', fmt(b.price / cityMedian));
    out('liveTxt', fmt(r.living)); out('owedTxt', fmt(r.owed)); out('leftTxt', fmt(left));
    out('limTxt', s.limits ? 'liczymy ' + fmt(s.limits * C.limit_share) + ' zł miesięcznie' : 'bank doliczy 5% limitu miesięcznie');
    show('over', s.years > C.max_years);

    var all = Math.max(s.income, r.living + r.owed + r.inst, 1);
    [['live', r.living], ['owed', r.owed], ['inst', r.inst], ['left', left]].forEach(function (x) { $('[data-w="' + x[0] + '"]').style.width = (x[1] / all * 100).toFixed(2) + '%'; });

    // co zmieni zdolność
    var list = [['O 1000 zł wyższy dochód', { income: s.income + 1000 }]];
    if (s.debts) list.push(['Spłata innych rat (' + fmt(s.debts) + ' zł)', { debts: 0 }]);
    if (s.limits) list.push(['Zamknięcie kart i limitów', { limits: 0 }]);
    if (s.years < C.max_years) list.push(['Kredyt na ' + C.max_years + ' lat zamiast ' + s.years, { years: C.max_years }]);
    if (s.rate > 1.1) list.push(['Oprocentowanie niższe o 1 p.p.', { rate: s.rate - 1 }]);
    list.push(['Oprocentowanie wyższe o 1 p.p.', { rate: s.rate + 1 }]);
    if (!s.debts) list.push(['Nowa rata 500 zł, np. za samochód', { debts: 500 }]);
    if (!s.limits) list.push(['Karta kredytowa z limitem 10 tys. zł', { limits: 10000 }]);
    if (!s.live) list.push(['Kolejne dziecko', { kids: s.kids + 1 }]);
    $('[data-change]').innerHTML = list.map(function (x) {
      var n = calc(x[1]).loan, d = n - r.loan;
      return '<tr><th scope="row">' + x[0] + '</th><td><b class="' + (d > 500 ? 'up' : d < -500 ? 'down' : '') + '">' + (Math.abs(d) < 500 ? 'bez zmian' : (d > 0 ? '+' : '−') + tys(Math.abs(d))) + '</b></td><td>' + tys(n) + '</td></tr>';
    }).join('');

    var rows = $$('[data-m2-median]'), top = rows.reduce(function (m, e) { return Math.max(m, b.price / +e.dataset.m2Median); }, 0);
    rows.forEach(function (e) {
      var m2 = b.price / +e.dataset.m2Median;
      $('[data-out-m2]', e).textContent = fmt(m2);
      $('.pbar i', e).style.width = (top ? m2 / top * 100 : 0).toFixed(1) + '%';
      e.classList.toggle('on', Math.round(m2) >= 50);
    });
    var price = Math.round(b.price / 1000) * 1000;
    if (price >= 50000) {
      $$('a[data-link]').forEach(function (a) { a.href = a.pathname + '?cena=' + price; });
      $$('[data-afford-link]').forEach(function (a) { a.href = a.getAttribute('href').replace(/budzet=\d*/, 'budzet=' + price); });
    }
    $$('[data-rate-calc]').forEach(function (a) {
      a.hidden = r.loan < 10000;
      a.href = '/kalkulatory/rata-kredytu/#mode=kredyt&kwota=' + r1000(Math.min(r.loan, b.price - b.own)) + '&lata=' + s.years + '&opr=' + s.rate;
    });
    $$('[data-city]').forEach(function (a) { a.href = '?miasto=' + a.dataset.city + hash() + '&tabela=1'; });
    if (touched) history.replaceState(null, '', location.pathname + location.search + hash());
  }

  function change(except) { touched = true; fill(except); render(); }
  $$('[data-in]', root).forEach(function (e) {
    var k = e.dataset.in;
    e.addEventListener('input', function () {
      var v = e.value === '' && NUM[k][0] === 0 ? 0 : parseFloat(e.value);
      if (isNaN(v) || v < NUM[k][0] || v > NUM[k][1]) return;
      s[k] = v; change(e);
    });
    e.addEventListener('change', function () {
      var v = parseFloat(e.value);
      if (isNaN(v)) { fill(); return; }
      s[k] = Math.min(NUM[k][1], Math.max(NUM[k][0], v)); change();
    });
  });
  root.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.set) { s[b.dataset.set] = +b.dataset.val; change(); }
    else if (b.hasAttribute('data-reset')) { Object.keys(start).forEach(function (k) { s[k] = start[k]; }); touched = false; history.replaceState(null, '', location.pathname); fill(); render(); }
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

  if (touched && (s.share !== start.share || s.buffer !== start.buffer || s.live)) $('#d-zal').open = true;
  fill();
  render();
  if (place && $('#dz-h')) $('#dz-h').scrollIntoView();
})();
