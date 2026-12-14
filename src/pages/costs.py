"""Koszty zakupu mieszkania i opłacalność najmu: stawki i obliczenia.

Stawki są tylko tutaj. Szablon przekazuje RULES do przeglądarki (calc-tools.js liczy tak samo),
a serwer wylicza wynik startowy, widoczny także bez JavaScriptu.

Źródła (sprawdzone 8.12.2026):
- Taksa notarialna: rozporządzenie MS z 28.06.2004 (tekst jedn. Dz.U. 2024 poz. 1566) ze zmianą
  Dz.U. 2026 poz. 1370 (od 5.11.2026). § 3 – progi; § 6 pkt 15a, 16, 19 – połowa stawki za umowę deweloperską,
  umowę przeniesienia własności lokalu i umowę sprzedaży lokalu mieszkalnego; § 12 – wypis 12 zł za stronę (1–10);
  § 15c – wniosek o wpis w KW 300 zł. Do taksy dolicza się VAT 23%. To stawki maksymalne.
- Opłaty sądowe: ustawa o kosztach sądowych w sprawach cywilnych (tekst jedn. Dz.U. 2025 poz. 1228):
  art. 42 – wpis własności i hipoteki po 200 zł; art. 43 pkt 3 – wpis roszczenia 150 zł;
  art. 44 ust. 1 pkt 1 i art. 45 – założenie KW 100 zł niezależnie od wpisu własności.
- Ustawa deweloperska (tekst jedn. Dz.U. 2026 poz. 880) art. 40 ust. 2 – koszty notariusza, wypisów i sądu
  przy umowie deweloperskiej po połowie: deweloper i nabywca.
- PCC: 2% ceny na rynku wtórnym (ustawa o PCC art. 7 ust. 1 pkt 1 lit. a); zwolnienie przy pierwszym
  mieszkaniu (art. 9 pkt 17); hipoteka o wysokości nieustalonej 19 zł (art. 7 ust. 1 pkt 7 lit. b).
- Ryczałt od najmu prywatnego: 8,5% do 100 000 zł przychodu rocznie, 12,5% od nadwyżki.
"""

RULES = {
    # [od wartości, stała kwota, stawka od nadwyżki] – § 3, ostatni próg z nowelizacji 2026
    "brackets": [[0, 100, 0], [3000, 100, 0.03], [10000, 310, 0.02], [30000, 710, 0.01],
                 [60000, 1010, 0.004], [1000000, 4770, 0.002], [2000000, 6770, 0.0025],
                 [5000000, 14270, 0.0015]],
    "cap": 25000,
    "vat": 0.23,
    "pcc": 0.02,
    "pcc_mortgage": 19,
    "kw_request": 300,
    "copy_page": 12,
    "copies": 3,     # założenie: 3 wypisy aktu po ok. 8 stron
    "pages": 8,
    "court_ownership": 200,
    "court_mortgage": 200,
    "court_new_kw": 100,
    "court_claim": 150,
    "rent_tax_limit": 100000,
    "rent_tax_low": 0.085,
    "rent_tax_high": 0.125,
}


def taksa(value, rules=RULES):
    """Maksymalna taksa z § 3 (netto)."""
    fee = 100
    for start, base, rate in rules["brackets"]:
        if value > start:
            fee = base + rate * (value - start)
    return min(fee, rules["cap"])


