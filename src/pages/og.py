"""Dane do obrazków przy udostępnianiu linku: /obraz/<adres strony>.png i /obraz/start.png. Rysuje pages/og_draw.py.

Tylko agregaty, które są na samej stronie (PriceStat, n ≥ 10). Miejsce bez statystyki dostaje obrazek ogólny.
"""
from geo.models import Area
from pages import data
from pages.templatetags.pl import fmt_date, fmt_int, plural_form
from stats.models import PriceStat

QUARTERS = 8
START = "/obraz/start.png"


def path_for(page_path, stat, until):
    """Adres obrazka; parametr v zmienia się z danymi, żeby Facebook i Cloudflare nie trzymały starego."""
    return f"/obraz{page_path.rstrip('/')}.png?v={until:%y%m%d}-{round(stat.median)}-{stat.n}"


def base(stat, months, until):
    return {"value": fmt_int(stat.median), "unit": "zł/m²",
            "note": f"mediana z {months} miesięcy · {fmt_int(stat.n)} {plural_form(stat.n, 'transakcja')}",
            "footer": f"Rejestr Cen Nieruchomości · dane do {fmt_date(until)}"}


def against(rows):
    return {"title": "Na tle okolicy, zł/m²",
            "rows": [{"name": n, "value": float(m), "label": fmt_int(m)} for n, m in rows]}


def for_area(area, site, ranking=False):
    s = site.r12([area]).get(area.id)
    if not s:
        return None
    parents, p = [], area.parent
    while p is not None:
        parents.append(p)
        p = p.parent
    kind = "Ranking cen" if ranking else area.kind.capitalize()
    c = {**base(s, 12, site.until), "kicker": " · ".join([kind] + ([area.label] if ranking else [x.label for x in parents])),
         "title": f"Ceny mieszkań {area.locative}" + (" – gdzie najdrożej, gdzie najtaniej" if ranking else "")}
    qs = sorted(PriceStat.objects.filter(area=area, period="Q", market="all", segment="all"),
                key=lambda q: q.period_start)[-QUARTERS:]
    if len(qs) >= 4:
        c["trend"] = {"title": "Mediana w kwartałach, zł/m²", "values": [float(q.median_ppm) for q in qs],
                      "first": fmt_int(qs[0].median_ppm), "last": fmt_int(qs[-1].median_ppm),
                      "from": data.quarter_label(qs[0].period_start), "to": data.quarter_label(qs[-1].period_start)}
    else:
        ps = site.r12(parents)
        rows = [(area.label, s.median)] + [(x.label, ps[x.id].median) for x in parents if x.id in ps]
        if len(rows) > 1:
            c["bars"] = against(rows)
    return c


def for_street(street, site):
    ps = PriceStat.objects.filter(street=street, period="R24", period_end=site.until, market="all",
                                  segment="all").first()
    if not ps:
        return None
    s = data.Stat.of(ps)
    refs = [a for a in (street.main_neighbourhood, street.main_district, site.city) if a is not None]
    rs = site.r12(refs)
    return {**base(s, 24, site.until), "kicker": " · ".join(["Ulica"] + [a.label for a in refs]),
            "title": f"Ceny mieszkań {street.phrase}",
            "bars": against([(street.label, s.median)] + [(a.label, rs[a.id].median) for a in refs if a.id in rs])}


def start(preview):
    cards = sorted(data.city_cards(preview), key=lambda c: -c["stat"].median)[:6]
    c = {"kicker": "Miasta, dzielnice, osiedla, ulice", "title": "Ile naprawdę płaci się za m² na Twoim osiedlu",
         "footer": "Rejestr Cen Nieruchomości"}
    if cards:
        c["table"] = {"title": "Mediana z 12 miesięcy, zł/m²",
                      "rows": [(x["city"].label, fmt_int(x["stat"].median)) for x in cards]}
    return c


def for_page(page, site):
    if page.path == f"/{site.city.slug}/ranking/":
        return for_area(site.city, site, ranking=True)
    if page.street_id:
        return for_street(page.street, site)
    if page.area_id:
        return for_area(page.area, site)
    return None
