/* Kalkulator raty i zdolności kredytowej (HANDOFF rozdz. 6). Obliczenia po stronie przeglądarki. */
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
  var s = { tab: 'rata', price: 0, down: 20, years: 25, rate: 7, income: 12000, other: 0 };
  $$('[data-in]').forEach(function (el) { s[el.dataset.in] = +el.value; });
  var hash = location.hash === '#zdolnosc';
  if (hash) s.tab = 'zd';

  function annuity(L, i, n) { return i > 0 ? L * i / (1 - Math.pow(1 + i, -n)) : L / n; }

  function render() {
    var i = s.rate / 1200, n = s.years * 12;
    var L = Math.max(0, s.price * (1 - s.down / 100));
    var A = annuity(L, i, n), interest = A * n - L;
    $$('a[data-link]').forEach(function (a) {  // pozostałe kalkulatory dostają tę samą cenę
      a.href = a.pathname + '?cena=' + Math.round(s.price) + (a.dataset.hash || '');
    });
    out('down', s.down); out('downAmt', fmt(s.price * s.down / 100));
    out('yearsTxt', s.years + ' ' + lata(s.years)); out('years', s.years);
    out('rateTxt', s.rate.toFixed(1).replace('.', ',') + '%');
    out('inst', fmt(A)); out('loan', fmt(L)); out('interest', fmt(interest)); out('total', fmt(A * n));
    out('loanK', fmt(L / 1000));
    var share = A * n > 0 ? interest / (A * n) : 0;
    out('intPct', Math.round(share * 100) + '%');
    var donut = document.querySelector('[data-donut]');
    if (donut) {
      var deg = (share * 360).toFixed(1);
      donut.style.background = 'conic-gradient(#F0A35E 0deg ' + deg + 'deg, #8FB0FF ' + deg + 'deg 360deg)';
      donut.setAttribute('aria-label', 'Odsetki to ' + Math.round(share * 100) + '% kwoty do spłaty');
    }
    var bars = document.querySelector('[data-bars]');
    if (bars) {
      var bal = L, maxY = A * 12, html = '';
      for (var y = 0; y < s.years; y++) {
        var ip = 0, cp = 0;
        for (var m = 0; m < 12; m++) { var it = bal * i; ip += it; cp += A - it; bal -= A - it; }
        html += '<div><i class="c" style="height:' + (cp / maxY * 100).toFixed(1) + '%"></i><i class="o" style="height:' + (ip / maxY * 100).toFixed(1) + '%"></i></div>';
      }
      bars.innerHTML = html;
    }
    // zdolność (uproszczona): rata do 40% dochodu netto minus inne zobowiązania
    var maxInst = Math.max(0, 0.4 * s.income - s.other);
    var maxLoan = i > 0 ? maxInst * (1 - Math.pow(1 + i, -n)) / i : maxInst * n;
    out('maxInst', fmt(maxInst)); out('maxLoan', fmt(maxLoan));
    if (cityMedian) out('m2', fmt(maxLoan / 0.8 / cityMedian));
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
  /* przełącznik kalkulatorów: rata i zdolność przełączamy na miejscu, pozostałe to zwykłe linki */
  var tabs = $$('.tabs a[data-tab]');
  function setTab(name) {
    s.tab = name;
    tabs.forEach(function (t) {
      if (t.dataset.tab === name) t.setAttribute('aria-current', 'page'); else t.removeAttribute('aria-current');
    });
    $$('[data-only]').forEach(function (el) { el.hidden = el.dataset.only !== name; });
  }
  tabs.forEach(function (t) {
    t.addEventListener('click', function (e) {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;  // nowa karta – zostawiamy przeglądarce
      e.preventDefault();
      setTab(t.dataset.tab);
      history.replaceState(null, '', t.dataset.tab === 'zd' ? '#zdolnosc' : location.pathname + location.search);
    });
  });
  window.addEventListener('hashchange', function () { setTab(location.hash === '#zdolnosc' ? 'zd' : 'rata'); });
  setTab(s.tab);
  render();
})();
