"""Strony publiczne: miasto, dzielnica, osiedle, ulica, kalkulator, metodologia, wyszukiwarka, sitemap.

Widoczność: lokalnie (DEBUG) i dla zalogowanej obsługi (is_staff) – wszystkie strony, także szkice (podgląd).
Dla pozostałych – tylko zatwierdzone strony i dopiero po starcie publicznym (SITE_PUBLIC=1).
"""
import json
import re
import unicodedata
from urllib.parse import urlencode

from django.conf import settings
from django.core.cache import cache
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.utils.html import escape
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe

from config.middleware import page_cache
from geo.models import Area, Street
from pages import buildings, afford, checker, compare, costs, data, duels, favs, formalities, guides, nearby, news, og, plan, poland, press, quiz, rankings, streetmap
from pages.models import Duel, Page, Parameter, Report
from pages.templatetags.pl import fmt_date, fmt_int, fmt_pct, plural_form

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
    # Zatwierdzona strona, która spadła poniżej progu transakcji (eligible=False), znika do czasu, aż znów go przekroczy.
    if not (is_preview(request) or (settings.SITE_PUBLIC and page.status == Page.Status.APPROVED and page.eligible)):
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


def with_image(m, stat, until):
    """Obrazek przy udostępnianiu linku; bez statystyki zostaje ogólny z base.html."""
    if stat:
        m["image"] = absolute(og.path_for(m["page"].path, stat, until))
    return m


@require_safe
def share_image(request, path=None):
    """PNG 1200 × 630 do udostępniania linków (og:image). Widoczny tylko dla widocznych stron."""
    if not site_open(request):
        raise Http404
    preview = is_preview(request)
    key = f"og:{int(preview)}:{path or ''}"
    png = None if preview else page_cache().get(key)
    if png is None:
        if path is None:
            card = og.start(preview)
        else:
            page = get_page(request, f"/{path}/")
            city = get_object_or_404(Area.objects.defer("geom"), kind=Area.Kind.CITY, slug=path.split("/")[0])
            card = og.for_page(page, data.Site(city, preview))
        if card is None:
            raise Http404
        from pages import og_draw  # Pillow wczytujemy dopiero tutaj – reszta strony go nie potrzebuje
        png = og_draw.render(card)
        if not preview:
            page_cache().set(key, png)
    r = HttpResponse(png, content_type="image/png")
    r["Cache-Control"] = "public, max-age=86400"
    return r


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
        except Http404:
            # obszar albo ulica zmieniła slug (stary adres nie wskazuje już żadnego obiektu) – wycofana strona z 301
            old = Page.objects.filter(path=request.path, status=Page.Status.RETIRED,
                                      redirect_to__isnull=False).select_related("redirect_to").first()
            if old:
                return redirect(old.redirect_to.path, permanent=True)
            raise
    wrapped.__name__ = view.__name__
    return wrapped


@require_safe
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
        title = f"Ceny mieszkań {area.label} {site.until.year} – cena za m² z transakcji"
    else:
        title = f"Ceny mieszkań {area.label}, {city_area.label} – cena za m² {site.until.year}"
    ctx["meta"] = meta(request, page, title, describe(ctx["stat"], until=site.until), ctx["breadcrumbs"],
                       ctx.get("faq"))
    with_image(ctx["meta"], ctx["stat"], site.until)
    ctx["news"] = news.block(area, site)
    ctx["fav_path"] = path  # gwiazdka „Moje okolice”
    ctx["seen"] = {"path": path, "name": area.label, "type": area.kind,  # „Ostatnio oglądane” w wyszukiwarce
                   "parent": "" if area.kind == Area.Kind.CITY else city_area.label}
    ctx["sec"] = data.SectionNumbers()
    template = "site/neighbourhood.html" if area.kind == Area.Kind.NEIGHBOURHOOD else "site/area.html"
    return render(request, template, ctx)


@require_safe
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
    where = f" ({street.main_district.label})" if street.part and street.main_district else ""
    title = f"Ceny mieszkań {street.label}{where}, {city_area.label} – cena za m²"
    desc = describe(ctx["stat"], 24, site.until) if ctx["stat"] else (
        f"Ceny transakcyjne mieszkań w okolicy {street.label} ({city_area.label}) z aktów notarialnych.")
    ctx["meta"] = with_image(meta(request, page, title, desc, ctx["breadcrumbs"]), ctx["stat"], site.until)
    ctx["sec"] = data.SectionNumbers()
    ctx["map"] = streetmap.street_map(street)
    if ctx["map"]:
        ctx["map_source"] = data.boundary_source(ctx["map"]["source"])
    if settings.BUILDINGS_ENABLED:
        ctx["buildings"] = buildings.street_buildings(street, site.until)
    ctx["fav_path"] = page.path
    ctx["seen"] = {"path": page.path, "name": street.label, "type": "ulica", "parent": city_area.label}
    return render(request, "site/street.html", ctx)


@require_safe
def streets_page(request, city):
    """Spis ulic miasta od A do Z – widoczny razem ze stroną miasta."""
    city_area = get_object_or_404(Area.objects.defer("geom"), kind=Area.Kind.CITY, slug=city)
    page = get_page(request, f"/{city}/")
    site = data.Site(city_area, is_preview(request))
    groups = data.street_index(site)
    if not groups:
        raise Http404
    path, total = data.streets_path(city_area), sum(len(g["streets"]) for g in groups)
    crumbs = [(city_area.label, f"/{city}/"), ("Ulice", path)]
    m = meta(request, page, "", "", crumbs)
    m.update(title=f"Ceny mieszkań {city_area.locative} – ulice od A do Z" + SUFFIX, canonical=absolute(path),
             description=f"Mediana ceny za m² mieszkań przy {total} ulicach {city_area.locative}, z aktów notarialnych "
                         f"(24 mies. do {fmt_date(site.until)}). Wybierz ulicę i zobacz liczbę transakcji i rozkład cen.")
    return render(request, "site/streets.html", {
        "city": city_area, "groups": groups, "total": total, "until": site.until, "breadcrumbs": crumbs, "meta": m,
        "min_n": settings.MIN_TRANSACTIONS_PER_PAGE, "site": site, "badge": f"Dane do {fmt_date(site.until)} · {site.source}"})


@require_safe
@with_redirects
def ranking_page(request, city):
    city_area = get_object_or_404(Area.objects.defer("geom"), kind=Area.Kind.CITY, slug=city)
    page = get_page(request, rankings.ranking_path(city_area))
    site = data.Site(city_area, is_preview(request))
    ctx = rankings.city_ranking(site)
    if ctx is None:
        raise Http404
    of_city = f" {ctx['gen']}" if ctx["gen"] else f" – {city_area.label}"
    title = f"Najdroższe i najtańsze {ctx['plural_nom']}{of_city} – ranking cen"
    desc = (f"Ranking {ctx['plural_gen']}{of_city} według mediany ceny za m² z aktów notarialnych "
            f"(12 mies. do {fmt_date(site.until)}): gdzie najdrożej, gdzie najtaniej, gdzie ceny rosną "
            f"i ile metrów kupisz za 500 tys. zł.")
    ctx["meta"] = with_image(meta(request, page, title, desc, ctx["breadcrumbs"], ctx["faq"]), ctx["stat"], site.until)
    ctx["report_url"] = latest_report_url(request)
    ctx["sec"] = data.SectionNumbers()
    return render(request, "site/ranking.html", ctx)


def visible_paths(request, prefix=""):
    qs = Page.objects.exclude(status=Page.Status.RETIRED).filter(path__startswith=prefix)
    if not is_preview(request):
        qs = qs.filter(status=Page.Status.APPROVED, eligible=True)
    return set(qs.values_list("path", flat=True))


def latest_report_url(request):
    """Najnowszy raport widoczny dla odwiedzającego (podgląd: także szkic)."""
    paths = visible_paths(request, "/raporty/")
    report = next((r for r in Report.objects.only("slug", "edition") if r.path in paths), None)
    return report.path if report else None


@require_safe
@with_redirects
def report_page(request, slug):
    report = get_object_or_404(Report, slug=slug)
    page = get_page(request, report.path)
    ctx = rankings.report_context(report, visible_paths(request))
    crumbs = [("Raporty", report.path), (report.title, report.path)]
    desc = (f"Mediany cen mieszkań z aktów notarialnych w {len(ctx['cities'])} miastach: zmiana rok do roku, "
            f"rynek pierwotny i wtórny, kwartały, najdroższe i najtańsze dzielnice, ceny według metrażu.")
    ctx["meta"] = meta(request, page, report.title, desc, crumbs[1:])
    ctx["breadcrumbs"] = crumbs[1:]
    ctx["sec"] = data.SectionNumbers()
    return render(request, "site/report.html", ctx)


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


MORTGAGE_DOWN, MORTGAGE_YEARS = 20, 25  # wartości startowe suwaków (calc_mortgage.html)
MORTGAGE_RATE = 6.0  # start kalkulatora raty: średnia NBP dla nowych kredytów w XI 2026 to 6,03% (dane z 12.2026)
MORTGAGE_AMOUNTS, MORTGAGE_TERMS = (300_000, 400_000, 500_000, 600_000, 800_000, 1_000_000), (15, 20, 25, 30)

MORTGAGE_FAQ = [
    {"q": "Jak obliczyć ratę kredytu hipotecznego?",
     "a": "Przy ratach równych rata = kwota kredytu × r / (1 − (1 + r)^−n), gdzie r to oprocentowanie roczne "
          "podzielone przez 12, a n – liczba miesięcy. Przy 600 tys. zł na 25 lat i 6% rocznie wychodzi ok. "
          "3870 zł miesięcznie. Kalkulator liczy to samo dla Twoich danych."},
    {"q": "Raty równe czy malejące?",
     "a": "Raty równe są na początku niższe, więc łatwiej o zdolność kredytową, ale łącznie płacisz więcej "
          "odsetek. W ratach malejących część kapitałowa jest stała – pierwsza rata jest wyższa, a każda kolejna "
          "niższa, i suma odsetek jest mniejsza. Większość kredytów w Polsce spłaca się w ratach równych."},
    {"q": "Co się opłaca przy nadpłacie: skrócić okres czy zmniejszyć ratę?",
     "a": "Skrócenie okresu daje większą oszczędność na odsetkach, bo nadal płacisz ratę z umowy i szybciej oddajesz "
          "kapitał. Zmniejszenie raty oszczędza mniej, ale co miesiąc zostaje Ci więcej pieniędzy. W kalkulatorze "
          "możesz przełączać obie strategie i porównać kwoty."},
    {"q": "Czy bank może pobrać opłatę za nadpłatę kredytu?",
     "a": "Przy zmiennym oprocentowaniu tylko w ciągu 36 miesięcy od zawarcia umowy. Opłata nie może być wyższa niż 3% "
          "spłacanej kwoty ani niż roczne odsetki od niej (art. 40 ustawy o kredycie hipotecznym). Przy stałej "
          "stopie bank może ją pobierać przez cały okres jej obowiązywania, ale nie więcej, niż wynoszą jego koszty "
          "związane z wcześniejszą spłatą. Zajrzyj do umowy, bo bank może z tej opłaty zrezygnować."},
    {"q": "Co się dzieje z ratą, gdy kończy się okres stałego oprocentowania?",
     "a": "Stałe oprocentowanie obowiązuje zwykle przez 5 lat. Potem bank proponuje nową stałą stopę albo przechodzisz "
          "na zmienną, a rata jest liczona od nowa. W kalkulatorze zaznacz „Oprocentowanie zmieni się w trakcie "
          "spłaty” i sprawdź, jaka będzie rata przy wyższym i niższym oprocentowaniu."},
    {"q": "Czym różni się RRSO od oprocentowania?",
     "a": "Oprocentowanie mówi tylko o odsetkach. RRSO (rzeczywista roczna stopa oprocentowania) uwzględnia też prowizję, "
          "ubezpieczenia i to, że płacisz co miesiąc, dlatego nawet bez opłat jest trochę wyższe: przy 6% wynosi "
          "ok. 6,17%. Nasze RRSO jest orientacyjne – bank dolicza jeszcze inne koszty, np. wycenę nieruchomości."},
    {"q": "Ile wynosi wkład własny przy kredycie hipotecznym?",
     "a": "Zwykle co najmniej 20% ceny mieszkania. Część banków przyjmuje 10%, jeśli kredyt jest dodatkowo "
          "ubezpieczony albo objęty gwarancją. Wyższy wkład oznacza niższą kwotę kredytu, a często też lepszą marżę."},
]


