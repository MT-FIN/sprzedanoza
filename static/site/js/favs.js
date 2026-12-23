/* SprzedanoZa.pl – „Moje okolice”. Lista tylko w localStorage: [{p: ścieżka, name, m: mediana, u: dane do,
   pm/pu: poprzednia mediana i data, nw: nowe dane jeszcze nieobejrzane}]. Serwer dostaje same ścieżki i oddaje aktualne agregaty. */
(function () {
  'use strict';
  var KEY = 'sz-okolice', MAX = 12, NBSP = '\u00a0', MINUS = '\u2212';
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function fmtInt(n) { var s = String(Math.round(n)); return s.length > 4 ? s.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP) : s; }
  function fmtPct(d) { var v = +d.toFixed(1); return (v > 0 ? '+' : v < 0 ? MINUS : '') + Math.abs(v).toFixed(1).replace('.', ',') + '%'; }
  function fmtDate(iso) { return iso.split('-').reverse().join('.'); }
  function plural(n, one, few, many) {
    var d = n % 10, h = n % 100;
    return n === 1 ? one : d > 1 && d < 5 && (h < 12 || h > 14) ? few : many;
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function load() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || '[]');
      return Array.isArray(v) ? v.filter(function (x) { return x && /^\/[a-z0-9\/-]+\/$/.test(x.p); }).slice(0, MAX) : [];
    } catch (e) { return []; }
  }
  function save(list) { try { localStorage.setItem(KEY, JSON.stringify(list)); return true; } catch (e) { return false; } }
  try { localStorage.setItem(KEY + '-t', '1'); localStorage.removeItem(KEY + '-t'); } catch (e) { return; } // zablokowana pamięć: bez gwiazdek
  function find(list, p) { return list.filter(function (x) { return x.p === p; })[0]; }

  function count() {
    var n = load().length;
    $$('[data-fav-count]').forEach(function (c) { c.textContent = n; c.hidden = !n; });
  }
  /* 'ok' | 'max' | 'blad'; at – miejsce na liście przy cofnięciu usunięcia */
  function add(item, at) {
    var list = load();
    if (find(list, item.p)) return 'ok';
    if (list.length >= MAX) return 'max';
    list.splice(at == null ? list.length : at, 0, item);
    if (!save(list)) return 'blad';
    count();
    return 'ok';
  }
  function remove(p) { save(load().filter(function (x) { return x.p !== p; })); count(); }
  var FULL = 'Lista mieści ' + MAX + ' miejsc. Usuń jedno, żeby dodać kolejne.';

  /* gwiazdka na stronie miejsca */
  var stars = $$('[data-fav]');
  function paintStars() {
    var list = load();
    stars.forEach(function (b) {
      var on = !!find(list, b.dataset.fav);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      $('span', b).textContent = on ? 'Zapisane w Moich okolicach' : 'Zapisz w Moich okolicach';
      b.hidden = false;
    });
  }
  stars.forEach(function (b) {
    b.addEventListener('click', function () {
      if (b.getAttribute('aria-pressed') === 'true') remove(b.dataset.fav);
      else {
        var r = add({ p: b.dataset.fav, name: b.dataset.name, m: +b.dataset.median, u: b.dataset.until });
        if (r !== 'ok') { $('span', b).textContent = r === 'max' ? FULL : 'Przeglądarka nie pozwala zapisać listy.'; return; }
      }
      paintStars();
    });
  });

  /* karty: od razu z zapisanych danych, potem z aktualnymi z serwera */
  var box = $('[data-favs]'), holder = $('[data-fav-list]');
  var empty = $('[data-favs-empty]'), note = $('[data-fav-note]'), cmp = $('[data-fav-compare]'), full = $('[data-fav-page]');
  var limit = holder && +holder.dataset.max || MAX, isPage = !!empty, info = {}, state = 'wait', gone = {};

  function card(x) {
    var d = info[x.p], c = el('article', 'city-card fav-card'), off = gone[x.p];
    var h = el('div', 'fav-top'), a = el('a', 't', d ? d.name : x.name || x.p);
    a.href = x.p; h.appendChild(a);
    if (isPage) {
      var b = el('button', 'fav-x', off ? 'Cofnij' : 'Usuń');
      b.type = 'button';
      b.setAttribute('aria-label', (off ? 'Cofnij usunięcie: ' : 'Usuń z listy: ') + a.textContent);
      b.addEventListener('click', function () {
        if (off) { if (add(off.item, off.at) === 'max') { say(FULL); return; } delete gone[x.p]; }
        else { gone[x.p] = { item: find(load(), x.p) || x, at: order.indexOf(x.p) }; remove(x.p); }
        draw();
        var again = $$('.fav-x', holder)[order.indexOf(x.p)];
        if (again) again.focus();
      });
      h.appendChild(b);
    }
    c.appendChild(h);
    if (off) { c.classList.add('gone'); c.appendChild(el('span', 'm', 'Usunięto z listy.')); return c; }
    if (d) c.appendChild(el('span', 'm', d.sub));
    if (state === 'ok' && !d) {
      c.appendChild(el('span', 'm', 'To miejsce ma teraz za mało transakcji, żeby pokazać cenę.'));
      return c;
    }
    if (x.m) {
      var v = el('span', 'v', fmtInt(x.m) + ' '); v.appendChild(el('small', '', 'zł/m²')); c.appendChild(v);
    }
    if (x.pm && x.pu) {
      var pct = (x.m / x.pm - 1) * 100, r = +pct.toFixed(1), l = el('span', 'm fav-ch');
      if (x.nw) l.appendChild(el('b', 'fav-new', 'Nowe dane'));
      if (r === 0) l.appendChild(document.createTextNode('Mediana bez zmian'));
      else l.appendChild(el('span', r > 0 ? 'up' : 'down', fmtPct(pct)));
      l.appendChild(document.createTextNode(r === 0 ? ' od danych do ' + fmtDate(x.pu)
        : ' od danych do ' + fmtDate(x.pu) + ' (było ' + fmtInt(x.pm) + ' zł/m²)'));
      c.appendChild(l);
    }
    if (d) {
      if (d.yoy != null) {
        var y = el('span', 'm', 'Rok do roku: ');
        y.appendChild(el('span', d.yoy > 0 ? 'up' : d.yoy < 0 ? 'down' : '', fmtPct(d.yoy)));
        y.appendChild(document.createTextNode(' (rynek wtórny)')); c.appendChild(y);
      }
      if (d.news) c.appendChild(el('span', 'm', 'Ostatnio w rejestrze: +' + fmtInt(d.news.n) + ' ' + plural(d.news.n, 'akt', 'akty', 'aktów') +
        ' w ' + d.news.weeks + (d.news.weeks === 4 ? ' tygodnie' : ' tygodni') + ' do ' + fmtDate(d.news.end)));
      c.appendChild(el('span', 'm', fmtInt(d.n) + ' ' + plural(d.n, 'transakcja', 'transakcje', 'transakcji') + ' w ' + d.window + ' mies. · dane do ' + fmtDate(d.until)));
    } else if (x.u) c.appendChild(el('span', 'm', 'Dane do ' + fmtDate(x.u) + (state === 'err' ? ' · nie udało się sprawdzić nowszych' : '')));
    return c;
  }

  var order = [];
  function draw() {
    if (!holder) return;
    var list = load();
    order = order.filter(function (p) { return find(list, p) || gone[p]; });
    list.forEach(function (x) { if (order.indexOf(x.p) < 0) order.push(x.p); });
    holder.textContent = '';
    order.slice(0, limit).forEach(function (p) { holder.appendChild(card(find(list, p) || gone[p].item)); });
    box.hidden = !order.length;
    if (empty) empty.hidden = !!order.length;
    if (full) full.textContent = list.length > limit ? 'Zobacz wszystkie (' + list.length + ')' : 'Otwórz moją listę';
    if (cmp) {
      var ks = list.filter(function (x) { return info[x.p] && x.p.indexOf('/ulica/') < 0; }).slice(0, 4);
      cmp.hidden = ks.length < 2;
      cmp.textContent = ks.length === list.length ? 'Porównaj te okolice' : 'Porównaj: ' + ks.map(function (x) { return info[x.p].name; }).join(', ');
      cmp.href = '/porownaj/?' + ks.map(function (x) { return 'o=' + encodeURIComponent(x.p.replace(/^\/|\/$/g, '')); }).join('&');
    }
  }
  function say(t) { if (note) { note.textContent = t; note.hidden = !t; } }

  var seq = 0;
  function refresh() {
    var list = load(), my = ++seq;
    if (!holder || !list.length) return;
    fetch('/moje-okolice/dane?' + list.map(function (x) { return 'p=' + encodeURIComponent(x.p); }).join('&'), { headers: { 'Accept': 'application/json' } })
      .then(function (r) { if (!r.ok) throw r.status; return r.json(); })
      .then(function (res) {
        if (my !== seq) return;
        info = {};
        res.places.forEach(function (d) { info[d.path] = d; });
        var now = load(); // lista mogła się zmienić w innej karcie
        now.forEach(function (x) {
          var d = info[x.p];
          if (!d) return;
          x.name = d.name;
          if (x.u && x.m && (d.until > x.u || d.until === x.u && d.median !== x.m)) { x.pm = x.m; x.pu = x.u; x.nw = 1; }
          x.m = d.median; x.u = d.until;
        });
        save(now); state = 'ok'; draw();
        if (isPage) { now.forEach(function (x) { delete x.nw; }); save(now); } // obejrzane – przy następnej wizycie bez znacznika
      })
      .catch(function () { if (my === seq) { state = 'err'; draw(); } });
  }
  function pick(p, name) {
    if (find(load(), p)) { say(name + ' już jest na liście.'); return; }
    var r = add({ p: p, name: name });
    say(r === 'max' ? FULL : r === 'ok' ? 'Dodano: ' + name + '.' : 'Przeglądarka nie pozwala zapisać listy.');
    if (r !== 'ok') return;
    delete gone[p]; draw(); refresh();
  }
  var form = $('[data-fav-add]');
  if (form) form.addEventListener('sz:pick', function (e) {
    if (e.detail) pick(e.detail.url, e.detail.name); else say('Wybierz miejsce z listy podpowiedzi.');
  });
  $$('[data-fav-quick]').forEach(function (b) { b.addEventListener('click', function () { pick(b.dataset.favQuick, b.dataset.name); }); });
  window.addEventListener('storage', function (e) { if (e.key === KEY) { count(); paintStars(); draw(); } });
  window.addEventListener('pageshow', function (e) { if (e.persisted) { count(); paintStars(); draw(); refresh(); } });

  count(); paintStars(); draw(); refresh();
})();
