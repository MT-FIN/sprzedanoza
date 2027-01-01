"""Strona „Dla mediów” (/dla-mediow/): liczby, grafiki PNG i tabela CSV z najnowszego widocznego raportu.

Wszystko pochodzi z zamrożonego Report.payload, więc cytat zgadza się ze stroną raportu także po aktualizacji danych.
Publikacja: PUBLISHED = None → tylko podgląd (dla odwiedzających 404, bez linków i mapy strony).
"""
import csv
import io
from datetime import date

from pages.templatetags.pl import fmt_date, fmt_int, fmt_pct

PATH = "/dla-mediow/"
PUBLISHED = date(2027, 1, 1)
SMALL, LARGE = "size_lt35", "size_70plus"
LOOK = 5  # podbić po zmianie wyglądu grafik: zmienia ich adres, więc nikt nie zobaczy starej wersji z cache
CSV_NAME = "ceny-mieszkan-miasta.csv"


def _until(c):
    return f"dane do {fmt_date(date.fromisoformat(c['until']))}"


def _bars(report, key, title, sub, unit):
    rows = sorted((c for c in report.payload["cities"] if key(c)), key=key, reverse=True)
    return {"kind": "bars", "title": title, "sub": sub,
            "rows": [{"name": c["name"], "note": _until(c), "value": float(key(c)), "label": f"{fmt_int(key(c))} {unit}"}
                     for c in rows]}


def medians(report):
    return _bars(report, lambda c: c["all"]["median"], "Ile kosztuje metr mieszkania",
                 "Mediana ceny transakcyjnej z 12 miesięcy, rynek pierwotny i wtórny", "zł/m²")


def area(report):
    budget = fmt_int(report.payload["budget"])
    return _bars(report, lambda c: c["m2"], f"Ile metrów kupisz za {budget} zł",
                 "Kwota podzielona przez medianę ceny za m² z 12 miesięcy", "m²")


def sizes(report):
    """Małe i duże mieszkania obok siebie. Wykresu kwartałów celowo tu nie ma: mediana obu rynków razem skacze, gdy do
    rejestru trafi inny zestaw nowych inwestycji (Warszawa, IV kw. 2025: +10%, a rynek wtórny bez zmian)."""
    rows = []
    for c in report.payload["cities"]:
        by_key = {s[0]: s for s in c["sizes"]}
        small, large = by_key.get(SMALL), by_key.get(LARGE)
        if small and large:
            rows.append({"name": c["name"], "note": _until(c),
                         "values": [(float(s[2]), f"{fmt_int(s[2])} zł/m²") for s in (small, large)]})
    if not rows:
        return None
    rows.sort(key=lambda r: -r["values"][0][0])
    return {"kind": "pairs", "title": "Małe mieszkanie, droższy metr" if all(
                r["values"][0][0] > r["values"][1][0] for r in rows) else "Cena metra a wielkość mieszkania",
            "sub": "Mediana ceny transakcyjnej z 12 miesięcy, rynek pierwotny i wtórny",
            "legend": ["do 35 m²", "70 m² i więcej"], "rows": rows}


PERIOD = "12 miesięcy do podanej daty w porównaniu z 12 poprzednimi"
MIX = "Mediana zmienia się też wtedy, gdy sprzedają się inne mieszkania niż rok wcześniej, więc to nie jest czysta podwyżka."


def yearly(report):
    """Zmiana rok do roku. Rynek wtórny jest pierwszy: na cały rynek mocno wpływa zestaw oddanych inwestycji."""
    rows = [{"name": c["name"], "note": _until(c),
             "values": [(v, "brak porównania" if v is None else fmt_pct(v, 1)) for v in (c["sec_yoy"], c["yoy"])]}
            for c in report.payload["cities"] if c["yoy"] is not None or c["sec_yoy"] is not None]
    if not rows:
        return None
    rows.sort(key=lambda r: (r["values"][0][0] is None, -(r["values"][0][0] or 0)))
    known = [r for r in rows if r["values"][0][0] is not None]
    g = {"kind": "changes", "title": "O ile zmieniły się ceny przez rok", "legend": ["rynek wtórny", "cały rynek"],
         "sub": f"Mediana ceny za m²: {PERIOD}", "rows": rows, "hint": MIX,
         "note": "Zmiana mediany rok do roku w największych miastach."}
    if len(known) > 1:
        a, b = known[-1], known[0]
        g["note"] = f"Rynek wtórny: od {a['values'][0][1]} ({a['name']}) do {b['values'][0][1]} ({b['name']})."
    return g


def movers(report):
    """Dzielnice i osiedla z największą zmianą na rynku wtórnym."""
    until = {c["name"]: _until(c) for c in report.payload["cities"]}

    def rows(key):
        return [{"name": m["name"], "note": f"{m['city']}, {until.get(m['city'], '')}", "value": m["yoy"],
                 "label": fmt_pct(m["yoy"], 1)} for m in report.payload[key][:5]]
    up, down = rows("movers_up"), rows("movers_down")
    if not up or not down:
        return None
    n = report.payload["yoy_min_n"]
    shown = {m["city"] for key in ("movers_up", "movers_down") for m in report.payload[key]}
    missing = [c["gen"] for c in report.payload["cities"] if c["sec_yoy"] is None and c["name"] not in shown]
    without = f" (bez {', '.join(missing)})" if missing else ""  # brak porównania ma być widoczny na grafice
    return {"kind": "movers", "title": "Gdzie ceny zmieniły się najbardziej", "legend": ["w górę", "w dół"],
            "sub": f"Mediana ceny za m² na rynku wtórnym: {PERIOD}",
            "sub2": f"Dzielnice i osiedla{without} z co najmniej {n} transakcjami w każdym z obu okresów",
            "rows": up + down, "sides": (up, down), "hint": MIX,
            "note": f"Najwięcej w górę: {up[0]['name']} ({up[0]['label']}). Najwięcej w dół: {down[0]['name']} ({down[0]['label']})."}


