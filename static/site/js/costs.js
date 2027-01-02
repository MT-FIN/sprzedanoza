/* Kalkulator kosztów zakupu: ile gotówki i kiedy, rynek wtórny i pierwotny, na czym oszczędzić.
   Silnik (startPlan) liczy tak samo jak costs.start_plan – przy zmianie poprawić oba miejsca. Stawki notariusza
   i sądu liczy window.purchaseCosts z calc-tools.js. */
(function () {
  'use strict';

  var DEPOSIT = 10;
  function startPlan(p, buyCosts) {
    var sec = p.market === 'wtorny', loanOn = !!p.mortgage;
    var res = buyCosts(p.price, p.market, sec && !!p.first, loanOn, p.agent, p.off), part = { tax: 0, notary: 0, dev: 0, court: 0, mtax: 0, agent: 0 };
    res.groups.forEach(function (g) { g.items.forEach(function (i) { part[g.key] += i.amount; }); });
    var own = loanOn ? Math.round(p.price * p.down / 100) : p.price, com = Math.round((p.price - own) * p.bank / 100);
    var bank = loanOn ? com + p.val + p.ins : 0;
    var court = [loanOn ? 'Sąd i hipoteka' : 'Sąd', part.court + part.mtax], agent = ['Pośrednik', part.agent], stages;
    var fees = loanOn ? [['Wycena mieszkania', p.val], ['Prowizja banku', com], ['Ubezpieczenie mieszkania na rok', p.ins]] : [];
    var credit = ['Kredyt w banku', sec ? 'przed aktem' : 'po umowie z deweloperem', fees];
    if (sec) {
      var dep = Math.min(Math.round(p.price * DEPOSIT / 100), own);
      stages = [['Umowa przedwstępna', 'na początku', [['Zadatek ' + DEPOSIT + '% ceny', dep], agent]], credit,
        ['Akt notarialny', 'zwykle po 1–3 miesiącach', [[loanOn ? 'Reszta wkładu własnego' : 'Reszta ceny', own - dep], ['Podatek PCC', part.tax], ['Notariusz', part.notary], court]],
        ['Po odbiorze kluczy', 'przed przeprowadzką', [['Remont i meble', p.reno]]]];
    } else {
      stages = [['Umowa deweloperska', 'na początku', [['Notariusz i wpis – Twoja połowa', part.dev], agent]], credit,
        ['Wpłaty dla dewelopera', 'według harmonogramu', [[loanOn ? 'Wkład własny' : 'Cena mieszkania', own]]],
        ['Odbiór mieszkania', 'po zakończeniu budowy', [['Wykończenie i meble', p.reno]]],
        ['Przeniesienie własności', 'po odbiorze', [['Notariusz', part.notary], court]]];
    }
    function obj(list) { return list.filter(function (i) { return i[1] > 0; }).map(function (i) { return { label: i[0], amount: i[1] }; }); }
    stages = stages.map(function (x) { var items = obj(x[2]); return { name: x[0], when: x[1], items: items, sum: items.reduce(function (a, i) { return a + i.amount; }, 0) }; })
      .filter(function (x) { return x.items.length; });
    var groups = bank ? res.groups.concat([{ key: 'bank', name: 'Bank', items: obj(fees), sum: bank }]) : res.groups, all = res.total + bank;
    return { groups: groups, buy: res.total, bank: bank, fees: all, pct: all / p.price * 100, part: part, own: own, loan: p.price - own, reno: p.reno, cash: own + all + p.reno, stages: stages };
  }
  if (typeof module !== 'undefined' && module.exports) { module.exports = { startPlan: startPlan }; return; }

  var root = document.querySelector('[data-costs]');
  if (!root || !window.purchaseCosts) return;
  var NB = '\u00a0', FINISH = +root.dataset.finish, AGENT = +root.dataset.agent;
  function $(s, el) { return (el || document).querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); }
  function fmt(n) {
    n = Math.round(n);
    var s = String(Math.abs(n));
    if (s.length > 4) s = s.replace(/\B(?=(\d{3})+(?!\d))/g, NB);
    return (n < 0 ? '−' : '') + s;
  }
  function dec(n) { return n.toFixed(1).replace('.', ','); }
  function num(n) { return String(+n.toFixed(2)).replace('.', ','); }
  function out(k, v) { $$('[data-out="' + k + '"]').forEach(function (e) { e.textContent = v; }); }

  // pola: zakres i nazwa w adresie strony; agent i reno mają osobne wartości dla każdego rynku
  var NUM = { price: [50000, 10000000, 'cena'], m2: [10, 300, 'm2'], mortgage: [0, 1, 'kredyt'], down: [10, 90, 'wklad'], first: [0, 1, 'pierwsze'],
    agentW: [0, 10, 'prowizja'], agentP: [0, 10, 'prowizjap'], off: [0, 100, 'taksa'], bank: [0, 10, 'bank'], val: [0, 10000, 'wycena'],
    ins: [0, 50000, 'polisa'], renoW: [0, 5000000, 'remont'], renoP: [0, 5000000, 'wykonczenie'] };
  var s = {}, start = {}, touched = false, finishOwn = false, cur = null;
  function K(k) { return k === 'agent' || k === 'reno' ? k + (s.market === 'wtorny' ? 'W' : 'P') : k; }
  $$('[data-in]', root).forEach(function (e) { var k = e.dataset.in; if (!(k in s)) s[k] = e.type === 'checkbox' ? +e.checked : +e.value || 0; });
  delete s.agent; delete s.reno;
  s.market = root.dataset.market; s.mortgage = 1; s.agentW = AGENT; s.agentP = 0; s.renoW = +root.dataset.reno; s.renoP = s.m2 * FINISH;
  Object.keys(s).forEach(function (k) { start[k] = s[k]; });
  if (location.hash.indexOf('=') > 0) {
    var q = new URLSearchParams(location.hash.slice(1));
    Object.keys(NUM).forEach(function (k) { var v = parseFloat(q.get(NUM[k][2])); if (!isNaN(v) && v >= NUM[k][0] && v <= NUM[k][1]) s[k] = v; });
    s.mortgage = Math.round(s.mortgage); s.first = Math.round(s.first);
    if (q.get('rynek') === 'pierwotny' || q.get('rynek') === 'wtorny') s.market = q.get('rynek');
    touched = true; finishOwn = q.has('wykonczenie');
    if (!finishOwn) s.renoP = s.m2 * FINISH;
  }
  function hash() {
    var q = new URLSearchParams();
    q.set('cena', s.price); q.set('rynek', s.market);
    Object.keys(NUM).forEach(function (k) { if (k !== 'price' && (k === 'renoP' ? finishOwn : s[k] !== start[k])) q.set(NUM[k][2], s[k]); });
    return '#' + q.toString();
  }
  function calc(extra) {
    var p = {}, k;
    for (k in s) p[k] = s[k];
    for (k in extra || {}) p[k] = extra[k];
    var x = p.market === 'wtorny' ? 'W' : 'P';
    p.agent = p['agent' + x]; p.reno = p['reno' + x];
    return startPlan(p, window.purchaseCosts);
  }
  function cityPrice(b) { return Math.round(+b.dataset.median * s.m2 / 1000) * 1000; }
  function fill(except) {
    $$('[data-in]', root).forEach(function (o) { var v = s[K(o.dataset.in)]; if (o.type === 'checkbox') o.checked = !!v; else if (o !== except) o.value = v; });
    $$('[data-set]', root).forEach(function (b) { b.setAttribute('aria-pressed', String(s[b.dataset.set]) === b.dataset.val ? 'true' : 'false'); });
    $$('[data-city]', root).forEach(function (b) { b.setAttribute('aria-pressed', cityPrice(b) === s.price ? 'true' : 'false'); });
  }

  function li(i) { return '<li><span>' + i.label + '</span><span>' + fmt(i.amount) + NB + 'zł</span></li>'; }
  function render() {
    cur = calc();
    var loan = !!s.mortgage, sec = s.market === 'wtorny';
    out('fees', fmt(cur.fees)); out('pct', dec(cur.pct)); out('cash', fmt(cur.cash)); out('own', fmt(cur.own)); out('reno', fmt(cur.reno));
    out('ownK', loan ? 'wkład własny' : 'cena mieszkania'); out('renoK', sec ? 'remont i meble' : 'wykończenie i meble'); out('renoL', sec ? 'Remont i meble' : 'Wykończenie i meble');
    out('downTxt', num(s.down) + '% · ' + fmt(s.price * s.down / 100) + NB + 'zł'); out('agentTxt', num(s[K('agent')]) + '%');
    out('offTxt', s.off ? '−' + num(s.off) + '%' : 'stawka maksymalna');
    out('loanNote', loan ? 'Resztę ceny, ' + fmt(cur.loan) + NB + 'zł, daje bank.' : 'Całą cenę płacisz ze swoich pieniędzy.');
    ['own', 'fees', 'reno'].forEach(function (k) { $('[data-w="' + k + '"]', root).style.width = (cur[k] / cur.cash * 100).toFixed(2) + '%'; });
    $$('[data-only]', root).forEach(function (e) { e.hidden = e.dataset.only === 'loan' ? !loan : e.dataset.only !== s.market; });
    $('[data-breakdown]').innerHTML = cur.groups.map(function (g) {
      return '<div class="brk-g"><h3><span>' + g.name + '</span><span>' + fmt(g.sum) + NB + 'zł</span></h3><ul>' + g.items.map(li).join('') + '</ul></div>';
    }).join('');
    var sum = 0;
    $('[data-stages]').innerHTML = cur.stages.map(function (x) {
      sum += x.sum;
      return '<li><div class="ks-h"><h3>' + x.name + '</h3><small>' + x.when + '</small></div><b class="ks-v">' + fmt(x.sum) + NB + 'zł</b><ul>' + x.items.map(li).join('') + '</ul><p>Razem do tej chwili <strong>' + fmt(sum) + NB + 'zł</strong></p></li>';
    }).join('');
    compare(); save();
    $$('a[data-link]').forEach(function (x) { x.href = x.pathname + '?cena=' + Math.round(s.price); });
    if (touched) history.replaceState(null, '', location.pathname + location.search + hash());
  }

  function compare() {
    var w = calc({ market: 'wtorny' }), p = calc({ market: 'pierwotny' }), d = p.cash - w.cash;
    var rows = [['Podatek PCC', w.part.tax, p.part.tax], ['Notariusz, sąd i hipoteka', w.buy - w.part.tax - w.part.agent, p.buy - p.part.agent], ['Pośrednik', w.part.agent, p.part.agent]];
    if (s.mortgage) rows.push(['Bank', w.bank, p.bank]);
    rows.push(['Remont lub wykończenie', w.reno, p.reno]);
    function tr(r, c) { return '<tr' + (c ? ' class="on"' : '') + '><th scope="row">' + r[0] + '</th><td>' + fmt(r[1]) + '</td><td>' + fmt(r[2]) + '</td></tr>'; }
    $('[data-compare]').innerHTML = rows.map(function (r) { return tr(r); }).join('') + tr(['Razem ponad cenę', w.fees + w.reno, p.fees + p.reno], 1);
    out('cmp', Math.abs(d) < 1000 ? 'Przy tej samej cenie oba rynki kosztują na start prawie tyle samo.'
      : 'Przy tej samej cenie ' + (d > 0 ? 'mieszkanie od dewelopera' : 'mieszkanie z rynku wtórnego') + ' wymaga na start o ' + fmt(Math.abs(d)) + NB + 'zł więcej.');
  }

  function save() {
    var a = s[K('agent')], ag = K('agent'), list = [], x;
    function add(name, note, extra) { var r = calc(extra), d = (s.price + cur.fees) - ((extra.price || s.price) + r.fees); if (d > 0) list.push([name, note, d]); }
    if (s.market === 'wtorny' && !s.first) add('Zwolnienie z PCC', 'gdy każdy z kupujących kupuje pierwsze mieszkanie', { first: 1 });
    x = {}; x.price = Math.round(s.price * 0.97); add('Cena niższa o 3%', 'do sprawdzenia: ceny z aktów w tej okolicy', x);
    if (a > 0) { x = {}; x[ag] = 0; add('Zakup bez pośrednika', 'oferty bezpośrednie', x); }
    if (a >= 1) { x = {}; x[ag] = a - 0.5; add('Prowizja niższa o 0,5 p.p.', 'do uzgodnienia przed podpisaniem umowy', x); }
    if (s.off < 30) add('Taksa notarialna niższa o 30%', 'poproś o wycenę 2–3 kancelarie', { off: 30 });
    if (s.mortgage && s.bank > 0) add('Kredyt bez prowizji', 'sprawdź, czy bank nie podnosi za to marży', { bank: 0 });
    list.sort(function (m, n) { return n[2] - m[2]; });
    $('[data-save]').innerHTML = list.map(function (r) { return '<tr><th scope="row">' + r[0] + '<small>' + r[1] + '</small></th><td><b class="up">' + fmt(r[2]) + NB + 'zł</b></td></tr>'; }).join('');
  }

  function change(k, except) {
    touched = true;
    if (k === 'renoP') finishOwn = true;
    if (k === 'm2' && !finishOwn) s.renoP = Math.round(s.m2 * FINISH);
    fill(except); render();
  }
  $$('[data-in]', root).forEach(function (e) {
    var n = e.dataset.in;
    if (e.type === 'checkbox') { e.addEventListener('change', function () { s[n] = +e.checked; change(n); }); return; }
    function put(v, except) {
      var k = K(n), b = n === 'm2' && $('[data-city][aria-pressed="true"]', root);  // metraż przy wybranym mieście zmienia też cenę
      s[k] = n === 'price' ? Math.round(v) : v;
      if (b) s.price = cityPrice(b);
      change(k, except);
    }
    e.addEventListener('input', function () { var v = parseFloat(e.value), l = NUM[K(n)]; if (!isNaN(v) && v >= l[0] && v <= l[1]) put(v, e); });
    e.addEventListener('change', function () { var v = parseFloat(e.value), l = NUM[K(n)]; if (isNaN(v)) fill(); else if (v < l[0] || v > l[1]) put(Math.min(l[1], Math.max(l[0], v))); });
  });
  root.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.set) { s[b.dataset.set] = b.dataset.set === 'market' ? b.dataset.val : +b.dataset.val; change(b.dataset.set); }
    else if (b.dataset.city) { s.price = cityPrice(b); change('price'); }
    else if (b.hasAttribute('data-reset')) { Object.keys(start).forEach(function (k) { s[k] = start[k]; }); touched = finishOwn = false; history.replaceState(null, '', location.pathname + location.search); fill(); render(); }
    else if (b.hasAttribute('data-copy')) share(b);
  });
  $('.ln-stick a').addEventListener('click', function (e) { e.preventDefault(); $('#wynik').scrollIntoView({ behavior: 'smooth' }); });
  window.addEventListener('hashchange', function () { if (location.hash.indexOf('=') > 0) location.reload(); });

  function share(b) {
    var url = location.origin + location.pathname + location.search + hash(), lab = $('span', b), old = b._t || (b._t = lab.textContent);
    function ok(t) { lab.textContent = t; setTimeout(function () { lab.textContent = old; }, 2200); }
    if (navigator.share && matchMedia('(pointer: coarse)').matches) { navigator.share({ title: document.title, url: url }).catch(function () {}); return; }
    if (navigator.clipboard) navigator.clipboard.writeText(url).then(function () { ok('Link skopiowany'); }, function () { ok('Skopiuj adres z paska'); });
    else { touched = true; render(); ok('Skopiuj adres z paska'); }
  }

  fill();
  render();
})();
