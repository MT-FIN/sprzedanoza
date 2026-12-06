"""Porównanie cen zł/m² z RCN (CSV z rcn_download.py) ze średnimi cenami transakcyjnymi NBP (BaRN).

Użycie:
    python compare_nbp.py NBP_XLSX CSV [CSV ...] [--md OUT.md]

NBP_XLSX: https://static.nbp.pl/dane/rynek-nieruchomosci/ceny_mieszkan.xlsx
Wymaga openpyxl. Filtr „czystych” rekordów jest taki sam jak w rcn_analyze.py.
"""
import csv, sys, statistics as st
from collections import defaultdict

import openpyxl

CITY = {"1465": "Warszawa", "1261": "Kraków", "0264": "Wrocław", "3064": "Poznań",
        "2261": "Gdańsk", "1061": "Łódź"}
MARKETS = {"rynekPierwotny": "Rynek pierwotny", "rynekWtorny": "Rynek wtórny"}
ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV"}


def num(s):
    try:
        return float(s.replace(",", "."))
    except (ValueError, AttributeError):
        return None


def clean_rows(path):
    """Yield (row, zł/m²) for the same 'clean' subset as rcn_analyze.py."""
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    per_tr = defaultdict(int)
    for r in rows:
        per_tr[r["TRAN_LOKALNY_ID_IIP"]] += 1
    for r in rows:
        if per_tr[r["TRAN_LOKALNY_ID_IIP"]] > 1:
            continue
        if r["TRAN_RODZAJ_TRANS"] != "wolnyRynek" or r["LOK_FUNKCJA"] != "mieszkalna":
            continue
        if r["NIER_UDZIAL"] not in ("1/1", ""):
            continue
        area = num(r["LOK_POW_UZYT"]) or 0
        price = num(r["LOK_CENA_BRUTTO"]) or num(r["TRAN_CENA_BRUTTO"]) or 0
        if not (15 <= area <= 250) or price <= 0:
            continue
        ppm = price / area
        if 2000 <= ppm <= 80000:
            yield r, ppm


def quarter(date):
    y, m = int(date[:4]), int(date[5:7])
    return f"{ROMAN[(m - 1) // 3 + 1]} {y}"


def load_nbp(path):
    """Return {(market_sheet, city, 'III 2025'): mean transaction price}."""
    wb = openpyxl.load_workbook(path, data_only=True)
    out = {}
    for sheet in MARKETS.values():
        rows = list(wb[sheet].iter_rows(values_only=True))
        hdr_i = next(i for i, r in enumerate(rows) if r and r[0] == "Kwartał")
        hdr = rows[hdr_i]
        kw = [i for i, c in enumerate(hdr) if c == "Kwartał"]
        start = kw[1]  # second block = Ceny transakcyjne
        end = kw[2] if len(kw) > 2 else len(hdr)
        cols = {str(hdr[i]).rstrip("*"): i for i in range(start + 1, end) if hdr[i]}
        for r in rows[hdr_i + 1:]:
            q = r[start] or r[0]
            if not q:
                continue
            for city, i in cols.items():
                if isinstance(r[i], (int, float)):
                    out[(sheet, city, str(q).strip())] = float(r[i])
    return out


def fmt(x):
    return f"{x:,.0f}".replace(",", " ") if x is not None else "–"


def main():
    args = sys.argv[1:]
    md_out = None
    if "--md" in args:
        i = args.index("--md")
        md_out = args[i + 1]
        del args[i:i + 2]
    nbp = load_nbp(args[0])

    lines = ["| Miasto | Kwartał | Rynek | RCN n | RCN średnia | RCN mediana | NBP średnia | Różnica śr. |",
             "|---|---|---|---|---|---|---|---|"]
    for path in args[1:]:
        groups = defaultdict(list)
        city = None
        for r, ppm in clean_rows(path):
            city = CITY.get(r["TERYT"], r["TERYT"])
            q = quarter(r["DOK_DATA"])
            year = "rok " + r["DOK_DATA"][:4]
            mk = r["TRAN_RODZAJ_RYNKU"]
            for period in (q, year):
                groups[(period, MARKETS.get(mk, "(brak rynku)"))].append(ppm)
                groups[(period, "łącznie")].append(ppm)
        if city is None:
            continue

        def order(k):
            p, m = k
            yr = p.startswith("rok")
            qn = 9 if yr else ["I", "II", "III", "IV"].index(p.split()[0])
            return (qn, ["Rynek pierwotny", "Rynek wtórny", "(brak rynku)", "łącznie"].index(m))

        for (period, market) in sorted(groups, key=order):
            vals = groups[(period, market)]
            if len(vals) < 30:
                continue
            mean, med = st.mean(vals), st.median(vals)
            ref = None
            if market in MARKETS.values():
                if period.startswith("rok"):
                    y = period.split()[1]
                    qs = [nbp.get((market, city, f"{rq} {y}")) for rq in ROMAN.values()]
                    qs = [v for v in qs if v is not None]
                    ref = st.mean(qs) if len(qs) == 4 else None
                else:
                    ref = nbp.get((market, city, period))
            diff = f"{100 * (mean - ref) / ref:+.1f}%" if ref else "–"
            label = f"**{period}**" if period.startswith("rok") else period
            lines.append(f"| {city} | {label} | {market} | {len(vals)} | {fmt(mean)} | {fmt(med)} | {fmt(ref)} | {diff} |")

    text = "\n".join(lines)
    print(text)
    if md_out:
        open(md_out, "w", encoding="utf-8").write(text + "\n")


if __name__ == "__main__":
    main()
