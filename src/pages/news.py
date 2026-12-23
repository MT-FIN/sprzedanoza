"""„Co nowego w okolicy”: akty, które ostatnio wpisano do rejestru (Transaction.version_ts – data wpisu w RCN).

To NIE jest zmiana cen, tylko porcja nowych danych: akt trafia do rejestru z opóźnieniem 1–6 miesięcy, zależnie od powiatu.
Okno kończy się na ostatnim wpisie, jaki mamy dla miasta (nie na dzisiejszej dacie): 4 tygodnie, a przy mniej niż MIN_N
wpisach 12 tygodni; poniżej tego bloku nie ma. Data wpisu zmienia się też przy poprawkach starych aktów (Gdańsk poprawia
hurtowo), dlatego liczymy tylko akty podpisane najwyżej rok przed końcem okna. Tylko agregaty, mediana od MIN_N transakcji.
"""
import statistics
from collections import Counter, defaultdict
from datetime import timedelta

from django.db.models import Max
from django.utils import timezone

from geo.models import Area, Street
from pages import data
from pages.checker import store
from pages.templatetags.pl import fmt_date, fmt_int, plural_form
from rcn.models import Transaction, Unit

MIN_N = 10
SHORT, LONG = 28, 84  # dni
BARS_MIN = 30  # od tylu wpisów w 12 tygodniach pokazujemy słupki tygodniowe
CONCENTRATION = 0.5
MONTHS_GEN = ("stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
              "października", "listopada", "grudnia")
MONTHS_LOC = ("styczniu", "lutym", "marcu", "kwietniu", "maju", "czerwcu", "lipcu", "sierpniu", "wrześniu",
              "październiku", "listopadzie", "grudniu")


def doc_span(first, last):
    """„od maja do września 2026”, „w maju 2026”."""
    if (first.year, first.month) == (last.year, last.month):
        return f"{'we' if first.month == 9 else 'w'} {MONTHS_LOC[first.month - 1]} {first.year}"
    y = f" {first.year}" if first.year != last.year else ""
    return f"od {MONTHS_GEN[first.month - 1]}{y} do {MONTHS_GEN[last.month - 1]} {last.year}"


def summary(rows):
    """rows: (dni od końca okna, zł/m², rynek, data aktu, punkt adresowy)."""
    for days in (SHORT, LONG):
        part = [r for r in rows if r[0] < days]
        if len(part) >= MIN_N:
            break
    else:
        return None
    docs = sorted(r[3] for r in part)
    known = [r[2] for r in part if r[2]]
    top = max(Counter(r[4] for r in part if r[4]).values(), default=0) / len(part)
    weeks = Counter(r[0] // 7 for r in rows)
    return {"n": len(part), "weeks": days // 7, "median": float(statistics.median(r[1] for r in part)),
            "new_share": known.count("pierwotny") / len(known) if len(known) >= MIN_N else None,
            "docs": doc_span(docs[len(docs) // 10], docs[len(docs) * 9 // 10]),
            "conc": top if top >= CONCENTRATION else None,
            "bars": [weeks.get(i, 0) for i in range(LONG // 7 - 1, -1, -1)] if len(rows) >= BARS_MIN else None}


def digest(city, until):
    """Podsumowania wszystkich obszarów i ulic miasta z jednego zapytania; w pamięci do następnego importu."""
    key = f"news:{city.id}:{until}"
    out = store().get(key)
    if out is not None:
        return out
    last = Transaction.objects.filter(feed__city=city).aggregate(m=Max("version_ts"))["m"]
    out = {"end": timezone.localtime(last).date() if last else None, "areas": {}, "streets": {}}
    if last:
        end = out["end"]
        areas, streets = defaultdict(list), defaultdict(list)
        qs = Unit.objects.filter(is_clean=True, city=city, transaction__feed__city=city, doc_date__gte=end - timedelta(days=365),
                                 transaction__version_ts__date__gt=end - timedelta(days=LONG))
        for ver, ppm, market, doc, addr, d, n, s in qs.values_list(
                "transaction__version_ts__date", "ppm", "market", "doc_date", "address_point_id", "district_id",
                "neighbourhood_id", "street_id"):
            row = ((end - ver).days, ppm, market, doc, addr)
            for a in (city.id, d, n):
                if a:
                    areas[a].append(row)
            if s:
                streets[s].append(row)
        for src, dst in ((areas, out["areas"]), (streets, out["streets"])):
            for k, rows in src.items():
                r = summary(rows)
                if r:
                    dst[k] = r
    store().set(key, out, 7 * 86400)
    return out


def top_places(area, site, dg, limit=5):
    """Gdzie przybyło najwięcej: dzielnice (miasto) albo ulice (dzielnica, osiedle) z widoczną stroną."""
    if area.kind == Area.Kind.CITY:
        objs, src, path = Area.objects.filter(city=area, kind=Area.Kind.DISTRICT).defer("geom"), dg["areas"], data.area_path
        want = dg["areas"][area.id]["weeks"]
    else:
        field = "main_district" if area.kind == Area.Kind.DISTRICT else "main_neighbourhood"
        objs = Street.objects.filter(**{field: area}, id__in=dg["streets"]).select_related("city").defer("city__geom")
        src, path, want = dg["streets"], data.street_path, dg["areas"][area.id]["weeks"]
    rows = [{"name": o.label, "url": site.link(path(o)), "n": src[o.id]["n"], "median": src[o.id]["median"]}
            for o in objs if o.id in src and src[o.id]["weeks"] == want]  # to samo okno co w nagłówku
    return sorted((r for r in rows if r["url"]), key=lambda r: -r["n"])[:limit]


def block(area, site):
    dg = digest(site.city, site.until)
    s = dg["areas"].get(area.id)
    if s is None:
        return None
    out = {**s, "end": dg["end"], "start": dg["end"] - timedelta(days=s["weeks"] * 7 - 1),
           "top": top_places(area, site, dg), "top_word": "dzielnice" if area.kind == Area.Kind.CITY else "ulice"}
    if s["bars"]:
        hi, n = max(s["bars"]), len(s["bars"])
        out["bars"] = []
        for i, v in enumerate(s["bars"]):
            a = dg["end"] - timedelta(days=(n - i) * 7 - 1)
            b = a + timedelta(days=6)
            out["bars"].append({"n": v, "h": f"{v / hi * 100:.0f}", "on": n - i <= s["weeks"],
                                "t": f"{a:%d.%m}–{fmt_date(b)}: {fmt_int(v)} {plural_form(v, 'wpis')}"})
    return out


def home_cards(preview, cities):
    """Strona główna: ile aktów przybyło w każdym mieście i w której dzielnicy najwięcej."""
    out = []
    for c in cities:
        site = data.Site(c["city"], preview)
        b = block(c["city"], site)
        if b and c["url"]:
            out.append({"name": c["city"].label, "url": c["url"] + "#nowe", "n": b["n"], "weeks": b["weeks"],
                        "end": b["end"], "docs": b["docs"], "top": b["top"][0] if b["top"] else None})
    return out


def warm():
    for city in Area.objects.filter(kind=Area.Kind.CITY).defer("geom"):
        until = data.data_until(city)
        if until:
            digest(city, until)