@require_safe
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
    rate = MORTGAGE_RATE
    # wynik startowy liczony na serwerze (ten sam algorytm co loan.js) – widoczny bez JavaScriptu
    loan = cena * (1 - MORTGAGE_DOWN / 100)
    rows = costs.loan_plan(loan, MORTGAGE_YEARS, rate)
    total = sum(r["pay"] for r in rows)
    res = {"loan": loan, "inst": rows[0]["pay"], "interest": total - loan, "total": total,
           "int_pct": round((total - loan) / total * 100), "down_amt": cena * MORTGAGE_DOWN / 100,
           "rrso": costs.rrso(rows, loan)}
    amounts = [{"loan": a, "terms": [{"y": y, "inst": costs.annuity(a, rate, y)} for y in MORTGAGE_TERMS]}
               for a in MORTGAGE_AMOUNTS]
    ctx = {"price": cena, "rate": rate, "city_median": median, "city": city, "price_50": price, "res": res,
           "down": MORTGAGE_DOWN, "years": MORTGAGE_YEARS, "partner_url": settings.PARTNER_MORTGAGE_URL,
           "plan": costs.plan_years(rows), "first": rows[0], "amounts": amounts, "terms": MORTGAGE_TERMS,
           "faq": MORTGAGE_FAQ,
           "meta": calc_meta("/kalkulatory/rata-kredytu/", "Kalkulator kredytu hipotecznego: rata i nadpłaty",
                             "Policz ratę kredytu hipotecznego, raty równe i malejące, oszczędność z nadpłat, RRSO "
                             "i pełny harmonogram spłaty. Sprawdź też, o ile wzrośnie rata po zmianie stóp.",
                             MORTGAGE_FAQ)}
    if city:
        site = data.Site(city, is_preview(request))
        ctx["area_links"] = data.city_cards(is_preview(request))
        for c in ctx["area_links"]:
            c["m2"] = cena / c["stat"].median
        ctx["city_url"] = site.link(data.area_path(city))
    return render(request, "site/calc_mortgage.html", ctx)


CAPACITY_LOANS = (300_000, 400_000, 500_000, 600_000, 700_000, 800_000, 1_000_000)
CAPACITY_HOMES = (("1 osoba", 1, 0), ("2 osoby", 2, 0), ("2 osoby i dziecko", 2, 1), ("2 osoby i dwoje dzieci", 2, 2))


def capacity_faq():
    need = [fmt_int(costs.income_needed(500_000, a, k, MORTGAGE_RATE)) for _, a, k in CAPACITY_HOMES]
    return [
        {"q": "Jak banki liczą zdolność kredytową?",
         "a": "Bank sprawdza dwie rzeczy: jaką część dochodu netto pochłoną wszystkie raty i czy po odjęciu kosztów "
              "utrzymania stać Cię na ratę także wtedy, gdy oprocentowanie wzrośnie. Do tego dochodzą rodzaj umowy "
              "i historia w BIK. Każdy bank ma własne zasady, dlatego kwoty różnią się nawet o kilkaset tysięcy złotych."},
        {"q": "Ile trzeba zarabiać, żeby dostać 500 tys. zł kredytu?",
         "a": f"Według naszego kalkulatora ok. {need[0]} zł netto miesięcznie, jeśli kredyt bierze jedna osoba, {need[1]} zł "
              f"przy dwóch osobach, {need[2]} zł przy dwóch osobach z dzieckiem i {need[3]} zł z dwojgiem dzieci. To wynik dla "
              f"25 lat i oprocentowania {fmt_int(MORTGAGE_RATE)}%, bez innych zobowiązań."},
        {"q": "Co obniża zdolność kredytową?",
         "a": "Inne raty, a także limity na kartach kredytowych i w koncie – bank wlicza je nawet wtedy, gdy z nich "
              "nie korzystasz. Do tego większa liczba osób na utrzymaniu, krótszy okres kredytowania i niższy albo "
              "nieregularny dochód."},
        {"q": "Jak zwiększyć zdolność kredytową?",
         "a": "Spłacić inne raty, zamknąć nieużywane karty i limity, wydłużyć okres kredytowania do 25 lat albo wziąć kredyt "
              "razem z drugą osobą o stałym dochodzie. W tabeli „Co zmieni Twoją zdolność” zobaczysz, ile daje każdy krok."},
        {"q": "Czy kredyt na 30 lat daje wyższą zdolność niż na 25?",
         "a": "Zwykle nie. Zgodnie z zaleceniami KNF banki liczą zdolność tak, jakby kredyt trwał najwyżej 25 lat. Dłuższy "
              "okres obniża jednak samą ratę, więc co miesiąc zostaje Ci więcej pieniędzy."},
        {"q": "Czy umowa zlecenie lub własna firma obniżają zdolność?",
         "a": "Często tak. Przy zleceniu i działalności gospodarczej bank zwykle patrzy na dłuższą historię wpływów, a część "
              "dochodu może pominąć. Wpisz w kalkulatorze średnią z ostatnich 12 miesięcy po podatkach i składkach, "
              "a potem sprawdź wynik w banku."},
        {"q": "Czy wkład własny zwiększa zdolność kredytową?",
         "a": "Nie, kwota kredytu zależy od dochodu i wydatków. Wkład pozwala jednak kupić droższe mieszkanie. Zwykle potrzebujesz "
              "20% ceny, a w części banków 10%."},
    ]


def capacity_input(request, key, default, lo, hi):
    try:
        v = float(request.GET.get(key, default))
        return v if lo <= v <= hi else default
    except ValueError:
        return default


@require_safe
def calc_capacity(request):
    if not site_open(request):
        raise Http404
    _, median, city = default_price()
    cities = [c for c in data.visible_cities(is_preview(request)) if data.data_until(c)]
    chosen = next((c for c in cities if c.slug == request.GET.get("miasto")), None)
    if chosen and chosen != city:
        s = data.Site(chosen, True).r12([chosen]).get(chosen.id)
        if s:
            median, city = s.median, chosen
    inputs = {"income": int(capacity_input(request, "dochod", 12000, 0, 1_000_000)),
              "debts": int(capacity_input(request, "raty", 0, 0, 1_000_000)), "adults": 2, "kids": 0,
              "years": MORTGAGE_YEARS, "rate": MORTGAGE_RATE, "share": costs.CAPACITY_SHARE, "buffer": costs.CAPACITY_BUFFER}
    res = costs.credit_capacity(**inputs)
    bar = max(inputs["income"], res["living"] + res["owed"] + res["inst"], 1)
    res["w"] = {k: round(res[k] / bar * 100, 2) for k in ("living", "owed", "inst", "left")}
    needed = [{"loan": a, "homes": [costs.income_needed(a, n, k, MORTGAGE_RATE) for _, n, k in CAPACITY_HOMES]}
              for a in CAPACITY_LOANS]
    faq = capacity_faq()
    res.update(loan_r=round(res["loan"], -3), budget_r=round(res["budget"], -3), own_r=round(res["budget"] * 0.2, -3))
    if median:
        res["m2_city"] = res["budget"] / median
    districts = []
    if city:
        site = data.Site(city, is_preview(request))
        districts = data.district_prices(site)
        top = max((res["budget"] / d["median"] for d in districts), default=0)
        for d in districts:
            d["m2"] = res["budget"] / d["median"]
            d["fits"] = round(d["m2"]) >= 50  # wyróżnienie wierszy, jak w capacity.js
            d["w"] = round(d["m2"] / top * 100, 1) if top else 0
    ctx = {"in": inputs, "res": res, "city": city, "city_median": median, "districts": districts,
           "cities": cities if len(cities) > 1 else [],
           "needed": needed, "homes": [h[0] for h in CAPACITY_HOMES], "terms": MORTGAGE_TERMS,
           "rules_json": json.dumps(costs.CAPACITY), "partner_url": settings.PARTNER_MORTGAGE_URL, "faq": faq,
           "meta": calc_meta("/kalkulatory/zdolnosc-kredytowa/", "Kalkulator zdolności kredytowej – ile pożyczysz "
                             "i ile m² kupisz",
                             "Policz zdolność kredytową z kosztami utrzymania i buforem na wzrost stóp. Zobacz, co ją "
                             "zwiększy i ile m² kupisz w każdej dzielnicy według cen z aktów.", faq)}
    if city:
        ctx["city_url"] = site.link(data.area_path(city))
    return render(request, "site/calc_capacity.html", ctx)


