/* Formalności przy zakupie: przełączniki rynek/kredyt, odhaczanie i terminy. Stan tylko w localStorage „sz-formalnosci”. */
(function () {
  'use strict';
  var DNI = ['niedziela', 'poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota'];
  function add(iso, n) { var p = iso.split('-'); return new Date(Date.UTC(+p[0], p[1] - 1, +p[2] + n)); }
  function fmt(d) { return ('0' + d.getUTCDate()).slice(-2) + '.' + ('0' + (d.getUTCMonth() + 1)).slice(-2) + '.' + d.getUTCFullYear() + ' (' + DNI[d.getUTCDay()] + ')'; }
  // [opis, data] – podstawy prawne w pages/formalities.py
  function terms(kind, iso) {
    if (kind === 'wniosek') return [['Decyzja banku', fmt(add(iso, 21))], ['Wiąże bank co najmniej do', fmt(add(iso, 35))]];
    if (kind === 'odbior') return [['Odpowiedź w sprawie wad do', fmt(add(iso, 14))], ['Usunięcie uznanych wad do', fmt(add(iso, 30))]];
    return [['Informacja IN-1 w gminie do', fmt(add(iso, 14))]];
  }
  if (typeof module !== 'undefined' && module.exports) { module.exports = { terms: terms }; return; }

  var root = document.querySelector('[data-fm]');
  if (!root) return;
  function $(s) { return root.querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || root).querySelectorAll(s)); }
  function read(k) { try { var v = JSON.parse(localStorage.getItem(k) || 'null'); return v && typeof v === 'object' ? v : null; } catch (e) { return null; } }
  var KEY = 'sz-formalnosci', ISO = /^20\d\d-\d\d-\d\d$/, s = { market: 'w', loan: 1, done: {}, dates: {} }, old = read(KEY), plan = read('sz-plan'), hints = {};
  if (old) {
    if (old.market === 'p') s.market = 'p';
    if (old.loan === 0) s.loan = 0;
    (Array.isArray(old.done) ? old.done : []).forEach(function (k) { s.done[k] = 1; });
    Object.keys(old.dates || {}).forEach(function (k) { if (ISO.test(old.dates[k])) s.dates[k] = old.dates[k]; });
  } else if (plan) {  // pierwszy raz: przejmujemy wybór z planu zakupu
    if (plan.market === 'pierwotny') s.market = 'p';
    if (plan.income === 0) s.loan = 0;
  }
  function save() { try { localStorage.setItem(KEY, JSON.stringify({ market: s.market, loan: s.loan, done: Object.keys(s.done), dates: s.dates })); } catch (e) { /* lista działa bez zapisu */ } }
  function render() {
    $$('[data-market]').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.market === s.market ? 'true' : 'false'); });
    $$('[data-loan]').forEach(function (b) { b.setAttribute('aria-pressed', +b.dataset.loan === s.loan ? 'true' : 'false'); });
    $$('[data-m], [data-loan-only]').forEach(function (e) { e.hidden = (!!e.dataset.m && e.dataset.m !== s.market) || (e.hasAttribute('data-loan-only') && !s.loan); });
    var all = 0, ok = 0;
    $$('[data-stage]').forEach(function (st) {
      if (st.hidden) return;
      var n = 0, d = 0;
      $$('li', st).forEach(function (li) { var c = li.querySelector('input'); c.checked = !!s.done[c.dataset.k]; if (!li.hidden) { n++; d += c.checked; } });
      st.querySelector('[data-n]').textContent = d + ' z ' + n; st.classList.toggle('ok', d === n); all += n; ok += d;
    });
    $('[data-done]').textContent = ok; $('[data-of]').textContent = 'z ' + all + ' punktów'; $('[data-bar]').style.width = (ok / all * 100) + '%';
    $$('[data-date]').forEach(function (e) {
      var k = e.dataset.date, o = $('[data-out="' + k + '"]');
      if (!(k in hints)) hints[k] = o.textContent;
      if (document.activeElement !== e) e.value = s.dates[k] || '';
      o.textContent = ''; e.parentNode.classList.toggle('on', !!s.dates[k]);  // puste terminy pomijamy w druku
      if (!s.dates[k]) { o.textContent = hints[k]; return; }
      terms(k, s.dates[k]).forEach(function (t) { var r = document.createElement('span'), b = document.createElement('b'); r.textContent = t[0]; b.textContent = t[1]; r.appendChild(b); o.appendChild(r); });
    });
  }
  root.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    if (b.dataset.market) s.market = b.dataset.market;
    else if (b.dataset.loan) s.loan = +b.dataset.loan;
    else if (b.hasAttribute('data-print')) { window.print(); return; }
    else if (b.hasAttribute('data-clear')) { s.done = {}; s.dates = {}; }
    else return;
    save(); render();
  });
  root.addEventListener('change', function (e) {
    var t = e.target;
    if (t.dataset.k) { if (t.checked) s.done[t.dataset.k] = 1; else delete s.done[t.dataset.k]; }
    else if (t.dataset.date) { if (ISO.test(t.value)) s.dates[t.dataset.date] = t.value; else delete s.dates[t.dataset.date]; }
    else return;
    save(); render();
  });
  $('[data-set-box]').hidden = false; $('[data-side]').hidden = false;
  render();
})();
