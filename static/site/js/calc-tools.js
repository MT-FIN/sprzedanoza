/* Koszty zakupu: window.purchaseCosts dla costs.js i rent.js. Stawki (RULES) przychodzą z serwera – pages/costs.py;
   wzory muszą być takie same jak tam. */
(function () {
  'use strict';
  var rulesEl = document.getElementById('calc-rules');
  if (!rulesEl) return;
  var R = JSON.parse(rulesEl.textContent);

  function taksa(v) {
    var fee = 100;
    R.brackets.forEach(function (b) { if (v > b[0]) fee = b[1] + b[2] * (v - b[0]); });
    return Math.min(fee, R.cap);
  }

  function purchaseCosts(price, market, first, mortgage, agent, off) {
    var vat = 1 + R.vat, half = taksa(price) / 2 * (1 - (off || 0) / 100), copies = R.copies * R.pages * R.copy_page, groups = [], court;
    var stawka = 'połowa stawki maks.' + (off ? ' − ' + String(off).replace('.', ',') + '%' : '');
    var wyp = 'Wypisy aktu (' + R.copies + ' × ok. ' + R.pages + ' str.)';
    if (market === 'wtorny') {
      groups.push(['tax', 'Podatek', [['PCC 2% od ceny' + (first ? ' – zwolnienie: pierwsze mieszkanie' : ''), first ? 0 : Math.round(price * R.pcc)]]]);
      groups.push(['notary', 'Notariusz (z VAT 23%)', [
        ['Taksa za umowę sprzedaży (' + stawka + ')', half * vat],
        ['Wniosek do księgi wieczystej', R.kw_request * vat],
        [wyp, copies * vat]]]);
      court = [['Wpis własności', R.court_ownership]];
    } else {
      groups.push(['dev', 'Umowa deweloperska – Twoja połowa (z VAT)', [
        ['Taksa (' + stawka + ') ÷ 2', half * vat / 2],
        ['Wniosek i wypisy ÷ 2', (R.kw_request + copies) * vat / 2],
        ['Wpis roszczenia do księgi ÷ 2', R.court_claim / 2]]]);
      groups.push(['notary', 'Umowa przeniesienia własności (z VAT)', [
        ['Taksa (' + stawka + ')', half * vat],
        ['Wniosek do księgi wieczystej', R.kw_request * vat],
        [wyp, copies * vat]]]);
      court = [['Założenie księgi wieczystej', R.court_new_kw], ['Wpis własności', R.court_ownership]];
    }
    if (mortgage) court.push(['Wpis hipoteki', R.court_mortgage]);
    groups.push(['court', 'Sąd – księga wieczysta', court]);
    if (mortgage) groups.push(['mtax', 'Podatek od hipoteki', [['PCC od hipoteki', R.pcc_mortgage]]]);
    if (agent) groups.push(['agent', 'Pośrednik', [['Prowizja ' + String(agent).replace('.', ',') + '% + VAT', price * agent / 100 * vat]]]);
    var total = 0;
    groups = groups.map(function (g) {
      var items = g[2].map(function (i) { var a = Math.round(i[1]); total += a; return { label: i[0], amount: a }; });
      return { key: g[0], name: g[1], items: items, sum: items.reduce(function (s, i) { return s + i.amount; }, 0) };
    });
    return { groups: groups, total: total, pct: price ? total / price * 100 : 0 };
  }

  window.purchaseCosts = purchaseCosts;  // korzysta z tego rent.js
})();
