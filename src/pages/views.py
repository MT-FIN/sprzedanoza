"""Strony publiczne: miasto, dzielnica, osiedle, ulica, kalkulator, metodologia, wyszukiwarka, sitemap.

Widoczność: lokalnie (DEBUG) i dla zalogowanej obsługi (is_staff) – wszystkie strony, także szkice (podgląd).
Dla pozostałych – tylko zatwierdzone strony i dopiero po starcie publicznym (SITE_PUBLIC=1).
"""
import json
import unicodedata

from django.conf import settings
from django.core.cache import cache
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.html import escape
from django.views.decorators.http import require_GET

from geo.models import Area, Street
from pages import data
from pages.models import Page, Parameter
from pages.templatetags.pl import fmt_date, fmt_int, plural_form

SUFFIX = " | SprzedanoZa.pl"


def is_preview(request):
    return settings.DEBUG or (request.user.is_authenticated and request.user.is_staff)


def site_open(request):
    return settings.SITE_PUBLIC or is_preview(request)


def get_page(request, path):
    page = Page.objects.filter(path=path).exclude(status=Page.Status.RETIRED).first()
    if page is None:
        old = Page.objects.filter(path=path, status=Page.Status.RETIRED).select_related("redirect_to").first()
        if old and old.redirect_to:
            raise RedirectTo(old.redirect_to.path)
        raise Http404
    if not (is_preview(request) or (settings.SITE_PUBLIC and page.status == Page.Status.APPROVED)):
        raise Http404
    return page


class RedirectTo(Exception):
    def __init__(self, path):
        self.path = path


def absolute(path):
    return settings.SITE_URL.rstrip("/") + path


def meta(request, page, title, description, crumbs, faq=None):
    indexable = settings.SITE_PUBLIC and page.indexable
    ld = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": name, "item": absolute(path)}
        for i, (name, path) in enumerate(crumbs, 1)]}]
    if faq:
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
            for f in faq]})
    return {
        "title": (page.title_override or title) + SUFFIX,
        "description": page.meta_description or description,
        "canonical": absolute(page.path),
        "robots": "index, follow" if indexable else "noindex, follow",
        "jsonld": json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"),
        "draft": page.status != Page.Status.APPROVED,
        "page": page,
    }


def describe(stat, window=12, until=None):
    return (f"Mediana {fmt_int(stat.median)} zł/m² z {fmt_int(stat.n)} {plural_form(stat.n, 'transakcja')} "
            f"({window} mies. do {fmt_date(until)}). Ceny z aktów notarialnych, nie z ogłoszeń: "
            f"rynek pierwotny i wtórny, trend, porównanie z okolicą.")


