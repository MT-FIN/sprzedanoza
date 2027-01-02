"""Koszty zakupu mieszkania i opłacalność najmu: stawki i obliczenia.

Stawki są tylko tutaj. Szablon przekazuje RULES do przeglądarki (calc-tools.js i rent.js liczą tak samo),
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
import math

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


def purchase_costs(price, market="wtorny", first_home=False, mortgage=False, agent_pct=0.0, notary_off=0, rules=RULES):
    """Koszty zakupu po stronie kupującego. Zwraca listę grup z pozycjami i sumę.
    `notary_off`: o ile procent notariusz obniżył taksę (wypisy i wniosek bez zmian)."""
    vat = 1 + rules["vat"]
    half = taksa(price, rules) / 2 * (1 - notary_off / 100)
    stawka = "połowa stawki maks." + (f" − {notary_off:g}%" if notary_off else "")
    copies = rules["copies"] * rules["pages"] * rules["copy_page"]
    groups = []
    if market == "wtorny":
        pcc = 0 if first_home else half_up(price * rules["pcc"])
        groups.append(("tax", "Podatek", [
            ("PCC 2% od ceny" + (" – zwolnienie: pierwsze mieszkanie" if first_home else ""), pcc)]))
        groups.append(("notary", "Notariusz (z VAT 23%)", [
            (f"Taksa za umowę sprzedaży ({stawka})", half * vat),
            ("Wniosek do księgi wieczystej", rules["kw_request"] * vat),
            (f"Wypisy aktu ({rules['copies']} × ok. {rules['pages']} str.)", copies * vat),
        ]))
        court = [("Wpis własności", rules["court_ownership"])]
    else:
        groups.append(("dev", "Umowa deweloperska – Twoja połowa (z VAT)", [
            (f"Taksa ({stawka}) ÷ 2", half * vat / 2),
            ("Wniosek i wypisy ÷ 2", (rules["kw_request"] + copies) * vat / 2),
            ("Wpis roszczenia do księgi ÷ 2", rules["court_claim"] / 2),
        ]))
        groups.append(("notary", "Umowa przeniesienia własności (z VAT)", [
            (f"Taksa ({stawka})", half * vat),
            ("Wniosek do księgi wieczystej", rules["kw_request"] * vat),
            (f"Wypisy aktu ({rules['copies']} × ok. {rules['pages']} str.)", copies * vat),
        ]))
        court = [("Założenie księgi wieczystej", rules["court_new_kw"]),
                 ("Wpis własności", rules["court_ownership"])]
    if mortgage:
        court.append(("Wpis hipoteki", rules["court_mortgage"]))
    groups.append(("court", "Sąd – księga wieczysta", court))
    if mortgage:
        groups.append(("mtax", "Podatek od hipoteki", [("PCC od hipoteki", rules["pcc_mortgage"])]))
    if agent_pct:
        groups.append(("agent", "Pośrednik", [(f"Prowizja {agent_pct:g}% + VAT".replace(".", ","),
                                               price * agent_pct / 100 * vat)]))
    out = [{"key": key, "name": g, "items": [{"label": label, "amount": half_up(a)} for label, a in items],
            "sum": sum(half_up(a) for _, a in items)} for key, g, items in groups]
    total = sum(i["amount"] for g in out for i in g["items"])
    return {"groups": out, "total": total, "pct": total / price * 100 if price else 0}


# Założenia startowe kalkulatora kosztów (nie stawki z przepisów) – źródła i daty w docs/strony.md
BANK_VALUATION = 400     # wycena mieszkania dla banku, zł
BANK_INSURANCE = 400     # ubezpieczenie mieszkania, pierwszy rok, zł
FINISH_PER_M2 = 2200     # wykończenie nowego mieszkania, zł/m²
RENOVATION = 30000       # odświeżenie używanego mieszkania, zł
DEPOSIT = 10             # zadatek przy umowie przedwstępnej, % ceny


def half_up(x):
    """Zaokrąglenie jak Math.round w przeglądarce."""
    return math.floor(x + 0.5)


def start_plan(price, market="wtorny", first_home=False, mortgage=True, down=20, agent_pct=0.0, notary_off=0,
               bank_pct=0.0, valuation=BANK_VALUATION, insurance=BANK_INSURANCE, reno=0, rules=RULES):
    """Ile gotówki trzeba mieć i kiedy: wkład własny, koszty zakupu, opłaty w banku i remont.
    `fees`: wszystko ponad cenę oprócz remontu. Ten sam algorytm liczy static/site/js/costs.js – zmieniać razem."""
    res = purchase_costs(price, market, first_home and market == "wtorny", mortgage, agent_pct, notary_off, rules)
    part = {k: sum(i["amount"] for g in res["groups"] if g["key"] == k for i in g["items"])
            for k in ("tax", "notary", "dev", "court", "mtax", "agent")}
    own = half_up(price * down / 100) if mortgage else price
    commission = half_up((price - own) * bank_pct / 100)
    bank = commission + valuation + insurance if mortgage else 0
    court = ("Sąd i hipoteka" if mortgage else "Sąd", part["court"] + part["mtax"])
    agent = ("Pośrednik", part["agent"])
    credit = ("Kredyt w banku", "przed aktem" if market == "wtorny" else "po umowie z deweloperem",
              [("Wycena mieszkania", valuation), ("Prowizja banku", commission),
               ("Ubezpieczenie mieszkania na rok", insurance)] if mortgage else [])
    if market == "wtorny":
        dep = min(half_up(price * DEPOSIT / 100), own)
        stages = [("Umowa przedwstępna", "na początku", [(f"Zadatek {DEPOSIT}% ceny", dep), agent]), credit,
                  ("Akt notarialny", "zwykle po 1–3 miesiącach",
                   [("Reszta wkładu własnego" if mortgage else "Reszta ceny", own - dep), ("Podatek PCC", part["tax"]),
                    ("Notariusz", part["notary"]), court]),
                  ("Po odbiorze kluczy", "przed przeprowadzką", [("Remont i meble", reno)])]
    else:
        stages = [("Umowa deweloperska", "na początku", [("Notariusz i wpis – Twoja połowa", part["dev"]), agent]),
                  credit,
                  ("Wpłaty dla dewelopera", "według harmonogramu",
                   [("Wkład własny" if mortgage else "Cena mieszkania", own)]),
                  ("Odbiór mieszkania", "po zakończeniu budowy", [("Wykończenie i meble", reno)]),
                  ("Przeniesienie własności", "po odbiorze", [("Notariusz", part["notary"]), court])]
    out = []
    for name, when, items in stages:
        items = [{"label": label, "amount": a} for label, a in items if a > 0]
        if items:
            out.append({"name": name, "when": when, "items": items, "sum": sum(i["amount"] for i in items)})
    groups = list(res["groups"])
    if bank:
        groups.append({"key": "bank", "name": "Bank", "sum": bank, "items": [
            {"label": label, "amount": a} for label, a in credit[2] if a > 0]})
    fees = res["total"] + bank
    return {"groups": groups, "buy": res["total"], "bank": bank, "fees": fees, "pct": fees / price * 100,
            "part": part, "own": own, "loan": price - own, "reno": reno, "cash": own + fees + reno, "stages": out}


def rent_tax(income, rules=RULES):
    limit = rules["rent_tax_limit"]
    return min(income, limit) * rules["rent_tax_low"] + max(income - limit, 0) * rules["rent_tax_high"]


def annuity(loan, rate_pct, years):
    i, n = rate_pct / 1200, years * 12
    return loan * i / (1 - (1 + i) ** -n) if i > 0 else loan / n


def loan_plan(loan, years, rate, kind="rowne", fix=0, rate2=None, over=0, once=0, once_year=1, keep="okres"):
    """Harmonogram miesięczny: raty równe lub malejące, zmiana oprocentowania po `fix` latach, nadpłaty.
    keep="okres": rata jak w umowie, kredyt kończy się wcześniej; keep="rata": okres bez zmian, rata maleje.
    Ten sam algorytm liczy static/site/js/loan.js (plan) – przy zmianie poprawić oba miejsca."""
    n, rows, bal, base, base_pay, last = years * 12, [], loan, loan, 0, None
    for m in range(1, n + 1):
        if bal <= 0.005:
            break
        pct = rate2 if fix and m > fix * 12 else rate
        r, left = pct / 1200, n - m + 1
        if r != last:
            base_pay, last = annuity(base, pct, left / 12), r
        interest = bal * r
        if keep == "rata":
            cap = bal / left if kind == "malejace" else annuity(bal, pct, left / 12) - interest
        else:
            cap = loan / n if kind == "malejace" else base_pay - interest
        if m == n or cap > bal:
            cap = bal
        extra = min(bal - cap, over + (once if m == once_year * 12 else 0))
        base -= loan / n if kind == "malejace" else base_pay - base * r
        bal -= cap + extra
        if bal < 0.005:
            bal = 0
        rows.append({"m": m, "pay": interest + cap, "cap": cap, "int": interest, "over": extra, "bal": bal})
    return rows


def rrso(rows, loan, fee_pct=0, monthly=0):
    """RRSO w %: stopa roczna, przy której wszystkie płatności są warte tyle, ile wypłacony kredyt po prowizji."""
    get, lo, hi = loan * (1 - fee_pct / 100), 0.0, 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        d = (1 + mid) ** (-1 / 12)
        if sum((r["pay"] + monthly) * d ** r["m"] for r in rows) > get:
            lo = mid
        else:
            hi = mid
    return lo * 100


def plan_years(rows):
    """Sumy roczne z harmonogramu miesięcznego."""
    out = []
    for i in range(0, len(rows), 12):
        part = rows[i:i + 12]
        out.append({"y": i // 12 + 1, "bal": part[-1]["bal"],
                    **{k: sum(r[k] for r in part) for k in ("pay", "cap", "int")}})
    return out


# Zdolność kredytowa. Koszty utrzymania: minimum socjalne IPiSS, gospodarstwa pracownicze, ceny II kw. 2026
# (https://www.ipiss.com.pl/wp-content/uploads/2026/10/MS-2Q_2026_10_15.pdf): 1 os. 2053,90; 2 os. 3445,19;
# z dzieckiem średnio 5199 (4993,08 i 5405,89); z dwojgiem 6522,59; z trojgiem 8057,89. Publikacja co kwartał.
# Samotny rodzic: koszt jednej osoby plus tyle, ile dzieci dokładają w rodzinie dwojga dorosłych (nasze przybliżenie).
# Udział rat 50% i bufor 2,5 p.p. to progi opisywane w Rekomendacji S KNF; okres do zdolności najwyżej 25 lat.
# Kalibracja na ofertach 11 banków z XII 2026: test_capacity_close_to_banks.
CAPACITY = {"single": 2054, "couple": [3445, 5200, 6523, 8058], "extra": 1535, "limit_share": 0.05, "max_years": 25,
            "down": 0.2, "min_down": 0.1, "low": 0.8, "high": 1.1}
CAPACITY_SHARE, CAPACITY_BUFFER = 50, 2.5
LOW_DOWN_MARGIN = 0.3   # o ile drożej przy wkładzie poniżej 20%, p.p. (założenie, źródła w docs/strony.md)


def living_costs(adults, kids, rules=CAPACITY):
    couple = rules["couple"]
    k = min(kids, len(couple) - 1)
    base = rules["single"] + couple[k] - couple[0] if adults == 1 else couple[k]
    return base + max(0, kids - k) * rules["extra"]


def credit_capacity(income, adults=2, kids=0, debts=0, limits=0, rate=6.0, years=25, share=CAPACITY_SHARE,
                    buffer=CAPACITY_BUFFER, rules=CAPACITY):
    """Kwota kredytu, która przechodzi oba testy: (1) wszystkie raty do `share`% dochodu przy obecnym oprocentowaniu,
    (2) po kosztach utrzymania rata mieści się w dochodzie przy oprocentowaniu wyższym o `buffer`.
    Ten sam algorytm liczy static/site/js/capacity.js – przy zmianie poprawić oba miejsca."""
    living, owed = living_costs(adults, kids, rules), debts + limits * rules["limit_share"]
    term = min(years, rules["max_years"])
    by_share = max(0, income * share / 100 - owed) / annuity(1, rate, term)
    by_living = max(0, income - living - owed) / annuity(1, rate + buffer, term)
    loan = min(by_share, by_living)
    inst = annuity(loan, rate, years)
    return {"loan": loan, "by": "share" if by_share <= by_living else "living", "living": living, "owed": owed,
            "inst": inst, "left": max(0, income - living - owed - inst), "budget": loan / (1 - rules["down"]),
            "low": round(loan * rules["low"], -4), "high": round(loan * rules["high"], -4)}


def income_needed(loan, adults, kids, rate=6.0, years=25, rules=CAPACITY):
    """Najniższy dochód netto, przy którym credit_capacity daje co najmniej `loan` (zaokrąglony w górę do 100 zł)."""
    need = max(annuity(loan, rate, years) * 100 / CAPACITY_SHARE,
               annuity(loan, rate + CAPACITY_BUFFER, years) + living_costs(adults, kids, rules))
    return -int(-need // 100) * 100


def rent_metrics(price, buy_costs, renovation, rent, admin, vacancy, other, mortgage=False, down=20,
                 rate=6.0, years=25, rules=RULES):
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


BELKA = 0.19  # podatek od odsetek


def debt_after(loan, rate, years, months):
    """Dług po `months` ratach równych."""
    i, n = rate / 1200, years * 12
    if months >= n:
        return 0
    return loan * ((1 + i) ** n - (1 + i) ** months) / ((1 + i) ** n - 1) if i > 0 else loan * (1 - months / n)


def rent_plan(price, buy, reno, rent, admin, vacancy, other, mortgage=False, down=20, rate=6.0, years=25,
              horizon=10, grow_rent=2.5, grow_price=2.5, alt=4.6, rules=RULES):
    """Najem rok po roku i te same pieniądze na obligacjach lub lokacie (`alt` % rocznie, minus 19% podatku).
    Dopłaty do najmu w słabszych latach trafiają w porównaniu także na obligacje, a nadwyżki z najmu są odkładane
    na ten sam procent – obie drogi kosztują właściciela tyle samo. Koszty rosną tak jak czynsz.
    `irr`: średni roczny zysk z gotówki włożonej w mieszkanie, gdyby je sprzedać po `horizon` latach.
    Ten sam algorytm liczy static/site/js/rent.js – przy zmianie poprawić oba miejsca."""
    loan = price * (1 - down / 100) if mortgage else 0
    own = price - loan + buy + reno
    inst = annuity(loan, rate, years) if loan else 0
    a, side, bonds, paid, rows, flows = alt * (1 - BELKA) / 100, 0, own, own, [], [-own]
    for y in range(1, horizon + 1):
        k = (1 + grow_rent / 100) ** (y - 1)
        income = rent * (12 - vacancy) * k
        noi = income - rent_tax(income, rules) - (admin * vacancy + other) * k
        pay = inst * 12 if y <= years else 0
        cash = noi - pay
        side = side * (1 + a) + max(cash, 0)
        bonds = bonds * (1 + a) + max(-cash, 0)
        paid += max(-cash, 0)
        value = price * (1 + grow_price / 100) ** y
        debt = debt_after(loan, rate, years, y * 12) if loan else 0
        rows.append({"y": y, "income": income, "noi": noi, "pay": pay, "cash": cash, "value": value, "debt": debt,
                     "flat": value - debt + side, "bonds": bonds, "paid": paid})
        flows.append(cash)
    last = rows[-1]
    flows[-1] += last["value"] - last["debt"]
    lo, hi = -0.9, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if sum(c / (1 + mid) ** n for n, c in enumerate(flows)) > 0:
            lo = mid
        else:
            hi = mid
    return {"rows": rows, "own": own, "loan": loan, "inst": inst, "irr": lo * 100, "alt_net": a * 100,
            "flat_gain": last["flat"] - last["paid"], "bonds_gain": last["bonds"] - last["paid"]}


def rent_needed(p, goal):
    """Najniższy czynsz, przy którym: goal="zero" – najem w 1. roku pokrywa koszty i ratę;
    goal="bonds" – po całym okresie mieszkanie dorównuje obligacjom. None, gdy nie wystarcza nawet 5% ceny miesięcznie."""
    def ok(rent):
        r = rent_plan(**{**p, "rent": rent})
        return r["rows"][0]["cash"] >= 0 if goal == "zero" else r["flat_gain"] >= r["bonds_gain"]
    lo, hi = 0, p["price"] * 0.05
    if not ok(hi):
        return None
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if ok(mid) else (mid, hi)
    return hi