def calculators(price):
    """Karty kalkulatorów z przykładowym wynikiem – liczonym tymi samymi funkcjami co same kalkulatory."""
    _, median, city = default_price()
    tys = fmt_int(price / 1000)
    rent, _ = rent_defaults(price, median, city)
    rent_res = costs.rent_metrics(price, rent["buy"], rent["reno"], rent["rent"], rent["admin"], rent["vacancy"],
                                  rent["other"])
    return [
        {"url": "/kalkulatory/rata-kredytu/", "icon": "rata", "t": "Rata kredytu", "cta": "Policz ratę",
         "d": "Raty równe i malejące, nadpłaty, zmiana oprocentowania i harmonogram spłaty.",
         "ex": f"{fmt_int(costs.annuity(price * 0.8, MORTGAGE_RATE, 25))} zł/mies.",
         "ex_d": f"mieszkanie za {tys} tys. zł, wkład 20%, 25 lat"},
        {"url": "/kalkulatory/zdolnosc-kredytowa/", "icon": "zdolnosc", "t": "Zdolność kredytowa", "cta": "Sprawdź zdolność",
         "d": "Ile możesz pożyczyć i ile m² kupisz za tę kwotę w poszczególnych dzielnicach.",
         "ex": f"{fmt_int(round(costs.credit_capacity(12000, rate=MORTGAGE_RATE)['loan'], -3))} zł",
         "ex_d": "kredytu dla 2 osób z dochodem 12 000 zł netto"},
        {"url": "/kalkulatory/koszty-zakupu/", "icon": "koszty", "t": "Koszty zakupu", "cta": "Policz koszty",
         "d": "Podatek, notariusz, pośrednik i bank oraz ile gotówki potrzebujesz i kiedy.",
         "ex": f"{fmt_int(costs.start_plan(price, agent_pct=COSTS_AGENT)['fees'])} zł",
         "ex_d": f"ponad cenę mieszkania za {tys} tys. zł (rynek wtórny, z prowizją)"},
        {"url": "/kalkulatory/oplacalnosc-najmu/", "icon": "najem", "t": "Opłacalność najmu", "cta": "Policz rentowność",
         "d": "Rentowność netto, wynik po racie i zysk po latach w porównaniu z obligacjami.",
         "ex": f"{fmt_pct(rent_res['net']).lstrip('+')} netto",
         "ex_d": f"rocznie przy najmie za {fmt_int(rent['rent'])} zł/mies."},
    ]


@require_safe
def calc_index(request):
    if not site_open(request):
        raise Http404
    return render(request, "site/calc_index.html", {
        "calculators": calculators(default_price()[0]),
        "meta": {"title": "Kalkulatory kredytu hipotecznego i zakupu mieszkania" + SUFFIX,
                 "description": "Darmowe kalkulatory dla kupujących mieszkanie: rata kredytu, zdolność kredytowa, "
                                "koszty zakupu i opłacalność najmu – z cenami z aktów notarialnych.",
                 "canonical": absolute("/kalkulatory/"),
                 "robots": "index, follow" if settings.SITE_PUBLIC else "noindex, follow"}})


def price_param(request, default):
    try:
        cena = int(float(request.GET.get("cena", default)))
        if not 50_000 <= cena <= 10_000_000:
            raise ValueError
    except ValueError:
        cena = default
    return cena


