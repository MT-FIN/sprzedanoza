"""Ranking dzielnic i osiedli miasta (na bieżąco) i raport cen (liczby zamrożone w Report.payload).

Zasady jak na całej stronie: tylko agregaty z PriceStat (n ≥ 10), żadnych pojedynczych lokali.
Zmiana rok do roku w rankingach dotyczy RYNKU WTÓRNEGO: mediana wszystkich transakcji w dzielnicy
czy osiedlu zmienia się głównie wtedy, gdy zmienia się udział nowych mieszkań albo jedna inwestycja
wchodzi lub wychodzi z okna (sprawdzone na danych: +44% r/r przy +16 pkt proc. rynku pierwotnego).
Na rynku wtórnym ten efekt jest dużo mniejszy, a i tak wymagamy ≥ 100 transakcji w obu latach.
"""
from datetime import date

from django.conf import settings
from django.utils import timezone

from geo.grammar import city_genitive
from geo.models import Area
from pages import charts
from pages.data import ROMAN, Site, area_path, diff_pct
from pages.models import Page
from pages.templatetags.pl import fmt_date, fmt_int, fmt_pct, plural_form, quarter_label
from stats.models import SIZE_BUCKETS, Composition, PriceStat

BUDGET = 500_000  # „ile m² kupisz za 500 tys. zł”
YOY_MIN_N = 100  # transakcji na rynku wtórnym w OBU oknach, żeby pokazać zmianę r/r obszaru
MOVERS_MIN = 6  # sekcja „gdzie drożeje” dopiero przy tylu obszarach ze zmianą r/r
MOVERS_TOP = 5
MAIN_LEVEL_MIN = 10  # od tylu dzielnic ze statystyką ranking prowadzą dzielnice (inaczej osiedla)
RANKING_MIN_AREAS = 5  # strona rankingu od tylu obszarów ze statystyką
CONCENTRATION = 0.5  # od takiego udziału transakcji spod jednego adresu oznaczamy obszar (jedna inwestycja)
CHART_QUARTERS = 8
MONTHS_GEN = ("stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
              "października", "listopada", "grudnia")
MONTHS_NOM = ("styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień",
              "październik", "listopad", "grudzień")
MONTHS_SLUG = ("styczen", "luty", "marzec", "kwiecien", "maj", "czerwiec", "lipiec", "sierpien", "wrzesien",
               "pazdziernik", "listopad", "grudzien")


def ranking_path(city):
    return f"/{city.slug}/ranking/"


def retired_paths(city):
    """Wycofane strony (np. osiedle-duplikat dzielnicy) – takich obszarów nie pokazujemy w rankingu."""
    return set(Page.objects.filter(path__startswith=f"/{city.slug}/", status=Page.Status.RETIRED)
               .values_list("path", flat=True))


def area_rows(site, kind, retired=frozenset()):
    """Obszary danego poziomu ze statystyką R12, od najdroższego. Zmiana r/r – rynek wtórny, n ≥ YOY_MIN_N."""
    areas = [a for a in Area.objects.filter(city=site.city, kind=kind).select_related("parent")
             .defer("geom", "parent__geom") if area_path(a) not in retired]
    cur = site.r12(areas)
    sec = site.r12(areas, market="wtorny")
    sec_prev = site.r12_prev(areas, market="wtorny")
    top_share = {c.area_id: c.n_top_address / c.n for c in Composition.objects.filter(
        area__in=areas, period="R12", period_end=site.until) if c.n}
    rows = []
    for a in areas:
        s = cur.get(a.id)
        if s is None:
            continue
        yoy = sec_median = None
        if a.id in sec and a.id in sec_prev and min(sec[a.id].n, sec_prev[a.id].n) >= YOY_MIN_N:
            yoy = diff_pct(sec[a.id].median, sec_prev[a.id].median)
            sec_median = sec[a.id].median
        conc = top_share.get(a.id, 0)
        parent = a.parent.label if a.parent and a.parent.kind == Area.Kind.DISTRICT else ""
        rows.append({"id": a.id, "name": a.label, "loc": a.locative, "kind": kind, "hist": a.is_historical, "parent": parent, "path": area_path(a),
                     "url": site.link(area_path(a)), "median": s.median, "n": s.n, "yoy": yoy,
                     "sec_median": sec_median, "conc": conc if conc >= CONCENTRATION else None,
                     "m2": BUDGET / s.median})
    rows.sort(key=lambda r: -r["median"])
    for i, r in enumerate(rows, 1):
        r["rank"] = f"{i:02d}"
    return rows


