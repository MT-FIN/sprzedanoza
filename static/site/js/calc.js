/* Kalkulator zdolności kredytowej (HANDOFF rozdz. 6); rata jest w loan.js. Obliczenia po stronie przeglądarki. */
(function () {
  'use strict';
  var root = document.querySelector('[data-calc]');
  if (!root) return;
  var NBSP = ' ';
  function fmt(n) {
    n = Math.round(n);
    var s = String(Math.abs(n));
    if (s.length > 4) s = s.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP);
    return (n < 0 ? '−' : '') + s;
  }
  function $$(sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); }
  function out(name, val) { $$('[data-out="' + name + '"]').forEach(function (el) { el.textContent = val; }); }
  function lata(n) { var d = n % 10, h = n % 100; return n === 1 ? 'rok' : (d >= 2 && d <= 4 && (h < 12 || h > 14) ? 'lata' : 'lat'); }

  var cityMedian = +root.dataset.cityMedian || 0;
  var s = { price: 0, down: 20, years: 25, rate: 7, income: 12000, other: 0 };
  // wartość startowa z pierwszego pola (liczba); suwak zaokrągla do swojego kroku, np. 749 000 → 750 000
  var seen = {};
  $$('[data-in]').forEach(function (el) {
    if (!seen[el.dataset.in]) { seen[el.dataset.in] = true; s[el.dataset.in] = +el.value; }
  });

  function render() {
    var i = s.rate / 1200, n = s.years * 12;
    out('yearsTxt', s.years + ' ' + lata(s.years)); out('years', s.years);
    out('rateTxt', s.rate.toFixed(1).replace('.', ',') + '%');
    // zdolność (uproszczona): rata do 40% dochodu netto minus inne zobowiązania; ten sam wzór w costs.credit_capacity
    var maxInst = Math.max(0, 0.4 * s.income - s.other);
    var maxLoan = i > 0 ? maxInst * (1 - Math.pow(1 + i, -n)) / i : maxInst * n;
    var budget = maxLoan / 0.8;  // cena mieszkania przy wkładzie 20%
    out('maxInst', fmt(maxInst)); out('maxLoan', fmt(maxLoan)); out('budget', fmt(budget));
    if (cityMedian) out('m2', fmt(budget / cityMedian));
    var afford = document.querySelector('[data-afford-link]');
    if (afford) afford.href = afford.getAttribute('href').replace(/budzet=\d*/, 'budzet=' + Math.round(budget));
    var rows = $$('[data-m2-median]');
    var top = rows.reduce(function (m, r) { return Math.max(m, budget / +r.dataset.m2Median); }, 0);
    rows.forEach(function (r) {
      var m2 = budget / +r.dataset.m2Median;
      r.querySelector('[data-out-m2]').textContent = fmt(m2);
      r.querySelector('.pbar i').style.width = (top ? m2 / top * 100 : 0).toFixed(1) + '%';
      r.classList.toggle('on', Math.round(m2) >= 50);  // jak w wyświetlanej liczbie
    });
    // pozostałe kalkulatory dostają tę samą cenę – tę, na jaką Cię stać
    var linkPrice = Math.round(budget / 1000) * 1000;
    if (linkPrice >= 50000) $$('a[data-link]').forEach(function (a) { a.href = a.pathname + '?cena=' + linkPrice; });
    $$('[data-years]').forEach(function (b) { b.setAttribute('aria-pressed', +b.dataset.years === s.years ? 'true' : 'false'); });
  }

  $$('[data-in]').forEach(function (el) {
    el.addEventListener('input', function () {
      var v = +el.value;
      if (isNaN(v)) return;
      s[el.dataset.in] = v;
      $$('[data-in="' + el.dataset.in + '"]').forEach(function (o) { if (o !== el) o.value = v; });
      render();
    });
  });
  $$('[data-years]').forEach(function (b) {
    b.addEventListener('click', function () {
      s.years = +b.dataset.years;
      $$('[data-in="years"]').forEach(function (o) { o.value = s.years; });
      render();
    });
  });
  render();
})();
