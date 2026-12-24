"""Quiz „Zgadnij cenę” (/zgadnij-cene/): na mapie widać dzielnicę albo osiedle, gracz zgaduje medianę zł/m².
Wygląd, punkty i tytuły według projektu Claude Design (docs/design/quiz/HANDOFF-quiz.md).

Losowanie, punkty i wynik liczy przeglądarka (static/site/js/quiz.js). Serwer oddaje dla miasta mapę i mediany
z PriceStat – te same agregaty, które są na publicznych stronach. Odpowiedzi nie są tajne: to zabawa, nie konkurs.
"""
import math

from django.conf import settings
from django.core.cache import cache

from geo.models import Area
from pages import afford, charts, data, rankings

ROUNDS = 5
FULL = ROUNDS * 100
MIX = "piec-miast"  # tryb: po jednej okolicy z pięciu miast
# (od ilu punktów, tytuł, zakres, plik obrazka do udostępniania)
RANKS = [(450, "Rzeczoznawca", "450–500 pkt", "rzeczoznawca"),
         (350, "Notariusz by się nie powstydził", "350–449", "notariusz"),
         (250, "Bystry kupujący", "250–349", "kupujacy"),
         (150, "Czytelnik ogłoszeń", "150–249", "czytelnik"),
         (0, "Turysta", "0–149", "turysta")]


def rank_for(points):
    return next(r for r in RANKS if points >= r[0])


def city_data(city, preview):
    """Mapa i mediany jednego miasta albo None, gdy okolic jest za mało na jedną grę."""
    site = data.Site(city, preview)
    if not site.until:
        return None
    key = f"quiz3:{city.slug}:{site.until}:{int(preview)}"
    out = cache.get(key)
    if out is None:
        out = build(site)
        cache.set(key, out or {}, 600)
    return out or None


def playable(r):
    """Do zgadywania: ze stroną, od progu strony (≥ 20 transakcji) i bez dominującej jednej inwestycji."""
    return r["url"] and not r["conc"] and r["n"] >= settings.MIN_TRANSACTIONS_PER_PAGE


def build(site):
    city = site.city
    retired = rankings.retired_paths(city)
    found = {k: rankings.area_rows(site, k, retired) for k in ("dzielnica", "osiedle")}
    # tło mapy jak w rankingu: dzielnice, a gdy jest ich mało (Wrocław, Poznań) – osiedla
    main = "dzielnica" if len(found["dzielnica"]) >= rankings.MAIN_LEVEL_MIN else "osiedle"
    base = {r["id"]: r for r in found[main]}
    pool = [r for r in found[main] if playable(r)]
    if main == "dzielnica":  # osiedla rysujemy własnym obrysem na tle dzielnic
        taken = {r["name"] for r in found[main]}
        pool += [r for r in found["osiedle"] if playable(r) and r["name"] not in taken]
    ref = site.r12([city]).get(city.id)
    if len(pool) < ROUNDS or ref is None:
        return None
    areas = [a for a in Area.objects.filter(city=city, kind=main).defer("geom") if data.area_path(a) not in retired]
    extra = list(Area.objects.filter(id__in=[r["id"] for r in pool if r["id"] not in base]).defer("geom"))
    parents = {a.id: a.parent for a in Area.objects.filter(id__in=[r["id"] for r in pool]).select_related("parent")
               .defer("geom", "parent__geom")}
    breaks = site.breaks if main == "dzielnica" else charts.quantile_breaks([r["median"] for r in base.values()])
    cells = []
    for a in areas:
        r = base.get(a.id)
        bg, fg = charts.RAMP[charts.ramp_class(r["median"], breaks)] if r else ("#FFFFFF", "#5A6474")
        cells.append({"id": a.id, "row": r, "bg": bg, "fg": fg, "selected": False})
    amap = data.area_map(city, areas + extra, cells + [{"id": a.id, "row": None, "selected": False} for a in extra])
    ground = [s for s in amap["shapes"] if "bg" in s]
    afford.thin_labels(ground)
    own = {s["id"]: s["d"] for s in amap["shapes"] if "bg" not in s}

    def kind(r):
        p = parents[r["id"]]
        if r["kind"] == "dzielnica" or not p or p.kind != Area.Kind.DISTRICT or p.label == r["name"]:
            return r["kind"]
        return f"osiedle · {p.label}" if p.is_historical else f"osiedle w dzielnicy {p.label}"

    meds = [r["median"] for r in pool]
    return {
        "slug": city.slug, "name": city.label, "loc": city.locative, "median": round(ref.median), "n": ref.n,
        "url": site.link(data.area_path(city)), "until": site.until.isoformat(), "kind": main,
        "source": amap["source"], "w": amap["w"], "h": amap["h"], "outline": amap["outline"],
        "legend": charts.legend(breaks),
        # suwak i skala wyniku: z zapasem poza najtańszą i najdroższą okolicę (Kraków: 8–24 tys. jak w projekcie)
        "lo": math.floor(min(meds) * .72 / 1000) * 1000, "hi": math.ceil(max(meds) * 1.2 / 1000) * 1000,
        "start": round(ref.median / 500) * 500,
        "shapes": [{"id": s["id"], "d": s["d"], "bg": s["bg"], "fg": s["fg"], "lx": s["lx"], "ly": s["ly"],
                    "sm": s["small"], "val": f"{s['row']['median'] / 1000:.1f}".replace(".", ",") if s["row"] else ""}
                   for s in ground],
        "places": [{"id": r["id"], "name": r["name"], "type": kind(r), "loc": r["loc"], "median": round(r["median"]),
                    "n": r["n"], "url": r["url"], "d": own.get(r["id"]),
                    "bg": charts.RAMP[charts.ramp_class(r["median"], breaks)][0]} for r in pool]}
