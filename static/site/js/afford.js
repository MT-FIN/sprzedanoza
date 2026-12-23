/* „Gdzie mnie stać?” – suwaki i odświeżanie wyniku bez przeładowania. Liczy serwer (pages/afford.py);
   bez JS formularz działa zwykłym przyciskiem. */
(function () {
  'use strict';
  var root = document.querySelector('[data-afford]');
  if (!root || !window.fetch || !window.DOMParser || !window.URLSearchParams) return;
  var form = root.querySelector('form'), box = document.getElementById('wynik'), status = root.querySelector('[data-status]');
  var timer, seq = 0, level = new URLSearchParams(location.search).get('poziom') || '';
  form.querySelector('[data-submit]').hidden = true;

  function digits(s) { return String(s).replace(/\D/g, ''); }
  function query() {
    var p = new URLSearchParams();
    p.set('miasto', (form.querySelector('[name=miasto]:checked') || {}).value || '');
    p.set('budzet', digits(form.budzet.value));
    p.set('metraz', digits(form.metraz.value));
    p.set('rynek', (form.querySelector('[name=rynek]:checked') || {}).value || 'all');
    if (level) p.set('poziom', level);
    return p.toString();
  }
  function load() {
    var q = query(), my = ++seq, url = form.getAttribute('action') + '?' + q;
    box.setAttribute('aria-busy', 'true');
    fetch(url, { credentials: 'same-origin' }).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.text();
    }).then(function (html) {
      if (my !== seq) return;  // w międzyczasie zmieniono ustawienia
      var fresh = new DOMParser().parseFromString(html, 'text/html').getElementById('wynik');
      if (!fresh) throw new Error('brak wyniku');
      box.innerHTML = fresh.innerHTML;
      box.removeAttribute('aria-busy');
      box.dispatchEvent(new CustomEvent('sz:updated', { bubbles: true }));
      history.replaceState(null, '', url);
      var h = box.querySelector('[data-summary]');
      status.textContent = h ? h.textContent : '';
    }).catch(function () { if (my === seq) location.href = url; });
  }
  function later(ms) { clearTimeout(timer); timer = setTimeout(load, ms); }

  form.addEventListener('submit', function (e) { e.preventDefault(); later(0); });
  form.addEventListener('input', function (e) {
    var t = e.target, name = t.dataset.for;
    if (name) form[name].value = t.value;
    else if (t.type === 'text') {
      var v = digits(t.value), r = form.querySelector('[data-for="' + t.name + '"]');
      if (r && v) r.value = v;
      if (!v) return;  // puste pole – czekamy na wpis
    }
    if (t.name === 'miasto') level = '';
    later(t.type === 'radio' ? 0 : name ? 250 : 700);
  });
  box.addEventListener('click', function (e) {
    var a = e.target.closest ? e.target.closest('a[data-level], a[data-city]') : null;
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    if (a.dataset.level) level = a.dataset.level;
    else {
      level = '';
      var c = form.querySelector('[name=miasto][value="' + a.dataset.city + '"]');
      if (c) c.checked = true;
    }
    later(0);
  });
})();
