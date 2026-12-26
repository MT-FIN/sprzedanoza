"""Porównywarka okolic (/porownaj/): 2–4 miasta, dzielnice lub osiedla obok siebie, także z różnych miast.

Wybór jest w adresie (?o=krakow/dzielnica/podgorze&o=…), więc wynik można wysłać linkiem. Tylko agregaty z PriceStat
i tylko obszary, których strony są widoczne (≥ 20 transakcji). Zmiana r/r jak w rankingach: rynek wtórny,
≥ YOY_MIN_N transakcji w obu latach."""
import re

from geo.models import Area
from pages import charts, data, rankings
from pages.templatetags.pl import fmt_int, quarter_label
from stats.models import SIZE_BUCKETS, Composition, PriceStat

MAX = 4
PATH_RE = re.compile(r"^([a-z0-9-]{1,80})(?:/(dzielnica|osiedle)/([a-z0-9-]{1,120}))?$")
MARKETS = (("all", "Wszystkie"), ("wtorny", "Wtórny"), ("pierwotny", "Pierwotny"))
PERIODS = (("Q", "Kwartalnie", "kwartal"), ("Y", "Rocznie", "rok"))
POINTS = {"Q": 8, "Y": 10}
KIND = {"miasto": "miasto", "dzielnica": "dzielnica", "osiedle": "osiedle"}


def key_of(area):
    return data.area_path(area).strip("/")


class Places:
    """Rozpoznaje klucze z adresu; Site na miasto liczony raz."""

    def __init__(self, preview):
        self.cities = {c.slug: c for c in data.visible_cities(preview)}
        self.preview, self._sites = preview, {}

    def site(self, city):
        if city.slug not in self._sites:
            self._sites[city.slug] = data.Site(city, self.preview)
        return self._sites[city.slug]

    def find(self, key):
        m = PATH_RE.match(key.strip("/"))
        city = self.cities.get(m[1]) if m else None
        if city is None:
            return None
        area = city if m[2] is None else Area.objects.filter(city=city, kind=m[2], slug=m[3]) \
            .select_related("parent").defer("geom", "parent__geom").first()
        if area is None or not self.site(city).until or not self.site(city).link(data.area_path(area)):
            return None
        return area


def resolve(places, keys):
    """(obszary w kolejności z adresu, czy coś pominięto). Bez powtórzeń, najwyżej MAX."""
    out, skipped = [], False
    for k in keys[:20]:
        a = places.find(k)
        if a is None or len(out) >= MAX and a not in out:
            skipped = True
        elif a not in out:
            out.append(a)
    return out, skipped


def example(places, city):
    """Przykład na stronie bez wyboru: dwie dzielnice (albo osiedla) miasta z największą liczbą transakcji."""
    site = places.site(city)
    for kind in ("dzielnica", "osiedle"):
        areas = [a for a in Area.objects.filter(city=city, kind=kind).select_related("parent")
                 .defer("geom", "parent__geom") if site.link(data.area_path(a))]
        st = site.r12(areas)
        top = sorted((a for a in areas if a.id in st), key=lambda a: -st[a.id].n)[:2]
        if len(top) == 2:
            return top
    return list(places.cities.values())[:2]


def suggestions(places, chosen, limit=6):
    """Co dodać: sąsiedzi ostatnio wybranej okolicy (ten sam poziom) i jej miasto."""
    if not chosen or len(chosen) >= MAX:
        return []
    last = chosen[-1]
    if last.kind == Area.Kind.CITY:
        found = [c for c in places.cities.values() if places.site(c).link(data.area_path(c))]
    else:
        geom = Area.objects.filter(id=last.id).values_list("geom", flat=True).get()
        near = Area.objects.filter(city=last.city, kind=last.kind, geom__dwithin=(geom, 50)).defer("geom").order_by("name")
        found = [last.city, *near]
    site = places.site
    return [a for a in found if a not in chosen
            and site(a if a.kind == Area.Kind.CITY else a.city).link(data.area_path(a))][:limit]


def labels(areas):
    """Krótkie nazwy; przy powtórzeniu (Stare Miasto w dwóch miastach, dzielnica i osiedle Podgórze) z dopiskiem."""
    out = []
    for a in areas:
        same = [b for b in areas if b.label == a.label]
        if len(same) == 1:
            out.append(a.label)
        elif len({b.city_id for b in same}) == len(same):
            out.append(f"{a.label} ({a.city.label})" if a.city_id else a.label)
        else:
            out.append(f"{a.label} ({KIND[a.kind]}{', ' + a.city.label if a.city_id else ''})")
    return out