def calc_meta(path, title, description, faq):
    ld = [{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faq]}]
    return {"title": title + SUFFIX, "description": description, "canonical": absolute(path),
            "robots": "index, follow" if settings.SITE_PUBLIC else "noindex, follow",
            "jsonld": json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")}


def calc_common(request, price):
    city = default_price()[2]
    ctx = {"rules_json": json.dumps(costs.RULES), "area_links": data.city_cards(is_preview(request))}
    if city:
        site = data.Site(city, is_preview(request))
        ctx["city"] = city
        ctx["city_url"] = site.link(data.area_path(city))
    return ctx


COSTS_AGENT = 2  # prowizja pośrednika na rynku wtórnym, % netto
COSTS_SHEET = (300_000, 400_000, 500_000, 600_000, 700_000, 800_000, 1_000_000, 1_250_000, 1_500_000)

COSTS_FAQ = [
    {"q": "Ile gotówki trzeba mieć na zakup mieszkania?",
     "a": "Wkład własny, czyli zwykle 20% ceny (niektóre banki przyjmują 10%), do tego koszty zakupu i pieniądze na "
          "remont. Bank nie pożycza na podatek, notariusza ani pośrednika, dlatego te kwoty musisz mieć odłożone."},
    {"q": "Ile kosztuje notariusz przy zakupie mieszkania?",
     "a": "Przy sprzedaży mieszkania notariusz może pobrać najwyżej połowę stawki maksymalnej z rozporządzenia "
          "o taksie notarialnej, plus 23% VAT. Przy cenie 600 tys. zł to 1585 zł netto (1950 zł z VAT). Do tego "
          "dochodzą wniosek do księgi wieczystej (do 300 zł netto) i wypisy aktu (do 12 zł netto za stronę). "
          "Notariusz może pobrać mniej – stawki można negocjować."},
    {"q": "Kto płaci podatek PCC przy zakupie mieszkania?",
     "a": "Kupujący na rynku wtórnym płaci 2% ceny. Pobiera go notariusz przy podpisaniu aktu. Przy zakupie od "
          "dewelopera PCC nie ma, bo w cenie jest już VAT."},
    {"q": "Kiedy pierwsze mieszkanie jest zwolnione z PCC?",
     "a": "Gdy kupujesz pierwsze mieszkanie lub dom na rynku wtórnym i ani Ty, ani pozostali kupujący (np. małżonek) "
          "nie mieliście wcześniej własności mieszkania, domu ani spółdzielczego własnościowego prawa do lokalu. "
          "Wyjątkiem jest udział do 50% nabyty w spadku. Nie ma limitu wieku ani metrażu. Szczegóły warto "
          "potwierdzić u notariusza."},
    {"q": "Kupujemy razem, ale tylko dla jednej osoby to pierwsze mieszkanie. Co z PCC?",
     "a": "Urząd skarbowy uważa, że zwolnienia wtedy nie ma i trzeba zapłacić 2% od całej ceny (interpretacja "
          "Dyrektora KIS z 14 grudnia 2026 r.). Naczelny Sąd Administracyjny orzekł w 2026 r. inaczej: zwolnienie "
          "przysługuje od części, którą kupuje osoba spełniająca warunki (wyroki III FSK 281/25 i III FSK 525/25). "
          "Notariusz zwykle pobierze pełny podatek, a o zwrot można wystąpić do urzędu. W małżeństwie ze wspólnym "
          "majątkiem sprawa jest trudniejsza, więc zapytaj doradcę podatkowego."},
    {"q": "Jakie koszty są przy zakupie od dewelopera?",
     "a": "Koszty notarialne i sądowe umowy deweloperskiej dzielicie z deweloperem po połowie. Za umowę "
          "przeniesienia własności płacisz sam: połowę stawki maksymalnej taksy, wniosek, wypisy oraz opłaty "
          "sądowe za założenie księgi wieczystej (100 zł) i wpis własności (200 zł)."},
    {"q": "Ile kosztuje wpis hipoteki przy kredycie?",
     "a": "Opłata sądowa za wpis hipoteki wynosi 200 zł, a podatek PCC od hipoteki zwykle 19 zł. Bank "
          "dolicza własne opłaty, np. za wycenę mieszkania. Wpiszesz je w polu „Opłaty w banku”."},
]

# Stawki najmu z ogłoszeń, zł za m² miesięcznie, VI 2026 (https://cenacheck.pl/poradnik/ceny-wynajmu-mieszkan).
# Podobne wartości w marcu 2026: znajdznajem.pl/raporty/2026-03. To ceny ofertowe, nie z RCN – odświeżać co pół roku.
RENT_PPM = {"warszawa": 83, "krakow": 69, "gdansk": 69, "wroclaw": 68, "poznan": 60}
RENT_HORIZONS = (10, 15, 20, 25)

RENT_FAQ = [
    {"q": "Czym różni się rentowność brutto od netto?",
     "a": "Rentowność brutto to roczny czynsz podzielony przez cenę mieszkania. Netto uwzględnia pustostany, "
          "koszty właściciela i podatek oraz dzieli wynik przez całą wydaną kwotę: cenę, koszty zakupu i remont."},
    {"q": "Jaka rentowność najmu jest dobra?",
     "a": "Porównaj ją z tym, co te same pieniądze zarobią bez ryzyka i bez pracy, np. na obligacjach skarbowych po "
          "podatku. Sam czynsz zwykle daje mniej, więc o wyniku decyduje zmiana ceny mieszkania. Tej nikt nie zna "
          "z góry, dlatego warto sprawdzić też wariant bez wzrostu cen."},
    {"q": "Jak opodatkowany jest najem prywatny w 2027 roku?",
     "a": "Ryczałtem od przychodów: 8,5% do 100 000 zł przychodu w roku i 12,5% od nadwyżki. Kosztów nie "
          "odliczasz. Małżonkowie mogą rozliczać przychód osobno – kalkulator liczy dla jednej osoby."},
    {"q": "Skąd wziąć stawkę czynszu najmu?",
     "a": "Z ogłoszeń podobnych mieszkań w tej samej okolicy. Rejestr Cen Nieruchomości zawiera tylko ceny "
          "sprzedaży, dlatego podpowiadamy średnią stawkę z ogłoszeń w mieście. Rzeczywisty czynsz bywa niższy."},
    {"q": "Czy kredyt poprawia opłacalność najmu?",
     "a": "Tylko wtedy, gdy mieszkanie zarabia rocznie więcej, niż kosztuje kredyt. W przeciwnym razie obniża wynik, "
          "a do raty trzeba co miesiąc dopłacać. Część raty to spłata kapitału, który zostaje Twoim majątkiem."},
]


@require_safe
def calc_costs(request):
    if not site_open(request):
        raise Http404
    default, median, _ = default_price()
    price = price_param(request, default)
    market = "pierwotny" if request.GET.get("rynek") == "pierwotny" else "wtorny"
    agent = COSTS_AGENT if market == "wtorny" else 0
    m2 = min(200, max(15, round(price / float(median)))) if median else data.DEFAULT_M2
    reno = {"wtorny": costs.RENOVATION, "pierwotny": m2 * costs.FINISH_PER_M2}
    plan = costs.start_plan(price, market, agent_pct=agent, down=MORTGAGE_DOWN, reno=reno[market])
    both = [costs.start_plan(price, k, agent_pct=a, down=MORTGAGE_DOWN, reno=reno[k])
            for k, a in (("wtorny", COSTS_AGENT), ("pierwotny", 0))]
    compare = [("Podatek PCC", *(p["part"]["tax"] for p in both)),
               ("Notariusz, sąd i hipoteka", *(p["buy"] - p["part"]["tax"] - p["part"]["agent"] for p in both)),
               ("Pośrednik", *(p["part"]["agent"] for p in both)), ("Bank", *(p["bank"] for p in both)),
               ("Remont lub wykończenie", *(p["reno"] for p in both)),
               ("Razem ponad cenę", *(p["fees"] + p["reno"] for p in both))]
    stages, upto = [], 0
    for x in plan["stages"]:
        upto += x["sum"]
        stages.append({**x, "upto": upto})
    ctx = calc_common(request, price)
    cities = []
    for c in ctx["area_links"]:
        cost = int(round(float(c["stat"].median) * 50, -3))
        p = costs.start_plan(cost, down=20)
        cities.append({**c, "median": round(float(c["stat"].median)), "price": cost, "own": p["own"],
                       "fees": p["fees"], "cash": p["cash"]})
    ctx.update({"price": price, "market": market, "agent": agent, "agent_default": f"{COSTS_AGENT:g}", "m2": m2,
                "down": MORTGAGE_DOWN, "finish": costs.FINISH_PER_M2, "renovation": costs.RENOVATION,
                "valuation": costs.BANK_VALUATION, "insurance": costs.BANK_INSURANCE, "plan": plan,
                "w": {k: plan[k] / plan["cash"] * 100 for k in ("own", "fees", "reno")}, "stages": stages,
                "compare": compare, "cities": sorted(cities, key=lambda c: c["cash"]),
                "sheet": [{"price": n, "sec": costs.purchase_costs(n, mortgage=True)["total"],
                           "first": costs.purchase_costs(n, first_home=True, mortgage=True)["total"],
                           "dev": costs.purchase_costs(n, "pierwotny", mortgage=True)["total"]}
                          for n in COSTS_SHEET], "faq": COSTS_FAQ,
                "meta": calc_meta("/kalkulatory/koszty-zakupu/", "Koszty zakupu mieszkania 2027: PCC, notariusz, "
                                  "księga wieczysta – kalkulator",
                                  "Policz koszty zakupu mieszkania i gotówkę na start: podatek PCC, notariusz, sąd, "
                                  "prowizja, bank i remont. Rynek wtórny i deweloper, krok po kroku.", COSTS_FAQ)})
    return render(request, "site/calc_costs.html", ctx)


def rent_defaults(price, median=None, city=None):
    """Dane startowe. Metraż zgadujemy z ceny i mediany miasta, żeby czynsz pasował do ceny z linku ?cena=."""
    m2 = min(200, max(15, round(price / float(median)))) if median else data.DEFAULT_M2
    ppm = RENT_PPM.get(city.slug if city else "", 60)
    return {"price": price, "buy": costs.purchase_costs(price, "wtorny")["total"], "reno": 30000,
            "rent": int(round(ppm * m2 / 50) * 50), "admin": 600, "vacancy": 1, "other": 1500, "down": MORTGAGE_DOWN,
            "rate": MORTGAGE_RATE, "years": MORTGAGE_YEARS, "horizon": 10, "grow_rent": 2.5, "grow_price": 2.5,
            "alt": 4.6}, m2


def rent_cities(cards):
    """Mieszkanie 50 m² w cenie mediany w każdym z miast: cena, czynsz z ogłoszeń i rentowność."""
    out = []
    for c in cards:
        if c["city"].slug not in RENT_PPM:
            continue
        price = int(round(float(c["stat"].median) * data.DEFAULT_M2, -3))
        p, _ = rent_defaults(price, c["stat"].median, c["city"])
        m = costs.rent_metrics(price, p["buy"], p["reno"], p["rent"], p["admin"], p["vacancy"], p["other"])
        out.append({**c, "median": round(float(c["stat"].median)), "ppm": RENT_PPM[c["city"].slug], "price": price,
                    "rent": p["rent"], "gross": m["gross"], "net": m["net"]})
    return sorted(out, key=lambda c: -c["net"])


@require_safe
def calc_rent(request):
    if not site_open(request):
        raise Http404
    default, median, city = default_price()
    price = price_param(request, default)
    inputs, m2 = rent_defaults(price, median, city)
    ctx = calc_common(request, price)
    plan = costs.rent_plan(**inputs)
    ctx.update({"in": inputs, "m2": m2, "faq": RENT_FAQ, "horizons": RENT_HORIZONS, "plan": plan, "last": plan["rows"][-1],
                "cities": rent_cities(ctx["area_links"]), "needed": costs.rent_needed(inputs, "bonds"),
                "result": costs.rent_metrics(price, inputs["buy"], inputs["reno"], inputs["rent"], inputs["admin"],
                                             inputs["vacancy"], inputs["other"]),
                "meta": calc_meta("/kalkulatory/oplacalnosc-najmu/", "Kalkulator opłacalności najmu mieszkania 2027 – "
                                  "rentowność i zysk po latach",
                                  "Policz rentowność netto wynajmu mieszkania, wynik po racie kredytu i zysk po 10–25 "
                                  "latach w porównaniu z obligacjami. Ceny z aktów notarialnych.", RENT_FAQ)})
    return render(request, "site/calc_rent.html", ctx)


def operator_ready():
    return bool(settings.OPERATOR_NAME and settings.OPERATOR_ADDRESS and settings.CONTACT_EMAIL)


def info_page(request, template, path, title, description):
    """Polityka prywatności i kontakt. Bez danych administratora – tylko podgląd z ostrzeżeniem."""
    if not site_open(request) or not (operator_ready() or is_preview(request)):
        raise Http404
    return render(request, template, {
        "operator": {"name": settings.OPERATOR_NAME, "address": settings.OPERATOR_ADDRESS,
                     "id": settings.OPERATOR_ID, "email": settings.CONTACT_EMAIL},
        "operator_missing": not operator_ready(),
        "ads_on": settings.ADS_MODE == "adsense",
        "meta": {"title": title + SUFFIX, "description": description, "canonical": absolute(path),
                 "robots": "index, follow" if settings.SITE_PUBLIC and operator_ready() else "noindex, follow"}})


@require_safe
def privacy(request):
    return info_page(request, "site/privacy.html", "/polityka-prywatnosci/", "Polityka prywatności",
                     "Jakie dane przetwarza SprzedanoZa.pl, w jakim celu, jak długo i jakie masz prawa.")


@require_safe
def contact(request):
    return info_page(request, "site/contact.html", "/kontakt/", "Kontakt",
                     "Kontakt z redakcją SprzedanoZa.pl: błędy w danych, prawa z RODO, współpraca.")


@require_safe
def about(request):
    preview = is_preview(request)
    if not site_open(request) or not (preview or (guides.ABOUT_PUBLISHED and operator_ready())):
        raise Http404
    cities = data.city_cards(preview)
    public = settings.SITE_PUBLIC and guides.ABOUT_PUBLISHED and operator_ready()
    return render(request, "site/about.html", {
        "cities": cities, "total": sum(c["stat"].n for c in cities), "guides": guides.visible(preview),
        "operator": {"name": settings.OPERATOR_NAME, "id": settings.OPERATOR_ID},
        "operator_missing": not operator_ready(),
        "meta": {"title": "O serwisie – skąd się wziął i kto go prowadzi" + SUFFIX,
                 "description": "SprzedanoZa.pl pokazuje ceny mieszkań z aktów notarialnych. Kto prowadzi serwis, "
                                "jak pracujemy z danymi i z czego się utrzymujemy.",
                 "canonical": absolute("/o-serwisie/"), "draft": not guides.ABOUT_PUBLISHED,
                 "robots": "index, follow" if public else "noindex, follow"}})


# --- dla mediów ----------------------------------------------------------------------------------

def press_report(request):
    """Najnowszy raport widoczny dla odwiedzającego; bez publikacji strony albo raportu – 404."""
    if not site_open(request) or not (is_preview(request) or (press.PUBLISHED and operator_ready())):
        raise Http404
    path = latest_report_url(request)
    if path is None:
        raise Http404
    return Report.objects.get(slug=path.strip("/").split("/")[1])


@require_safe
def press_page(request):
    report = press_report(request)
    ctx = rankings.report_context(report, visible_paths(request))
    ctx.update({
        "sec": data.SectionNumbers(), "graphics": press.items(report), "operator_missing": not operator_ready(),
        "csv_url": f"{press.PATH}{press.CSV_NAME}?v={press.version(report)}",
        "report_url": report.path, "report_full": absolute(report.path),
        "email": settings.PRESS_EMAIL or settings.CONTACT_EMAIL, "phone": settings.PRESS_PHONE,
        "phone_href": "".join(ch for ch in settings.PRESS_PHONE if ch.isdigit() or ch == "+"),
        "meta": {"title": "Dla mediów – ceny mieszkań do cytowania" + SUFFIX,
                 "description": "Ceny transakcyjne mieszkań dla mediów: najważniejsze liczby, wykresy PNG i tabela CSV "
                                "do pobrania, zasady cytowania i kontakt.",
                 "canonical": absolute(press.PATH), "draft": not press.PUBLISHED,
                 "robots": "index, follow" if settings.SITE_PUBLIC and press.PUBLISHED else "noindex, follow"}})
    return render(request, "site/press.html", ctx)


@require_safe
def press_graphic(request, slug):
    if slug not in press.files():
        raise Http404
    chart, style = press.files()[slug]
    report = press_report(request)
    key = f"press:{slug}:{press.version(report)}"
    png = None if is_preview(request) else page_cache().get(key)
    if png is None:
        g = press.graphic(report, chart)
        if g is None:
            raise Http404
        from pages import press_draw  # Pillow tylko tutaj, jak w share_image
        if is_preview(request) and request.GET.get("styl") in press_draw.STYLES:
            style = request.GET["styl"] if g["kind"] in ("bars", "pairs") else style
        png = press_draw.render(g, style)
        if not is_preview(request):
            page_cache().set(key, png)
    r = HttpResponse(png, content_type="image/png")
    r["Cache-Control"] = "public, max-age=86400"
    return r


@require_safe
def press_table(request):
    r = HttpResponse(press.table(press_report(request)), content_type="text/csv; charset=utf-8")
    r["Content-Disposition"] = f'attachment; filename="sprzedanoza-{press.CSV_NAME}"'
    r["X-Robots-Tag"] = "noindex"
    return r


# --- poradniki -----------------------------------------------------------------------------------

@require_safe
def guides_index(request):
    items = guides.visible(is_preview(request))
    if not site_open(request) or not items:
        raise Http404
    public = settings.SITE_PUBLIC and any(g.published for g in items)
    return render(request, "site/guides.html", {
        "guides": items, "breadcrumbs": [("Strona główna", "/"), ("Poradniki", "/poradniki/")],
        "meta": {"title": "Poradniki o cenach mieszkań" + SUFFIX,
                 "description": "Poradniki dla kupujących i sprzedających mieszkanie, oparte na cenach z aktów notarialnych.",
                 "canonical": absolute("/poradniki/"), "draft": not any(g.published for g in items),
                 "robots": "index, follow" if public else "noindex, follow"}})


@require_safe
def guide_page(request, slug):
    preview = is_preview(request)
    guide = guides.find(slug, preview) if site_open(request) else None
    ctx = guides.context(guide, preview, {"rate": float(param("mortgage_rate_example", 7.0)), "down": MORTGAGE_DOWN,
                                          "years": MORTGAGE_YEARS}) if guide else None
    if ctx is None:
        raise Http404
    crumbs = [("Strona główna", "/"), ("Poradniki", "/poradniki/"), (guide.title, guide.path)]
    org = {"@type": "Organization", "name": "SprzedanoZa.pl", "url": absolute("/")}
    ld = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": name, "item": absolute(path)}
        for i, (name, path) in enumerate(crumbs, 1)]}]
    if guide.published:
        ld.append({"@context": "https://schema.org", "@type": "Article", "headline": guide.title, "inLanguage": "pl",
                   "description": guide.description, "datePublished": guide.published.isoformat(),
                   "mainEntityOfPage": absolute(guide.path), "author": org, "publisher": org})
    return render(request, guide.template, {
        "guide": guide, "g": ctx, "breadcrumbs": crumbs, "about": preview or guides.ABOUT_PUBLISHED,
        "other": [g for g in guides.visible(preview) if g.slug != slug],
        "meta": {"title": guide.title + SUFFIX, "description": guide.description, "canonical": absolute(guide.path),
                 "draft": not guide.published, "jsonld": json.dumps(ld, ensure_ascii=False).replace("</", "<\\/"),
                 "robots": "index, follow" if settings.SITE_PUBLIC and guide.published else "noindex, follow"}})


