"""Poradniki (/poradniki/) i strona „O serwisie”.

Teksty są napisane w szablonach (templates/site/guides/), a liczby liczymy na bieżąco z PriceStat, więc tekst nie
może stwierdzać niczego, co przestałoby być prawdą po aktualizacji danych: kolejność miast, kierunek zmian i przykłady
wybiera kod, a akapit bez danych znika.

Publikacja: published=None → strona tylko w podglądzie (dla odwiedzających 404, bez linków i mapy strony). Datę wpisuje
się dopiero, gdy właściciel serwisu przeczyta i zaakceptuje tekst.
"""
from dataclasses import dataclass
from datetime import date

from geo.models import Area
from pages import costs, data, rankings
from stats.models import Composition, PriceStat

ABOUT_PUBLISHED = date(2026, 12, 28)
SMALL, MEDIUM = "size_lt35", "size_35_50"
MIN_N = 20  # małe mieszkania w dzielnicy – od tylu transakcji wymieniamy ją w tekście
EXAMPLE_MIN_N = 200  # przykłady „pułapek” – tylko z dużych prób
EXAMPLE_SHIFT = 0.2  # o tyle musi wzrosnąć udział rynku pierwotnego, żeby tłumaczyć nim wzrost mediany
AD_M2 = 45  # przykładowe ogłoszenie


@dataclass(frozen=True)
class Guide:
    slug: str
    title: str
    lead: str
    description: str
    build: str  # klucz funkcji budującej kontekst (context)
    published: date | None = None

    @property
    def path(self):
        return f"/poradniki/{self.slug}/"

    @property
    def template(self):
        return f"site/guides/{self.slug}.html"


GUIDES = (
    Guide("ile-kosztuje-kawalerka", "Ile naprawdę kosztuje kawalerka? Pięć miast w liczbach",
          "Ceny małych mieszkań z aktów notarialnych: ile się płaci, gdzie jest taniej i kiedy opłaca się dopłacić do większego.",
          "Ile kosztuje kawalerka w Warszawie, Krakowie, Wrocławiu, Poznaniu i Gdańsku: mediany cen z aktów "
          "notarialnych, tańsze i droższe dzielnice, rata i koszty zakupu.", "small_flats", date(2026, 12, 28)),
    Guide("jak-czytac-ceny-transakcyjne", "Cena z ogłoszenia a cena z aktu. Jak czytać ceny transakcyjne",
          "Pięć pułapek, przez które ta sama okolica wygląda na drogą albo tanią, i sposób na sprawdzenie ogłoszenia w kilka minut.",
          "Czym różni się cena ofertowa od transakcyjnej, co mówi mediana, dlaczego średnia dzielnicy potrafi "
          "skoczyć bez wzrostu cen i jak sprawdzić cenę z ogłoszenia.", "reading_prices", date(2026, 12, 28)),
)


def visible(preview):
    return [g for g in GUIDES if preview or g.published]


def find(slug, preview):
    return next((g for g in visible(preview) if g.slug == slug), None)


def sitemap_paths():
    ready = visible(False)
    return ((("/poradniki/",) if ready else ()) + tuple(g.path for g in ready)
            + (("/o-serwisie/",) if ABOUT_PUBLISHED else ()))


def _sites(preview):
    return [s for s in (data.Site(c, preview) for c in data.visible_cities(preview)) if s.until]


# --- kawalerki -----------------------------------------------------------------------------------

