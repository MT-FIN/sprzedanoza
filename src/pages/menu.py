"""Rozwijane menu w nagłówku: miasta z medianą i linkami, najnowszy raport, podświetlona grupa."""
from config.middleware import page_cache
from pages import data, rankings
from pages.models import Page, Report

SECTIONS = {
    "kalkulatory": "calc",
    "plan-zakupu": "tools", "formalnosci-zakupu": "tools", "gdzie-mnie-stac": "tools", "porownaj": "tools", "porownaj-oferty": "tools", "sprawdz-cene": "tools", "zgadnij-cene": "tools",
    "poradniki": "know", "raporty": "know", "metodologia": "know", "o-serwisie": "know",
    "dla-mediow": "know",
}


def build(preview):
    cities = []
    for city in data.visible_cities(preview):
        site = data.Site(city, preview)
        stat = site.r12([city]).get(city.id) if site.until else None
        if stat is None:
            continue
        cities.append({"name": city.label, "slug": city.slug, "url": data.area_path(city), "median": stat.median,
                       "ranking": site.link(rankings.ranking_path(city)),
                       "streets": data.streets_path(city) if any("/ulica/" in p for p in site.links) else None})
    pages = Page.objects.filter(path__startswith="/raporty/").exclude(status=Page.Status.RETIRED)
    if not preview:
        pages = pages.filter(status=Page.Status.APPROVED, eligible=True)
    paths = set(pages.values_list("path", flat=True))
    report = next((r.path for r in Report.objects.only("slug", "edition") if r.path in paths), None)
    return {"cities": cities, "report": report}


def content(preview):
    """Dane zmieniają się tylko z aktualizacją albo zatwierdzeniem strony – wtedy pamięć stron i tak jest czyszczona."""
    if preview:
        return build(True)
    out = page_cache().get("menu")
    if out is None:
        out = build(False)
        page_cache().set("menu", out)
    return out


def menu(path, preview):
    first = path.strip("/").split("/")[0]
    out = content(preview)
    active = SECTIONS.get(first) or ("cities" if any(c["slug"] == first for c in out["cities"]) else "")
    return {**out, "active": active}
