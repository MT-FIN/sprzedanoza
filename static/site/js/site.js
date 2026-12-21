/* SprzedanoZa.pl – interaktywne wyspy. Bez JS strona pokazuje wszystkie dane w stanie domyślnym. */
(function () {
  'use strict';
  var NBSP = ' ', MINUS = '−';
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function fmtInt(n) {
    n = Math.round(n);
    var s = String(Math.abs(n));
    if (s.length > 4) s = s.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP);
    return (n < 0 ? MINUS : '') + s;
  }
  function fmtPct(d) {
    var v = Math.round(d * 10) / 10;
    if (v === 0) return '0,0%';
    return (v > 0 ? '+' : MINUS) + Math.abs(v).toFixed(1).replace('.', ',') + '%';
  }
  function press(buttons, on) { buttons.forEach(function (b) { b.setAttribute('aria-pressed', b === on ? 'true' : 'false'); }); }

  /* menu mobilne */
  var menuBtn = $('[data-menu]'), mnav = $('#mnav');
  if (menuBtn && mnav) menuBtn.addEventListener('click', function () {
    var open = mnav.classList.toggle('open');
    menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
  });

  /* wyszukiwarka z podpowiedziami */
  $$('[data-search]').forEach(function (form) {
    var input = $('input', form), list = $('.sugg', form), timer, items = [], active = -1, seq = 0;
    function close() { list.hidden = true; input.setAttribute('aria-expanded', 'false'); active = -1; }
    function render(q) {
      list.innerHTML = '';
      items.forEach(function (r, i) {
        var li = document.createElement('li');
        li.setAttribute('role', 'option'); li.id = list.id + '-' + i;
        li.setAttribute('aria-selected', 'false');
        var name = document.createElement('div');
        var nm = document.createElement('div'); nm.className = 's-name';
        var low = r.name.toLowerCase(), k = low.indexOf(q.toLowerCase());
        if (k >= 0 && q) {
          nm.appendChild(document.createTextNode(r.name.slice(0, k)));
          var b = document.createElement('b'); b.textContent = r.name.slice(k, k + q.length); nm.appendChild(b);
          nm.appendChild(document.createTextNode(r.name.slice(k + q.length)));
        } else nm.textContent = r.name;
        var meta = document.createElement('div'); meta.className = 's-meta';
        meta.textContent = r.type + (r.parent ? ' · ' + r.parent : '');
        name.appendChild(nm); name.appendChild(meta);
        var val = document.createElement('div'); val.className = 's-val'; val.textContent = r.median + ' zł/m²';
        li.appendChild(name); li.appendChild(val);
        li.addEventListener('mousedown', function (e) { e.preventDefault(); location.href = r.url; });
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
    input.addEventListener('input', function () {
      clearTimeout(timer);
      var q = input.value.trim();
      if (q.length < 2) { items = []; close(); return; }
      timer = setTimeout(function () {
        var my = ++seq;
        fetch('/szukaj/podpowiedzi?q=' + encodeURIComponent(q), { headers: { 'Accept': 'application/json' } })
          .then(function (r) { return r.ok ? r.json() : { results: [] }; })
          .then(function (d) { if (my === seq) { items = d.results || []; active = -1; render(q); } })
          .catch(function () {});
      }, 150);
    });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); setActive(active + 1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
      else if (e.key === 'Enter' && active >= 0 && items[active]) { e.preventDefault(); location.href = items[active].url; }
      else if (e.key === 'Escape') close();
    });
    input.addEventListener('blur', function () { setTimeout(close, 100); });
  });
  document.addEventListener('keydown', function (e) {
    var t = e.target.tagName;
    if (e.key === '/' && t !== 'INPUT' && t !== 'TEXTAREA' && !e.metaKey && !e.ctrlKey) {
      var q = $('#hdr-q'); if (q) { e.preventDefault(); q.focus(); }
    }
  });

  /* przełącznik rynku (hero) */
  $$('[data-market-group]').forEach(function (group) {
    var buttons = $$('[data-market]', group), root = group.parentNode;
    buttons.forEach(function (b) {
      b.addEventListener('click', function () {
        press(buttons, b);
        $$('[data-market-panel]', root).forEach(function (p) { p.hidden = p.getAttribute('data-market-panel') !== b.dataset.market; });
      });
    });
  });

  /* wykres trendu: okres i wybór punktu */
  $$('[data-trend]').forEach(function (sec) {
    var pbtn = $$('[data-period]', sec);
    pbtn.forEach(function (b) {
      b.addEventListener('click', function () {
        press(pbtn, b);
        $$('[data-period-panel]', sec).forEach(function (p) { p.hidden = p.getAttribute('data-period-panel') !== b.dataset.period; });
      });
    });
    $$('[data-period-panel]', sec).forEach(function (panel) {
      var hits = $$('.hits button', panel);
      hits.forEach(function (h) {
        h.addEventListener('click', function () {
          var i = h.dataset.i;
          press(hits, h);
          $$('.tip, .vline', panel).forEach(function (el) { el.hidden = el.dataset.i !== i; });
          $$('.dot', panel).forEach(function (el) { el.classList.toggle('on', el.dataset.i === i); });
          $('[data-sel-value]', panel).textContent = h.dataset.v;
          $('[data-sel-label]', panel).textContent = h.dataset.l;
        });
      });
    });
  });

  /* wykres wielu linii (raport): linia pionowa i dymek z wartościami wszystkich miast dla kwartału */
  $$('[data-mchart]').forEach(function (sec) {
    var hits = $$('.hits button', sec);
    function show(i) {
      $$('.mtip, .vline', sec).forEach(function (el) { el.hidden = el.dataset.i !== i; });
    }
    hits.forEach(function (h) {
      ['mouseenter', 'focus', 'click'].forEach(function (ev) { h.addEventListener(ev, function () { show(h.dataset.i); }); });
      ['mouseleave', 'blur'].forEach(function (ev) { h.addEventListener(ev, function () { show(null); }); });
    });
  });

  /* kartogram (mapa i kafelki) + panel wybranego obszaru + podświetlenie wiersza tabeli */
  $$('[data-map]').forEach(function (sec) {
    var vbtn = $$('[data-view]', sec);
    vbtn.forEach(function (b) {
      b.addEventListener('click', function () {
        press(vbtn, b);
        $$('[data-view-panel]', sec).forEach(function (p) { p.hidden = p.getAttribute('data-view-panel') !== b.dataset.view; });
      });
    });
    var items = $$('.tile, .sh[role="button"]', sec), panel = $('[data-panel]', sec), hl = $('.amap .hl', sec);
    if (!panel) return;
    var ref = +panel.dataset.ref, lo = +panel.dataset.lo, hi = +panel.dataset.hi;
    function f(name) { return $('[data-f="' + name + '"]', panel); }
    function show(t) {
      items.forEach(function (el) { el.setAttribute('aria-pressed', el.dataset.id === t.dataset.id ? 'true' : 'false'); });
      if (hl) {
        var sh = $('.sh[data-id="' + t.dataset.id + '"]', sec);
        hl.setAttribute('d', sh ? sh.getAttribute('d') : '');
      }
      var med = +t.dataset.diff, d = (med / ref - 1) * 100;
      f('name').textContent = t.dataset.name; f('name2').textContent = t.dataset.name;
      f('median').textContent = t.dataset.median;
      f('n').textContent = t.dataset.n; f('nw').textContent = t.dataset.nw;
      f('diff').textContent = fmtPct(d) + ' vs ' + panel.dataset.refname;
      f('diff').classList.toggle('down', d < 0);
      f('bar').style.width = Math.max(0, Math.min(100, (med - lo) / (hi - lo) * 100)).toFixed(1) + '%';
      var link = f('link');
      if (t.dataset.url) { link.href = t.dataset.url; link.hidden = false; } else link.hidden = true;
      $$('tbody tr', sec).forEach(function (tr) { tr.classList.toggle('on', tr.dataset.id === t.dataset.id); });
    }
    items.forEach(function (t) {
      t.addEventListener('click', function () { show(t); });
      if (t.tagName.toLowerCase() === 'path') t.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); show(t); }
      });
    });
    var sel = items.filter(function (t) { return t.getAttribute('aria-pressed') === 'true'; })[0];
    if (sel) show(sel);
  });

  /* sortowanie tabeli rankingowej */
  $$('table[data-sortable]').forEach(function (table) {
    var tbody = $('tbody', table), state = { key: 'median', dir: -1 };
    var heads = $$('th[aria-sort]', table);
    $$('[data-sort]', table).forEach(function (btn) {
      btn.addEventListener('click', function () {
        var key = btn.dataset.sort;
        state.dir = state.key === key ? -state.dir : (key === 'name' ? 1 : -1);
        state.key = key;
        var rows = $$('tr', tbody);
        rows.sort(function (a, b) {
          if (key === 'name') return state.dir * a.dataset.name.localeCompare(b.dataset.name, 'pl');
          return state.dir * (+a.dataset[key] - +b.dataset[key]);
        });
        rows.forEach(function (r) { tbody.appendChild(r); });
        heads.forEach(function (th) {
          var b = $('[data-sort]', th), on = b.dataset.sort === key;
          th.setAttribute('aria-sort', on ? (state.dir === 1 ? 'ascending' : 'descending') : 'none');
          $('span', b).textContent = on ? (state.dir === 1 ? '↑' : '↓') : '↕';
        });
      });
    });
  });

  /* „Ile kosztuje X m²” */
  $$('[data-estimate]').forEach(function (sec) {
    var input = $('[data-m-input]', sec), med0 = +sec.dataset.median, q10 = +sec.dataset.q1, q30 = +sec.dataset.q3;
    var link = $('[data-rate-link]', sec), buckets = [];
    try { buckets = JSON.parse(sec.dataset.buckets || '[]'); } catch (e) { buckets = []; }
    input.addEventListener('input', function () {
      var m = +input.value, med = med0, q1 = q10, q3 = q30;
      /* mediana koszyka metrażu, do którego wpada wybrany metraż (jak estimate() w data.py) */
      var b = buckets.filter(function (x) { return m >= x.lo && (!x.hi || m < x.hi); })[0];
      if (b) { med = b.median; q1 = b.q1; q3 = b.q3; }
      var lbl = $('[data-bucket]', sec);
      if (lbl) lbl.textContent = b ? b.label : 'wszystkich metraży';
      $$('[data-m]', sec).forEach(function (el) { el.textContent = m; });
      $$('[data-est]', sec).forEach(function (el) { el.textContent = fmtInt(med * m / 1000); });
      $('[data-lo]', sec).textContent = fmtInt(q1 * m / 1000);
      $('[data-hi]', sec).textContent = fmtInt(q3 * m / 1000);
      if (link) link.href = '/kalkulatory/rata-kredytu/?cena=' + Math.round(med * m / 1000) * 1000;
    });
  });
})();