def _small_city(site, loan):
    city = site.city
    seg = {p.segment: p for p in PriceStat.objects.filter(
        area=city, period="R12", period_end=site.until, market="all", segment__in=(SMALL, MEDIUM))}
    whole = site.r12([city]).get(city.id)
    if SMALL not in seg or whole is None:
        return None
    s = seg[SMALL]
    price, ppm, m2 = float(s.median_price), float(s.median_ppm), float(s.median_area_m2)
    row = {"name": city.label, "loc": city.locative, "url": site.link(data.area_path(city)), "until": site.until,
           "n": s.n, "price": price, "ppm": ppm, "m2": m2, "city_ppm": whole.median,
           "premium": data.diff_pct(ppm, whole.median), "slug": city.slug}
    if MEDIUM in seg and float(seg[MEDIUM].median_area_m2) > m2:
        b = seg[MEDIUM]
        row["bigger"] = {"price": float(b.median_price), "m2": float(b.median_area_m2),
                         "extra": float(b.median_price) - price, "extra_m2": float(b.median_area_m2) - m2}
        row["bigger"]["per_m2"] = round(row["bigger"]["extra"] / row["bigger"]["extra_m2"], -2)
    row["down"] = price * loan["down"] / 100
    row["inst"] = round(costs.annuity(price - row["down"], loan["rate"], loan["years"]), -1)
    row["buy"] = costs.purchase_costs(price, mortgage=True)["total"]
    row["cash"] = row["down"] + row["buy"]
    # dzielnice: bez tych, w których ponad połowa transakcji pochodzi spod jednego adresu
    areas = {a.id: a for a in Area.objects.filter(city=city, kind=Area.Kind.DISTRICT).defer("geom")}
    skip = {c.area_id for c in Composition.objects.filter(area__in=areas, period="R12", period_end=site.until)
            if c.n and c.n_top_address / c.n >= rankings.CONCENTRATION}
    ds = [{"name": areas[p.area_id].label, "url": site.link(data.area_path(areas[p.area_id])),
           "price": float(p.median_price), "m2": float(p.median_area_m2), "n": p.n}
          for p in PriceStat.objects.filter(area__in=areas, period="R12", period_end=site.until, market="all",
                                            segment=SMALL, n__gte=MIN_N) if p.area_id not in skip]
    ds.sort(key=lambda r: r["price"])
    k = 3 if len(ds) >= 6 else 1
    row["cheap"], row["dear"] = (ds[:k], ds[-k:][::-1]) if len(ds) >= 2 else ([], [])
    row["hist"] = bool(areas) and all(a.is_historical for a in areas.values())
    return row


def small_flats(preview, loan):
    rows = [r for r in (_small_city(s, loan) for s in _sites(preview)) if r]
    if len(rows) < 2:
        return None
    rows.sort(key=lambda r: -r["price"])
    top = rows[0]["price"]
    for r in rows:
        r["w"] = f"{r['price'] / top * 100:.1f}"
    more = [r for r in rows if r.get("bigger")]
    return {"rows": rows, "dear": rows[0], "cheap": rows[-1], "gap": rows[0]["price"] - rows[-1]["price"],
            "n": sum(r["n"] for r in rows), "premium_all": all(r["premium"] > 0 for r in rows),
            "premium_lo": min(r["premium"] for r in rows), "premium_hi": max(r["premium"] for r in rows),
            "bigger": more, "bigger_cheaper": bool(more) and all(r["bigger"]["per_m2"] < r["ppm"] for r in more),
            **loan,
            "until_min": min(r["until"] for r in rows), "until_max": max(r["until"] for r in rows)}


# --- jak czytać ceny -----------------------------------------------------------------------------