@require_safe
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


@require_safe
def home(request):
    if not site_open(request):
        return render(request, "coming_soon.html")
    cities = data.city_cards(is_preview(request))
    return render(request, "site/home.html", {
        "sec": data.SectionNumbers(), "cities": rankings.home_cards(cities, is_preview(request)), "poland": poland.home_map(cities), "news": news.home_cards(is_preview(request), cities),
        "guides": guides.visible(is_preview(request)),
        "report_url": latest_report_url(request),
        "meta": {"title": "SprzedanoZa.pl – ceny mieszkań z aktów notarialnych, nie z ogłoszeń",
                 "description": "Ile naprawdę płaci się za m² na Twoim osiedlu. Mediany cen transakcyjnych dla miast, "
                                "dzielnic, osiedli i ulic z Rejestru Cen Nieruchomości.",
                 "canonical": absolute("/"),
                 "jsonld": json.dumps([
                     {"@context": "https://schema.org", "@type": "WebSite", "name": "SprzedanoZa.pl",
                      "url": absolute("/"), "inLanguage": "pl"},
                     {"@context": "https://schema.org", "@type": "Organization", "name": "SprzedanoZa.pl",
                      "url": absolute("/"), "logo": absolute("/favicon-192.png")}], ensure_ascii=False),
                 "robots": "index, follow" if settings.SITE_PUBLIC else "noindex, follow"}})


# --- Moje okolice ------------------------------------------------------------------------------

@require_safe
def favs_page(request):
    if not site_open(request):
        raise Http404
    return render(request, "site/favs.html", {
        "yoy_min_n": rankings.YOY_MIN_N,
        "cities": [{"name": c.label, "url": data.area_path(c)} for c in data.visible_cities(is_preview(request))],
        "meta": {"title": "Moje okolice" + SUFFIX, "description": "", "canonical": absolute("/moje-okolice/"),
                 "robots": "noindex, follow"}})  # lista jest w przeglądarce – w indeksie byłaby pusta strona


@require_safe
def favs_data(request):
    if not site_open(request):
        raise Http404
    r = JsonResponse({"places": favs.places(request.GET.getlist("p"), is_preview(request))})
    r["Cache-Control"] = "private, no-store"
    return r


# --- quiz „Zgadnij cenę” ----------------------------------------------------------------------------

QUIZ_FAQ = [
    {"q": "Skąd są odpowiedzi w quizie?",
     "a": "Z Rejestru Cen Nieruchomości, czyli z aktów notarialnych. Odpowiedzią jest mediana ceny za m² ze "
          "wszystkich mieszkań sprzedanych w okolicy w ostatnich 12 miesiącach."},
    {"q": "Dlaczego odpowiedź różni się od cen w ogłoszeniach?",
     "a": "Ogłoszenia pokazują, ile chce sprzedający. W akcie notarialnym jest cena, którą kupujący naprawdę zapłacił."},
    {"q": "Czy mogę zagrać ze znajomymi?",
     "a": "Tak. Po ostatniej rundzie wpisz pseudonim i wyślij link do pojedynku. Znajomy zagra w tych samych okolicach, "
          "kiedy będzie miał czas, a potem oboje zobaczycie, kto był bliżej w każdej rundzie. Pojedynek kasujemy po 30 dniach."},
    {"q": "Czym różni się mecz od pojedynku?",
     "a": "Mecz składa się z kilku pojedynków i wygrywa go ten, kto pierwszy zdobędzie 2 albo 3 zwycięstwa. Długość wybierasz, "
          "gdy rzucasz wyzwanie. Każde starcie ma nowe okolice, a remis nie daje punktu nikomu."},
]


def quiz_cities(request):
    preview = is_preview(request)
    return [c for c in data.visible_cities(preview) if quiz.city_data(c, preview)]


def quiz_context(request, wanted):
    """Kontekst strony quizu; wanted – slug miasta albo „piec-miast”."""
    cities = quiz_cities(request)
    if not cities:
        raise Http404
    mix = quiz.MIX if len(cities) >= quiz.ROUNDS else None
    default = default_price()[2]
    city = next((c for c in cities if c.slug == wanted), None) or next((c for c in cities if c == default), cities[0])
    five = mix and wanted == mix
    return {
        "cities": cities, "mix": mix, "rounds": quiz.ROUNDS, "full": quiz.FULL,
        "mode": mix if five else city.slug, "mode_name": "5 miast" if five else city.label,
        "mode_loc": "w 5 miastach" if five else city.locative,
        "ranks": quiz.RANKS, "ranks_js": [r[:2] for r in quiz.RANKS], "name_max": duels.NAME_MAX,
        "min_n": settings.MIN_TRANSACTIONS_PER_PAGE, "faq": QUIZ_FAQ}


@require_safe
def quiz_page(request, notice="", status=200):
    if not site_open(request):
        raise Http404
    old = duels.find(request.GET.get("rewanz"))
    going = bool(old and duels.going(old))
    if going and (child := Duel.objects.filter(parent=old).first()):  # następne starcie meczu już jest
        return private(redirect(child.path))
    ctx = quiz_context(request, old.mode if going else request.GET.get("miasto"))
    meta_ = calc_meta("/zgadnij-cene/", "Zgadnij cenę mieszkania – quiz z prawdziwymi cenami",
                      "Ile kosztuje m² na Mokotowie, a ile we Wrzeszczu? Zobacz okolicę na mapie, zgadnij cenę i porównaj "
                      "ją z aktami notarialnymi. 5 rund i pojedynek 1 na 1 ze znajomym.", QUIZ_FAQ)
    image = "og-quiz.png"
    if request.GET or notice:  # link z wyzwaniem albo z wybranym miastem – nie do indeksu
        meta_["robots"] = "noindex, follow"
        if request.GET.get("wynik"):  # udostępniony wynik: własny tytuł i obrazek z tytułem gracza
            score = int_param(request, "wynik", (0, 0, quiz.FULL))
            meta_["title"] = f"Mam {score}/{quiz.FULL} w quizie SprzedanoZa.pl – a Ty?"
            image = f"og-quiz-{quiz.rank_for(score)[3]}.png"
    meta_["image"] = absolute(static(f"site/img/{image}"))
    rematch = {"code": old.code, "a": old.a_name, "b": old.b_name, "match": duels.match(old) if going else None} \
        if old and old.b_guesses else None
    return render(request, "site/quiz.html", {**ctx, "meta": meta_, "notice": notice, "rematch": rematch}, status=status)


# --- pojedynek 1 na 1 (pages/duels.py) -----------------------------------------------------------

def private(response):
    response["Cache-Control"] = "private, no-store"
    return response


def duel_body(request):
    """JSON z przeglądarki. Wymagany typ treści nie przejdzie z obcej strony bez zgody CORS, więc wystarcza bez tokenu
    (strona quizu jest wspólna dla wszystkich)."""
    if not site_open(request):
        raise Http404
    if request.content_type != "application/json":
        raise duels.DuelError("Nie udało się odczytać odpowiedzi.")
    try:
        body = json.loads(request.body[:2000])
    except ValueError:
        body = None
    if not isinstance(body, dict):
        raise duels.DuelError("Nie udało się odczytać odpowiedzi.")
    return body


def duel_error(e):
    return private(JsonResponse({"error": str(e)}, status=400))


@csrf_exempt
@require_POST
def duel_create(request):
    try:
        duel = duels.create(duel_body(request), quiz_cities(request), is_preview(request))
    except duels.DuelError as e:
        return duel_error(e)
    return private(JsonResponse({"kod": duel.code, "url": duel.path}))


@csrf_exempt
@require_POST
def duel_name(request):
    """Sprawdzenie pseudonimu przed grą, żeby odmowa nie czekała na końcu."""
    try:
        return private(JsonResponse({"imie": duels.clean_name(duel_body(request).get("imie"))}))
    except duels.DuelError as e:
        return duel_error(e)


@csrf_exempt
@require_POST
def duel_finish(request, code):
    try:
        body = duel_body(request)
        duel = duels.find(code)
        if duel is None:
            raise duels.DuelError("Ten pojedynek już wygasł.")
        mine = duels.finish(duel, body)
    except duels.DuelError as e:
        return duel_error(e)
    return private(JsonResponse({"url": duel.path, "przyjete": mine}))


@require_safe
def duel_list(request):
    """Stan pojedynków zapamiętanych w przeglądarce (najwyżej 10 kodów)."""
    if not site_open(request):
        raise Http404
    found = filter(None, map(duels.find, request.GET.get("kody", "")[:120].split(",")[:10]))
    return private(JsonResponse({"pojedynki": [duels.brief(d) for d in found]}))


@require_safe
def duel_page(request, code):
    if not site_open(request):
        raise Http404
    duel = duels.find(code)
    if duel is None:
        return private(quiz_page(request, notice="Tego pojedynku już nie ma. Pojedynki kasujemy po "
                                                 f"{duels.KEEP_DAYS} dniach. Możesz zagrać nowy.", status=404))
    ctx = quiz_context(request, duel.mode)
    meta_ = {"canonical": absolute(duel.path), "robots": "noindex, follow", "image": absolute(static("site/img/og-quiz.png")),
             "description": "Pięć okolic, te same dla obu osób. Kto lepiej zna prawdziwe ceny mieszkań z aktów notarialnych?"}
    if duel.b_guesses is None:
        if ctx["mode"] != duel.mode:  # miasto zniknęło z serwisu
            return private(quiz_page(request, notice="Tego pojedynku nie da się już rozegrać.", status=404))
        m = duels.match(duel)
        meta_["title"] = f"{duel.a_name} wyzywa Cię na " + (f"mecz do {m['target']} wygranych" if m else "pojedynek") + ": zgadnij cenę mieszkania"
        if m and m["leg"] > 1:
            meta_["title"] = f"Starcie {m['leg']}: {m['text']} – mecz na ceny mieszkań"
        what = "Pojedynek na ceny mieszkań" if not m else f"Mecz na ceny mieszkań do {m['target']} wygranych" if m["leg"] == 1 \
            else f"Starcie {m['leg']}, {m['text']}, gramy do {m['target']}"
        return private(render(request, "site/quiz.html", {**ctx, "meta": meta_, "duel": duel, "url": absolute(duel.path), "duel_js": duels.for_game(duel), "a": duels.side(duel, "a"), "m": m,
            "share_text": f"{what} ({ctx['mode_name']}). Zgadnij ceny w tych samych 5 okolicach. Kto będzie bliżej?"}))
    res = duels.result(duel)
    m = res["match"]
    meta_["title"] = f"{res['a']['name']} {res['a']['sum']} : {res['b']['sum']} {res['b']['name']} – pojedynek na ceny mieszkań"
    return private(render(request, "site/duel.html", {**ctx, "meta": meta_, "d": res, "m": m, "url": absolute(duel.path), "share_text": "\n".join([
        f"Pojedynek na ceny mieszkań ({ctx['mode_name']})", *(f"{s['name']} {s['sum']} {s['squares']}" for s in (res["a"], res["b"])),
        *([f"Mecz do {m['target']} wygranych: {m['text']}"] if m else [])])}))