def with_bars(rows, reference):
    """Pasek długości mediany w tabeli (jak w rankingu na stronie miasta) i różnica wobec miasta."""
    if not rows:
        return rows
    meds = [r["median"] for r in rows]
    lo = (int(min(meds)) // 1000) * 1000 - 1000
    hi = -(-int(max(meds)) // 1000) * 1000
    for r in rows:
        r["w"] = charts.pct_pos(r["median"], lo, hi)
        r["diff"] = diff_pct(r["median"], reference)
        r["up"] = (r["diff"] or 0) >= 0
    return {"rows": rows, "ref_pos": charts.pct_pos(reference, lo, hi)}


def headline(rows):
    """Obszary, o których wolno pisać „najdroższy/najtańszy”: co najmniej tyle transakcji co próg strony
    i bez dominującego adresu (jedna inwestycja). W tabelach zostają wszystkie obszary ze statystyką."""
    ok = [r for r in rows if r["n"] >= settings.MIN_TRANSACTIONS_PER_PAGE and not r["conc"]]
    return ok or rows


def movers(rows):
    """Najszybciej drożejące i taniejące obszary (rynek wtórny). Puste, gdy obszarów ze zmianą jest za mało."""
    known = [r for r in rows if r["yoy"] is not None]
    if len(known) < MOVERS_MIN:
        return None
    up = sorted((r for r in known if r["yoy"] > 0), key=lambda r: -r["yoy"])[:MOVERS_TOP]
    down = sorted((r for r in known if r["yoy"] < 0), key=lambda r: r["yoy"])[:MOVERS_TOP]
    return {"up": up, "down": down, "count": len(known)}


def levels(site):
    retired = retired_paths(site.city)
    districts = area_rows(site, Area.Kind.DISTRICT, retired)
    neighbourhoods = area_rows(site, Area.Kind.NEIGHBOURHOOD, retired)
    main = districts if len(districts) >= MAIN_LEVEL_MIN or not neighbourhoods else neighbourhoods
    # „gdzie drożeje” na najdrobniejszym poziomie, na którym jest dość obszarów ze zmianą r/r
    mv = movers(neighbourhoods) or movers(districts)
    return districts, neighbourhoods, main, mv


def home_cards(cards, preview):
    """Karty miast na stronie głównej: do danych z data.city_cards dokłada wykres kwartałów i skrajne okolice.
    Najdrożej / najtaniej jak w rankingu: tylko obszary z headline()."""
    out = []
    for c in cards:
        city, extra = c["city"], {}
        qs = sorted(PriceStat.objects.filter(area=city, period="Q", market="all", segment="all"),
                    key=lambda ps: ps.period_start)[-CHART_QUARTERS:]
        if len(qs) >= 3:
            points = charts.sparkline([float(q.median_ppm) for q in qs], w=200, h=48)
            extra["trend"] = {"points": points, "last": points.split()[-1].split(","),
                              "from": quarter_label(qs[0].period_start), "to": quarter_label(qs[-1].period_start)}
        main = headline(levels(Site(city, preview))[2])
        if len(main) >= 2:
            extra["extremes"] = [("Najdrożej", main[0]), ("Najtaniej", main[-1])]
        out.append({**c, **extra})
    return out


def kind_words(kind):
    return ("dzielnice", "dzielnic", "dzielnica") if kind == Area.Kind.DISTRICT else ("osiedla", "osiedli", "osiedle")


def city_ranking(site):
    """Kontekst strony /<miasto>/ranking/ albo None (za mało danych)."""
    city = site.city
    if not site.until:
        return None
    cs = site.r12([city]).get(city.id)
    if cs is None:
        return None
    districts, neighbourhoods, main, mv = levels(site)
    if len(districts) + len(neighbourhoods) < RANKING_MIN_AREAS:
        return None
    gen = city_genitive(city.label)
    main_kind = main[0]["kind"]
    plural_nom, plural_gen, _ = kind_words(main_kind)
    of_city = f" {gen}" if gen else ""
    head = headline(main)
    top, bottom = head[0], head[-1]
    by_m2 = sorted(head, key=lambda r: -r["m2"])
    sec_cur = site.r12([city], market="wtorny").get(city.id)
    sec_prev = site.r12_prev([city], market="wtorny").get(city.id)
    city_sec_yoy = diff_pct(sec_cur.median, sec_prev.median) if sec_cur and sec_prev else None
    ctx = {
        "city": city, "site": site, "until": site.until, "stat": cs, "gen": gen,
        "main_kind": main_kind, "plural_nom": plural_nom, "plural_gen": plural_gen,
        "h1": f"Najdroższe i najtańsze {plural_nom}{of_city}",
        "districts": with_bars(districts, cs.median) if districts else None,
        "neighbourhoods": with_bars(neighbourhoods, cs.median) if neighbourhoods else None,
        "movers": mv, "top": top, "bottom": bottom, "head_skipped": top is not main[0] or bottom is not main[-1],
        "min_page_n": settings.MIN_TRANSACTIONS_PER_PAGE, "cheapest_m2": by_m2[0], "dearest_m2": by_m2[-1],
        "budget": BUDGET, "city_m2": BUDGET / cs.median, "city_sec_yoy": city_sec_yoy, "yoy_min_n": YOY_MIN_N,
        "district_heading": "Dawne dzielnice" if districts and all(r["hist"] for r in districts) else "Ranking dzielnic",
        "city_url": site.link(area_path(city)),
        "breadcrumbs": [(city.label, area_path(city)), (f"Ranking {plural_gen}", ranking_path(city))],
        "badge": site.badge(cs.n),
    }
    ctx["faq"] = ranking_faq(ctx)
    return ctx


def ranking_faq(c):
    city, until = c["city"], fmt_date(c["until"])
    top, bottom, loc = c["top"], c["bottom"], city.locative
    word = "dzielnica" if c["main_kind"] == Area.Kind.DISTRICT else "osiedle"
    adj = ("najdroższa", "najtańsza") if word == "dzielnica" else ("najdroższe", "najtańsze")
    of_city = f" {c['gen']}" if c["gen"] else f" ({city.label})"
    q_top = (f"Która dzielnica{of_city} jest najdroższa?" if word == "dzielnica"
             else f"Które osiedle{of_city} jest najdroższe?")
    items = [
        {"q": q_top,
         "a": f"{top['name']}: mediana {fmt_int(top['median'])} zł/m² z {fmt_int(top['n'])} "
              f"{plural_form(top['n'], 'transakcja')} w 12 miesiącach do {until}. To "
              f"{fmt_pct(top['diff'], 0)} wobec mediany całego miasta ({fmt_int(c['stat'].median)} zł/m²)."},
        {"q": f"Gdzie {loc} jest najtaniej?",
         "a": f"{adj[1][:1].upper() + adj[1][1:]} {word} to {bottom['name']}: mediana {fmt_int(bottom['median'])} zł/m² "
              f"({fmt_pct(bottom['diff'], 0)} wobec miasta, {fmt_int(bottom['n'])} "
              f"{plural_form(bottom['n'], 'transakcja')})."},
        {"q": f"Ile metrów mieszkania kupię {loc} za 500 tys. zł?",
         "a": f"Przy medianie całego miasta – ok. {fmt_int(c['city_m2'])} m². Najwięcej {c['cheapest_m2']['loc']} "
              f"(ok. {fmt_int(c['cheapest_m2']['m2'])} m²), najmniej {c['dearest_m2']['loc']} "
              f"(ok. {fmt_int(c['dearest_m2']['m2'])} m²). Do ceny dolicz koszty zakupu: PCC, notariusza i prowizję."},
    ]
    mv = c["movers"]
    if mv and mv["up"]:
        best = mv["up"][0]
        items.append({
            "q": f"Gdzie {loc} ceny rosną najszybciej?",
            "a": f"Na rynku wtórnym najszybciej drożały mieszkania {best['loc']}: {fmt_pct(best['yoy'], 1)} rok do roku. "
                 f"Porównujemy mediany z 12 miesięcy do {until} i 12 miesięcy wcześniej, tylko tam, gdzie w obu "
                 f"okresach było co najmniej {YOY_MIN_N} transakcji."})
    items.append({
        "q": "Dlaczego zmianę cen liczycie tylko dla rynku wtórnego?",
        "a": "Mediana wszystkich transakcji w dzielnicy czy osiedlu potrafi skoczyć o kilkadziesiąt procent tylko "
             "dlatego, że w danym roku sprzedano więcej nowych mieszkań albo do rejestru trafiła jedna duża "
             "inwestycja. Na rynku wtórnym ten efekt jest dużo mniejszy, więc zmiana lepiej oddaje ruch cen."})
    return items


# --- raport --------------------------------------------------------------------------------------

def edition_slug(edition: date):
    return f"ceny-mieszkan-{MONTHS_SLUG[edition.month - 1]}-{edition.year}"


def edition_label(edition: date):
    return f"{MONTHS_NOM[edition.month - 1]} {edition.year}"


def visible_ranking_cities():
    from pages.data import visible_cities
    return visible_cities(preview=False)


def _row_snap(r, city):
    return {"name": r["name"], "loc": r["loc"], "parent": r["parent"], "kind": r["kind"], "city": city.label, "path": r["path"],
            "median": round(r["median"]), "n": r["n"], "m2": round(r["m2"], 1),
            "sec_median": round(r["sec_median"]) if r["sec_median"] else None,
            "conc": round(r["conc"], 2) if r["conc"] else None,
            "yoy": round(r["yoy"], 1) if r["yoy"] is not None else None}


def city_snapshot(city):
    site = Site(city, preview=False)
    if not site.until:
        return None
    cur = {m: site.r12([city], market=m).get(city.id) for m in ("all", "pierwotny", "wtorny")}
    if cur["all"] is None:
        return None
    prev = {m: site.r12_prev([city], market=m).get(city.id) for m in ("all", "pierwotny", "wtorny")}
    districts, neighbourhoods, main, mv = levels(site)
    qs = sorted(PriceStat.objects.filter(area=city, period="Q", market="all", segment="all"),
                key=lambda ps: ps.period_start)[-8:]
    sizes = {ps.segment: ps for ps in PriceStat.objects.filter(
        area=city, period="R12", period_end=site.until, market="all", segment__in=[b[0] for b in SIZE_BUCKETS])}
    q_last = qs[-1] if qs else None
    q_prev = next((q for q in qs if q_last and q.period_start.year == q_last.period_start.year - 1
                   and q.period_start.month == q_last.period_start.month), None)

    def stat(m):
        s = cur[m]
        return {"median": round(s.median), "n": s.n} if s else None

    def yoy(m):
        return round(diff_pct(cur[m].median, prev[m].median), 1) if cur[m] and prev[m] else None

    return {
        "slug": city.slug, "name": city.label, "locative": city.locative, "gen": city_genitive(city.label),
        "path": area_path(city), "ranking_path": ranking_path(city), "until": site.until.isoformat(),
        "source": site.source, "all": stat("all"), "primary": stat("pierwotny"), "secondary": stat("wtorny"),
        "yoy": yoy("all"), "sec_yoy": yoy("wtorny"), "m2": round(BUDGET / cur["all"].median, 1),
        "quarters": [[q.period_start.isoformat(), round(float(q.median_ppm)), q.n] for q in qs],
        "q_last_yoy": round(diff_pct(float(q_last.median_ppm), float(q_prev.median_ppm)), 1) if q_prev else None,
        "sizes": [[key, label, round(float(sizes[key].median_ppm)), sizes[key].n]
                  for key, _, _, label in SIZE_BUCKETS if key in sizes],
        "level": main[0]["kind"] if main else None,
        "top": [_row_snap(r, city) for r in headline(main)[:3]],
        "bottom": [_row_snap(r, city) for r in headline(main)[-3:][::-1]] if len(headline(main)) > 3 else [],
        "movers": [_row_snap(r, city) for r in (mv["up"] + mv["down"])] if mv else [],
    }


def build_payload(edition: date, cities=None):
    """Liczby raportu w chwili budowy – później strona czyta tylko payload."""
    snaps = [s for s in (city_snapshot(c) for c in (cities if cities is not None else visible_ranking_cities())) if s]
    movers_all = [m for s in snaps for m in s["movers"]]
    up = sorted((m for m in movers_all if m["yoy"] > 0), key=lambda m: -m["yoy"])[:10]
    down = sorted((m for m in movers_all if m["yoy"] < 0), key=lambda m: m["yoy"])[:5]
    payload = {"edition": edition.isoformat(), "built_at": timezone.now().isoformat(), "cities": snaps,
               "movers_up": up, "movers_down": down, "budget": BUDGET, "yoy_min_n": YOY_MIN_N}
    payload["findings"] = findings(payload)
    return payload


def findings(p):
    """Najważniejsze wnioski – zdania wyłącznie z liczb z raportu."""
    cs = p["cities"]
    if len(cs) < 2:
        return []
    out = []
    by_med = sorted(cs, key=lambda c: -c["all"]["median"])
    hi, lo = by_med[0], by_med[-1]
    cheaper = fmt_pct(abs(diff_pct(lo['all']['median'], hi['all']['median'])), 0).lstrip("+")
    out.append(f"Najdrożej z {len(cs)} miast jest {hi['locative']}: mediana {fmt_int(hi['all']['median'])} zł/m² "
               f"w ostatnich 12 miesiącach. Najtaniej – {lo['locative']}: {fmt_int(lo['all']['median'])} zł/m², "
               f"czyli o {cheaper} mniej.")
    sec = [c for c in cs if c["sec_yoy"] is not None]
    if len(sec) >= 2:
        s = sorted(sec, key=lambda c: -c["sec_yoy"])
        if all(abs(c["sec_yoy"]) < 5 for c in sec):
            out.append(f"Na rynku wtórnym ceny prawie stoją: zmiana rok do roku od {fmt_pct(s[-1]['sec_yoy'])} "
                       f"({s[-1]['name']}) do {fmt_pct(s[0]['sec_yoy'])} ({s[0]['name']}).")
        else:
            out.append(f"Na rynku wtórnym zmiana rok do roku wyniosła od {fmt_pct(s[-1]['sec_yoy'])} "
                       f"({s[-1]['name']}) do {fmt_pct(s[0]['sec_yoy'])} ({s[0]['name']}).")
    m2 = sorted(cs, key=lambda c: -c["m2"])
    out.append(f"Za {fmt_int(p['budget'])} zł kupisz w medianie ok. {fmt_int(m2[0]['m2'])} m² {m2[0]['locative']}, "
               f"ale tylko ok. {fmt_int(m2[-1]['m2'])} m² {m2[-1]['locative']}.")
    small_dearer = [c for c in cs if len(c["sizes"]) >= 2 and c["sizes"][0][0] == "size_lt35"
                    and c["sizes"][-1][0] == "size_70plus" and c["sizes"][0][2] > c["sizes"][-1][2]]
    with_sizes = [c for c in cs if len(c["sizes"]) >= 2]
    if with_sizes:
        k = len(small_dearer)
        out.append(f"W {k} z {len(with_sizes)} miast metr małego mieszkania (do 35 m²) kosztował więcej niż metr "
                   f"mieszkania od 70 m²." if k else
                   "W żadnym z miast metr małego mieszkania (do 35 m²) nie był droższy niż metr mieszkania od 70 m².")
    if p["movers_up"]:
        top = p["movers_up"][:3]
        out.append("Najszybciej na rynku wtórnym drożały: " + ", ".join(
            f"{m['name']} ({m['city']}, {fmt_pct(m['yoy'])})" for m in top) + ".")
    return out


def report_context(report, visible):
    """Kontekst strony raportu z zamrożonego payloadu. visible – ścieżki stron, do których wolno linkować."""
    p = report.payload

    def link(path):
        return path if path in visible else None

    cities = []
    for i, c in enumerate(p["cities"]):
        cities.append({**c, "slug": c["path"].strip("/"), "url": link(c["path"]), "ranking_url": link(c["ranking_path"]),
                       "until_d": date.fromisoformat(c["until"]), "color": charts.SERIES[i % len(charts.SERIES)],
                       "level_words": kind_words(c["level"]) if c["level"] else None,
                       "top": [{**r, "url": link(r["path"])} for r in c["top"]],
                       "bottom": [{**r, "url": link(r["path"])} for r in c["bottom"]],
                       "has_conc": any(r.get("conc") for r in c["top"] + c["bottom"]),
                       "q_last": quarter_label(date.fromisoformat(c["quarters"][-1][0])) if c["quarters"] else None,
                       "q_last_median": c["quarters"][-1][1] if c["quarters"] else None})
    keys = sorted({q[0] for c in p["cities"] for q in c["quarters"]})[-CHART_QUARTERS:]
    labels = {}
    for k in keys:
        d = date.fromisoformat(k)
        labels[k] = (quarter_label(d), ROMAN[(d.month - 1) // 3], str(d.year))
    chart = charts.multi_line([{"name": c["name"], "slug": c["slug"], "color": c["color"],
                                "values": {q[0]: (q[1], q[2]) for q in c["quarters"] if q[0] in keys}}
                               for c in cities],
                              keys, labels) if keys else None
    qtable = [{"name": c["name"], "slug": c["slug"], "cells": [next((fmt_int(q[1]) for q in c["quarters"] if q[0] == k), "–")
                                            for k in keys]} for c in cities]
    sizes_head = [label for key, _, _, label in SIZE_BUCKETS]
    sizes = [{"name": c["name"], "slug": c["slug"], "cells": [next((s for s in c["sizes"] if s[0] == key), None)
                                           for key, _, _, _ in SIZE_BUCKETS]} for c in cities]
    until_dates = sorted({c["until_d"] for c in cities})
    return {
        "report": report, "p": p, "cities": cities, "chart": chart, "qkeys": [labels[k][0] for k in keys],
        "qtable": qtable, "sizes_head": sizes_head, "sizes": sizes, "findings": p["findings"],
        "movers_up": [{**m, "url": link(m["path"])} for m in p["movers_up"]],
        "movers_down": [{**m, "url": link(m["path"])} for m in p["movers_down"]],
        "edition": date.fromisoformat(p["edition"]), "edition_label": edition_label(date.fromisoformat(p["edition"])),
        "same_until": len(until_dates) == 1, "until_min": until_dates[0] if until_dates else None,
        "until_max": until_dates[-1] if until_dates else None,
        "built": timezone.datetime.fromisoformat(p["built_at"]).date(),
    }