def _pitfalls(site):
    """Kandydaci na przykłady: skok mediany przez udział nowych mieszkań oraz jedna dominująca inwestycja."""
    areas = {a.id: a for a in Area.objects.filter(city=site.city).exclude(kind=Area.Kind.CITY).defer("geom")
             if site.link(data.area_path(a))}
    cur, prev = site.r12(areas), site.r12_prev(areas)
    new = site.r12(areas, "pierwotny")
    sec, sec_prev = site.r12(areas, "wtorny"), site.r12_prev(areas, "wtorny")
    comp = {(c.area_id, c.period_end): c for c in Composition.objects.filter(area__in=areas, period="R12")}
    mix, single = [], []
    for i, a in areas.items():
        now, before = comp.get((i, site.until)), comp.get((i, site.prev_until))
        if i not in cur or cur[i].n < EXAMPLE_MIN_N or not now:
            continue
        base = {"name": a.label, "loc": a.locative, "city": site.city.label, "url": site.link(data.area_path(a)),
                "median": cur[i].median, "n": cur[i].n, "until": site.until}
        share = now.n_top_address / now.n
        if share >= rankings.CONCENTRATION:
            single.append({**base, "share": share})
        if before and i in prev and i in sec and i in sec_prev and prev[i].n >= EXAMPLE_MIN_N \
                and min(sec[i].n, sec_prev[i].n) >= rankings.YOY_MIN_N:
            yoy, sec_yoy = data.diff_pct(cur[i].median, prev[i].median), data.diff_pct(sec[i].median, sec_prev[i].median)
            was, is_ = before.n_primary / before.n, now.n_primary / now.n
            dearer = i in new and new[i].median > sec[i].median  # tekst mówi, że nowe mieszkania są droższe
            if yoy >= 5 and sec_yoy <= 0 and is_ - was >= EXAMPLE_SHIFT and dearer:
                mix.append({**base, "yoy": yoy, "sec_yoy": sec_yoy, "was": was, "now": is_})
    return mix, single


def _ad_example(site):
    """Wymyślone ogłoszenie w prawdziwej dzielnicy: cena tuż powyżej trzeciego kwartyla dla tego metrażu."""
    best = None
    areas = [a for a in Area.objects.filter(city=site.city, kind=Area.Kind.DISTRICT).defer("geom")
             if site.link(data.area_path(a))]
    for a in areas:
        s = site.r12([a]).get(a.id)
        if s and (best is None or s.n > best[1].n):
            best = (a, s)
    if not best:
        return None
    a, s = best
    b = data.bucket_for(data.size_buckets(a, site, s), AD_M2)
    if not b:
        return None
    st = b["stat"]
    price = -(-st.q3 * AD_M2 // 10_000) * 10_000
    return {"name": a.label, "city": site.city.label, "url": site.link(data.area_path(a)), "m2": AD_M2,
            "price": price, "ppm": price / AD_M2, "bucket": b["label"], "stat": st, "until": site.until,
            "over": data.diff_pct(price / AD_M2, st.median), "typical": st.median * AD_M2,
            "lo": st.q1 * AD_M2, "hi": st.q3 * AD_M2}


def reading_prices(preview, loan):
    sites = _sites(preview)
    rows, mix, single = [], [], []
    for site in sites:
        c = site.city
        ps = PriceStat.objects.filter(area=c, period="R12", period_end=site.until, segment="all", market="all").first()
        if ps is None:
            continue
        sizes = {p.segment: float(p.median_ppm) for p in PriceStat.objects.filter(
            area=c, period="R12", period_end=site.until, market="all", segment__in=(SMALL, "size_70plus"))}
        rows.append({"name": c.label, "url": site.link(data.area_path(c)), "until": site.until,
                     "median": float(ps.median_ppm), "mean": float(ps.mean_ppm),
                     "diff": float(ps.mean_ppm - ps.median_ppm), "small": sizes.get(SMALL),
                     "large": sizes.get("size_70plus")})
        m, s = _pitfalls(site)
        mix, single = mix + m, single + s
    if not rows:
        return None
    by_city = {s.city.slug: s for s in sites}
    return {"rows": rows, "mean_higher": all(r["diff"] > 0 for r in rows), "widest": max(rows, key=lambda r: r["diff"]),
            "sizes": [r for r in rows if r["small"] and r["large"]],
            "mix": max(mix, key=lambda r: (round(r["now"] - r["was"], 2), r["yoy"] - r["sec_yoy"]), default=None),
            "single": max(single, key=lambda r: r["share"], default=None),
            "ad": _ad_example(by_city.get("krakow", sites[0])),
            "until_min": min(r["until"] for r in rows), "until_max": max(r["until"] for r in rows)}


def context(guide, preview, loan):
    """loan: {"rate": %, "down": %, "years": lat} – te same wartości startowe co w kalkulatorze raty."""
    return {"small_flats": small_flats, "reading_prices": reading_prices}[guide.build](preview, loan)
