/* SprzedanoZa.pl – „Sprawdź cenę mieszkania”. Bez JS formularz działa (miejsce dopasowuje serwer).
   Treść wklejonego ogłoszenia jest analizowana tylko tutaj, w przeglądarce – nigdy nie trafia na serwer. */
(function () {
  'use strict';
  var root = document.querySelector('[data-check]');
  if (!root) return;
  function $(sel, r) { return (r || root).querySelector(sel); }
  function $$(sel, r) { return Array.prototype.slice.call((r || root).querySelectorAll(sel)); }

  /* --- rynek → lista stanów --- */
  function syncCond() {
    var m = ($('[data-market-radio]:checked') || {}).value || 'wtorny';
    $$('[data-cond]').forEach(function (g) {
      var on = g.getAttribute('data-cond') === m;
      g.hidden = !on;
      $$('input', g).forEach(function (i) { i.disabled = !on; });
      if (on && !$('input:checked', g)) { var d = $('input[value="dobry"], input[value="deweloperski"]', g); if (d) d.checked = true; }
    });
  }
  $$('[data-market-radio]').forEach(function (r) { r.addEventListener('change', syncCond); });

  /* --- „Dodaj do porównania ofert”: zapis w przeglądarce, porównuje offers.js --- */
  var add = $('[data-offer]');
  if (add) add.addEventListener('click', function (e) {
    try {
      var o = JSON.parse(add.getAttribute('data-offer')), s = JSON.parse(localStorage.getItem('sz-oferty') || 'null') || {}, l = Array.isArray(s.list) ? s.list : [];
      if (l.some(function (x) { return x.path === o.path && x.price === o.price && x.m2 === o.m2; })) return;
      if (l.length >= 4) { e.preventDefault(); $('.d', add).textContent = 'Masz już 4 oferty. Usuń jedną w porównywarce, żeby dodać kolejną.'; add.removeAttribute('data-offer'); add = null; return; }
      l.push(o); s.list = l; localStorage.setItem('sz-oferty', JSON.stringify(s));
    } catch (err) { /* bez zapisu – porównywarka otworzy się pusta */ }
  });

  /* --- miejsce z podpowiedziami i odczyt ogłoszenia: ad-tools.js --- */
  var A = window.adTools, input = $('[data-place]'), path = $('[data-place-path]');
  if (!A || !input) return;
  var place = A.picker(input, path, $('#miejsce-sugg'));

  var paste = $('[data-paste]');
  if (paste) {
    paste.hidden = false;
    $('[data-paste-go]').addEventListener('click', function () {
      var text = $('textarea', paste).value || '', ad = A.parse(text), found = [], msg = $('[data-paste-msg]');
      var NAMES = { cena: 'cena', metraz: 'metraż', pietro: 'piętro', rynek: 'rynek', stan: 'stan', miejsce: 'miejsce' };
      ['cena', 'metraz', 'pietro'].forEach(function (k) {
        if (ad[k] !== undefined) { $('#' + k).value = ad[k]; found.push(NAMES[k]); }
      });
      if (ad.rynek) { var r = $('[data-market-radio][value="' + ad.rynek + '"]'); if (r) { r.checked = true; found.push(NAMES.rynek); } }
      syncCond();
      if (ad.stan) { var s = $('input[name="stan"][value="' + ad.stan + '"]:not(:disabled)'); if (s) { s.checked = true; found.push(NAMES.stan); } }
      function say() {
        msg.textContent = found.length ? 'Uzupełniono: ' + found.join(', ') + '. Sprawdź pola przed wysłaniem.'
          : 'Nie znaleźliśmy danych w tym tekście – uzupełnij pola ręcznie.';
      }
      say();
      A.findPlace(text, ad).then(function (r) { if (r) { place.choose(r); found.push(NAMES.miejsce); say(); } });
    });
  }
})();
