/* SprzedanoZa.pl – pojedynek 1 na 1 w quizie: udostępnianie, lista „Twoje pojedynki”, oczekiwanie na rywala.
   Samą grę prowadzi quiz.js. W localStorage: sz-pojedynki (kod i strona a/b, do 10) i sz-pseudonim. */
window.SZDuel = (function () {
  'use strict';
  var LIST = 'sz-pojedynki', NAME = 'sz-pseudonim', BASE = '/zgadnij-cene/pojedynek/';
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function read(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function write(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* tryb prywatny: działa do zamknięcia strony */ } }
  function list() { try { var l = JSON.parse(read(LIST)); return Array.isArray(l) ? l.filter(function (x) { return x && /^[a-z2-9]{8}$/.test(x.kod); }) : []; } catch (e) { return []; } }
  function add(kod, strona) { write(LIST, JSON.stringify([{ kod: kod, strona: strona }].concat(list().filter(function (x) { return x.kod !== kod; })).slice(0, 10))); }
  function role(kod) { var x = list().filter(function (d) { return d.kod === kod; })[0]; return x ? x.strona : ''; }
  function name(v) { if (v) write(NAME, v); return v || read(NAME) || ''; }
  function post(url, body) {
    return fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) throw new Error(j.error || 'Nie udało się połączyć z serwerem. Spróbuj jeszcze raz.');
        return j;
      });
    }, function () { throw new Error('Brak połączenia. Sprawdź internet i spróbuj jeszcze raz.'); });
  }
  function states(codes) {
    return fetch('/zgadnij-cene/pojedynki?kody=' + codes.join(',')).then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (j) { return j.pojedynki; });
  }

  /* przyciski wysyłania: [data-send] z data-text i data-url */
  $$('[data-send]').forEach(function (box) {
    var text = box.dataset.text, url = new URL(box.dataset.url, document.baseURI).href;
    var native = box.querySelector('[data-native]'), copy = box.querySelector('[data-copy-link]'), wa = box.querySelector('[data-wa]'), out = box.querySelector('input');
    if (wa) wa.href = 'https://wa.me/?text=' + encodeURIComponent(text + '\n' + url);
    if (native && navigator.share) {
      native.hidden = false;
      native.addEventListener('click', function () { navigator.share({ text: text, url: url }).catch(function () { /* zamknięte okno */ }); });
    }
    copy.addEventListener('click', function () {
      function manual() { out.hidden = false; out.focus(); out.select(); }
      if (!navigator.clipboard) return manual();
      navigator.clipboard.writeText(copy.dataset.full != null ? text + '\n' + url : url).then(function () {
        var t = copy.textContent;
        copy.textContent = 'Skopiowano';
        setTimeout(function () { copy.textContent = t; }, 1500);
      }).catch(manual);
    });
    out.value = url;
  });

  /* strona pojedynku */
  var page = document.querySelector('[data-duel-code]');
  if (page) {
    var code = page.dataset.duelCode, me = role(code);
    if (page.hasAttribute('data-done')) {  // wynik: „Ty” przy właściwej stronie, rewanż tylko dla graczy
      if (me) {
        $$('[data-you="' + me + '"]').forEach(function (e) { e.hidden = false; });
        $$('[data-rematch]').forEach(function (e) { e.hidden = !!e.dataset.rematch && e.dataset.rematch !== me; });
        $$('[data-turn="' + me + '"]').forEach(function (e) { e.hidden = false; });
        $$('[data-own]').forEach(function (e) { e.hidden = true; });
        var w = page.dataset.win, h = document.querySelector('[data-duel-h]'), m = page.dataset.match;
        if (w) h.textContent = w === me ? 'Wygrywasz ' + (m === 'over' ? 'cały mecz!' : m ? 'to starcie!' : 'pojedynek!') : m === 'over' ? 'Mecz przegrany' : m ? 'To starcie przegrywasz' : 'Tym razem przegrywasz';
      }
      if (me && !page.hasAttribute('data-next')) watch(code, function (d) { if (d.dalej) { location.reload(); return true; } });
    } else if (me === 'a') {  // autor nie gra drugi raz, tylko czeka
      $$('[data-wait]').forEach(function (e) { e.hidden = false; });
      document.querySelector('[data-duel-h]').textContent = 'Pojedynek czeka na rywala';
      watch(code, function (d) { if (d.koniec) { location.reload(); return true; } });
    }
  }
  function score(m, r) { return (r === 'a' ? m.a + ' : ' + m.b : m.b + ' : ' + m.a) + ' (do ' + m.do + ')'; }
  function watch(kod, seen) {
    var n = 0;
    (function tick() {
      n += 1;
      if (n > 200) return;  // po ok. godzinie przestajemy pytać
      setTimeout(function () {
        if (document.hidden) return tick();
        states([kod]).then(function (l) { if (!l[0] || !seen(l[0])) tick(); }, tick);
      }, n < 20 ? 8000 : 20000);
    })();
  }

  /* „Twoje pojedynki” na stronie quizu */
  var mine = document.querySelector('[data-duels]'), saved = list();
  if (mine && saved.length) states(saved.map(function (x) { return x.kod; })).then(function (l) {
    var ol = mine.querySelector('ul');
    l.forEach(function (d) {
      var m = d.mecz;
      if (m && !m.koniec && d.dalej && role(d.dalej)) return;  // z trwającego meczu wystarczy ostatnie starcie
      var r = role(d.kod), rival = r === 'a' ? d.b : d.a, li = document.createElement('li'), a = document.createElement('a'), b = document.createElement('b'), s = document.createElement('span');
      a.href = BASE + d.kod + '/';
      if (!d.koniec) { b.textContent = r === 'a' ? 'Czeka na rywala' : 'Do rozegrania: ' + d.a; s.textContent = (r === 'a' ? 'Wyślij link jeszcze raz' : 'Zagraj') + (m ? ' · mecz ' + score(m, r) : ''); }
      else {
        b.textContent = 'Ty – ' + rival;
        s.textContent = (r === 'a' ? d.pa + ' : ' + d.pb : d.pb + ' : ' + d.pa) + (d.w ? d.w === r ? ' · wygrana' : ' · przegrana' : ' · remis') + 
          (m ? ' · mecz ' + score(m, r) + (m.koniec ? m.koniec === r ? ', wygrany' : ', przegrany' : '') : '') +
          (d.dalej ? role(d.dalej) ? '' : m && !m.koniec ? ' · czeka następne starcie' : ' · czeka rewanż' : m && !m.koniec ? r === 'b' ? ' · Twoja kolej' : ' · zaczyna ' + rival : '');
      }
      a.appendChild(b); a.appendChild(s); li.appendChild(a); ol.appendChild(li);
    });
    mine.hidden = !l.length;
  }).catch(function () { /* lista jest dodatkiem */ });

  return { add: add, role: role, name: name, post: post, base: BASE };
})();