def item(area, name, color, site, m2):
    cur = {m: site.r12([area], market=m).get(area.id) for m, _ in MARKETS}
    s = cur["all"]
    if s is None:
        return None
    prev = site.r12_prev([area], market="wtorny").get(area.id)
    sec = cur["wtorny"]
    yoy = data.diff_pct(sec.median, prev.median) if sec and prev and min(sec.n, prev.n) >= rankings.YOY_MIN_N else None
    comp = Composition.objects.filter(area=area, period="R12", period_end=site.until).first()
    conc = comp.n_top_address / comp.n if comp and comp.n else 0
    sizes = {b["key"]: b for b in data.size_buckets(area, site, s)}
    est = data.estimate(s, m2, list(sizes.values()))
    parent = area.parent.label if area.parent_id and area.parent.kind == Area.Kind.DISTRICT else ""
    where = [x for x in (KIND[area.kind], parent if parent != area.label else "",
                         area.city.label if area.city_id else "") if x]
    return {"area": area, "slug": key_of(area), "name": name, "sub": " · ".join(where), "color": color,
            "url": site.link(data.area_path(area)), "loc": area.locative, "until": site.until, "stat": s,
            "sec": sec, "prim": cur["pierwotny"], "yoy": yoy, "sizes": sizes, "est": est["est"],
            "m2_500": rankings.BUDGET / s.median, "conc": conc if conc >= rankings.CONCENTRATION else None,
            "new_share": comp.n_primary / comp.n if comp and comp.n and comp.n_primary + comp.n_secondary else None}


def market_known(n, ps):
    """Czy w okresie dość transakcji ma znany rynek. Brak wiersza rynku = mniej niż MIN_N_STAT transakcji."""
    parts = [n.get((ps.area_id, ps.period_start, m), 9) for m in ("pierwotny", "wtorny")]
    return sum(parts) >= data.MARKET_KNOWN_YOY * n.get((ps.area_id, ps.period_start, "all"), 0)


def series(items, market, period):
    """Dane wykresu: mediany w pełnych kwartałach (miasta, dzielnice) albo latach (także osiedla)."""
    by = {i["area"].id: {} for i in items}
    rows = list(PriceStat.objects.filter(area__in=by, segment="all", period=period))
    if market != "all":
        # bez okresów, w których zbyt wiele transakcji nie ma oznaczonego rynku (Poznań do połowy 2025)
        n = {(ps.area_id, ps.period_start, ps.market): ps.n for ps in rows}
        rows = [ps for ps in rows if ps.market == market and market_known(n, ps)]
    for ps in rows:
        if ps.market != market:
            continue
        by[ps.area_id][ps.period_start.isoformat()] = (float(ps.median_ppm), ps.n, ps.period_start)
    keys = sorted({k for v in by.values() for k in v})[-POINTS[period]:]
    lab = {}
    for v in by.values():
        for k, (_, _, d) in v.items():
            lab[k] = (quarter_label(d), data.ROMAN[(d.month - 1) // 3], str(d.year)) if period == "Q" \
                else (str(d.year), str(d.year), "")
    if len(keys) < 2:
        return None
    chart = charts.multi_line([{"name": i["name"], "slug": i["slug"], "color": i["color"],
                                "values": {k: v[:2] for k, v in by[i["area"].id].items() if k in keys}}
                               for i in items], keys, lab)
    return {"chart": chart, "heads": [lab[k][0] for k in keys],
            "table": [{"name": i["name"], "slug": i["slug"],
                       "cells": [fmt_int(by[i["area"].id][k][0]) if k in by[i["area"].id] else "–" for k in keys]}
                      for i in items]}


def compare(areas, places, m2, market, period):
    names = labels(areas)
    items = [item(a, n, charts.SERIES[k], places.site(a if a.kind == Area.Kind.CITY else a.city), m2)
             for k, (a, n) in enumerate(zip(areas, names))]
    items = [i for i in items if i]
    if not items:
        return None
    if len({i["area"].city_id or i["area"].id for i in items}) > 1:  # „na Starym Mieście (Poznań)”
        for i in items:
            if i["area"].city_id:
                i["loc"] += f" ({i['area'].city.label})"
    first = items[0]["stat"].median
    for i in items[1:]:
        i["diff"] = data.diff_pct(i["stat"].median, first)
    quarterly = all(i["area"].kind != Area.Kind.NEIGHBOURHOOD for i in items)
    period = "Y" if not quarterly or period == "rok" else "Q"
    cheap, dear = min(items, key=lambda i: i["stat"].median), max(items, key=lambda i: i["stat"].median)
    gap = data.diff_pct(dear["stat"].median, cheap["stat"].median) if len(items) > 1 else None
    until = {i["until"] for i in items}
    return {"items": items, "m2": m2, "market": market, "period": period, "quarterly": quarterly,
            "cheap": cheap, "dear": dear, "gap": gap, "est_gap": dear["est"] - cheap["est"],
            "same_until": len(until) == 1, "until": min(until), "any_conc": any(i["conc"] for i in items),
            "sizes": [{"label": label, "cells": [i["sizes"].get(key) for i in items]}
                      for key, _, _, label in SIZE_BUCKETS if any(key in i["sizes"] for i in items)],
            "trend": series(items, market, period), "full": len(items) >= MAX}
