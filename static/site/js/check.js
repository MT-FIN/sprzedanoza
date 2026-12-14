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

  /* --- miejsce z podpowiedziami --- */
  var input = $('[data-place]'), path = $('[data-place-path]'), list = $('#miejsce-sugg'), items = [], active = -1, timer, seq = 0;
  var TYPES = { miasto: 'miasto', dzielnica: 'dzielnica', osiedle: 'osiedle', ulica: 'ulica' };
  function close() { list.hidden = true; input.setAttribute('aria-expanded', 'false'); active = -1; }
  function choose(r) { input.value = r.name; path.value = r.path; close(); }
  function render() {
    list.innerHTML = '';
    items.forEach(function (r, i) {
      var li = document.createElement('li');
      li.setAttribute('role', 'option'); li.id = 'miejsce-o' + i; li.setAttribute('aria-selected', 'false');
      var box = document.createElement('div'), nm = document.createElement('div'), meta = document.createElement('div');
      nm.className = 's-name'; nm.textContent = r.name;
      meta.className = 's-meta'; meta.textContent = (TYPES[r.type] || r.type) + (r.parent ? ' · ' + r.parent : '');
      box.appendChild(nm); box.appendChild(meta); li.appendChild(box);
      li.addEventListener('mousedown', function (e) { e.preventDefault(); choose(r); });
      list.appendChild(li);
    });
    list.hidden = !items.length;
    input.setAttribute('aria-expanded', items.length ? 'true' : 'false');
  }
  function setActive(i) {
    var lis = $$('li', list);
    if (!lis.length) return;
    active = (i + lis.length) % lis.length;
    lis.forEach(function (li, j) { li.setAttribute('aria-selected', j === active ? 'true' : 'false'); });
    input.setAttribute('aria-activedescendant', lis[active].id);
  }
  function lookup(q, pickFirst) {
    var my = ++seq;
    fetch('/sprawdz-cene/miejsca?q=' + encodeURIComponent(q), { headers: { 'Accept': 'application/json' } })
      .then(function (r) { return r.ok ? r.json() : { results: [] }; })
      .then(function (d) {
        if (my !== seq) return;
        items = d.results || []; active = -1;
        if (pickFirst && items.length) choose(items[0]); else render();
      })
      .catch(function () {});
  }
  if (input) {
    input.addEventListener('input', function () {
      path.value = '';  // wpisany tekst bez wyboru – serwer dopasuje sam
      clearTimeout(timer);
      var q = input.value.trim();
      if (q.length < 2) { items = []; close(); return; }
      timer = setTimeout(function () { lookup(q, false); }, 150);
    });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); setActive(active + 1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
      else if (e.key === 'Enter' && active >= 0 && items[active]) { e.preventDefault(); choose(items[active]); }
      else if (e.key === 'Escape') close();
    });
    input.addEventListener('blur', function () { setTimeout(close, 100); });
  }

  /* --- wklejone ogłoszenie --- */
  function num(s) { return parseFloat(String(s).replace(/[\s .]/g, '').replace(',', '.')); }
  function parseAd(t) {
    var out = {}, m, low = t.toLowerCase();
    // cena: „cena: 890 000 zł”, „890.000 PLN”, „1,2 mln zł”
    m = low.match(/(\d+(?:[.,]\d+)?)\s*mln\s*(?:zł|pln)/);
    if (m) out.cena = Math.round(num(m[1].replace('.', ',')) * 1e6);
    if (!out.cena) {
      var best = 0, re = /(\d{1,3}(?:[\s .]\d{3})+|\d{5,8})(?:[.,]\d{2})?\s*(?:zł|pln)(?!\s*\/)/g;
      while ((m = re.exec(low))) { var v = num(m[1]); if (v >= 50000 && v > best) best = v; }
      if (best) out.cena = best;
    }
    // metraż: „52 m²”, „52,5 m2”, „52 mkw”, ale nie „zł/m²”
    m = low.match(/(?:powierzchnia|metraż)[^\d]{0,20}(\d{1,3}(?:[.,]\d{1,2})?)/) ||
        low.match(/(?:^|[^\/\d])(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:m²|m2|mkw|m\.kw|metr)/);
    if (m) { var a = num(m[1]); if (a >= 10 && a <= 300) out.metraz = String(a).replace('.', ','); }
    // piętro: „piętro: 3”, „3 piętro”, „parter”, „3/5”
    if (/\bparter/.test(low)) out.pietro = '0';
    m = low.match(/piętro[:\s]*(\d{1,2})/) || low.match(/(\d{1,2})\s*(?:\.|-te)?\s*piętr/);
    if (m) out.pietro = m[1];
    // rynek
    if (/rynek[:\s]*pierwotny|bezpośrednio od dewelopera|stan deweloperski|lokal deweloperski/.test(low)) out.rynek = 'pierwotny';
    else if (/rynek[:\s]*wtórny/.test(low)) out.rynek = 'wtorny';
    // stan
    if (/generaln\w* remont|kapitaln\w* remont|do remontu/.test(low)) out.stan = 'remont';
    else if (/do odświeżenia|do odswiezenia/.test(low)) out.stan = 'odswiezenie';
    else if (/wysoki\w* standard|apartament premium|luksus/.test(low)) out.stan = 'wysoki';
    else if (/po remoncie|po generalnym remoncie|wyremontowan/.test(low)) out.stan = 'po-remoncie';
    else if (/pod klucz/.test(low)) out.stan = 'pod-klucz';
    else if (/stan deweloperski|do wykończenia|do wykonczenia/.test(low)) out.stan = 'deweloperski';
    else if (/do zamieszkania|dobry stan|bardzo dobry stan/.test(low)) out.stan = 'dobry';
    // ulica: „ul. Dietla”, „ulica Józefa Dietla”
    m = t.match(/\b(?:ul\.|ulica|al\.|aleja|os\.|osiedle)\s+([A-ZŁŚŻŹĆŃÓĘĄ][\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ-]*(?:\s+[A-ZŁŚŻŹĆŃÓĘĄ][\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ-]*){0,2})/);
    if (m) out.miejsce = m[1];
    return out;
  }
  var paste = $('[data-paste]');
  if (paste) {
    paste.hidden = false;
    $('[data-paste-go]').addEventListener('click', function () {
      var ad = parseAd($('textarea', paste).value || ''), found = [];
      var NAMES = { cena: 'cena', metraz: 'metraż', pietro: 'piętro', rynek: 'rynek', stan: 'stan', miejsce: 'miejsce' };
      ['cena', 'metraz', 'pietro'].forEach(function (k) {
        if (ad[k] !== undefined) { $('#' + k).value = ad[k]; found.push(NAMES[k]); }
      });
      if (ad.rynek) { var r = $('[data-market-radio][value="' + ad.rynek + '"]'); if (r) { r.checked = true; found.push(NAMES.rynek); } }
      syncCond();
      if (ad.stan) { var s = $('input[name="stan"][value="' + ad.stan + '"]:not(:disabled)'); if (s) { s.checked = true; found.push(NAMES.stan); } }
      if (ad.miejsce) { input.value = ad.miejsce; path.value = ''; lookup(ad.miejsce, true); found.push(NAMES.miejsce); }
      $('[data-paste-msg]').textContent = found.length
        ? 'Uzupełniono: ' + found.join(', ') + '. Sprawdź pola przed wysłaniem.'
        : 'Nie znaleźliśmy danych w tym tekście – uzupełnij pola ręcznie.';
    });
  }
})();
