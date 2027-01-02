/* Odczyt wklejonego ogłoszenia i pole miejsca z podpowiedziami – wspólne dla „Sprawdź cenę” (check.js)
   i porównywarki ofert (offers.js). Treść ogłoszenia zostaje w przeglądarce; do serwera idzie tylko nazwa miejsca. */
(function () {
  'use strict';
  var CITIES = [['krakow', /krak[oó]w/i], ['warszawa', /warszaw/i], ['wroclaw', /wroc[lł]aw/i], ['poznan', /pozna[nń]/i], ['gdansk', /gda[nń]sk/i]];
  function num(s) { return parseFloat(String(s).replace(/[\s\u00a0\u202f.]/g, '').replace(',', '.')); }
  function dec(s) { return parseFloat(String(s).replace(',', '.')); }  // metraż: kropka to przecinek, nie tysiące

  function price(low) {
    var m = low.match(/(\d+(?:[.,]\d+)?)\s*mln\s*(?:zł|pln)/);
    if (m) return Math.round(dec(m[1]) * 1e6);
    var N = '(\\d{1,3}(?:[\\s\\u00a0\\u202f.]\\d{3})+|\\d{5,8})(?:,\\d{2})?\\s*(?:zł|pln)(?!\\s*\\/)', re, all = [];
    m = low.match(new RegExp('cena[^\\d]{0,20}' + N));
    if (m && num(m[1]) >= 50000) return num(m[1]);
    re = new RegExp(N, 'g');
    while ((m = re.exec(low))) { var v = num(m[1]); if (v >= 50000 && v <= 30000000) all.push(v); }
    // pierwsza kwota od 100 tys. – dalej bywają ceny „podobnych ogłoszeń” z tej samej strony
    return all.filter(function (x) { return x >= 100000; })[0] || all[0] || 0;
  }
  function parse(t) {
    var out = {}, m, low = t.toLowerCase(), p = price(low), a;
    if (p) out.cena = p;
    m = low.match(/(?:powierzchnia|metraż)[^\d]{0,20}(\d{1,3}(?:[.,]\d{1,2})?)(?!\d)/);
    if (m && !(dec(m[1]) >= 10 && dec(m[1]) <= 300)) m = null;
    m = m || low.match(/(?:^|[^\/\d.,])(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:m²|m2|mkw|m\.\s?kw|metr(?:ów|y)?\s*kw)/);
    if (m) { a = dec(m[1]); if (a >= 10 && a <= 300) out.metraz = String(a).replace('.', ','); }
    if (/\bparter(?!ow)/.test(low)) out.pietro = '0';
    m = low.match(/piętro[:\s]*(\d{1,2})(?!\d)/) || low.match(/(?:^|[^\d])(\d{1,2})\s*(?:\.|-te)?\s*piętr(?!ow)/);
    if (m && +m[1] <= 40) out.pietro = m[1];
    m = low.match(/(?:liczba pokoi|pokoje)[:\s]*(\d)(?!\d)/) || low.match(/(?:^|[^\d])(\d)[\s-]*(?:pokoj|pokoi|pok\.)/);
    if (m && +m[1]) out.pokoje = m[1]; else if (/kawalerk/.test(low)) out.pokoje = '1';
    m = low.match(/czynsz[^\d\n]{0,40}\n?\s*(\d{1,2}[\s\u00a0.]?\d{3}|\d{2,4})(?:,\d{2})?\s*(?:zł|pln)/);
    if (m && num(m[1]) >= 50 && num(m[1]) <= 5000) out.czynsz = num(m[1]);
    if (/rynek[:\s]*pierwotny|bezpośrednio od dewelopera|stan deweloperski|lokal deweloperski/.test(low)) out.rynek = 'pierwotny';
    if (/rynek[:\s]*wtórny/.test(low)) out.rynek = 'wtorny';
    if (/generaln\w* remont|kapitaln\w* remont|do remontu/.test(low) && !/po (?:generaln\w*|kapitaln\w*) remon/.test(low)) out.stan = 'remont';
    else if (/do odświeżenia|do odswiezenia/.test(low)) out.stan = 'odswiezenie';
    else if (/wysoki\w* standard|apartament premium|luksus/.test(low)) out.stan = 'wysoki';
    else if (/po remoncie|po (?:generaln|kapitaln)\w* remoncie|wyremontowan/.test(low)) out.stan = 'po-remoncie';
    else if (/pod klucz/.test(low)) out.stan = 'pod-klucz';
    else if (/stan deweloperski|do wykończenia|do wykonczenia/.test(low)) out.stan = 'deweloperski';
    else if (/do zamieszkania|dobry stan/.test(low)) out.stan = 'dobry';
    if (/bez prowizji|0\s?% prowizji|bez pośrednik|bezpośrednio od właściciela|oferta prywatna|osoba prywatna/.test(low)) out.bezprow = true;
    m = t.match(/https?:\/\/[^\s<>"']+/); if (m) out.link = m[0];
    m = t.match(/(?:^|[\s(,])(?:ul\.|ulica|ulicy|al\.|aleja|os\.|osiedle|osiedlu)\s*([A-ZŁŚŻŹĆŃÓĘĄ][\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ-]*(?:[ \u00a0]+[A-ZŁŚŻŹĆŃÓĘĄ][\wąćęłńóśźżĄĆĘŁŃÓŚŹŻ-]*){0,2})/);
    if (m) out.miejsce = m[1];
    var first = 1e9;
    CITIES.forEach(function (c) { var i = t.search(c[1]); if (i >= 0 && i < first) { first = i; out.miasto = c[0]; } });
    return out;
  }
  // nazwy do sprawdzenia w wyszukiwarce miejsc: ulica, potem człony adresu stojące przed nazwą miasta
  function placeNames(t, ad) {
    var city = CITIES.filter(function (c) { return c[0] === ad.miasto; })[0], out = [];
    function add(x) { x = x.trim(); if (x.length >= 3 && x.length <= 30 && !/\d/.test(x) && out.indexOf(x) < 0) out.push(x); }
    if (ad.miejsce) {
      var w = ad.miejsce.split(/[ \u00a0]+/).filter(function (x) { return !CITIES.some(function (c) { return c[1].test(x); }); });
      if (w.length) { add(w.join(' ')); if (w.length > 1) add(w[w.length - 1]); }
    }
    if (city) {
      t.replace(/https?:\/\/\S+/g, ' ').split('\n').some(function (line) {
        var parts = line.split(/[,|•–.;:()]/), i = -1;
        parts.some(function (p, j) { if (city[1].test(p)) { i = j; return true; } return false; });
        if (i < 0) return false;
        parts.forEach(function (p, j) { if (j !== i && Math.abs(j - i) <= 3 && /^\s*[A-ZŁŚŻŹĆ]/.test(p)) add(p); });
        return out.length > 3;
      });
    }
    return out.slice(0, 6);
  }
  if (typeof module !== 'undefined' && module.exports) { module.exports = { parse: parse, placeNames: placeNames }; return; }

  function search(q, city) {
    return fetch('/sprawdz-cene/miejsca?q=' + encodeURIComponent(q) + (city ? '&miasto=' + city : ''), { headers: { 'Accept': 'application/json' } })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (d) { return d.results || []; });
  }
  function bare(s) { return s.toLowerCase().replace(/^(ul|al|os|pl)\.\s*/, ''); }
  // „Kleczkowskiej” → „kleczkowska”, „Średniej” → „średnia”
  function forms(q) { q = bare(q); return /ej$/.test(q) ? [q, q.replace(/i?ej$/, 'a'), q.replace(/ej$/, 'a')] : [q]; }
  // pierwsze pewne miejsce z ogłoszenia albo null. Bez nazwy miasta bierzemy tylko nazwę, która jest w jednym mieście
  function findPlace(t, ad) {
    return placeNames(t, ad).reduce(function (chain, q) {
      return chain.then(function (hit) {
        if (hit) return hit;
        return search(q, ad.miasto).then(function (rs) {
          // cała nazwa albo nazwisko patrona („Dietla” → „Józefa Dietla”) – podobnie brzmiących nie zgadujemy
          rs = rs.filter(function (r) { return r.type !== 'miasto'; });
          var f = forms(q), same = rs.filter(function (r) { return f.indexOf(bare(r.name)) >= 0; }), list = same.length ? same : rs.filter(function (r) { return f.indexOf(bare(r.name).split(' ').pop()) >= 0; });
          if (!list.length) return null;
          var city = list[0].path.split('/')[1];
          return ad.miasto || list.every(function (r) { return r.path.split('/')[1] === city; }) ? list[0] : null;
        });
      });
    }, Promise.resolve(null)).catch(function () { return null; });
  }

  function picker(input, path, list, onChoose) {
    var items = [], active = -1, timer, seq = 0;
    function close() { list.hidden = true; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); active = -1; }
    function choose(r) { seq++; clearTimeout(timer); input.value = r.name; path.value = r.path; close(); if (onChoose) onChoose(r); }
    function render() {
      list.innerHTML = '';
      items.forEach(function (r, i) {
        var li = document.createElement('li'), box = document.createElement('div'), nm = document.createElement('div'), meta = document.createElement('div');
        li.setAttribute('role', 'option'); li.id = list.id + '-o' + i; li.setAttribute('aria-selected', 'false');
        nm.className = 's-name'; nm.textContent = r.name;
        meta.className = 's-meta'; meta.textContent = r.type + (r.parent ? ' · ' + r.parent : '');
        box.appendChild(nm); box.appendChild(meta); li.appendChild(box);
        li.addEventListener('mousedown', function (e) { e.preventDefault(); choose(r); });
        list.appendChild(li);
      });
      list.hidden = !items.length;
      input.setAttribute('aria-expanded', items.length ? 'true' : 'false');
    }
    // komunikat zamiast pustej listy: szukamy, brak wyniku albo błąd połączenia
    function note(t) {
      items = []; active = -1; list.innerHTML = '';
      var li = document.createElement('li'); li.className = 's-head'; li.setAttribute('role', 'option'); li.setAttribute('aria-disabled', 'true'); li.textContent = t;
      list.appendChild(li); list.hidden = false; input.setAttribute('aria-expanded', 'true');
    }
    function setActive(i) {
      var lis = list.querySelectorAll('li');
      if (!items.length) return;
      active = (i + lis.length) % lis.length;
      Array.prototype.forEach.call(lis, function (li, j) { li.setAttribute('aria-selected', j === active ? 'true' : 'false'); });
      input.setAttribute('aria-activedescendant', lis[active].id);
    }
    input.addEventListener('input', function () {
      path.value = '';  // wpisany tekst bez wyboru
      clearTimeout(timer);
      var q = input.value.trim(), my = ++seq;
      if (q.length < 2) { items = []; close(); return; }
      timer = setTimeout(function () {
        var slow = setTimeout(function () { if (my === seq) note('Szukam…'); }, 400);
        function done(fn) { clearTimeout(slow); if (my === seq && document.activeElement === input) fn(); }
        search(q).then(function (r) { done(function () { items = r; active = -1; if (r.length) render(); else note('Nie mamy takiego miejsca. Wpisz ulicę, osiedle albo dzielnicę.'); }); },
          function () { done(function () { note('Nie udało się pobrać podpowiedzi. Spróbuj ponownie za chwilę.'); }); });
      }, 150);
    });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); setActive(active + 1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
      else if (e.key === 'Enter' && active >= 0 && items[active]) { e.preventDefault(); choose(items[active]); }
      else if (e.key === 'Escape') close();
    });
    input.addEventListener('blur', function () { setTimeout(close, 100); });
    return { choose: choose };
  }
  window.adTools = { parse: parse, findPlace: findPlace, picker: picker };
})();