@require_safe
def quiz_data(request):
    if not site_open(request):
        raise Http404
    preview = is_preview(request)
    city = next((c for c in data.visible_cities(preview) if c.slug == request.GET.get("miasto")), None)
    out = quiz.city_data(city, preview) if city else None
    if out is None:
        raise Http404
    r = JsonResponse(out)
    r["Cache-Control"] = "private, max-age=600"
    return r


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


def search(request, q, limit, streets=True):
    q = norm(q.strip())
    if len(q) < 2:
        return []
    index = [e for e in index_for(request) if streets or e["type"] != "ulica"]
    starts = [e for e in index if e["_k"].startswith(q)]
    words = [e for e in index if e not in starts and any(w.startswith(q) for w in e["_k"].split())]
    rank = {"miasto": 0, "dzielnica": 1, "osiedle": 2, "ulica": 3}
    hits = sorted(starts, key=lambda e: (rank.get(e["type"], 9), -e["n"])) + sorted(words, key=lambda e: -e["n"])
    return [{k: v for k, v in e.items() if k != "_k"} for e in hits[:limit]]


def suggested(request):
    """Proponowane miejsca do pustego pola: miasta od największej liczby transakcji."""
    cities = sorted((e for e in index_for(request) if e["type"] == "miasto"), key=lambda e: -e["n"])
    return [{k: v for k, v in e.items() if k != "_k"} for e in cities[:6]]


@require_safe
def suggest(request):
    if not site_open(request):
        raise Http404
    if not request.GET.get("q", "").strip():
        return JsonResponse({"results": [], "suggested": suggested(request)})
    return JsonResponse({"results": search(request, request.GET.get("q", ""), 8,
                                           streets=request.GET.get("typ") != "obszar")})


@csrf_exempt  # tylko odczyt; strony są wspólne w pamięci podręcznej, więc nie mają tokenu
@require_POST
def nearby_place(request):
    """„Ceny w mojej okolicy” – współrzędne w treści zapytania, nie w adresie (opis w pages/nearby.py)."""
    if not site_open(request):
        raise Http404
    try:
        where = nearby.parse(json.loads(request.body[:500]))
    except ValueError:
        where = None
    if where is None:
        return JsonResponse({"error": "bad-position"}, status=400)
    found = nearby.find(*where, index_for(request))
    if found["result"]:
        found["result"] = {k: v for k, v in found["result"].items() if k != "_k"}
    r = JsonResponse(found)
    r["Cache-Control"] = "private, no-store"
    return r


@require_safe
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


def sitemap_entries():
    """[(adres, data ostatniej zmiany albo None)] – mapa strony i zgłoszenia IndexNow."""
    if not settings.SITE_PUBLIC:
        return []
    fixed = ("/", "/metodologia/", "/kalkulatory/", "/kalkulatory/rata-kredytu/", "/kalkulatory/zdolnosc-kredytowa/",
             "/kalkulatory/koszty-zakupu/", "/kalkulatory/oplacalnosc-najmu/", "/sprawdz-cene/", "/porownaj-oferty/", "/plan-zakupu/", "/gdzie-mnie-stac/",
             "/porownaj/", "/zgadnij-cene/") + (("/polityka-prywatnosci/", "/kontakt/") if operator_ready() else ()) + guides.sitemap_paths() + (
        (formalities.PATH,) if formalities.PUBLISHED else ()) + (
        (press.PATH,) if press.PUBLISHED and operator_ready() else ())
    entries = [(absolute(p), None) for p in fixed]
    entries += [(absolute(data.streets_path(c)), None) for c in data.visible_cities(False)
                if Page.objects.filter(path__startswith=f"/{c.slug}/ulica/", status=Page.Status.APPROVED, eligible=True).exists()]
    for p in Page.objects.filter(status=Page.Status.APPROVED, eligible=True, needs_review=False).order_by("path"):
        # eligibility_checked_at zmienia się tylko wtedy, gdy aktualizacja zmieniła liczbę transakcji na stronie
        dates = [d for d in (p.content_updated_at, p.approved_at, p.eligibility_checked_at) if d]
        entries.append((absolute(p.path), max(dates, default=None)))
    return entries


@require_safe
def sitemap(request):
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url, changed in sitemap_entries():
        lines.append(f"<url><loc>{escape(url)}</loc>"
                     + (f"<lastmod>{changed.date().isoformat()}</lastmod>" if changed else "") + "</url>")
    lines.append("</urlset>")
    return HttpResponse("\n".join(lines), content_type="application/xml; charset=utf-8")


# --- strony błędów -------------------------------------------------------------------------------
NOT_FOUND_LINKS = [
    {"url": "/", "icon": "dom", "t": "Strona główna", "d": "Miasta i najnowsze dane o cenach mieszkań.",
     "cta": "Przejdź"},
    {"url": "/kalkulatory/", "icon": "kalkulator", "t": "Kalkulatory", "d": "Rata, zdolność kredytowa, koszty zakupu i najem.",
     "cta": "Otwórz kalkulatory"},
    {"url": "/metodologia/", "icon": "info", "t": "Metodologia", "d": "Skąd mamy dane i jak liczymy mediany.",
     "cta": "Przeczytaj"},
]


def not_found(request, exception=None):
    """404: przed startem ta sama minimalna strona co „Wkrótce”, po starcie (i w podglądzie) w szablonie serwisu."""
    if not site_open(request):
        return render(request, "coming_soon.html", status=404)
    links = [*NOT_FOUND_LINKS]
    city = Page.objects.filter(kind=Page.Kind.CITY).exclude(status=Page.Status.RETIRED).select_related("area")
    if not is_preview(request):
        city = city.filter(status=Page.Status.APPROVED)
    for p in reversed(city.order_by("area__name")[:3]):
        links.insert(1, {"url": p.path, "icon": "miasto", "t": p.area.label if p.area else p.path.strip("/").title(), "d": "Ceny w dzielnicach, osiedlach i na ulicach.",
                         "cta": "Zobacz ceny"})
    return render(request, "site/404.html", {
        "links": links,
        "meta": {"title": "Nie znaleziono strony" + SUFFIX, "robots": "noindex, follow"}}, status=404)


# --- sprawdź cenę mieszkania ---------------------------------------------------------------------
CHECK_FAQ = [{"q": q, "a": a} for q, a in [
    ("Skąd bierzecie ceny do porównania?",
     "Z Rejestru Cen Nieruchomości, czyli z aktów notarialnych. To ceny, za które mieszkania faktycznie "
     "sprzedano, a nie ceny z ogłoszeń. Porównujemy tylko statystyki z co najmniej 20 transakcji."),
    ("Czy to jest wycena mieszkania?",
     "Nie. Wycenę (operat szacunkowy) sporządza rzeczoznawca majątkowy po obejrzeniu lokalu. Pokazujemy, jak cena "
     "z ogłoszenia wypada na tle cen podobnych mieszkań w okolicy – to dobry punkt wyjścia do negocjacji."),
    ("Dlaczego stan mieszkania to szacunek?",
     "Rejestr nie zawiera informacji o stanie, standardzie ani roku budowy. Korekty za stan to nasze założenia, "
     "pokazane wprost w tabeli. Korekty za trend, metraż i piętro liczymy z transakcji."),
    ("Czy zapisujecie wpisaną cenę albo treść ogłoszenia?",
     "Nie. Treść wklejonego ogłoszenia jest przetwarzana wyłącznie w Twojej przeglądarce i nie trafia na serwer. "
     "Cena, metraż i miejsce trafiają do serwera tylko w adresie strony, żeby policzyć wynik."),
]]


def check_input(request):
    """Pola formularza (zawsze) i błędy walidacji; ok=False, gdy brakuje danych do obliczenia."""
    g = request.GET
    f = {"miejsce": g.get("miejsce", "")[:120], "gdzie": g.get("gdzie", "")[:200],
         "rynek": g.get("rynek") if g.get("rynek") in checker.MARKETS else "wtorny",
         "cena": g.get("cena", "")[:12], "metraz": g.get("metraz", "")[:8], "pietro": g.get("pietro", "")[:3],
         "parking": g.get("parking", "")[:10], "stan": g.get("stan", "")[:20]}
    errors, val = [], {}
    sent = "cena" in g or "metraz" in g  # samo ?gdzie= (link ze strony obszaru) to jeszcze nie wysłany formularz

    def num(key, lo, hi, label, cast=float, required=True):
        raw = f[key].replace(" ", "").replace(" ", "").replace(",", ".")
        if not raw:
            if required and sent:
                errors.append(f"Podaj {label}.")
            return None
        try:
            v = cast(float(raw))
        except ValueError:
            errors.append(f"Nieprawidłowa wartość: {label}.")
            return None
        if not lo <= v <= hi:
            errors.append(f"{label[0].upper()}{label[1:]} spoza zakresu {fmt_int(lo)}–{fmt_int(hi)}.")
            return None
        return v

    val["price"] = num("cena", 50_000, 30_000_000, "cenę z ogłoszenia", int)
    val["m2"] = num("metraz", 10, 300, "metraż")
    val["floor"] = num("pietro", 0, 40, "piętro", int, required=False)
    val["extras"] = num("parking", 0, 1_000_000, "kwotę za miejsce postojowe lub komórkę", int, required=False) or 0
    if val["price"] and val["extras"] >= val["price"]:
        errors.append("Kwota za miejsce postojowe lub komórkę musi być niższa od ceny.")
    if val["price"] and val["m2"] and not 2_000 <= (val["price"] - val["extras"]) / val["m2"] <= 80_000:
        errors.append("Cena za m² wychodzi nierealna – sprawdź cenę i metraż.")
    target = checker.resolve(f["gdzie"]) if f["gdzie"] else None
    if target is not None:
        tcity = target if isinstance(target, Area) and target.kind == Area.Kind.CITY else target.city
        if tcity.id not in {c.id for c in data.visible_cities(is_preview(request))}:
            target, f["gdzie"] = None, ""
    if target is None and f["miejsce"].strip():
        hit = next((p for p in check_places(request, f["miejsce"], 1)), None)
        target = checker.resolve(hit["path"]) if hit else None
        if hit:
            f["gdzie"], f["miejsce"] = hit["path"], hit["name"]
    if target is None and sent:
        errors.append("Wybierz miejsce z listy podpowiedzi: ulicę, osiedle albo dzielnicę.")
    if target is not None and not f["miejsce"]:
        f["miejsce"] = target.label
    val["target"] = target
    val["market"] = f["rynek"]
    val["condition"] = f["stan"] if f["stan"] in {k for k, _, _ in checker.CONDITIONS[f["rynek"]]} \
        else checker.DEFAULT_CONDITION[f["rynek"]]
    f["stan"] = val["condition"]
    ok = sent and not errors and val["price"] and val["m2"] and target is not None
    return f, val, errors, ok