def price_map(report):
    g = medians(report)
    gap = fmt_int(g["rows"][0]["value"] - g["rows"][-1]["value"])
    return {**g, "title": "Ceny metra na mapie", "note": f"Między najdroższym a najtańszym miastem jest {gap} zł różnicy na metrze."}


GRAPHICS = {"ceny-za-metr": medians, "zmiana-rok-do-roku": yearly, "najwieksze-zmiany": movers, "metry-za-budzet": area,
            "male-i-duze": sizes, "mapa-cen": price_map}
LIGHT, DARK = "papier", "granat"  # wygląd z press_draw.STYLES; „metki” czekają na grafiki do postów
ONE_LOOK = {"mapa-cen": "mapa"}  # te wykresy nie mają wersji ciemnej
DARK_SUFFIX = "-ciemna"


def files():
    """Nazwa pliku → (wykres, wygląd)."""
    out = {slug: (slug, ONE_LOOK.get(slug, LIGHT)) for slug in GRAPHICS}
    return out | {slug + DARK_SUFFIX: (slug, DARK) for slug in GRAPHICS if slug not in ONE_LOOK}


def graphic(report, slug):
    g = GRAPHICS[slug](report)
    if g:
        g["source"] = f"Źródło: SprzedanoZa.pl na podstawie Rejestru Cen Nieruchomości, wydanie z {fmt_date(built(report))}"
    return g


def built(report):
    return date.fromisoformat(report.payload["built_at"][:10])


def version(report):
    """Parametr v: nowa edycja lub przeliczenie zmienia adres, więc Cloudflare nie poda starego pliku."""
    return f"{LOOK}-{report.edition:%y%m}-{report.payload['built_at'][:16].translate(str.maketrans('', '', '-:T'))}"


def note(g):
    """Jedno zdanie obok wykresu, policzone z tych samych wierszy."""
    if g.get("note"):
        return g["note"]
    if g["kind"] == "bars":
        first, last = g["rows"][0], g["rows"][-1]
        return f"Najwięcej: {first['name']}, {first['label']}. Najmniej: {last['name']}, {last['label']}."
    row = max(g["rows"], key=lambda r: abs(r["values"][0][0] - r["values"][1][0]))
    return f"Największa różnica: {row['name']}, {row['values'][0][1]} ({g['legend'][0]}) i {row['values'][1][1]} ({g['legend'][1]})."


def items(report):
    """Podglądy na stronie: adres, tytuł i opis słowny (liczby także dla czytników ekranu)."""
    out = []
    for slug in GRAPHICS:
        g = graphic(report, slug)
        if not g:
            continue
        values = [f"{r['name']} {r['label']}" for r in g["rows"]] if "values" not in g["rows"][0] else [
            f"{r['name']}: " + ", ".join(f"{k} {v[1]}" for k, v in zip(g["legend"], r["values"])) for r in g["rows"]]
        dark = "" if slug in ONE_LOOK else slug + DARK_SUFFIX
        out.append({"url": f"{PATH}{slug}.png?v={version(report)}", "file": f"sprzedanoza-{slug}.png",
                    "dark": dark and f"{PATH}{dark}.png?v={version(report)}", "dark_file": f"sprzedanoza-{dark}.png", "title": g["title"],
                    "note": note(g), "sub": ". ".join(filter(None, (g["sub"], g.get("sub2")))), "hint": g.get("hint", ""), "alt": f"{g['title']}. {'; '.join(values)}."})
    return out


def table(report):
    """CSV dla polskiego Excela: średnik, przecinek dziesiętny, BOM."""
    f = io.StringIO()
    w = csv.writer(f, delimiter=";", lineterminator="\r\n")
    w.writerow(["Miasto", "Mediana zł/m²", "Zmiana r/r %", "Rynek wtórny zł/m²", "Rynek wtórny r/r %", "Rynek pierwotny zł/m²",
                f"m² za {report.payload['budget']} zł", "Liczba transakcji", "Dane do"])

    def num(v, digits=0):
        return "" if v is None else f"{v:.{digits}f}".replace(".", ",")

    for c in report.payload["cities"]:
        sec, prim = c["secondary"], c["primary"]
        w.writerow([c["name"], num(c["all"]["median"]), num(c["yoy"], 1), num(sec and sec["median"]), num(c["sec_yoy"], 1),
                    num(prim and prim["median"]), num(c["m2"], 1), c["all"]["n"], c["until"]])
    w.writerow([])
    w.writerow([f"Mediany z 12 miesięcy do daty w ostatniej kolumnie. Źródło: SprzedanoZa.pl na podstawie Rejestru Cen "
                f"Nieruchomości, https://sprzedanoza.pl{report.path}"])
    return ("\ufeff" + f.getvalue()).encode("utf-8")
