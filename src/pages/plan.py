"""„Plan zakupu mieszkania” – kreator: budżet → metraż → okolice → kompromisy → plan do PDF.

Serwer daje tylko tabelę cen okolic (agregaty z PriceStat, n ≥ 10). Budżet, okolice i kompromisy liczy plan.js
w przeglądarce, więc dochód i oszczędności nie trafiają na serwer.
Statusy okolic są takie same jak w afford.py („Gdzie mnie stać?”).
"""
from collections import defaultdict

from geo.models import Area
from pages import data, rankings
from stats.models import SIZE_BUCKETS, Composition, PriceStat

SEGMENTS = [b[0] for b in SIZE_BUCKETS]


def _pair(v):
    return [round(float(v[0])), round(float(v[1]))] if v else 0


def city_prices(city, preview):
    """Miasto z okolicami. Ceny: [mediana, dolny kwartyl]; "a" – wszystkie transakcje, "s" – według metrażu,
    "w"/"p" – rynek wtórny i pierwotny. 0 = za mało transakcji."""
    site = data.Site(city, preview)
    if not site.until:
        return None
    retired = rankings.retired_paths(city)
    areas = [a for a in Area.objects.filter(city=city, kind__in=(Area.Kind.DISTRICT, Area.Kind.NEIGHBOURHOOD))
             .select_related("parent").defer("geom", "parent__geom") if data.area_path(a) not in retired]
    stats, count = defaultdict(dict), {}
    qs = PriceStat.objects.filter(area__in=[city.id, *(a.id for a in areas)], period="R12", period_end=site.until)
    for aid, market, seg, med, q1, n in qs.values_list("area_id", "market", "segment", "median_ppm", "p25_ppm", "n"):
        if market == "all" or seg == "all":
            stats[aid][market, seg] = (med, q1)
        if (market, seg) == ("all", "all"):
            count[aid] = n
    if city.id not in count:
        return None
    conc = {c.area_id for c in Composition.objects.filter(area__in=areas, period="R12", period_end=site.until)
            if c.n and c.n_top_address / c.n >= rankings.CONCENTRATION}

    def prices(aid):
        s = stats[aid]
        return {"a": _pair(s["all", "all"]), "s": [_pair(s.get(("all", k))) for k in SEGMENTS],
                "w": _pair(s.get(("wtorny", "all"))), "p": _pair(s.get(("pierwotny", "all")))}

    rows = [{"k": data.area_path(a), "t": a.label, "d": int(a.kind == Area.Kind.DISTRICT), "n": count[a.id],
             "u": int(site.link(data.area_path(a)) is not None), "c": int(a.id in conc),
             "o": a.parent.label if a.parent and a.parent.kind == Area.Kind.DISTRICT else "", **prices(a.id)}
            for a in areas if a.id in count]
    districts = sum(r["d"] for r in rows)
    return {"slug": city.slug, "name": city.label, "loc": city.locative, "until": data.fmt_date(site.until),
            "main": "d" if districts >= rankings.MAIN_LEVEL_MIN or districts == len(rows) else "o",
            "n": count[city.id], **prices(city.id), "areas": rows}


def plan_data(preview):
    return [c for c in (city_prices(c, preview) for c in data.visible_cities(preview)) if c and c["areas"]]
