/* Kalkulatory kosztów zakupu i opłacalności najmu. Stawki (RULES) przychodzą z serwera – pages/costs.py;
   wzory muszą być takie same jak tam. */
(function () {
  'use strict';
  var rulesEl = document.getElementById('calc-rules');
  if (!rulesEl) return;
  var R = JSON.parse(rulesEl.textContent);
  var NBSP = ' ', MINUS = '−';
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function fmt(n) {
    n = Math.round(n);
    var s = String(Math.abs(n));
    if (s.length > 4) s = s.replace(/\B(?=(\d{3})+(?!\d))/g, NBSP);
    return (n < 0 ? MINUS : '') + s;
  }
  function dec(n, d) { return (n < 0 ? MINUS : '') + Math.abs(n).toFixed(d === undefined ? 1 : d).replace('.', ','); }
  function out(name, val) { $$('[data-out="' + name + '"]').forEach(function (el) { el.textContent = val; }); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  function taksa(v) {
    var fee = 100;
    R.brackets.forEach(function (b) { if (v > b[0]) fee = b[1] + b[2] * (v - b[0]); });
    return Math.min(fee, R.cap);
  }

  function purchaseCosts(price, market, first, mortgage, agent) {
    var vat = 1 + R.vat, half = taksa(price) / 2, copies = R.copies * R.pages * R.copy_page, groups = [], court;
    var wyp = 'Wypisy aktu (' + R.copies + ' × ok. ' + R.pages + ' str.)';
    if (market === 'wtorny') {
      groups.push(['Podatek', [['PCC 2% od ceny' + (first ? ' – zwolnienie: pierwsze mieszkanie' : ''), first ? 0 : Math.round(price * R.pcc)]]]);
      groups.push(['Notariusz (z VAT 23%)', [
        ['Taksa za umowę sprzedaży (połowa stawki maks.)', half * vat],
        ['Wniosek do księgi wieczystej', R.kw_request * vat],
        [wyp, copies * vat]]]);
      court = [['Wpis własności', R.court_ownership]];
    } else {
      groups.push(['Umowa deweloperska – Twoja połowa (z VAT)', [
        ['Taksa (połowa stawki maks.) ÷ 2', half * vat / 2],
        ['Wniosek i wypisy ÷ 2', (R.kw_request + copies) * vat / 2],
        ['Wpis roszczenia do księgi ÷ 2', R.court_claim / 2]]]);
      groups.push(['Umowa przeniesienia własności (z VAT)', [
        ['Taksa (połowa stawki maks.)', half * vat],
        ['Wniosek do księgi wieczystej', R.kw_request * vat],
        [wyp, copies * vat]]]);
      court = [['Założenie księgi wieczystej', R.court_new_kw], ['Wpis własności', R.court_ownership]];
    }
    if (mortgage) court.push(['Wpis hipoteki', R.court_mortgage]);
    groups.push(['Sąd – księga wieczysta', court]);
    if (mortgage) groups.push(['Podatek od hipoteki', [['PCC od hipoteki', R.pcc_mortgage]]]);
    if (agent) groups.push(['Pośrednik', [['Prowizja ' + String(agent).replace('.', ',') + '% + VAT', price * agent / 100 * vat]]]);
    var total = 0;
    groups = groups.map(function (g) {
      var items = g[1].map(function (i) { var a = Math.round(i[1]); total += a; return { label: i[0], amount: a }; });
      return { name: g[0], items: items, sum: Math.round(g[1].reduce(function (s, i) { return s + i[1]; }, 0)) };
    });
    return { groups: groups, total: total, pct: price ? total / price * 100 : 0 };
  }

  function rentTax(income) {
    return Math.min(income, R.rent_tax_limit) * R.rent_tax_low + Math.max(income - R.rent_tax_limit, 0) * R.rent_tax_high;
  }
  function annuity(L, ratePct, years) {
    var i = ratePct / 1200, n = years * 12;
    return i > 0 ? L * i / (1 - Math.pow(1 + i, -n)) : L / n;
  }
  function lata(n) { var d = n % 10, h = n % 100; return n === 1 ? 'rok' : (d >= 2 && d <= 4 && (h < 12 || h > 14) ? 'lata' : 'lat'); }

  /* wspólne: pola, linki z ceną */
  function bindInputs(s, render) {
    var seen = {};
    $$('[data-in]').forEach(function (el) {
      // wartość startowa z pierwszego pola (liczba); suwak zaokrągla do swojego kroku, np. 749 000 → 750 000
      if (!seen[el.dataset.in]) {
        seen[el.dataset.in] = true;
        s[el.dataset.in] = el.type === 'checkbox' ? el.checked : +el.value;
      }
      el.addEventListener(el.type === 'checkbox' ? 'change' : 'input', function () {
        var v = el.type === 'checkbox' ? el.checked : +el.value;
        if (el.type !== 'checkbox' && (el.value === '' || isNaN(v))) return;
        s[el.dataset.in] = v;
        if (el.type !== 'checkbox') $$('[data-in="' + el.dataset.in + '"]').forEach(function (o) { if (o !== el) o.value = v; });
        render(el.dataset.in);
      });
    });
  }
  function priceLinks(price) {
    var map = { rata: '/kalkulatory/rata-kredytu/', najem: '/kalkulatory/oplacalnosc-najmu/', koszty: '/kalkulatory/koszty-zakupu/' };
    $$('[data-link]').forEach(function (a) { a.href = map[a.dataset.link] + '?cena=' + Math.round(price); });
  }

  /* koszty zakupu */
  var costsRoot = document.querySelector('[data-costs]');
  if (costsRoot) {
    var s = { market: 'wtorny' }, agentTouched = false;
    var opts = $$('[data-market-opt]');
    opts.forEach(function (b) { if (b.getAttribute('aria-pressed') === 'true') s.market = b.dataset.marketOpt; });
    var box = costsRoot.querySelector('[data-breakdown]');
    var render = function (changed) {
      if (changed === 'agent') agentTouched = true;
      var r = purchaseCosts(s.price, s.market, s.market === 'wtorny' && s.first, s.mortgage, s.agent);
      out('total', fmt(r.total)); out('pct', dec(r.pct)); out('all', fmt(s.price + r.total));
      out('agentTxt', dec(s.agent) + '%');
      box.innerHTML = r.groups.map(function (g) {
        return '<div class="brk-g"><h3><span>' + esc(g.name) + '</span><span>' + fmt(g.sum) + ' zł</span></h3><ul>' +
          g.items.map(function (i) { return '<li><span>' + esc(i.label) + '</span><span>' + fmt(i.amount) + ' zł</span></li>'; }).join('') + '</ul></div>';
      }).join('');
      $$('[data-only-market]').forEach(function (el) { el.hidden = el.dataset.onlyMarket !== s.market; });
      priceLinks(s.price);
    };
    bindInputs(s, render);
    opts.forEach(function (b) {
      b.addEventListener('click', function () {
        opts.forEach(function (o) { o.setAttribute('aria-pressed', o === b ? 'true' : 'false'); });
        s.market = b.dataset.marketOpt;
        if (!agentTouched) {  // deweloper zwykle bez pośrednika
          s.agent = s.market === 'wtorny' ? 2 : 0;
          $$('[data-in="agent"]').forEach(function (o) { o.value = s.agent; });
        }
        render('market');
      });
    });
    render();
  }

  /* opłacalność najmu */
  var rentRoot = document.querySelector('[data-rent]');
  if (rentRoot) {
    var t = {}, buyTouched = false;
    var renderRent = function (changed) {
      if (changed === 'buy') buyTouched = true;
      if (changed === 'price' && !buyTouched) {
        t.buy = purchaseCosts(t.price, 'wtorny', false, false, 0).total;
        $$('[data-in="buy"]').forEach(function (o) { o.value = t.buy; });
      }
      var income = t.rent * (12 - t.vacancy), tax = rentTax(income), costs = t.admin * t.vacancy + t.other;
      var noi = income - tax - costs, invested = t.price + t.buy + t.reno;
      out('income', fmt(income)); out('tax', fmt(tax)); out('costs', fmt(costs)); out('noi', fmt(noi));
      out('invested', fmt(invested));
      out('gross', t.price ? dec(t.rent * 12 / t.price * 100) : '–');
      out('net', invested ? dec(noi / invested * 100) : '–');
      out('monthly', fmt(noi / 12));
      out('payback', noi > 0 ? dec(invested / noi) : '–');
      out('vacancyTxt', t.vacancy + ' mies.'); out('downTxt', t.down + '%');
      out('rateTxt', dec(t.rate) + '%'); out('yearsTxt', t.years + ' ' + lata(t.years));
      $$('[data-only-mortgage]').forEach(function (el) { el.hidden = !t.mortgage; });
      if (t.mortgage) {
        var loan = t.price * (1 - t.down / 100), inst = annuity(loan, t.rate, t.years);
        var own = t.price * t.down / 100 + t.buy + t.reno, cf = noi / 12 - inst;
        out('inst', fmt(inst)); out('cashflow', (cf > 0 ? '+' : '') + fmt(cf)); out('own', fmt(own));
        out('coc', own ? dec((noi - inst * 12) / own * 100) : '–');
      }
      priceLinks(t.price);
    };
    bindInputs(t, renderRent);
    renderRent();
  }
})();
