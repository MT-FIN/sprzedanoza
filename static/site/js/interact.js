/* SprzedanoZa.pl – interaktywne tabele i wykres porównawczy.
   Sortowanie: table[data-sortable], przyciski [data-sort=klucz], wartości w data-<klucz> wiersza (puste = brak danych, zawsze na końcu).
   Filtry: [data-tools=id tabeli] (inc/table_tools.html). Wybór miast: [data-city-pick] steruje całą stroną.
   Bez JS tabele i wykres pokazują wszystkie dane, a kontrolki są ukryte. */
(function () {
  'use strict';
  var NBSP = '\u00a0', MINUS = '\u2212';
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function fmtInt(n) {
    var s = String(Math.abs(Math.round(n)));
    if (s.length > 4) s = s.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP);
    return (Math.round(n) < 0 ? MINUS : '') + s;
  }
  function fmtPct(d, digits) {
    var v = +d.toFixed(digits);
    return (v > 0 ? '+' : v < 0 ? MINUS : '') + Math.abs(v).toFixed(digits).replace('.', ',') + '%';
  }
  /* „lodz” znajduje „Łódź” */
  function fold(s) { return s.toLowerCase().replace(/ł/g, 'l').normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }

  /* --- sortowanie --- */
  var sorts = {}, filters = {};
  function sortTable(table, key, dir) {
    var tbody = $('tbody', table), rows = $$('tr', tbody);
    rows.sort(function (a, b) {
      var x = a.dataset[key], y = b.dataset[key];
      if (!x || !y) return (x ? 0 : 1) - (y ? 0 : 1);
      return dir * (key === 'name' ? x.localeCompare(y, 'pl') : x - y);
    });
    rows.forEach(function (r) { tbody.appendChild(r); });
    $$('th[aria-sort]', table).forEach(function (th) {
      var b = $('[data-sort]', th), on = b.dataset.sort === key;
      th.setAttribute('aria-sort', on ? (dir === 1 ? 'ascending' : 'descending') : 'none');
      $('span', b).textContent = on ? (dir === 1 ? '↑' : '↓') : '↕';
    });
    table.dispatchEvent(new CustomEvent('sz:sorted'));
  }
  document.addEventListener('click', function (e) {
    var btn = e.target.closest && e.target.closest('table[data-sortable] [data-sort]');
    if (!btn) return;
    var table = btn.closest('table'), key = btn.dataset.sort, now = btn.closest('th').getAttribute('aria-sort');
    var dir = now === 'ascending' ? -1 : now === 'descending' ? 1 : (btn.dataset.dir ? +btn.dataset.dir : key === 'name' ? 1 : -1);
    sortTable(table, key, dir);
    if (table.id) sorts[table.id] = { key: key, dir: dir };
  });

  /* --- filtry tabeli --- */
  function matches(tr, field) {
    var v = field.value;
    if (!v) return true;
    if (field.hasAttribute('data-q')) return fold(tr.dataset.name + ' ' + (tr.dataset.parent || '')).indexOf(fold(v.trim())) >= 0;
    var x = tr.dataset[field.dataset.key], op = v.split(':');
    if (op[0] === 'gt') return !!x && +x > +op[1];
    if (op[0] === 'lt') return !!x && +x < +op[1];
    return x === v;
  }
  function initTools(box) {
    var table = document.getElementById(box.dataset.tools);
    if (!table) return;
    var fields = $$('input, select', box), rows = $$('tbody tr', table), reset = $('[data-reset]', box);
    var empty = document.createElement('p');
    empty.className = 'tt-empty'; empty.hidden = true;
    empty.textContent = 'Nic nie pasuje do tych filtrów.';
    table.parentNode.appendChild(empty);
    var parents = $('[data-key="parent"]', box);
    if (parents) {
      var seen = {};
      rows.forEach(function (r) { if (r.dataset.parent) seen[r.dataset.parent] = 1; });
      var names = Object.keys(seen).sort(function (a, b) { return a.localeCompare(b, 'pl'); });
      if (names.length > 1) names.forEach(function (n) { parents.appendChild(new Option(n, n)); });
      else parents.closest('label').hidden = true;
    }
    function apply() {
      var shown = 0, on = fields.some(function (f) { return f.value; });
      rows.forEach(function (r) {
        r.hidden = !fields.every(function (f) { return matches(r, f); });
        if (!r.hidden) shown++;
      });
      $('[data-count]', box).textContent = on ? 'Widoczne: ' + shown + ' z ' + rows.length : 'Razem: ' + rows.length;
      reset.hidden = !on;
      empty.hidden = shown > 0;
      table.dispatchEvent(new CustomEvent('sz:filtered', { detail: { active: on } }));
      filters[table.id] = { scope: box.dataset.scope || '', values: fields.map(function (f) { return f.value; }) };
    }
    /* po odświeżeniu wyniku („Gdzie mnie stać?”) filtry zostają, chyba że zmieniło się miasto lub poziom */
    var old = filters[table.id];
    if (old && old.scope === (box.dataset.scope || '')) fields.forEach(function (f, i) { f.value = old.values[i] || ''; });
    fields.forEach(function (f) { f.addEventListener('input', apply); });
    reset.addEventListener('click', function () {
      fields.forEach(function (f) { f.value = ''; });
      apply(); fields[0].focus();
    });
    box.hidden = false;
    apply();
  }
  function init(root) {
    $$('[data-tools]', root).forEach(initTools);
    $$('table[data-sortable][id]', root).forEach(function (t) {
      var s = sorts[t.id];
      if (s) sortTable(t, s.key, s.dir);
    });
  }
  init(document);

  /* --- długa tabela [data-short="dzielnice,dzielnic"]: pierwsze i ostatnie wiersze, środek na żądanie --- */
  var EDGE = 5, LONG = 13;
  $$('table[data-short]').forEach(function (table) {
    var tbody = $('tbody', table), count = $$('tr', tbody).length, open = false, filtered = false;
    if (count < LONG) return;
    var words = table.dataset.short.split(','), d = count % 10, few = d > 1 && d < 5 && (count % 100 < 12 || count % 100 > 14);
    var row = document.createElement('tr'), td = document.createElement('td'), btn = document.createElement('button');
    row.className = 'short-row'; td.colSpan = $$('thead th', table).length; btn.type = 'button';
    td.appendChild(btn); row.appendChild(td);
    function lay() {
      var rows = $$('tr', tbody).filter(function (r) { return r !== row; });
      rows.forEach(function (r, i) { r.classList.toggle('cut', !open && !filtered && i >= EDGE && i < rows.length - EDGE); });
      row.hidden = filtered;
      btn.textContent = open ? 'Zwiń listę' : 'Pokaż wszystkie ' + count + ' ' + words[few ? 0 : 1];
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      tbody.insertBefore(row, open ? null : rows[EDGE]);
    }
    btn.addEventListener('click', function () {
      open = !open; lay();
      btn.focus({ preventScroll: true });
      if (!open) row.scrollIntoView({ block: 'center' });
    });
    table.addEventListener('sz:sorted', lay);
    table.addEventListener('sz:filtered', function (e) { filtered = e.detail.active; lay(); });
    lay();
  });
  document.addEventListener('sz:updated', function (e) { init(e.target); });

  /* --- wykres trendu: podgląd punktu pod kursorem --- */
  $$('[data-trend] .hits button').forEach(function (h) {
    h.addEventListener('mouseenter', function () { h.click(); });
  });

  /* --- wykres wielu linii (raport) --- */
  function step(span, list) {
    for (var i = 0; i < list.length; i++) if (span / list[i] <= 4) return list[i];
    return list[list.length - 1];
  }
  function chart(sec) {
    var data = JSON.parse($('script[type="application/json"]', sec).textContent), box = $('.mchart', sec);
    var svg = $('svg.line', box), hitBox = $('.hits', box), hits = $$('button', hitBox), badge = $('[data-unit]', sec);
    var mode = 'ppm', unit = badge.textContent, visible = null, pinned = null, count = data.labels.length;
    function el(tag, cls, css) {
      var n = document.createElement(tag);
      if (cls) n.className = cls;
      if (css) n.style.cssText = css;
      n.setAttribute('aria-hidden', 'true');
      return n;
    }
    function x(i) { return (i + 0.5) / count * 100; }
    function show(i) { $$('.mtip, .vline', box).forEach(function (n) { n.hidden = n.dataset.i !== String(i); }); }
    function focusLine(slug) {
      $$('[data-s]', box).forEach(function (n) { n.classList.toggle('dim', !!slug && n.dataset.s !== slug); });
    }
    function common(list, i) { return list.every(function (s) { return s.v[i] !== null; }); }
    function draw() {
      var list = data.series.filter(function (s) { return !visible || visible[s.slug]; }), base = 0;
      /* zmiana w % wymaga wspólnego początku – choć jednego okresu z danymi dla wszystkich widocznych linii */
      var canPct = data.labels.some(function (_, i) { return common(list, i); });
      if (!canPct) mode = 'ppm';
      $$('[data-mode]', sec).forEach(function (b) {
        if (b.dataset.mode === 'pct') b.disabled = !canPct;
        b.setAttribute('aria-pressed', b.dataset.mode === mode ? 'true' : 'false');
      });
      if (mode === 'pct') {
        /* wspólny punkt startu: pierwszy kwartał, w którym dane mają wszystkie widoczne miasta */
        while (base < count && !common(list, base)) base++;
      }
      var series = list.map(function (s) {
        var b = s.v[base];
        return { name: s.name, slug: s.slug, color: s.color, v: s.v.map(function (v, i) {
          if (v === null || (mode === 'pct' && (i < base || !b))) return null;
          return mode === 'pct' ? (v / b - 1) * 100 : v;
        }) };
      });
      var all = [].concat.apply([], series.map(function (s) { return s.v; })).filter(function (v) { return v !== null; });
      var min = Math.min.apply(null, all), max = Math.max.apply(null, all);
      var pad = Math.max((max - min) * 0.12, mode === 'pct' ? 1 : 100);
      var st = step(max - min + 2 * pad, mode === 'pct' ? [1, 2, 5, 10, 20, 50, 100] : [50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000]);
      var lo = Math.floor((min - pad) / st) * st, hi = Math.ceil((max + pad) / st) * st;
      if (mode === 'ppm') lo = Math.max(lo, 0);
      function y(v) { return 100 - (v - lo) / (hi - lo) * 100; }
      function fmt(v) { return mode === 'pct' ? fmtPct(v, 1) : fmtInt(v); }

      $$('.gl, .mdot, .mend, .mtip, .vline', box).forEach(function (n) { n.remove(); });
      svg.textContent = '';
      function add(n) { box.insertBefore(n, hitBox); return n; }
      for (var g = lo; g <= hi; g += st) {
        var gl = el('div', 'gl' + (mode === 'pct' && g === 0 ? ' zero' : ''), 'top:' + y(g) + '%'), t = document.createElement('span');
        t.textContent = mode === 'pct' ? fmtPct(g, 0) : fmtInt(g); gl.appendChild(t); box.insertBefore(gl, svg);
      }
      var ends = [];
      series.forEach(function (s) {
        var pts = [], last = null;
        s.v.forEach(function (v, i) {
          if (v === null) return;
          pts.push(x(i) + ',' + y(v)); last = v;
          add(el('div', 'mdot', 'left:' + x(i) + '%;top:' + y(v) + '%;border-color:' + s.color)).dataset.s = s.slug;
        });
        var line = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
        var at = { points: pts.join(' '), fill: 'none', stroke: s.color, 'stroke-width': 2, 'stroke-linejoin': 'round',
                   'stroke-linecap': 'round', 'vector-effect': 'non-scaling-stroke', 'data-s': s.slug };
        Object.keys(at).forEach(function (k) { line.setAttribute(k, at[k]); });
        svg.appendChild(line);
        if (last !== null) ends.push({ top: y(last), s: s });
      });
      ends.sort(function (a, b) { return a.top - b.top; });
      ends.forEach(function (e, i) {
        if (i) e.top = Math.max(e.top, ends[i - 1].top + 7);
        var n = add(el('div', 'mend', 'top:' + e.top + '%'));
        n.dataset.s = e.s.slug;
        n.appendChild(el('i', '', 'background:' + e.s.color));
        n.appendChild(document.createTextNode(e.s.name));
      });
      data.labels.forEach(function (lab, i) {
        var vl = add(el('div', 'vline', 'left:' + x(i) + '%')); vl.dataset.i = i; vl.hidden = true;
        var tip = add(el('div', 'tip mtip', 'left:' + x(i) + '%;top:0;transform:translate(' + (i === 0 ? '-15%' : i === count - 1 ? '-85%' : '-50%') + ',0)'));
        tip.dataset.i = i; tip.hidden = true;
        var head = document.createElement('div'); head.textContent = lab; tip.appendChild(head);
        var rows = series.filter(function (s) { return s.v[i] !== null; }).sort(function (a, b) { return b.v[i] - a.v[i]; });
        rows.forEach(function (s) {
          var p = document.createElement('p'), b = document.createElement('b');
          p.appendChild(el('i', '', 'background:' + s.color));
          p.appendChild(document.createTextNode(s.name + ' '));
          b.textContent = fmt(s.v[i]); p.appendChild(b); tip.appendChild(p);
        });
        if (!rows.length) { var none = document.createElement('p'); none.textContent = 'brak danych'; tip.appendChild(none); }
        hits[i].setAttribute('aria-label', lab + ': ' + (rows.map(function (s) {
          return s.name + ' ' + fmt(s.v[i]) + (mode === 'pct' ? '' : ' zł/m²');
        }).join(', ') || 'brak danych'));
      });
      badge.textContent = mode === 'pct' ? 'Zmiana mediany od: ' + data.labels[base] : unit;
      box.setAttribute('aria-label', 'Wykres: ' + (mode === 'pct' ? 'zmiana mediany w procentach' : 'mediany cen za m²') +
        ', ' + series.map(function (s) { return s.name; }).join(', '));
      show(pinned);
    }
    hits.forEach(function (h) {
      var i = h.dataset.i;
      h.addEventListener('mouseenter', function () { show(i); });
      h.addEventListener('focus', function () { show(i); });
      h.addEventListener('mouseleave', function () { show(pinned); });
      h.addEventListener('blur', function () { show(pinned); });
      h.addEventListener('click', function () { pinned = pinned === i ? null : i; show(pinned); });
    });
    var modes = $$('[data-mode]', sec);
    modes.forEach(function (b) {
      b.addEventListener('click', function () {
        mode = b.dataset.mode;
        draw();
      });
    });
    $('[data-modes]', sec).hidden = false;
    $('[data-static-legend]', sec).hidden = true;
    return { set: function (v) { visible = v; draw(); }, focus: focusLine };
  }
  var charts = $$('[data-mchart]').map(chart);

  /* --- kopiowanie linku --- */
  $$('[data-copy]').forEach(function (b) {
    if (!navigator.clipboard) return;
    b.hidden = false;
    b.addEventListener('click', function () {
      var old = b.textContent;
      navigator.clipboard.writeText(b.dataset.copy).then(function () {
        b.textContent = 'Skopiowano';
        setTimeout(function () { b.textContent = old; }, 2000);
      }).catch(function () { b.textContent = b.dataset.copy; });
    });
  });

  /* --- wybór miast: przyciski w kilku sekcjach, jeden wspólny stan --- */
  var picks = $$('[data-city-pick]');
  if (!picks.length) return;
  var slugs = $$('[data-pick]', picks[0]).map(function (b) { return b.dataset.pick; }), on = {};
  slugs.forEach(function (s) { on[s] = true; });
  function apply() {
    var n = slugs.filter(function (s) { return on[s]; }).length;
    picks.forEach(function (p) {
      $$('[data-pick]', p).forEach(function (b) {
        var act = on[b.dataset.pick], only = act && n === 1;
        b.setAttribute('aria-pressed', act ? 'true' : 'false');
        if (only) { b.setAttribute('aria-disabled', 'true'); b.title = 'Co najmniej jedna pozycja musi zostać'; }
        else { b.removeAttribute('aria-disabled'); b.removeAttribute('title'); }
      });
      $('[data-pick-all]', p).hidden = n === slugs.length;
    });
    $$('[data-city]').forEach(function (el) { el.hidden = !on[el.dataset.city]; });
    charts.forEach(function (c) { c.set(on); });
  }
  picks.forEach(function (p) {
    p.hidden = false;
    p.addEventListener('click', function (e) {
      var b = e.target.closest('button');
      if (!b) return;
      if (b.hasAttribute('data-pick-all')) {
        slugs.forEach(function (s) { on[s] = true; });
        apply(); $('[data-pick]', p).focus();
        return;
      }
      if (b.getAttribute('aria-disabled') === 'true') return;
      on[b.dataset.pick] = !on[b.dataset.pick];
      apply();
      charts.forEach(function (c) { c.focus(null); });
    });
    $$('[data-pick]', p).forEach(function (b) {
      b.addEventListener('mouseenter', function () { if (on[b.dataset.pick]) charts.forEach(function (c) { c.focus(b.dataset.pick); }); });
      b.addEventListener('mouseleave', function () { charts.forEach(function (c) { c.focus(null); }); });
    });
  });
})();
