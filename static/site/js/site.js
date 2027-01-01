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

  /* menu główne: komputer – panele po najechaniu myszą, kliknięciu lub z klawiatury; telefon – rozwijane grupy */
  var menuBtn = $('[data-menu]'), nav = $('[data-nav]');
  if (nav) (function () {
    var groups = $$('.nv', nav), wide = window.matchMedia('(min-width: 760px)'), timer = null, hovered = null;
    nav.setAttribute('data-js', '');
    function set(g, open) {
      g.classList.toggle('open', open);
      $('.nv-b', g).setAttribute('aria-expanded', open ? 'true' : 'false');
      if (!open && hovered === g) hovered = null;
    }
    function closeAll(but) { clearTimeout(timer); groups.forEach(function (g) { if (g !== but) set(g, false); }); }
    groups.forEach(function (g) {
      var btn = $('.nv-b', g);
      btn.addEventListener('click', function () {
        clearTimeout(timer);
        var open = !g.classList.contains('open') || hovered === g;  // klik tuż po najechaniu zostawia panel otwarty
        if (wide.matches) closeAll(g);
        set(g, open);
        hovered = null;
      });
      g.addEventListener('pointerenter', function (e) {
        if (e.pointerType !== 'mouse' || !wide.matches) return;
        clearTimeout(timer);
        var other = groups.some(function (x) { return x !== g && x.classList.contains('open'); });
        timer = setTimeout(function () {
          if (g.classList.contains('open')) return;
          closeAll(g); set(g, true); hovered = g;
        }, other ? 60 : 120);  // sam przejazd kursorem nad paskiem nie otwiera panelu
      });
      g.addEventListener('pointerleave', function (e) {
        if (e.pointerType !== 'mouse' || !wide.matches) return;
        clearTimeout(timer);
        timer = setTimeout(function () { set(g, false); }, 280);
      });
      g.addEventListener('focusout', function (e) {
        if (wide.matches && e.relatedTarget && !g.contains(e.relatedTarget)) set(g, false);
      });
    });
    function toggle(open) {
      nav.classList.toggle('open', open);
      if (menuBtn) menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    }
    if (menuBtn) menuBtn.addEventListener('click', function () { toggle(!nav.classList.contains('open')); });
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      var g = groups.filter(function (x) { return x.classList.contains('open'); })[0];
      if (g) { var inside = g.contains(document.activeElement); set(g, false); if (inside) $('.nv-b', g).focus(); }
      else if (nav.classList.contains('open')) { toggle(false); menuBtn.focus(); }
    });
    document.addEventListener('click', function (e) { if (wide.matches && !nav.contains(e.target)) closeAll(); });
    /* link do miejsca na tej samej stronie (/#miasta) nie przeładowuje jej – menu trzeba zamknąć */
    nav.addEventListener('click', function (e) { if (e.target.closest('a')) { closeAll(); toggle(false); } });
    wide.addEventListener('change', function () { closeAll(); toggle(false); });
  })();

  /* „Ostatnio oglądane” – tylko w tej przeglądarce (localStorage): [{url, name, type, parent}], najnowsze na początku */
  var SEEN = 'sz-ostatnie', SEEN_MAX = 6, SEEN_SHOW = 4;
  function seenLoad() {
    try {
      var v = JSON.parse(localStorage.getItem(SEEN) || '[]');
      return Array.isArray(v) ? v.filter(function (x) {
        return x && /^\/[a-z0-9\/-]+\/$/.test(x.url) && typeof x.name === 'string' && x.name;
      }).slice(0, SEEN_MAX) : [];
    } catch (e) { return []; }
  }
  function seenClear() { try { localStorage.removeItem(SEEN); } catch (e) {} }
  var place = $('[data-seen]');
  if (place) {
    var rest = seenLoad().filter(function (x) { return x.url !== place.dataset.seen; });
    rest.unshift({ url: place.dataset.seen, name: place.dataset.name, type: place.dataset.type, parent: place.dataset.parent });
    try { localStorage.setItem(SEEN, JSON.stringify(rest.slice(0, SEEN_MAX))); } catch (e) {}
  }
  function trans(n) { var d = n % 10, h = n % 100; return n === 1 ? 'transakcja' : d > 1 && d < 5 && (h < 12 || h > 14) ? 'transakcje' : 'transakcji'; }
  /* „Ceny w mojej okolicy”: pytamy o lokalizację dopiero po kliknięciu; na serwer idzie punkt zaokrąglony do ok. 100 m */
  var GEO = 'geolocation' in navigator && window.isSecureContext;
  function locate(done, fail) {
    navigator.geolocation.getCurrentPosition(function (pos) {
      var c = pos.coords;
      fetch('/szukaj/w-poblizu', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({
        lat: +c.latitude.toFixed(3), lon: +c.longitude.toFixed(3), acc: Math.round(c.accuracy || 0) }) })
        .then(function (r) { if (!r.ok) throw 0; return r.json(); })
        .then(function (d) {
          if (d.result) done(d.result);
          else if (d.nearest) fail('Nie mamy jeszcze danych dla tego miejsca. Najbliżej: ' + d.nearest.name + ' (' + fmtInt(d.nearest.km) + NBSP + 'km).');
          else fail('Wygląda na to, że jesteś poza Polską. Wpisz miejsce ręcznie.');
        })
        .catch(function () { fail('Nie udało się znaleźć okolicy. Spróbuj ponownie albo wpisz miejsce.'); });
    }, function (e) {
      fail(e.code === 1 ? 'Brak zgody na lokalizację. Możesz ją włączyć w ustawieniach przeglądarki albo wpisać miejsce.'
        : 'Nie udało się ustalić lokalizacji. Wpisz miejsce ręcznie.');
    }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 300000 });
  }
  var BUSY = 'Sprawdzam lokalizację…';
  if (GEO) $$('[data-geo]').forEach(function (b) {
    var note = $('[data-geo-note]', b.parentNode);
    b.hidden = false;
    b.addEventListener('click', function () {
      b.disabled = true; note.textContent = BUSY;
      locate(function (r) { location.href = r.url; }, function (msg) { b.disabled = false; note.textContent = msg; });
    });
    window.addEventListener('pageshow', function () { b.disabled = false; note.textContent = ''; }); // powrót przyciskiem „wstecz”
  });
  var ICONS = {
    geo: '<circle cx="12" cy="12" r="6.5"/><circle cx="12" cy="12" r="1.5"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3"/>',
    seen: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    city: '<path d="M4 20V9l6-3v14M10 20V4l9 4v12M3 20h18M14 11h1M14 15h1"/>'
  };

  /* wyszukiwarka z podpowiedziami */
  $$('[data-search]').forEach(function (form) {
    var input = $('input[type=search]', form), list = $('.sugg', form), timer, items = [], active = -1, seq = 0, cities = null, busy = false;
    /* porównywarka: wybór z listy dopisuje okolicę do adresu zamiast otwierać jej stronę */
    function go(r) {
      if (r.geo) { near(); return; }
      if (form.hasAttribute('data-fav-add')) { // Moje okolice: wybór dopisuje miejsce do listy (favs.js)
        input.value = ''; items = []; close();
        form.dispatchEvent(new CustomEvent('sz:pick', { detail: r }));
        return;
      }
      if (!form.dataset.param) { location.href = r.url; return; }
      input.value = '';
      var h = document.createElement('input');
      h.type = 'hidden'; h.name = form.dataset.param; h.value = r.url.replace(/^\/|\/$/g, '');
      form.appendChild(h); input.disabled = true; form.submit();
    }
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
        li.addEventListener('mousedown', function (e) { e.preventDefault(); go(r); });
        list.appendChild(li);
      });
      list.hidden = !items.length;
      input.setAttribute('aria-expanded', items.length ? 'true' : 'false');
    }
    /* puste pole: ostatnio oglądane i proponowane miasta */
    function head(text, clear) {
      var li = document.createElement('li'); li.className = 's-head'; li.setAttribute('role', 'presentation');
      var t = document.createElement('span'); t.textContent = text; li.appendChild(t);
      if (clear) {
        var b = document.createElement('button'); b.type = 'button'; b.textContent = 'Wyczyść';
        b.setAttribute('aria-label', 'Wyczyść ostatnio oglądane');
        b.addEventListener('click', function () { seenClear(); input.focus(); hints(); });
        b.addEventListener('blur', leave);
        li.appendChild(b);
      }
      li.addEventListener('mousedown', function (e) { e.preventDefault(); });
      list.appendChild(li);
    }
    function row(r, icon, meta, val) {
      var li = document.createElement('li'), i = items.push(r) - 1;
      li.setAttribute('role', 'option'); li.id = list.id + '-' + i; li.setAttribute('aria-selected', 'false');
      li.className = 's-hint';
      li.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + ICONS[icon] + '</svg><div><div class="s-name"></div><div class="s-meta"></div></div>';
      $('.s-name', li).textContent = r.name; $('.s-meta', li).textContent = meta;
      if (val) { var v = document.createElement('div'); v.className = 's-cnt'; v.textContent = val; li.appendChild(v); }
      li.addEventListener('mousedown', function (e) { e.preventDefault(); });
      li.addEventListener('click', function () { go(r); });
      list.appendChild(li);
    }
    function near() {
      if (busy) return;
      var meta = $('.s-geo .s-meta', list);
      busy = true; meta.textContent = BUSY; // panel zostaje otwarty, także gdy okienko zgody zabierze fokus
      locate(function (r) { busy = false; go(r); }, function (msg) {
        busy = false;
        if (input.value.trim()) return;
        hints(); $('.s-geo .s-meta', list).textContent = msg;
        input.focus();
      });
    }
    function hints() {
      if (busy) return;
      var areas = (form.dataset.src || '').indexOf('typ=obszar') >= 0, used = {};
      used[location.pathname] = true;
      var seen = seenLoad().filter(function (r) { return !used[r.url] && !(areas && r.type === 'ulica'); }).slice(0, SEEN_SHOW);
      list.innerHTML = ''; items = []; active = -1; input.removeAttribute('aria-activedescendant');
      if (GEO) { row({ geo: true, name: 'Ceny w mojej okolicy' }, 'geo', 'Zapytamy o zgodę na lokalizację'); list.lastChild.classList.add('s-geo'); }
      if (seen.length) {
        head('Ostatnio oglądane', true);
        seen.forEach(function (r) { used[r.url] = true; row(r, 'seen', r.type + (r.parent ? ' · ' + r.parent : '')); });
      }
      var more = (cities || []).filter(function (r) { return !used[r.url]; });
      if (more.length) {
        head('Proponowane · transakcje z 12 mies.');
        more.forEach(function (r) { row(r, 'city', r.median + ' zł/m²', fmtInt(r.n) + NBSP + trans(r.n)); });
      }
      list.hidden = !items.length;
      input.setAttribute('aria-expanded', items.length ? 'true' : 'false');
    }
    function openHints() {
      if (input.value.trim() || !list.hidden) return;
      hints();
      if (cities) return;
      cities = [];
      fetch(form.dataset.src || '/szukaj/podpowiedzi?q=', { headers: { 'Accept': 'application/json' } })
        .then(function (r) { if (!r.ok) throw 0; return r.json(); })
        .then(function (d) {
          cities = d.suggested || [];
          if (!input.value.trim() && document.activeElement === input) hints();
        })
        .catch(function () { cities = null; });
    }
    function leave() {
      setTimeout(function () { if (!busy && document.activeElement !== input && !list.contains(document.activeElement)) close(); }, 100);
    }
    function setActive(i) {
      var lis = $$('[role=option]', list);
      if (!lis.length) return;
      active = (i + lis.length) % lis.length;
      lis.forEach(function (li, j) { li.setAttribute('aria-selected', j === active ? 'true' : 'false'); });
      input.setAttribute('aria-activedescendant', lis[active].id);
      lis[active].scrollIntoView({ block: 'nearest' });
    }
    input.addEventListener('input', function () {
      clearTimeout(timer);
      var q = input.value.trim();
      if (q.length < 2) { seq++; items = []; close(); openHints(); return; }
      timer = setTimeout(function () {
        var my = ++seq;
        fetch((form.dataset.src || '/szukaj/podpowiedzi?q=') + encodeURIComponent(q), { headers: { 'Accept': 'application/json' } })
          .then(function (r) { return r.ok ? r.json() : { results: [] }; })
          .then(function (d) { if (my === seq) { items = d.results || []; active = -1; render(q); } })
          .catch(function () {});
      }, 150);
    });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); setActive(active + 1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
      else if (e.key === 'Enter' && active >= 0 && items[active]) { e.preventDefault(); go(items[active]); }
      else if (e.key === 'Escape') close();
    });
    input.addEventListener('focus', openHints);
    input.addEventListener('click', openHints);
    input.addEventListener('blur', leave);
    if (form.hasAttribute('data-fav-add')) form.addEventListener('submit', function (e) { e.preventDefault(); if (input.value.trim() && items[0]) go(items[0]); });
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
    var table = $('table[data-sortable]', sec), rows = table ? $$('tbody tr', table) : [];
    var data = $('script[type="application/json"]', sec), layers = {}, current = null;
    if (data) JSON.parse(data.textContent).forEach(function (l) { layers[l.key] = l; });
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
      current = t.dataset.id;
      var y = layers.yoy && layers.yoy.values[current];
      f('yoyrow').hidden = !y;
      if (y) f('yoy').textContent = y.text.replace(' r/r', '');
      var link = f('link');
      if (t.dataset.url) { link.href = t.dataset.url; link.hidden = false; } else link.hidden = true;
      rows.forEach(function (tr) { tr.classList.toggle('on', tr.dataset.id === t.dataset.id); });
    }
    function byId(id) { return items.filter(function (el) { return el.dataset.id === id; })[0]; }

    /* kolor mapy i kafelków: cena, zmiana r/r albo liczba transakcji; tabela sortuje się według tego samego */
    var lbtn = $$('[data-layer]', sec);
    function paint(l) {
      $$('.sh, .tile', sec).forEach(function (el) {
        var v = l.values[el.dataset.id], txt = el.dataset.name + ': ' + (v ? v.text : 'za mało danych');
        el.setAttribute('aria-label', txt);
        if (el.tagName.toLowerCase() === 'path') {
          el.setAttribute('fill', v ? v.bg : '#F0F3F7');
          $('title', el).textContent = txt;
        } else {
          el.style.background = v ? v.bg : '#F0F3F7'; el.style.color = v ? v.fg : '#5A6474';
          el.title = txt; $('.v', el).textContent = v ? v.val : '–';
        }
      });
      $$('.lbl text', sec).forEach(function (t) {
        var v = l.values[t.dataset.id];
        t.textContent = v ? v.val : ''; if (v) t.setAttribute('fill', v.fg);
      });
      $$('.ramp', sec).forEach(function (ramp) {
        $$('div', ramp).forEach(function (d, i) { $('i', d).style.background = l.legend[i].bg; $('span', d).textContent = l.legend[i].label; });
      });
      $$('[data-lay-cap]', sec).forEach(function (c) { c.textContent = l.cap; });
    }
    lbtn.forEach(function (b) {
      b.addEventListener('click', function () {
        press(lbtn, b);
        paint(layers[b.dataset.layer]);
        if (table) table.classList.toggle('show-n', b.dataset.layer === 'n'); // na telefonie: transakcje zamiast zmiany r/r
        var s = table && $('[data-sort="' + b.dataset.layer + '"]', table);
        if (s && s.closest('th').getAttribute('aria-sort') !== 'descending') {
          s.click();
          if (s.closest('th').getAttribute('aria-sort') !== 'descending') s.click();
        }
      });
    });
    if (lbtn.length) $('[data-layers]', sec).hidden = false;

    /* tabela → mapa: najechanie obrysowuje obszar, kliknięcie go wybiera, „na mapie” przewija do mapy */
    rows.forEach(function (tr) {
      var id = tr.dataset.id, go = $('[data-on-map]', tr);
      function hover(on) { $$('.sh, .tile', sec).forEach(function (el) { if (el.dataset.id === id) el.classList.toggle('hv', on); }); }
      if (go) go.hidden = false;
      tr.addEventListener('mouseenter', function () { hover(true); });
      tr.addEventListener('mouseleave', function () { hover(false); });
      tr.addEventListener('click', function (e) {
        if (e.target.closest('a')) return;
        var t = byId(id);
        if (t) show(t);
        if (e.target.closest('[data-on-map]')) {
          var calm = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
          $('.map-row', sec).scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'start' });
        }
      });
    });
    /* filtr tabeli przygasza na mapie obszary, których nie ma na liście */
    if (table) table.addEventListener('sz:filtered', function (e) {
      var ids = {}, first = null;
      rows.forEach(function (tr) { if (!tr.hidden) ids[tr.dataset.id] = true; });
      $$('tbody tr', table).forEach(function (tr) { if (!first && !tr.hidden) first = tr.dataset.id; });
      $$('.sh, .tile, .lbl text', sec).forEach(function (el) {
        el.classList.toggle('dim', e.detail.active && !ids[el.dataset.id]);
      });
      if (e.detail.active && first && !ids[current]) show(byId(first));
    });
    items.forEach(function (t) {
      t.addEventListener('click', function () { show(t); });
      if (t.tagName.toLowerCase() === 'path') t.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); show(t); }
      });
    });
    var sel = items.filter(function (t) { return t.getAttribute('aria-pressed') === 'true'; })[0];
    if (sel) show(sel);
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

  /* slider wykresów (strona „Dla mediów”); bez skryptu przewija się palcem i miniaturami */
  $$('[data-slider]').forEach(function (box) {
    var track = $('[data-track]', box), go = $$('[data-go]', box), steps = $$('[data-step]', box), now = 0;
    var slides = $$('figure', track);
    var aim = 0, rest;  /* cel animacji, żeby szybkie stuknięcia się sumowały */
    function show(i) { aim = Math.max(0, Math.min(slides.length - 1, i)); track.scrollTo({ left: slides[aim].offsetLeft }); }
    function mark() {
      var x = track.scrollLeft;
      now = 0;
      slides.forEach(function (f, i) { if (Math.abs(f.offsetLeft - x) < Math.abs(slides[now].offsetLeft - x)) now = i; });
      if (x > 0 && x >= track.scrollWidth - track.clientWidth - 2) now = slides.length - 1;  /* ostatnia karta nie dojedzie do lewej krawędzi */
      go.forEach(function (a, i) { if (i === now) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
      steps[0].disabled = now === 0; steps[1].disabled = now === go.length - 1;
      var text = (now + 1) + ' / ' + go.length, count = $('[data-count]', box);
      if (count.textContent !== text) count.textContent = text;
    }
    go.forEach(function (a, i) { a.addEventListener('click', function (e) { e.preventDefault(); show(i); }); });
    steps.forEach(function (b) { b.addEventListener('click', function () { show(aim + Number(b.dataset.step)); }); });
    track.addEventListener('scroll', function () {
      mark();
      clearTimeout(rest);
      rest = setTimeout(function () { aim = now; }, 200);
    }, { passive: true });
    $('[data-arrows]', box).hidden = false;
    mark();
    /* jasna / ciemna wersja: podmienia obraz, miniaturę i plik do pobrania */
    var looks = $('[data-looks]');
    var figs = $$('figure', track).map(function (f, i) {
      var img = $('img', f), links = $$('a', f);
      return { f: f, img: img, thumb: $('img', go[i]), links: links, url: img.getAttribute('src'), file: links[1].getAttribute('download') };
    });
    $$('button', looks).forEach(function (b) {
      b.addEventListener('click', function () {
        var dark = b.hasAttribute('data-dark');
        $$('button', looks).forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
        figs.forEach(function (g) {
          if (!g.f.dataset.dUrl) return;
          var url = dark ? g.f.dataset.dUrl : g.url;
          g.img.src = g.thumb.src = url;
          g.links.forEach(function (a) { a.href = url; });
          g.links[1].setAttribute('download', dark ? g.f.dataset.dFile : g.file);
        });
      });
    });
    looks.hidden = false;
  });

  /* „Kopiuj” przy podpisie źródła (strona „Dla mediów”) */
  if (navigator.clipboard) $$('[data-copy]').forEach(function (b) {
    b.hidden = false;
    b.addEventListener('click', function () {
      navigator.clipboard.writeText($('[data-copy-text]', b.parentNode).textContent.trim()).then(function () {
        b.textContent = 'Skopiowano';
        setTimeout(function () { b.textContent = 'Kopiuj'; }, 2000);
      });
    });
  });
})();
