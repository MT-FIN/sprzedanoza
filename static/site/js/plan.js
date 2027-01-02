/* Plan zakupu mieszkania: budżet → metraż → okolice → kompromisy → plan do PDF. Wszystko liczy się w przeglądarce.
   Zdolność: capacity.js (window.creditCapacity), koszty: calc-tools.js (window.purchaseCosts), ceny: pages/plan.py.
   Statusy okolic jak w pages/afford.py: cena m² budżetu ≥ mediana – w budżecie, ≥ dolny kwartyl – na styk. */
(function () {
  'use strict';

  function segment(m2) { return m2 < 35 ? 0 : m2 < 50 ? 1 : m2 < 70 ? 2 : 3; }
  // [mediana, dolny kwartyl] dla rynku i metrażu albo null, gdy transakcji jest za mało
  function pricesOf(a, market, m2) { return (market === 'wtorny' ? a.w : market === 'pierwotny' ? a.p : a.s[segment(m2)] || a.a) || null; }
  function statusOf(price, m2, pr) { var ppm = price / m2; return ppm >= pr[0] ? 'yes' : ppm >= pr[1] ? 'edge' : 'no'; }

  // Najwyższa cena: kredyt ≤ zdolność (i ≤ najwyższa rata), a gotówka starcza na wkład, koszty, remont i rezerwę
  function solve(p, env) {
    var C = env.conf, sec = p.market !== 'pierwotny', base = capAt(p.rate), low = p.down < 20 ? capAt(p.rate + C.low) : base;
    // zdolność przy danym oprocentowaniu, z uwzględnieniem najwyższej raty
    function capAt(rate) {
      if (!(p.income > 0)) return { loan: 0, rate: rate };
      var c = env.credit.capacity({ income: p.income, adults: p.adults, kids: p.kids, debts: p.debts, limits: 0, rate: rate, years: p.years, share: C.share, buffer: C.buffer, live: 0 }, env.cap).loan;
      var byRate = p.inst ? p.inst / env.credit.annuity(1, rate, p.years * 12) : Infinity;
      return { loan: Math.min(c, byRate), rate: rate, byInst: byRate < c };
    }
    var reno = p.reno === null ? (sec ? C.reno : Math.round(p.m2 * C.finish)) : p.reno, have = Math.max(0, p.savings - p.reserve);
    function at(price) {
      // kredyt do 80% ceny po zwykłej stopie; większy (wkład od 10%) drożej o C.low
      var k = base, loan = Math.min(base.loan, price * 0.8), more = p.down < 20 ? Math.min(low.loan, price * (1 - p.down / 100)) : 0;
      if (more > loan) { loan = more; k = low; }
      loan = Math.floor(loan);
      if (loan < 1) loan = 0;
      var fees = env.buy(price, sec ? 'wtorny' : 'pierwotny', sec && !!p.first, loan > 0, sec ? p.agent : 0, 0).total + (loan ? C.bank : 0);
      return { price: price, loan: loan, own: price - loan, fees: fees, reno: reno, cash: price - loan + fees + reno, k: k };
    }
    var lo = 0, hi = 50000;  // w tysiącach złotych
    while (lo < hi) { var mid = Math.ceil((lo + hi) / 2); if (at(mid * 1000).cash <= have) lo = mid; else hi = mid - 1; }
    var r = at(lo * 1000);
    if (!lo) { r.fees = 0; r.cash = 0; r.reno = reno; }
    var cap = r.k.loan;
    r.cap = cap; r.have = have; r.left = Math.max(0, have - r.cash); r.years = p.years;
    r.rate = Math.round(r.k.rate * 100) / 100; r.dear = r.k.rate > p.rate;
    r.inst = r.loan ? env.credit.annuity(r.loan, r.k.rate, p.years * 12) : 0;
    r.limit = !lo ? 'none' : !cap ? 'cash' : r.loan < cap - 2000 ? 'own' : r.k.byInst ? 'inst' : 'both';
    return r;
  }
  function rate(areas, price, p) {
    var out = [];
    areas.forEach(function (a) {
      var pr = pricesOf(a, p.market, p.m2);
      if (pr) out.push({ a: a, pr: pr, st: statusOf(price, p.m2, pr), cost: pr[0] * p.m2, low: pr[1] * p.m2 });
    });
    return out;
  }
  // największy metraż (pełne m²), przy którym typowa cena mieści się w budżecie
  function fits(a, price, market, max) {
    for (var m = max; m >= 15; m--) { var pr = pricesOf(a, market, m); if (pr && price >= pr[0] * m) return m; }
    return 0;
  }
  if (typeof module !== 'undefined' && module.exports) { module.exports = { solve: solve, rate: rate, fits: fits, pricesOf: pricesOf }; return; }

  var root = document.querySelector('[data-plan]');
  if (!root || !window.purchaseCosts || !window.creditCapacity) return;
  function json(id) { return JSON.parse(document.getElementById(id).textContent); }
  var DATA = json('plan-data'), CONF = json('plan-conf'), QR = document.getElementById('plan-conf').dataset.qr;
  var ENV = { conf: CONF, cap: json('cap-rules'), buy: window.purchaseCosts, credit: window.creditCapacity };
  var KEY = 'sz-plan', NB = '\u00a0', MAXP = 5, SHOW = 10, STEPS = ['Budżet', 'Metraż', 'Okolica', 'Kompromisy', 'Twój plan'];
  function $(s, el) { return (el || document).querySelector(s); }
  function $$(s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); }
  function esc(t) { return String(t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function fmt(n) {
    n = Math.round(n);
    var s = String(Math.abs(n));
    if (s.length > 4) s = s.replace(/\B(?=(\d{3})+(?!\d))/g, NB);
    return (n < 0 ? '−' : '') + s;
  }
  function zl(n) { return fmt(n) + NB + 'zł'; }
  function tys(n) { return fmt(n / 1000) + NB + 'tys.' + NB + 'zł'; }
  function pct(n) { return String(n).replace('.', ',') + '%'; }
  function rata(n) { return 'ok. ' + zl(Math.round(n / 10) * 10); }
  function form(n, one, few, many) { var d = n % 10, h = n % 100; return n + NB + (n === 1 ? one : d >= 2 && d <= 4 && (h < 12 || h > 14) ? few : many); }
  function out(k, v) { $$('[data-out="' + k + '"]').forEach(function (e) { e.textContent = v; }); }

  var NUM = { savings: [0, 20000000], income: [0, 1000000], debts: [0, 1000000], inst: [0, 1000000], reserve: [0, 20000000], reno: [0, 5000000], rate: [0.1, 25], years: [5, 35], agent: [0, 10], m2: [15, 200] };
  var SET = { adults: [1, 2], kids: [0, 1, 2, 3, 4], down: [10, 20], market: ['all', 'wtorny', 'pierwotny'], level: ['d', 'o'], city: DATA.map(function (c) { return c.slug; }) };
  var BLANK = { debts: 1, inst: 1, reserve: 1, agent: 1 };  // zero pokazujemy jako puste pole
  var start = { savings: 180000, income: 12000, adults: 2, kids: 0, first: 1, debts: 0, inst: 0, reserve: 0, reno: null, down: 20, rate: CONF.rate, years: CONF.years, agent: CONF.agent, m2: 50, market: 'all', city: CONF.city, level: '', picks: [] };
  var s = {}, step = 1, touched = false, hide = false, opened = {}, res, rows;
  function reset() { Object.keys(start).forEach(function (k) { s[k] = k === 'picks' ? [] : start[k]; }); }
  reset();
  try {
    var old = JSON.parse(localStorage.getItem(KEY) || 'null');
    if (old && typeof old === 'object') {
      Object.keys(NUM).forEach(function (k) { var v = old[k]; if (typeof v === 'number' && v >= NUM[k][0] && v <= NUM[k][1]) s[k] = v; });
      Object.keys(SET).forEach(function (k) { if (SET[k].indexOf(old[k]) >= 0) s[k] = old[k]; });
      s.m2 = Math.round(s.m2); s.years = Math.round(s.years);
      s.first = old.first ? 1 : 0;
      if (Array.isArray(old.picks)) s.picks = old.picks.filter(function (k) { return !!find(k); }).slice(0, MAXP);
      step = Math.min(5, Math.max(1, Math.round(+old.step) || 1)); touched = true;
    }
  } catch (e) { /* brak dostępu do pamięci – plan działa bez zapisu */ }
  function store() {
    if (!touched) return;
    var o = {}; for (var k in s) o[k] = s[k];
    o.step = step;
    try { localStorage.setItem(KEY, JSON.stringify(o)); } catch (e) { /* jw. */ }
  }
  function city(slug) { return DATA.filter(function (c) { return c.slug === (slug || s.city); })[0]; }
  function find(k) { for (var i = 0; i < DATA.length; i++) for (var j = 0; j < DATA[i].areas.length; j++) if (DATA[i].areas[j].k === k) return { c: DATA[i], a: DATA[i].areas[j] }; return null; }
  function level() {
    var c = city(), has = function (d) { return c.areas.some(function (a) { return a.d === d; }); }, want = s.level || c.main;
    return want === 'd' && !has(1) ? 'o' : want === 'o' && !has(0) ? 'd' : want;
  }
  function areasOf() { var d = level() === 'd' ? 1 : 0; return city().areas.filter(function (a) { return a.d === d; }); }
  function withS(extra) { var p = {}, k; for (k in s) p[k] = s[k]; for (k in extra || {}) p[k] = extra[k]; return p; }
  function yes(list) { return list.filter(function (r) { return r.st === 'yes'; }); }
  function picked() {
    return s.picks.map(find).filter(Boolean).map(function (f) {
      var pr = pricesOf(f.a, s.market, s.m2);
      return { c: f.c, a: f.a, pr: pr, st: pr ? statusOf(res.price, s.m2, pr) : null, cost: pr ? pr[0] * s.m2 : 0, low: pr ? pr[1] * s.m2 : 0 };
    });
  }
  var ST = { yes: 'w budżecie', edge: 'na styk', no: 'za drogo' };
  var MK = { all: 'nowe lub używane', wtorny: 'używane', pierwotny: 'od dewelopera' };

  function fill(except) {
    $$('[data-in]', root).forEach(function (e) {
      var k = e.dataset.in;
      if (e.type === 'checkbox') e.checked = !!s[k];
      else if (e !== except) e.value = s[k] === null || (BLANK[k] && !s[k]) ? '' : s[k];
    });
    $$('[data-set]', root).forEach(function (b) { var k = b.dataset.set, v = k === 'level' ? level() : s[k]; b.setAttribute('aria-pressed', String(v) === b.dataset.val ? 'true' : 'false'); });
  }

  /* krok 1 */
  function renderBudget() {
    out('price', res.price ? zl(res.price) : '–'); out('price2', res.price ? tys(res.price) : 'swój budżet');
    var parts = [['own', res.loan ? 'wkład własny' : 'cena mieszkania', res.own], ['fees', 'koszty zakupu', res.fees], ['reno', s.market === 'pierwotny' ? 'wykończenie i meble' : 'remont i meble', res.reno], ['left', 'zostaje', res.left]];
    $('[data-flow]').innerHTML = !res.price ? '' : '<div class="pz-two"><div><span>Kredyt</span><b>' + zl(res.loan) + '</b><small>' + (res.loan ? 'rata ' + rata(res.inst) + ' przez ' + form(s.years, 'rok', 'lata', 'lat') + (res.dear ? ', oprocentowanie ' + pct(res.rate) : '') : 'kupujesz za gotówkę') + '</small></div><div><span>Twoja gotówka</span><b>' + zl(res.cash) + '</b><small>z ' + zl(res.have) + (s.reserve ? ' bez rezerwy' : ' oszczędności') + '</small></div></div>' +
      '<div class="pz-bar" aria-hidden="true">' + parts.map(function (x) { return '<i class="' + x[0] + '" style="width:' + (x[2] / Math.max(res.have, 1) * 100).toFixed(2) + '%"></i>'; }).join('') + '</div>' +
      '<ul class="pz-leg">' + parts.filter(function (x) { return x[2] >= 1; }).map(function (x) { return '<li><i class="' + x[0] + '"></i>' + x[1] + ' <b>' + zl(x[2]) + '</b></li>'; }).join('') + '</ul>';
    $('[data-down]').hidden = res.limit === 'none' || res.limit === 'cash';
    [10, 20].forEach(function (d) { var r = solve(withS({ down: d }), ENV); out('down' + d, r.price ? 'do ' + tys(r.price) : 'za mało gotówki'); });
    out('whyT', { none: 'Brakuje gotówki na koszty.', cash: 'Zakup za gotówkę.', own: 'Ogranicza Cię gotówka, nie dochód.', inst: 'Ogranicza Cię najwyższa rata.', both: 'Ogranicza Cię zdolność kredytowa.' }[res.limit]);
    out('why', {
      none: 'Przy tych danych oszczędności nie wystarczą na koszty zakupu i ' + (s.market === 'pierwotny' ? 'wykończenie' : 'remont') + ' (' + zl(res.reno) + '). Zmień kwotę remontu w dokładniejszych ustawieniach albo zwiększ oszczędności.',
      cash: s.income ? 'Przy tym dochodzie nie zostaje nic na ratę, więc liczymy zakup za gotówkę.' : 'Liczymy zakup za gotówkę, bez kredytu.',
      own: 'Po kosztach zakupu i remoncie zostaje Ci ' + zl(res.own) + ', czyli ' + fmt(res.own / res.price * 100) + '% ceny. ' + (s.down === 20 ? 'Przy wkładzie 20% wyższy dochód nie podniesie budżetu. Zrobi to wkład 10%, większe oszczędności albo tańszy remont.' : (res.dear ? 'To najniższy wkład, jaki przyjmują banki. ' : '') + 'Budżet podniosą większe oszczędności albo tańszy remont.'),
      inst: 'W ustawieniach wpisujesz najwyżej ' + zl(s.inst) + ' miesięcznie.',
      both: 'Przy tym dochodzie bank pożyczy ok. ' + tys(Math.round(res.cap / 1e4) * 1e4) + '. Budżet podniesie wyższy dochód, spłata innych rat albo większe oszczędności. Jeśli wolisz niższą ratę, ustaw ją w dokładniejszych ustawieniach.'
    }[res.limit]);
  }

  /* krok 2 */
  function renderCities() {
    var list = DATA.map(function (c) { return { c: c, m: res.price ? fits(c, res.price, s.market, 200) : 0, pr: pricesOf(c, s.market, s.m2) }; }).sort(function (a, b) { return b.m - a.m; });
    var top = list[0].m || 1;
    $('[data-cities]').innerHTML = list.map(function (x) {
      return '<button type="button" data-set="city" data-val="' + x.c.slug + '" aria-pressed="' + (x.c.slug === s.city) + '"><span>' + esc(x.c.name) + '</span><i aria-hidden="true"><u style="width:' + (x.m / top * 100).toFixed(1) + '%"></u></i><b>' + (x.m ? (x.m >= 200 ? 'ponad 200' : x.m) + NB + 'm²' : 'mniej niż 15' + NB + 'm²') + '</b></button>';
    }).join('');
  }

  /* krok 3 */
  function areaRow(r) {
    var on = s.picks.indexOf(r.a.k) >= 0;
    return '<li><button type="button" class="pz-a ' + r.st + '" data-pick="' + r.a.k + '" aria-pressed="' + on + '"><span class="n"><b>' + esc(r.a.t) + '</b><small>' + (r.a.o ? esc(r.a.o) + ' · ' : '') + form(r.a.n, 'transakcja', 'transakcje', 'transakcji') + (r.a.c ? ' · większość w jednej inwestycji' : '') + '</small></span><span class="v"><b>' + tys(r.cost) + '</b><small>' + (r.st === 'yes' ? 'typowa cena' : 'brakuje ' + tys(Math.max(1000, r.cost - res.price))) + '</small></span></button></li>';
  }
  function group(id, title, note, list) {
    if (!list.length) return '';
    var all = opened[id], cut = all ? list : list.slice(0, SHOW);
    return '<section class="pz-g ' + id + '"><h3>' + title + ' <span>' + list.length + '</span></h3><p>' + note + '</p><ul>' + cut.map(areaRow).join('') + '</ul>' +
      (list.length > cut.length ? '<button type="button" class="btn-o" data-open="' + id + '">Pokaż wszystkie: ' + list.length + '</button>' : '') + '</section>';
  }
  function renderAreas() {
    var c = city(), y = yes(rows).sort(function (a, b) { return b.cost - a.cost; }), word = level() === 'd' ? ['dzielnica', 'dzielnice', 'dzielnic'] : ['osiedle', 'osiedla', 'osiedli'];
    var e = rows.filter(function (r) { return r.st === 'edge'; }).sort(function (a, b) { return a.cost - b.cost; });
    var n = rows.filter(function (r) { return r.st === 'no'; }).sort(function (a, b) { return a.cost - b.cost; });
    out('areasSay', !res.price ? 'Najpierw ustal budżet w pierwszym kroku.' : !rows.length ? 'Za mało transakcji tego rodzaju, żeby porównać okolice. Zmień rynek albo miasto.'
      : y.length ? 'W budżecie ' + tys(res.price) + ' przy ' + s.m2 + ' m² masz ' + form(y.length, 'dzielnica' === word[0] ? 'dzielnicę' : word[0], word[1], word[2]) + ' ' + c.loc + '. Zaznacz do ' + MAXP + ' okolic, które Ci się podobają.'
        : 'Żadna okolica ' + c.loc + ' nie mieści się w budżecie ' + tys(res.price) + ' przy ' + s.m2 + ' m². Zaznacz te, na których Ci zależy, a w następnym kroku pokażemy, co zmienić.');
    $('[data-areas]').innerHTML = !res.price ? '' : group('yes', 'W budżecie', 'Co najmniej połowa mieszkań sprzedała się za tyle albo taniej.', y) + group('edge', 'Na styk', 'Zdarzają się mieszkania w tej cenie, ale większość jest droższa.', e) + group('no', 'Za drogo', 'Od najbliższych Twojemu budżetowi.', n);
    $('[data-levels]').hidden = !c.areas.some(function (a) { return a.d; }) || !c.areas.some(function (a) { return !a.d; });
    $('[data-map-link]').href = '/gdzie-mnie-stac/?miasto=' + c.slug + '&budzet=' + Math.min(5e6, Math.max(1e5, res.price)) + '&metraz=' + s.m2 + '&rynek=' + s.market + '&poziom=' + (level() === 'd' ? 'dzielnica' : 'osiedle');
  }

  /* krok 4 */
  function options() {
    var base = yes(rows), have = {}, list = [], c = [];
    base.forEach(function (r) { have[r.a.k] = 1; });
    [5, 10].forEach(function (d) { if (s.m2 - d >= 20) c.push([d + ' m² mniej', 'czyli ' + (s.m2 - d) + ' m²', { m2: s.m2 - d }]); });
    if (s.down === 20 && res.limit === 'own') c.push(['Wkład 10% zamiast 20%', 'większość banków się zgadza, ale zwykle drożej', { down: 10 }]);
    if (res.reno >= 10000 && s.market !== 'pierwotny') c.push(['Remont odłożony na później', 'mieszkanie gotowe do zamieszkania', { reno: 0 }]);
    if (s.agent && s.market !== 'pierwotny') c.push(['Zakup bez pośrednika', 'oferty bezpośrednie', { agent: 0 }]);
    if (s.debts) c.push(['Spłata innych rat', zl(s.debts) + ' miesięcznie', { debts: 0 }]);
    if (s.inst && res.limit === 'inst') c.push(['Rata wyższa o 300 zł', 'czyli ' + zl(s.inst + 300), { inst: s.inst + 300 }]);
    c.push(['20 tys. zł więcej oszczędności', 'np. pomoc rodziny albo pół roku odkładania', { savings: s.savings + 20000 }]);
    if (s.market !== 'wtorny') c.push(['Tylko używane', 'bez nowych mieszkań', { market: 'wtorny' }]);
    if (s.market !== 'pierwotny') c.push(['Tylko od dewelopera', 'z wykończeniem od zera', { market: 'pierwotny' }]);
    c.forEach(function (x) {
      var p = withS(x[2]), r = solve(p, ENV), y = yes(rate(areasOf(), r.price, p)), fresh = y.filter(function (z) { return !have[z.a.k]; }).sort(function (a, b) { return b.a.n - a.a.n; });
      list.push({ t: x[0], d: x[1] + (Math.abs(r.inst - res.inst) >= 100 ? ', rata ' + rata(r.inst) : ''), set: x[2], price: r.price, gain: y.length - base.length, fresh: fresh });
    });
    return list.sort(function (a, b) { return b.gain - a.gain || b.price - a.price; });
  }
  var offered = [];
  function renderTrade() {
    var p = picked(), html = '';
    if (!res.price) { $('[data-picks]').innerHTML = '<p class="pz-say">Najpierw ustal budżet w pierwszym kroku.</p>'; $('[data-trade]').innerHTML = ''; return; }
    if (p.length) html = '<h3 class="pz-h">Wybrane okolice</h3><ul class="pz-pk">' + p.map(function (x) {
      var m = x.st && x.st !== 'yes' ? fits(x.a, res.price, s.market, s.m2 - 1) : 0;
      return '<li class="' + (x.st || '') + '"><b>' + esc(x.a.t) + (x.c.slug !== s.city ? ', ' + esc(x.c.name) : '') + '</b><span>' + (!x.st ? 'Za mało transakcji tego rodzaju, żeby podać cenę.' : x.st === 'yes' ? 'Mieści się w budżecie. Typowa cena ' + tys(x.cost) + '.'
        : 'Do typowej ceny brakuje ' + tys(Math.max(1000, x.cost - res.price)) + '. ' + (m ? 'W budżecie zmieści się tu ok. ' + m + ' m².' : 'Nawet kawalerka jest tu zwykle droższa.') ) + '</span></li>';
    }).join('') + '</ul>';
    else html = '<p class="pz-say">Nie masz jeszcze wybranych okolic. Możesz wrócić do poprzedniego kroku i je zaznaczyć.</p>';
    $('[data-picks]').innerHTML = html;
    offered = options();
    var good = offered.filter(function (o) { return o.gain > 0; }), rest = offered.filter(function (o) { return o.gain <= 0; });
    function li(o) {
      var i = offered.indexOf(o), names = o.fresh.slice(0, 3).map(function (z) { return esc(z.a.t); }).join(', ') + (o.fresh.length > 3 ? ' i inne' : '');
      return '<li><div><b>' + o.t + '</b><small>' + o.d + '</small></div><div class="g"><b>' + (o.gain > 0 ? '+' + form(o.gain, 'okolica', 'okolice', 'okolic') : o.gain < 0 ? '−' + form(-o.gain, 'okolica', 'okolice', 'okolic') : 'bez zmian') + '</b><small>' + (names ? 'dochodzi: ' + names : 'budżet ' + tys(o.price)) + '</small></div><button type="button" class="btn-o" data-use="' + i + '" aria-label="Zastosuj: ' + o.t + '">Zastosuj</button></li>';
    }
    $('[data-trade]').innerHTML = '<h3 class="pz-h">' + (good.length ? 'To powiększy Twój wybór' : 'Te zmiany nie powiększą wyboru') + '</h3><p class="cap-13">Liczymy ' + (level() === 'd' ? 'dzielnice' : 'osiedla') + ' ' + esc(city().loc) + ' w budżecie. Teraz jest ich ' + yes(rows).length + ' z ' + rows.length + '. Każdą zmianę liczymy osobno.</p><ul class="pz-tr">' + good.map(li).join('') + '</ul>' +
      (rest.length ? (good.length ? '<details class="pz-rest"><summary>Zmiany, które nie powiększą wyboru</summary>' : '') + '<ul class="pz-tr">' + rest.map(li).join('') + '</ul>' + (good.length ? '</details>' : '') : '');
  }

  /* krok 5 i PDF */
  var TODO = ['Sprawdź zdolność w co najmniej dwóch bankach, zanim wpłacisz zadatek.', 'Porównaj cenę każdej oferty z cenami z aktów: sprzedanoza.pl/sprawdz-cene', 'Zapytaj o czynsz, fundusz remontowy i planowane remonty budynku.',
    'Obejrzyj mieszkanie drugi raz, o innej porze dnia.', 'Przeczytaj księgę wieczystą: właściciel, hipoteki, roszczenia.', 'Ustal na piśmie, co stanie się z zadatkiem, jeśli bank odmówi kredytu.'];
  // oferty z porównywarki (offers.js, „sz-oferty”) – tylko do odczytu
  function readOffers() {
    try {
      var l = (JSON.parse(localStorage.getItem('sz-oferty') || 'null') || {}).list;
      return Array.isArray(l) ? l.filter(function (o) { return o && o.price > 0 && o.m2 > 0 && o.name; }).slice(0, 4) : [];
    } catch (e) { return []; }
  }
  function renderSheet() {
    var offers = readOffers();
    $('[data-off-say]').textContent = offers.length ? 'W planie ' + (offers.length === 1 ? 'jest 1 oferta' : 'są ' + offers.length + ' oferty') + ' z porównywarki.' + (hide ? ' Przy ukrytym budżecie nie pokazujemy ich w pliku.' : '') : 'Masz już ogłoszenia na oku? Wklej je, a zestawimy ceny i pełny koszt. Oferty trafią też do planu.';
    var p = picked(), c = city(), d = new Date(), day = ('0' + d.getDate()).slice(-2) + '.' + ('0' + (d.getMonth() + 1)).slice(-2) + '.' + d.getFullYear();
    function kv(k, v, n) { return '<div><dt>' + k + '</dt><dd>' + v + (n ? '<small>' + n + '</small>' : '') + '</dd></div>'; }
    var until = {}, src; p.forEach(function (x) { until[x.c.name] = x.c.until; }); if (!p.length) until[c.name] = c.until;
    src = Object.keys(until).map(function (k) { return k + ' do ' + until[k]; }).join(', ');
    var html = '<header><div><div class="pz-brand">SprzedanoZa<span>.pl</span></div><h3>Plan zakupu mieszkania</h3></div><time>' + day + '</time></header>';
    html += '<dl class="pz-key">' + (hide ? '' : kv('Cena mieszkania do', res.price ? zl(res.price) : '–')) + kv('Metraż', 'ok. ' + s.m2 + ' m²') + kv('Rodzaj', MK[s.market]) + kv('Miasto', esc(c.name)) + '</dl>';
    if (!hide && res.price) html += '<section><h4>Pieniądze</h4><table><tbody>' + [['Kredyt', res.loan, res.loan ? 'rata ' + rata(res.inst) + ' przez ' + form(s.years, 'rok', 'lata', 'lat') + ', oprocentowanie ' + pct(res.rate) : 'zakup za gotówkę'], [res.loan ? 'Wkład własny' : 'Cena z własnych pieniędzy', res.own, res.loan ? fmt(res.own / res.price * 100) + '% ceny' : ''],
      ['Koszty zakupu', res.fees, s.market === 'pierwotny' ? 'notariusz, sąd' + (res.loan ? ', bank' : '') : (s.first ? 'notariusz, sąd' : 'podatek PCC, notariusz, sąd') + (res.loan ? ', bank' : '') + (s.agent ? ', pośrednik' : '')], [s.market === 'pierwotny' ? 'Wykończenie i meble' : 'Remont i meble', res.reno, '']].map(function (x) { return '<tr><th scope="row">' + x[0] + '</th><td>' + zl(x[1]) + '</td><td>' + x[2] + '</td></tr>'; }).join('') +
      '<tr class="sum"><th scope="row">Gotówka na start</th><td>' + zl(res.cash) + '</td><td>wkład, koszty i remont</td></tr></tbody></table></section>';
    html += '<section><h4>Okolice</h4>' + (p.length ? '<table class="pz-ar"><thead><tr><th scope="col">Okolica</th><th scope="col">Typowa cena za ' + s.m2 + ' m²</th><th scope="col">Cena metra</th>' + (hide ? '' : '<th scope="col">W Twoim budżecie</th>') + '</tr></thead><tbody>' + p.map(function (x) {
      var m = x.pr && !hide ? fits(x.a, res.price, s.market, 200) : 0;
      return '<tr><th scope="row">' + esc(x.a.t) + '<small>' + esc(x.a.o ? x.a.o + ', ' + x.c.name : x.c.name) + '</small></th>' + (x.pr ? '<td>' + zl(Math.round(x.cost / 1000) * 1000) + '<small>co czwarte poniżej ' + tys(x.low) + '</small></td><td>' + zl(x.pr[0]) + '</td>' + (hide ? '' : '<td>' + (m ? 'ok. ' + m + ' m²' : 'mniej niż 15 m²') + '<small>' + ST[x.st] + '</small></td>') : '<td colspan="' + (hide ? 2 : 3) + '">za mało transakcji</td>') + '</tr>';
    }).join('') + '</tbody></table>' : '<p>Nie wybrano jeszcze okolic. Zaznacz je w kroku „Okolica”.</p>') + '</section>';
    if (!hide && offers.length) html += '<section><h4>Oferty</h4><table class="pz-ar"><thead><tr><th scope="col">Oferta</th><th scope="col">Cena</th><th scope="col">Cena metra</th><th scope="col">Na tle aktów</th></tr></thead><tbody>' + offers.map(function (o) {
      var d = o.res && typeof o.res.diff === 'number' ? Math.round(o.res.diff) : null, over = o.price - res.price;
      return '<tr><th scope="row">' + esc(o.name) + '<small>' + String(o.m2).replace('.', ',') + ' m²' + (o.res && o.res.city ? ', ' + esc(o.res.city) : '') + '</small></th><td>' + zl(o.price) + '<small>' + (!res.price ? '' : over > 0 ? 'ponad budżet o ' + tys(Math.max(1000, over)) : 'w budżecie') + '</small></td><td>' + zl(o.price / o.m2) + '</td><td>' + (d === null ? 'brak porównania' : d === 0 ? 'jak mediana' : (d > 0 ? '+' : '−') + Math.abs(d) + '%<small>' + (d > 0 ? 'powyżej mediany' : 'poniżej mediany') + '</small>') + '</td></tr>';
    }).join('') + '</tbody></table></section>';
    if (!hide && res.price) {
      var good = options().filter(function (o) { return o.gain > 0; }).slice(0, 3);
      if (good.length) html += '<section><h4>Co powiększy wybór</h4><ul class="pz-li">' + good.map(function (o) { return '<li><b>' + o.t + '</b>: ' + form(o.gain, 'okolica', 'okolice', 'okolic') + ' więcej w budżecie' + (o.fresh.length ? ', np. ' + o.fresh.slice(0, 2).map(function (z) { return esc(z.a.t); }).join(' i ') : '') + '</li>'; }).join('') + '</ul></section>';
    }
    html += '<section><h4>Zanim podpiszesz umowę</h4><ul class="pz-todo">' + TODO.map(function (x) { return '<li>' + x + '</li>'; }).join('') + '</ul></section>';
    html += '<footer><img src="' + QR + '" width="76" height="76" alt="Kod QR do planu na SprzedanoZa.pl"><p>Ceny: mediany z aktów notarialnych z 12 miesięcy (' + esc(src) + '), Rejestr Cen Nieruchomości.' + (hide ? '' : ' Budżet to szacunek, a nie decyzja banku ani porada kredytowa.') + '<br><b>sprzedanoza.pl/plan-zakupu</b></p></footer>';
    $('[data-sheet]').innerHTML = html;
  }

  /* karta z boku */
  function figure() {
    var W = 10, n = s.m2, f = Math.floor(n / W), r = n % W, h = f + (r ? 1 : 0), k = h > 12 ? 20 : 10, g = '';
    if (k === 20) { W = 20; f = Math.floor(n / W); r = n % W; h = f + (r ? 1 : 0); }
    for (var x = 1; x < W; x++) g += 'M' + x + ' 0V' + (x <= r || !r ? h : f);
    for (var y = 1; y < h; y++) g += 'M0 ' + y + 'H' + (y < f || (y === f && !r) ? W : y === f ? W : r);
    var o = r ? 'M0 0H' + W + 'V' + f + 'H' + r + 'V' + h + 'H0Z' : 'M0 0H' + W + 'V' + h + 'H0Z', e = $('[data-figure]');
    e.setAttribute('viewBox', '-.3 -.3 ' + (W + .6) + ' ' + (h + .6)); e.setAttribute('aria-label', 'Metraż ' + n + ' m²');
    e.innerHTML = '<path class="fl" d="' + o + '"/><path class="gr" d="' + g + '"/><path class="wl" d="' + o + '"/>';
  }
  function renderSide() {
    var names = s.picks.map(find).filter(Boolean).map(function (f) { return esc(f.a.t); });
    var list = [['Cena do', res.price ? zl(res.price) : '–'], ['Rata', res.loan ? rata(res.inst) : '–'], ['Metraż', s.m2 + ' m², ' + MK[s.market]], [esc(city().name), names.length ? names.join(', ') : step > 2 ? 'wybierz okolice' : yes(rows).length + ' z ' + rows.length + ' okolic w budżecie']];
    $('[data-side]').innerHTML = list.map(function (x) { return '<div><dt>' + x[0] + '</dt><dd>' + x[1] + '</dd></div>'; }).join('');
    var nav = [res.price ? 'do ' + tys(res.price) : 'do uzupełnienia', s.m2 + ' m²', names.length ? form(names.length, 'okolica', 'okolice', 'okolic') : city().name, 'większy wybór', 'zapis do PDF'];
    nav.forEach(function (t, i) { $('[data-nav="' + (i + 1) + '"]').textContent = t; });
  }

  function render() {
    res = solve(s, ENV); rows = rate(areasOf(), res.price, s);
    renderBudget(); figure(); renderSide();
    if (step === 2) renderCities();
    if (step === 3) renderAreas();
    if (step === 4) renderTrade();
    renderSheet(); store();
  }
  function show(n, move) {
    step = n;
    $$('[data-step]').forEach(function (e) { e.hidden = +e.dataset.step !== n; });
    $$('[data-go]').forEach(function (b) { if (+b.dataset.go === n) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current'); b.parentNode.classList.toggle('done', +b.dataset.go < n); });
    $('[data-back]').hidden = n === 1;
    var nx = $('[data-next]'); nx.hidden = n === 5; if (n < 5) nx.textContent = 'Dalej: ' + (n === 4 ? 'twój plan' : STEPS[n].toLowerCase());
    fill(); render();
    if (move) { var h = $('#k' + n); h.focus({ preventScroll: true }); $('[data-nav-steps]').scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); }
  }
  function go(n) { if (n === step) return; touched = true; history.pushState({ plan: n }, '', '#krok-' + n); show(n, true); }
  function change(except) { touched = true; fill(except); render(); }

  $$('[data-in]', root).forEach(function (e) {
    var k = e.dataset.in;
    if (e.type === 'checkbox') { e.addEventListener('change', function () { s[k] = +e.checked; change(); }); return; }
    e.addEventListener('input', function () {
      if (e.value === '' && (BLANK[k] || k === 'reno')) { s[k] = k === 'reno' ? null : 0; change(e); return; }
      var v = parseFloat(e.value);
      if (isNaN(v) || v < NUM[k][0] || v > NUM[k][1]) return;
      s[k] = k === 'm2' || k === 'years' ? Math.round(v) : v; change(e);
    });
    e.addEventListener('change', function () {
      var v = parseFloat(e.value);
      if (!isNaN(v)) { v = Math.min(NUM[k][1], Math.max(NUM[k][0], v)); s[k] = k === 'm2' || k === 'years' ? Math.round(v) : v; change(); } else fill();
    });
  });
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest('button');
    if (!b) return;
    var d = b.dataset, i;
    if (d.go) go(+d.go);
    else if (!root.contains(b)) return;
    else if (d.set) { s[d.set] = typeof start[d.set] === 'number' ? +d.val : d.val; if (d.set === 'city') s.level = ''; opened = {}; refocus(change, '[data-set="' + d.set + '"][data-val="' + d.val + '"]', b); }
    else if (d.pick) {
      i = s.picks.indexOf(d.pick);
      if (i >= 0) s.picks.splice(i, 1); else if (s.picks.length < MAXP) s.picks.push(d.pick); else { out('areasSay', 'Możesz wybrać najwyżej ' + MAXP + ' okolic. Odznacz jedną, żeby dodać kolejną.'); $('[data-out="areasSay"]').scrollIntoView({ block: 'center' }); return; }
      refocus(change, '[data-pick="' + d.pick + '"]', b);
    }
    else if (d.open) { opened[d.open] = true; i = d.open; renderAreas(); var nextRow = $$('.pz-g.' + i + ' [data-pick]')[SHOW]; if (nextRow) nextRow.focus({ preventScroll: true }); }
    else if (d.use) { var set = offered[+d.use].set; Object.keys(set).forEach(function (k) { s[k] = set[k]; }); change(); $('[data-trade] .pz-h').setAttribute('tabindex', '-1'); $('[data-trade] .pz-h').focus({ preventScroll: true }); }
    else if (b.hasAttribute('data-next')) go(step + 1);
    else if (b.hasAttribute('data-back')) go(step - 1);
    else if (b.hasAttribute('data-print')) print();
    else if (b.hasAttribute('data-clear')) { reset(); touched = false; hide = false; $('[data-hide]').checked = false; try { localStorage.removeItem(KEY); } catch (e) { /* jw. */ } history.replaceState(null, '', location.pathname); show(1, true); }
  });
  // listy budujemy od nowa, więc po kliknięciu przywracamy fokus na ten sam przycisk
  function refocus(fn, sel, b) { var box = b.closest('[data-step]'); fn(); if (!document.contains(b)) { var e = $(sel, box); if (e) e.focus({ preventScroll: true }); } }
  $('[data-hide]').addEventListener('change', function () { hide = this.checked; renderSheet(); });
  var title = document.title;
  window.addEventListener('beforeprint', function () { renderSheet(); document.title = 'Plan zakupu mieszkania ' + city().name + ' ' + new Date().toLocaleDateString('sv-SE'); });
  window.addEventListener('afterprint', function () { document.title = title; });
  window.addEventListener('popstate', function () { var m = /^#krok-([1-5])$/.exec(location.hash); show(m ? +m[1] : 1, false); });

  var m = /^#krok-([1-5])$/.exec(location.hash);
  if (m) step = +m[1];
  if (s.debts || s.inst || s.reserve || s.reno !== null || s.rate !== CONF.rate || s.years !== CONF.years || s.agent !== CONF.agent) $('[data-more]').open = true;
  $('[data-nav-steps]').hidden = false;
  show(step, false);
})();