def with_redirects(view):
    def wrapped(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except RedirectTo as r:
            return redirect(r.path, permanent=True)
    wrapped.__name__ = view.__name__
    return wrapped


@require_GET
@with_redirects
def area_page(request, city, kind=None, slug=None):
    city_area = get_object_or_404(Area.objects.defer("geom"), kind=Area.Kind.CITY, slug=city)
    if kind is None:
        area, path = city_area, f"/{city}/"
    else:
        area = get_object_or_404(Area.objects.select_related("parent", "parent__parent")
                                 .defer("parent__geom", "parent__parent__geom"),
                                 city=city_area, kind=kind, slug=slug)
        path = f"/{city}/{kind}/{slug}/"
    page = get_page(request, path)
    site = data.Site(city_area, is_preview(request))
    ctx = data.area_context(area, site)
    if ctx is None:
        raise Http404
    if area.kind == Area.Kind.CITY:
        title = f"Ceny mieszkań {area.label} – transakcje"
    else:
        title = f"Ceny mieszkań {area.label}, {city_area.label} – transakcje"
    ctx["meta"] = meta(request, page, title, describe(ctx["stat"], until=site.until), ctx["breadcrumbs"],
                       ctx.get("faq"))
    template = "site/neighbourhood.html" if area.kind == Area.Kind.NEIGHBOURHOOD else "site/area.html"
    return render(request, template, ctx)


@require_GET
@with_redirects
def street_page(request, city, slug):
    city_area = get_object_or_404(Area.objects.defer("geom"), kind=Area.Kind.CITY, slug=city)
    street = get_object_or_404(Street.objects.select_related(
        "city", "main_neighbourhood__parent__parent", "main_district__parent").defer(
        "geom", "city__geom", "main_neighbourhood__geom", "main_neighbourhood__parent__geom",
        "main_neighbourhood__parent__parent__geom", "main_district__geom", "main_district__parent__geom"),
        city=city_area, slug=slug)
    page = get_page(request, f"/{city}/ulica/{slug}/")
    site = data.Site(city_area, is_preview(request))
    ctx = data.street_context(street, site)
    title = f"Ceny mieszkań {street.label}, {city_area.label} – transakcje"
    desc = describe(ctx["stat"], 24, site.until) if ctx["stat"] else (
        f"Ceny transakcyjne mieszkań w okolicy {street.label} ({city_area.label}) z aktów notarialnych.")
    ctx["meta"] = meta(request, page, title, desc, ctx["breadcrumbs"])
    return render(request, "site/street.html", ctx)


def default_price():
    city = Area.objects.filter(kind=Area.Kind.CITY, slug="krakow").defer("geom").first()
    if city:
        site = data.Site(city, True)
        s = site.r12([city]).get(city.id)
        if s:
            return int(round(s.median * data.DEFAULT_M2, -3)), s.median, city
    return 750000, None, None


def param(key, default):
    p = Parameter.objects.filter(key=key).order_by("-valid_from").first()
    return p.value if p else default


@require_GET
def calc_mortgage(request):
    if not site_open(request):
        raise Http404
    price, median, city = default_price()
    try:
        cena = int(float(request.GET.get("cena", price)))
        if not 50_000 <= cena <= 10_000_000:
            raise ValueError
    except ValueError:
        cena = price
    rate = float(param("mortgage_rate_example", 7.0))
    ctx = {"price": cena, "rate": rate, "city_median": median, "city": city, "price_50": price,
           "partner_url": settings.PARTNER_MORTGAGE_URL,
           "meta": {"title": "Kalkulator raty kredytu hipotecznego i zdolności kredytowej" + SUFFIX,
                    "description": "Policz ratę kredytu hipotecznego, łączny koszt odsetek i orientacyjną zdolność "
                                   "kredytową. Ceny mieszkań z aktów notarialnych.",
                    "canonical": absolute("/kalkulatory/rata-kredytu/"),
                    "robots": "index, follow" if settings.SITE_PUBLIC else "noindex, follow"}}
    if city:
        site = data.Site(city, is_preview(request))
        ctx["area_links"] = data.city_cards(is_preview(request))
        ctx["city_url"] = site.link(data.area_path(city))
    return render(request, "site/calc_mortgage.html", ctx)


@require_GET
def methodology(request):
    if not site_open(request):
        raise Http404
    return render(request, "site/methodology.html", {
        "cities": data.city_cards(is_preview(request)),
        "meta": {"title": "Skąd mamy dane i jak liczymy ceny" + SUFFIX,
                 "description": "Rejestr Cen Nieruchomości, reguły czyszczenia danych, mediana i kwartyle, "
                                "progi publikacji i częstotliwość aktualizacji.",
                 "canonical": absolute("/metodologia/"),
                 "robots": "index, follow" if settings.SITE_PUBLIC else "noindex, follow"}})


@require_GET
def home(request):
    if not site_open(request):
        return render(request, "coming_soon.html")
    return render(request, "site/home.html", {
        "cities": data.city_cards(is_preview(request)),
        "meta": {"title": "SprzedanoZa.pl – ceny mieszkań z aktów notarialnych, nie z ogłoszeń",
                 "description": "Ile naprawdę płaci się za m² na Twoim osiedlu. Mediany cen transakcyjnych dla miast, "
                                "dzielnic, osiedli i ulic z Rejestru Cen Nieruchomości.",
                 "canonical": absolute("/"),
                 "robots": "index, follow" if settings.SITE_PUBLIC else "noindex, follow"}})


# --- wyszukiwarka --------------------------------------------------------------------------------

def norm(s):
    s = s.lower().replace("ł", "l")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def index_for(request):
    preview = is_preview(request)
    key = f"search-index:{int(preview)}"
    entries = cache.get(key)
    if entries is None:
        entries = data.search_index(preview)
        for e in entries:
            e["_k"] = norm(e["name"].removeprefix("ul. ").removeprefix("al. ").removeprefix("pl. "))
        cache.set(key, entries, 600)
    return entries


def search(request, q, limit):
    q = norm(q.strip())
    if len(q) < 2:
        return []
    starts = [e for e in index_for(request) if e["_k"].startswith(q)]
    words = [e for e in index_for(request) if e not in starts and any(w.startswith(q) for w in e["_k"].split())]
    rank = {"miasto": 0, "dzielnica": 1, "osiedle": 2, "ulica": 3}
    hits = sorted(starts, key=lambda e: (rank.get(e["type"], 9), -e["n"])) + sorted(words, key=lambda e: -e["n"])
    return [{k: v for k, v in e.items() if k != "_k"} for e in hits[:limit]]


@require_GET
def suggest(request):
    if not site_open(request):
        raise Http404
    return JsonResponse({"results": search(request, request.GET.get("q", ""), 8)})


@require_GET
def search_page(request):
    if not site_open(request):
        raise Http404
    q = request.GET.get("q", "")
    results = search(request, q, 30)
    if len(results) == 1:
        return redirect(results[0]["url"])
    return render(request, "site/search.html", {
        "q": q, "results": results,
        "meta": {"title": "Szukaj" + SUFFIX, "description": "", "canonical": absolute("/szukaj/"),
                 "robots": "noindex, follow"}})


@require_GET
def sitemap(request):
    pages = Page.objects.filter(status=Page.Status.APPROVED, eligible=True, needs_review=False) \
        if settings.SITE_PUBLIC else Page.objects.none()
    urls = [absolute("/"), absolute("/metodologia/"), absolute("/kalkulatory/rata-kredytu/")] \
        if settings.SITE_PUBLIC else []
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        lines.append(f"<url><loc>{escape(u)}</loc></url>")
    for p in pages.order_by("path"):
        lastmod = (p.content_updated_at or p.approved_at)
        lines.append(f"<url><loc>{escape(absolute(p.path))}</loc>"
                     + (f"<lastmod>{lastmod.date().isoformat()}</lastmod>" if lastmod else "") + "</url>")
    lines.append("</urlset>")
    return HttpResponse("\n".join(lines), content_type="application/xml; charset=utf-8")