def check_places(request, q, limit, city_slug=""):
    """Najpierw wpis dosłownie. Bez wyniku: miasto jako filtr („Wrocław Krzyki”) i odmiana („Kleczkowskiej”)."""
    words = [w for w in norm(q).replace(",", " ").split() if w not in ("ul.", "al.", "os.", "pl.", "ul")]
    q, cities = " ".join(words), data.visible_cities(is_preview(request))
    if len(q) < 2:
        return []
    hits = place_hits(cities, q, limit, city_slug)
    named = next((c for c in cities if norm(c.label) in words), None) if not hits and len(words) > 1 else None
    if named:
        words.remove(norm(named.label))
        q, city_slug = " ".join(words), named.slug
        hits = place_hits(cities, q, limit, city_slug) if len(q) > 1 else []
    stem = re.sub(r"i?ej$", "", q)
    return hits or (place_hits(cities, stem, limit, city_slug) if stem != q and len(stem) > 3 else [])


def place_hits(cities, q, limit, city_slug):
    hits = []
    for city in cities:
        until = data.data_until(city)
        if not until or (city_slug and city.slug != city_slug):
            continue
        for e in checker.place_index(city, until):
            k = norm(e["name"].removeprefix("ul. ").removeprefix("al. ").removeprefix("pl. "))
            if k.startswith(q):
                hits.append((0, e))
            elif any(w.startswith(q) for w in k.split()):
                hits.append((1, e))
    rank = {"miasto": 0, "dzielnica": 1, "osiedle": 2, "ulica": 3}
    hits.sort(key=lambda h: (h[0], rank.get(h[1]["type"], 9), -h[1]["n"]))
    return [e for _, e in hits[:limit]]


@require_safe
def check_suggest(request):
    if not site_open(request):
        raise Http404
    return JsonResponse({"results": [{k: e[k] for k in ("name", "type", "parent", "path")}
                                     for e in check_places(request, request.GET.get("q", ""), 8,
                                                           request.GET.get("miasto", "")[:40])]})


AFFORD_FAQ = [
    {"q": "Skąd wiadomo, czy mieszkanie mieści się w budżecie?",
     "a": "Mnożymy Twój metraż przez medianę ceny za m² z aktów notarialnych z ostatnich 12 miesięcy. „W budżecie” "
          "znaczy, że co najmniej połowa transakcji w okolicy była tańsza niż Twój budżet w przeliczeniu na m². "
          "„Na styk” – że tańsza była mniej więcej co czwarta do co drugiej."},
    {"q": "Czy znajdę ogłoszenie w takiej cenie?",
     "a": "Nie zawsze. To ceny z podpisanych umów, a ceny w ogłoszeniach są zwykle wyższe, bo kupujący negocjują. "
          "Mediana obejmuje też mieszkania do remontu i gorzej położone."},
    {"q": "Czy budżet obejmuje podatek i notariusza?",
     "a": "Nie, porównujemy samą cenę mieszkania. Na rynku wtórnym dochodzi zwykle 2% podatku PCC, notariusz i opłaty "
          "sądowe, czasem też prowizja pośrednika. Policzysz je w kalkulatorze kosztów zakupu."},
    {"q": "Dlaczego niektórych dzielnic nie ma na liście?",
     "a": "Pokazujemy obszary, w których było co najmniej 10 transakcji w ostatnich 12 miesiącach. Przy mniejszej "
          "liczbie mediana byłaby przypadkowa."},
]


def int_param(request, name, limits):
    lo, default, hi = limits
    raw = "".join(ch for ch in request.GET.get(name, "")[:20] if ch.isascii() and ch.isdigit())
    return min(max(int(raw), lo), hi) if raw else default


OFFERS_FAQ = [
    {"q": "Dlaczego nie wystarczy sam link do ogłoszenia?",
     "a": "Portale ogłoszeniowe nie pozwalają na automatyczne odczytywanie stron. Dlatego wklejasz treść ogłoszenia, "
          "a cenę, metraż i adres odczytujemy w Twojej przeglądarce. Link możesz dodać, żeby łatwo wrócić do oferty."},
    {"q": "Jak porównać dwa mieszkania o różnej wielkości i stanie?",
     "a": "Sama cena nie wystarczy. Każdą ofertę porównujemy z aktami notarialnymi podobnych mieszkań z okolicy, a do ceny "
          "dodajemy podatek, notariusza, pośrednika i remont. Widać wtedy, ile naprawdę kosztuje każde z nich."},
    {"q": "Czy oferta powyżej mediany jest zła?",
     "a": "Nie musi być. Ceny w ogłoszeniach są zwykle wyższe niż w aktach, bo kupujący negocjują. Rejestr nie zna też "
          "widoku, układu ani wykończenia. Różnica mówi, o co warto zapytać i od czego zacząć rozmowę o cenie."},
    {"q": "Skąd bierze się kwota remontu?",
     "a": "To nasz szacunek według stanu mieszkania. Możesz wpisać własną kwotę w danych oferty."},
    {"q": "Czy zapisujecie moje oferty?",
     "a": "Oferty zapisują się tylko w Twojej przeglądarce. Do porównania wysyłamy na serwer miejsce, cenę, metraż, piętro, "
          "rynek i stan, bez treści ogłoszenia i linku. Nie zapisujemy ich poza dziennikami serwera."},
]


@require_safe
def offers_page(request):
    if not site_open(request):
        raise Http404
    conf = {"rate": MORTGAGE_RATE, "years": MORTGAGE_YEARS, "down": MORTGAGE_DOWN, "agent": COSTS_AGENT,
            "share": costs.CAPACITY_SHARE, "buffer": costs.CAPACITY_BUFFER, "low": costs.LOW_DOWN_MARGIN,
            "bank": costs.BANK_VALUATION + costs.BANK_INSURANCE, "reno": costs.RENOVATION, "finish": costs.FINISH_PER_M2}
    return render(request, "site/offers.html", {
        "low": costs.LOW_DOWN_MARGIN,
        "conf_json": json.dumps(conf), "cap_json": json.dumps(costs.CAPACITY), "rules_json": json.dumps(costs.RULES),
        "conditions": {m: [{"k": k, "t": t} for k, t, _ in c] for m, c in checker.CONDITIONS.items()},
        "conf": conf, "faq": OFFERS_FAQ, "min_n": checker.MIN_N,
        "meta": calc_meta("/porownaj-oferty/", "Porównywarka ofert mieszkań: cena, pełny koszt i rata",
                          "Wklej ogłoszenia i porównaj mieszkania obok siebie: cena na tle aktów notarialnych, koszty zakupu, "
                          "remont, rata i czynsz. Bez zakładania konta.", OFFERS_FAQ)})


@require_safe
def offer_result(request):
    """Ocena jednej oferty dla porównywarki: te same obliczenia co „Sprawdź cenę”, same statystyki zbiorcze."""
    if not site_open(request):
        raise Http404
    f, val, errors, ok = check_input(request)
    res = {}
    if ok:
        target = val["target"]
        city = target if isinstance(target, Area) and target.kind == Area.Kind.CITY else target.city
        res = checker.check(target=target, until=data.data_until(city), market=val["market"], price=val["price"],
                            m2=val["m2"], floor=val["floor"], condition=val["condition"], extras=val["extras"])
        if "error" in res:
            errors, ok = [res["error"]], False
    if not ok:
        r = JsonResponse({"errors": errors or ["Uzupełnij cenę, metraż i miejsce."]})
    else:
        r = JsonResponse({"name": f["miejsce"], "path": f["gdzie"], "city": city.label,
                          "verdict": res["verdict"], "verdict_txt": res["verdict_txt"], "diff": round(res["diff"], 1),
                          "pct_below": round(res["pct_below"]), "median": res["median_price"],
                          "lo": res["range_lo"], "hi": res["range_hi"], "n_txt": res["n_txt"],
                          "where": res["place"].phrase, "until": fmt_date(res["until"])})
    r["X-Robots-Tag"] = "noindex"
    r["Cache-Control"] = "private, no-store"
    return r


PLAN_FAQ = [
    {"q": "Jak obliczyć, na jakie mieszkanie mnie stać?",
     "a": "Liczą się dwie rzeczy naraz: ile pożyczy bank i ile masz gotówki. Z oszczędności płacisz nie tylko wkład "
          "własny, ale też podatek, notariusza, pośrednika i remont. Plan odejmuje te koszty, zanim pokaże cenę."},
    {"q": "Czy wystarczy 10% wkładu własnego?",
     "a": "W większości banków tak, ale część wymaga 20%. Przy niższym wkładzie bank chce dodatkowego zabezpieczenia, zwykle "
          "ubezpieczenia, i często podnosi oprocentowanie, aż dług spadnie do 80% wartości mieszkania. Pamiętaj, że "
          "koszty zakupu płacisz osobno, ponad wkład."},
    {"q": "Skąd plan wie, w których okolicach się zmieszczę?",
     "a": "Porównuje Twój budżet z cenami z aktów notarialnych z ostatnich 12 miesięcy. „W budżecie” znaczy, że co "
          "najmniej połowa mieszkań sprzedała się za tyle albo taniej. „Na styk” – że było ich od jednej czwartej do połowy."},
    {"q": "Czy widzicie moje zarobki i oszczędności?",
     "a": "Nie. Plan liczy się w Twojej przeglądarce i tam się zapisuje. Dochód i oszczędności nie trafiają na nasz "
          "serwer. Plan usuniesz przyciskiem „Wyczyść plan”."},
    {"q": "Jak zapisać plan w PDF?",
     "a": "W ostatnim kroku wybierz „Zapisz PDF”, a w oknie drukowania drukarkę „Zapisz jako PDF”. W pliku nie ma "
          "dochodu. Możesz też ukryć budżet, zanim pokażesz plan pośrednikowi."},
    {"q": "Czy bank na pewno da mi taki kredyt?",
     "a": "Nie. To szacunek według typowych zasad. Bank sprawdza też rodzaj umowy i historię w BIK, a wyniki banków "
          "potrafią się różnić o kilkaset tysięcy złotych. Zanim wpłacisz zadatek, sprawdź zdolność w banku."},
]


