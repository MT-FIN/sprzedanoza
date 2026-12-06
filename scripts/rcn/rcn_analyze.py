"""Quality report for RCN 'lokale' CSVs produced by rcn_download.py.
Usage: python rcn_analyze.py CSV [CSV ...]
"""
import csv, re, sys, statistics as st
from collections import Counter, defaultdict

CITY = {"1465": "Warszawa", "1261": "Kraków", "0264": "Wrocław", "3064": "Poznań",
        "2261": "Gdańsk", "1061": "Łódź"}
THRESH = 20


def num(s):
    try:
        return float(s.replace(",", "."))
    except (ValueError, AttributeError):
        return None


def parse_addr(a):
    d = {}
    for part in (a or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            d[k.strip()] = v.strip()
    return d


def pct(a, b):
    return f"{100 * a / b:5.1f}%" if b else "  n/a"


def q(vals, p):
    vals = sorted(vals)
    return vals[min(len(vals) - 1, int(p * len(vals)))]


def report(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    n = len(rows)
    teryt = rows[0]["TERYT"] if rows else "?"
    print(f"\n{'=' * 70}\n{CITY.get(teryt, teryt)} (TERYT {teryt}) – {n} rekordów lokali, plik {path.split('/')[-1]}")
    if not n:
        return None

    # transactions vs units
    by_tr = defaultdict(list)
    for r in rows:
        by_tr[r["TRAN_LOKALNY_ID_IIP"]].append(r)
    multi = [t for t, rs in by_tr.items() if len(rs) > 1]
    print(f"Transakcje unikalne: {len(by_tr)}; wielolokalowe: {len(multi)} ({pct(len(multi), len(by_tr))}) "
          f"obejmujące {sum(len(by_tr[t]) for t in multi)} lokali")

    for f in ["TRAN_RODZAJ_TRANS", "TRAN_RODZAJ_RYNKU", "LOK_FUNKCJA", "NIER_PRAWO", "TRAN_SPRZEDAJACY"]:
        c = Counter(r[f] or "(puste)" for r in rows)
        print(f"{f}: " + "; ".join(f"{k} {pct(v, n).strip()}" for k, v in c.most_common(6)))
    udz = sum(1 for r in rows if r["NIER_UDZIAL"] not in ("1/1", ""))
    print(f"Udział inny niż 1/1: {udz} ({pct(udz, n).strip()})")

    # completeness
    print("Kompletność pól:")
    checks = {
        "geometria (punkt)": lambda r: r.get("N_2180", r.get("X_2180", "")) != "",
        "LOK_ADRES": lambda r: r["LOK_ADRES"] != "",
        "ulica w adresie": lambda r: "UL" in parse_addr(r["LOK_ADRES"]),
        "numer porządkowy": lambda r: "NR_PORZ" in parse_addr(r["LOK_ADRES"]),
        "powierzchnia użytkowa": lambda r: (num(r["LOK_POW_UZYT"]) or 0) > 0,
        "liczba izb": lambda r: r["LOK_LICZBA_IZB"] != "",
        "kondygnacja": lambda r: r["LOK_NR_KOND"] != "",
        "LOK_CENA_BRUTTO": lambda r: (num(r["LOK_CENA_BRUTTO"]) or 0) > 0,
        "TRAN_CENA_BRUTTO": lambda r: (num(r["TRAN_CENA_BRUTTO"]) or 0) > 0,
        "rodzaj rynku": lambda r: r["TRAN_RODZAJ_RYNKU"] != "",
    }
    for k, fn in checks.items():
        c = sum(1 for r in rows if fn(r))
        print(f"  {k:24s} {pct(c, n)}")

    # monthly distribution
    months = Counter(r["DOK_DATA"][:7] for r in rows)
    print("Miesiące (data aktu): " + " ".join(f"{m[5:]}:{months[m]}" for m in sorted(months)))

    # clean subset for price per m2
    clean = []
    rej = Counter()
    for r in rows:
        if len(by_tr[r["TRAN_LOKALNY_ID_IIP"]]) > 1:
            rej["transakcja wielolokalowa"] += 1; continue
        if r["TRAN_RODZAJ_TRANS"] != "wolnyRynek":
            rej["nie wolny rynek"] += 1; continue
        if r["LOK_FUNKCJA"] != "mieszkalna":
            rej["funkcja nie mieszkalna"] += 1; continue
        if r["NIER_UDZIAL"] not in ("1/1", ""):
            rej["udział ułamkowy"] += 1; continue
        area = num(r["LOK_POW_UZYT"]) or 0
        price = num(r["LOK_CENA_BRUTTO"]) or num(r["TRAN_CENA_BRUTTO"]) or 0
        if not (15 <= area <= 250):
            rej["powierzchnia poza 15–250 m²"] += 1; continue
        if price <= 0:
            rej["brak ceny"] += 1; continue
        ppm = price / area
        if not (2000 <= ppm <= 80000):
            rej["cena/m² poza 2–80 tys."] += 1; continue
        clean.append((r, ppm))
    print(f"Rekordy „czyste” do statystyk cen: {len(clean)} ({pct(len(clean), n).strip()}); odrzucone: "
          + "; ".join(f"{k} {v}" for k, v in rej.most_common()))
    if clean:
        p = [x for _, x in clean]
        print(f"Cena/m² (zł): mediana {st.median(p):,.0f}; P10 {q(p, .1):,.0f}; P90 {q(p, .9):,.0f}".replace(",", " "))
        for mk in ["rynekPierwotny", "rynekWtorny"]:
            pp = [x for r, x in clean if r["TRAN_RODZAJ_RYNKU"] == mk]
            if pp:
                print(f"  {mk:15s} n={len(pp):6d} mediana {st.median(pp):,.0f}".replace(",", " "))

    # street-level coverage for pSEO threshold
    streets = Counter()
    for r, _ in clean:
        a = parse_addr(r["LOK_ADRES"])
        if "UL" in a:
            streets[(a.get("MSC", ""), a["UL"])] += 1
    ok = {k: v for k, v in streets.items() if v >= THRESH}
    covered = sum(ok.values())
    print(f"Ulice z ≥1 transakcją: {len(streets)}; z ≥{THRESH} (próg strony): {len(ok)}, "
          f"pokrywają {pct(covered, len(clean)).strip()} czystych transakcji")
    print("Top ulice: " + "; ".join(f"{k[1]} ({v})" for k, v in streets.most_common(5)))
    msc = Counter(parse_addr(r["LOK_ADRES"]).get("MSC", "(brak)") for r in rows)
    print("MSC w adresie: " + "; ".join(f"{k} {v}" for k, v in msc.most_common(4)))
    ul_prefix = Counter((parse_addr(r["LOK_ADRES"]).get("UL", "").split(" ") or [""])[0] for r in rows)
    print("Prefiksy UL: " + "; ".join(f"'{k}' {v}" for k, v in ul_prefix.most_common(6)))
    return dict(city=CITY.get(teryt, teryt), n=n, clean=len(clean),
                median=st.median([x for _, x in clean]) if clean else None,
                streets_ok=len(ok), cover=covered / len(clean) if clean else 0)


if __name__ == "__main__":
    out = [report(p) for p in sys.argv[1:]]
    print("\n\nPODSUMOWANIE")
    print(f"{'Miasto':10s} {'rekordy':>8s} {'czyste':>8s} {'mediana zł/m²':>14s} {'ulice ≥20':>10s} {'pokrycie':>9s}")
    for o in filter(None, out):
        print(f"{o['city']:10s} {o['n']:8d} {o['clean']:8d} {o['median'] or 0:14,.0f} {o['streets_ok']:10d} {100 * o['cover']:8.1f}%".replace(",", " "))