def purchase_costs(price, market="wtorny", first_home=False, mortgage=False, agent_pct=0.0, rules=RULES):
    """Koszty zakupu po stronie kupującego. Zwraca listę grup z pozycjami i sumę."""
    vat = 1 + rules["vat"]
    half = taksa(price, rules) / 2
    copies = rules["copies"] * rules["pages"] * rules["copy_page"]
    groups = []
    if market == "wtorny":
        pcc = 0 if first_home else round(price * rules["pcc"])
        groups.append(("Podatek", [
            ("PCC 2% od ceny" + (" – zwolnienie: pierwsze mieszkanie" if first_home else ""), pcc)]))
        groups.append(("Notariusz (z VAT 23%)", [
            ("Taksa za umowę sprzedaży (połowa stawki maks.)", half * vat),
            ("Wniosek do księgi wieczystej", rules["kw_request"] * vat),
            (f"Wypisy aktu ({rules['copies']} × ok. {rules['pages']} str.)", copies * vat),
        ]))
        court = [("Wpis własności", rules["court_ownership"])]
    else:
        groups.append(("Umowa deweloperska – Twoja połowa (z VAT)", [
            ("Taksa (połowa stawki maks.) ÷ 2", half * vat / 2),
            ("Wniosek i wypisy ÷ 2", (rules["kw_request"] + copies) * vat / 2),
            ("Wpis roszczenia do księgi ÷ 2", rules["court_claim"] / 2),
        ]))
        groups.append(("Umowa przeniesienia własności (z VAT)", [
            ("Taksa (połowa stawki maks.)", half * vat),
            ("Wniosek do księgi wieczystej", rules["kw_request"] * vat),
            (f"Wypisy aktu ({rules['copies']} × ok. {rules['pages']} str.)", copies * vat),
        ]))
        court = [("Założenie księgi wieczystej", rules["court_new_kw"]),
                 ("Wpis własności", rules["court_ownership"])]
    if mortgage:
        court.append(("Wpis hipoteki", rules["court_mortgage"]))
    groups.append(("Sąd – księga wieczysta", court))
    if mortgage:
        groups.append(("Podatek od hipoteki", [("PCC od hipoteki", rules["pcc_mortgage"])]))
    if agent_pct:
        groups.append(("Pośrednik", [(f"Prowizja {agent_pct:g}% + VAT".replace(".", ","),
                                      price * agent_pct / 100 * vat)]))
    out = [{"name": g, "items": [{"label": label, "amount": round(a)} for label, a in items],
            "sum": round(sum(a for _, a in items))} for g, items in groups]
    total = sum(i["amount"] for g in out for i in g["items"])
    return {"groups": out, "total": total, "pct": total / price * 100 if price else 0}


def rent_tax(income, rules=RULES):
    limit = rules["rent_tax_limit"]
    return min(income, limit) * rules["rent_tax_low"] + max(income - limit, 0) * rules["rent_tax_high"]


def annuity(loan, rate_pct, years):
    i, n = rate_pct / 1200, years * 12
    return loan * i / (1 - (1 + i) ** -n) if i > 0 else loan / n


CAPACITY_DSTI = 0.4  # rata do 40% dochodu netto (uproszczenie; banki liczą indywidualnie)
CAPACITY_DOWN = 0.2  # wkład własny przyjęty do przeliczenia kredytu na cenę mieszkania


def credit_capacity(income, other, rate_pct, years):
    """Uproszczona zdolność: maksymalna rata, kwota kredytu i cena mieszkania przy wkładzie 20%.
    Ten sam wzór liczy calc.js – przy zmianie poprawić oba miejsca."""
    inst = max(0.0, CAPACITY_DSTI * income - other)
    i, n = rate_pct / 1200, years * 12
    loan = inst * (1 - (1 + i) ** -n) / i if i > 0 else inst * n
    return {"inst": inst, "loan": loan, "budget": loan / (1 - CAPACITY_DOWN)}


def rent_metrics(price, buy_costs, renovation, rent, admin, vacancy, other, mortgage=False, down=20,
                 rate=7.0, years=25, rules=RULES):
    """Opłacalność najmu w pierwszym roku. Czynsz administracyjny płaci najemca, właściciel – w pustostanie."""
    income = rent * (12 - vacancy)
    tax = rent_tax(income, rules)
    costs = admin * vacancy + other
    noi = income - tax - costs
    invested = price + buy_costs + renovation
    out = {
        "income": income, "tax": tax, "costs": costs, "noi": noi, "invested": invested,
        "gross": rent * 12 / price * 100 if price else 0,
        "net": noi / invested * 100 if invested else 0,
        "payback": invested / noi if noi > 0 else None,
        "monthly": noi / 12,
    }
    if mortgage:
        loan = price * (1 - down / 100)
        inst = annuity(loan, rate, years)
        own = price * down / 100 + buy_costs + renovation
        out.update({"loan": loan, "inst": inst, "own": own, "cashflow": noi / 12 - inst,
                    "coc": (noi - inst * 12) / own * 100 if own else 0})
    return out