@require_safe
def plan_page(request):
    if not site_open(request):
        raise Http404
    cities = plan.plan_data(is_preview(request))
    if not cities:
        raise Http404
    default = default_price()[2]
    conf = {"rate": MORTGAGE_RATE, "years": MORTGAGE_YEARS, "share": costs.CAPACITY_SHARE,
            "low": costs.LOW_DOWN_MARGIN, "buffer": costs.CAPACITY_BUFFER, "agent": COSTS_AGENT, "bank": costs.BANK_VALUATION + costs.BANK_INSURANCE,
            "reno": costs.RENOVATION, "finish": costs.FINISH_PER_M2,
            "city": default.slug if default and any(c["slug"] == default.slug for c in cities) else cities[0]["slug"]}

    def js(x):
        return json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    return render(request, "site/plan.html", {
        "data_json": js(cities), "conf_json": js(conf), "cap_json": js(costs.CAPACITY), "rules_json": js(costs.RULES),
        "conf": conf, "cities": cities, "faq": PLAN_FAQ,
        "formalities": formalities.PATH if is_preview(request) or formalities.PUBLISHED else "",
        "meta": calc_meta("/plan-zakupu/", "Plan zakupu mieszkania krok po kroku: budżet, metraż, okolica",
                          "Ułóż plan zakupu pierwszego mieszkania: policz budżet, wybierz metraż i zobacz okolice, na które "
                          "Cię stać. Ceny z aktów notarialnych, gotowy plan w PDF.", PLAN_FAQ)})


@require_safe
def formalities_page(request):
    if not site_open(request) or not (is_preview(request) or formalities.PUBLISHED):
        raise Http404
    meta = calc_meta(formalities.PATH, "Formalności przy zakupie mieszkania: lista krok po kroku",
                     "Co sprawdzić przed zakupem mieszkania: księga wieczysta, umowa przedwstępna i zadatek, kredyt, akt "
                     "notarialny, odbiór i podatek. Lista do odhaczania z terminami.", formalities.FAQ)
    if not formalities.PUBLISHED:
        meta.update(draft=True, robots="noindex, follow")
    return render(request, "site/formalities.html", {
        "stages": formalities.stages(), "laws": formalities.LAWS, "law_date": formalities.LAW_DATE,
        "faq": formalities.FAQ, "meta": meta})


@require_safe
def afford_page(request):
    if not site_open(request):
        raise Http404
    preview = is_preview(request)
    cities = [c for c in data.visible_cities(preview) if data.data_until(c)]
    default = default_price()[2]
    city = next((c for c in cities if c.slug == request.GET.get("miasto")), None) \
        or next((c for c in cities if c == default), cities[0] if cities else None)
    if city is None:
        raise Http404
    market = request.GET.get("rynek")
    res = afford.afford(city, cities, preview, int_param(request, "budzet", afford.BUDGET),
                        int_param(request, "metraz", afford.M2),
                        market if market in dict(afford.MARKETS) else "all", request.GET.get("poziom"))
    meta_ = calc_meta("/gdzie-mnie-stac/", "Gdzie mnie stać na mieszkanie? Mapa dzielnic dla Twojego budżetu",
                      "Podaj budżet i metraż, a mapa pokaże dzielnice i osiedla, w których stać Cię na mieszkanie. "
                      "Ceny z aktów notarialnych, nie z ogłoszeń.", AFFORD_FAQ)
    if request.GET:  # wynik dla konkretnych liczb – nie do indeksu
        meta_["robots"] = "noindex, follow"
    return render(request, "site/afford.html", {
        "res": res, "city": city, "cities": cities, "markets": afford.MARKETS, "faq": AFFORD_FAQ, "meta": meta_,
        "budget": int_param(request, "budzet", afford.BUDGET), "m2": int_param(request, "metraz", afford.M2),
        "market": market if market in dict(afford.MARKETS) else "all"})


COMPARE_FAQ = [
    {"q": "Co można porównać?",
     "a": "Miasta, dzielnice i osiedla, najwyżej cztery naraz i także z różnych miast. Na liście są miejsca, "
          "w których w ostatnich 12 miesiącach było co najmniej 20 transakcji."},
    {"q": "Dlaczego dwie okolice różnią się ceną?",
     "a": "Oprócz położenia liczy się to, co się tam sprzedaje. Dużo nowych albo małych mieszkań podnosi medianę. "
          "Dlatego obok niej pokazujemy osobno rynek wtórny, udział rynku pierwotnego i ceny według metrażu."},
    {"q": "Czy mogę wysłać komuś porównanie?",
     "a": "Tak. Wybrane okolice są zapisane w adresie strony, więc wystarczy skopiować link. Liczby zmieniają się "
          "po aktualizacji danych."},
]


def compare_url(keys, **extra):
    q = [("o", k) for k in keys] + [(k, v) for k, v in extra.items() if v]
    return "/porownaj/" + ("?" + urlencode(q, safe="/") if q else "")


@require_safe
def compare_page(request):
    if not site_open(request):
        raise Http404
    places = compare.Places(is_preview(request))
    if not places.cities:
        raise Http404
    m2 = int_param(request, "metraz", afford.M2)
    market = request.GET.get("rynek") if request.GET.get("rynek") in dict(compare.MARKETS) else "all"
    period = request.GET.get("okres") if request.GET.get("okres") == "rok" else ""
    areas, skipped = compare.resolve(places, request.GET.getlist("o"))
    notice = "Pominęliśmy miejsce, którego nie znamy albo które ma za mało transakcji." if skipped else ""
    q = request.GET.get("dodaj", "").strip()
    if q:  # wpis bez wybrania podpowiedzi: bierzemy najlepsze trafienie
        hit = next(iter(search(request, q, 1, streets=False)), None)
        area = places.find(hit["url"]) if hit else None
        if area is None:
            notice = f"Nie znaleźliśmy „{q[:60]}”. Wpisz nazwę miasta, dzielnicy albo osiedla."
        elif area not in areas and len(areas) < compare.MAX:
            areas.append(area)
    keys = [compare.key_of(a) for a in areas]
    extra = {"metraz": m2 if m2 != afford.M2[1] else "", "rynek": market if market != "all" else "", "okres": period}
    if q and not notice:
        return redirect(compare_url(keys, **extra))
    is_example = not areas
    default = default_price()[2]
    shown = areas or compare.example(places, places.cities.get(default.slug) if default else None
                                     or next(iter(places.cities.values())))
    res = compare.compare(shown, places, m2, market, period)
    shown_keys = [i["slug"] for i in res["items"]] if res else []
    for i in res["items"] if res else []:
        i["remove"] = compare_url([k for k in shown_keys if k != i["slug"]], **extra)
    examples = []
    if is_example:
        pairs = [compare.example(places, c) for c in places.cities.values()]
        cities = list(places.cities.values())[:compare.MAX]
        for p in [cities] * (len(cities) > 1) + pairs:
            examples.append({"t": " i ".join(a.label for a in p) if len(p) == 2 else ", ".join(a.label for a in p),
                             "sub": "miasta" if p[0].kind == Area.Kind.CITY else p[0].city.label,
                             "href": compare_url([compare.key_of(a) for a in p])})
    meta_ = calc_meta("/porownaj/", "Porównaj ceny mieszkań: dzielnice, osiedla i miasta",
                      "Zestaw do czterech okolic i sprawdź, gdzie mieszkania są tańsze: mediany z aktów notarialnych, "
                      "zmiana rok do roku, ceny według metrażu i wykres.", COMPARE_FAQ)
    if request.GET:  # nieskończenie wiele zestawień – do indeksu tylko strona narzędzia
        meta_["robots"] = "noindex, follow"
    return render(request, "site/compare.html", {
        "res": res, "keys": keys, "keys_all": shown_keys, "is_example": is_example, "m2": m2, "notice": notice,
        "suggestions": [{"name": a.label, "href": compare_url(keys + [compare.key_of(a)], **extra)}
                        for a in compare.suggestions(places, areas)],
        "market_links": [{"t": t, "on": k == market, "href": compare_url(
            shown_keys, **{**extra, "rynek": k if k != "all" else ""})} for k, t in compare.MARKETS],
        "period_links": [{"t": t, "on": res["period"] == k, "href": compare_url(
            shown_keys, **{**extra, "okres": v if v == "rok" else ""})} for k, t, v in compare.PERIODS]
        if res and res["quarterly"] else [],
        "share": absolute(compare_url(shown_keys, **extra)), "examples": examples, "faq": COMPARE_FAQ,
        "yoy_min_n": rankings.YOY_MIN_N, "meta": meta_})


@require_safe
def price_check(request):
    if not site_open(request):
        raise Http404
    f, val, errors, ok = check_input(request)
    res = None
    if ok:
        target = val["target"]
        city = target if isinstance(target, Area) and target.kind == Area.Kind.CITY else target.city
        until = data.data_until(city)
        res = checker.check(target=target, until=until, market=val["market"], price=val["price"], m2=val["m2"],
                            floor=val["floor"], condition=val["condition"], extras=val["extras"])
        if "error" in res:
            errors.append(res["error"])
            res = None
        else:
            lo = min(res["q"][10], res["offer_ppm"]) * 0.97
            hi = max(res["q"][90], res["offer_ppm"]) * 1.03
            pos = {k: (v - lo) / (hi - lo) * 100 for k, v in res["q"].items()}
            res["box"] = {"p10": pos[10], "q1": pos[25], "md": pos[50], "q3": pos[75], "p90": pos[90],
                          "ww": pos[90] - pos[10], "w": pos[75] - pos[25],
                          "offer": (res["offer_ppm"] - lo) / (hi - lo) * 100}
            res["page"] = data.Site(city, is_preview(request)).link(f["gdzie"])
            res["offer_json"] = json.dumps({
                "name": f["miejsce"], "path": f["gdzie"], "price": val["price"], "m2": val["m2"], "market": val["market"],
                "cond": val["condition"], "floor": val["floor"], "extras": val["extras"] or None}, ensure_ascii=False)
    conditions = {m: [{"k": k, "t": t, "v": v} for k, t, v in c] for m, c in checker.CONDITIONS.items()}
    meta_ = calc_meta("/sprawdz-cene/", "Sprawdź cenę mieszkania z ogłoszenia – porównanie z cenami transakcyjnymi",
                      "Wpisz cenę, metraż i adres z ogłoszenia, a pokażemy, jak wypada na tle cen, za które faktycznie "
                      "sprzedano podobne mieszkania w okolicy. Dane z aktów notarialnych.", CHECK_FAQ)
    if request.GET:  # wynik dla konkretnych liczb – nie do indeksu
        meta_["robots"] = "noindex, follow"
    return render(request, "site/price_check.html", {
        "f": f, "res": res, "errors": errors, "conditions": conditions, "min_n": checker.MIN_N,
        "markets": [("wtorny", "Wtórny"), ("pierwotny", "Pierwotny (deweloper)")],
        "window": checker.WINDOW_MONTHS, "faq": CHECK_FAQ,
        "meta": meta_})
