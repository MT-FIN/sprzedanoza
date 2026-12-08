from django.test import TestCase, override_settings


class LaunchGuardTests(TestCase):
    """Do startu publicznego serwis ma być niewidoczny dla wyszukiwarek."""

    @override_settings(SITE_PUBLIC=False)
    def test_robots_blocks_everything_before_launch(self):
        r = self.client.get("/robots.txt")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Disallow: /\n", r.content.decode())
        self.assertEqual(r["X-Robots-Tag"], "noindex, nofollow")

    @override_settings(SITE_PUBLIC=True)
    def test_public_site_is_indexable(self):
        r = self.client.get("/robots.txt")
        self.assertNotIn("Disallow: /\n", r.content.decode())
        self.assertNotIn("X-Robots-Tag", r)

    @override_settings(SITE_PUBLIC=False)
    def test_coming_soon(self):
        r = self.client.get("/")
        self.assertContains(r, "SprzedanoZa.pl")
        self.assertEqual(r["X-Robots-Tag"], "noindex, nofollow")

    def test_healthz(self):
        r = self.client.get("/healthz")
        self.assertEqual(r.content, b"ok\n")
        self.assertIn("no-cache", r["Cache-Control"])


# --- strony publiczne -------------------------------------------------------------------------------
from datetime import date  # noqa: E402

from django.contrib.auth import get_user_model  # noqa: E402
from django.core.cache import cache  # noqa: E402
from django.contrib.gis.geos import MultiPolygon, Polygon  # noqa: E402

from geo.grammar import street_phrase  # noqa: E402
from geo.models import Area, Dataset, Street  # noqa: E402
from pages import charts  # noqa: E402
from pages.models import Page  # noqa: E402
from pages.templatetags.pl import fmt_int, fmt_pct, plural_form  # noqa: E402
from rcn.models import Feed  # noqa: E402
from stats.models import PriceStat  # noqa: E402


class FormattingTests(TestCase):
    def test_numbers(self):
        self.assertEqual(fmt_int(1057), "1057")
        self.assertEqual(fmt_int(14983), "14 983")
        self.assertEqual(fmt_int(1272203), "1 272 203")
        self.assertEqual(fmt_pct(2.44), "+2,4%")
        self.assertEqual(fmt_pct(-13.3), "−13,3%")
        self.assertEqual(fmt_pct(0.01), "0,0%")

    def test_plural(self):
        self.assertEqual([plural_form(n, "transakcja") for n in (1, 3, 5, 12, 22, 1057)],
                         ["transakcja", "transakcje", "transakcji", "transakcji", "transakcje", "transakcji"])

    def test_street_phrase(self):
        self.assertEqual(street_phrase("ul.", "Myśliwska"), "przy ul. Myśliwskiej")
        self.assertEqual(street_phrase("ul.", "Portowa"), "przy ul. Portowej")
        self.assertEqual(street_phrase("ul.", "Rydlówka"), "przy ul. Rydlówka")  # rzeczownik – bez odmiany
        self.assertEqual(street_phrase("ul.", "Aleksandra Fredry"), "przy ul. Aleksandra Fredry")
        self.assertEqual(street_phrase("os.", "Osiedle Piastów"), "na osiedlu Piastów")

    def test_tile_grid_unique_cells(self):
        items = [(i, (i % 5) * 1000 + i * 7, (i // 5) * 1000) for i in range(18)]
        grid, rows, cols = charts.tile_grid(items)
        self.assertEqual(len(grid), 18)
        self.assertEqual(len(set(grid.values())), 18)
        self.assertLessEqual(cols, 6)


def square(x, y, size=1000):
    return MultiPolygon(Polygon.from_bbox((x, y, x + size, y + size)), srid=2180)


def stat(area=None, street=None, period="R12", n=100, med=15000, until=date(2026, 9, 30), start=date(2025, 10, 1),
         market="all"):
    return PriceStat.objects.create(
        area=area, street=street, period=period, period_start=start, period_end=until, market=market, n=n,
        median_ppm=med, p25_ppm=med - 1000, p75_ppm=med + 1500, p10_ppm=med - 2500, p90_ppm=med + 3000,
        mean_ppm=med, median_price=med * 50, median_area_m2=50, rules_version=1)


@override_settings(SITE_PUBLIC=False)
class SitePagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        cls.city = Area.objects.create(kind="miasto", name="Kraków", slug="krakow", geom=square(0, 0, 4000),
                                       dataset=ds, name_locative="w Krakowie")
        cls.district = Area.objects.create(kind="dzielnica", name="Podgórze", slug="podgorze", parent=cls.city,
                                           city=cls.city, geom=square(0, 0, 2000), dataset=ds,
                                           name_locative="w Podgórzu")
        Area.objects.create(kind="dzielnica", name="Dębniki", slug="debniki", parent=cls.city, city=cls.city,
                            geom=square(2000, 0, 2000), dataset=ds)
        cls.nb = Area.objects.create(kind="osiedle", name="Zabłocie", slug="zablocie", parent=cls.district,
                                     city=cls.city, geom=square(0, 0), dataset=ds, name_locative="na Zabłociu")
        cls.street = Street.objects.create(city=cls.city, simc="1", ulic="1", name="Myśliwska", prefix="ul.",
                                           slug="mysliwska", dataset=ds, main_neighbourhood=cls.nb,
                                           main_district=cls.district)
        cls.quiet = Street.objects.create(city=cls.city, simc="1", ulic="2", name="Cicha", prefix="ul.",
                                          slug="cicha", dataset=ds, main_neighbourhood=cls.nb,
                                          main_district=cls.district)
        Feed.objects.create(teryt_powiat="1261", name="Kraków", city=cls.city, data_until=date(2026, 9, 30))
        for a, med in ((cls.city, 14983), (cls.district, 15892), (cls.nb, 19142)):
            stat(area=a, med=med)
            stat(area=a, med=med - 500, until=date(2025, 9, 30), start=date(2024, 10, 1))
        stat(street=cls.street, period="R24", n=40, med=13778, start=date(2024, 10, 1))
        for path, kind, kw in (("/krakow/", "miasto", {"area": cls.city}),
                               ("/krakow/dzielnica/podgorze/", "dzielnica", {"area": cls.district}),
                               ("/krakow/osiedle/zablocie/", "osiedle", {"area": cls.nb}),
                               ("/krakow/ulica/mysliwska/", "ulica", {"street": cls.street}),
                               ("/krakow/ulica/cicha/", "ulica", {"street": cls.quiet})):
            Page.objects.create(path=path, kind=kind, eligible=True, eligibility_n=40, **kw)
        cls.staff = get_user_model().objects.create_user("obsluga", password="x", is_staff=True)

    def setUp(self):
        cache.clear()  # indeks wyszukiwarki jest w pamięci podręcznej

    def test_hidden_before_launch(self):
        for path in ("/krakow/", "/krakow/osiedle/zablocie/", "/kalkulatory/rata-kredytu/", "/szukaj/podpowiedzi"):
            self.assertEqual(self.client.get(path).status_code, 404, path)

    def test_staff_preview(self):
        self.client.force_login(self.staff)
        r = self.client.get("/krakow/")
        self.assertContains(r, "Ceny mieszkań w Krakowie")
        self.assertContains(r, "14 983")
        self.assertContains(r, "Podgląd")
        self.assertContains(r, 'content="noindex, follow"')
        self.assertContains(r, 'class="amap"')  # mapa dzielnic w prawdziwych granicach
        self.assertContains(r, 'data-name="Podgórze"', count=3)  # mapa, kafelek, wiersz tabeli
        self.assertContains(r, "granice © OpenStreetMap")
        r = self.client.get("/krakow/osiedle/zablocie/")
        self.assertContains(r, "Ceny mieszkań na Zabłociu")
        self.assertContains(r, "vs Podgórze")
        r = self.client.get("/krakow/ulica/mysliwska/")
        self.assertContains(r, "przy ul. Myśliwskiej")
        self.assertContains(r, "Okno 24 mies.")

    def test_street_without_stat_shows_fallback(self):
        self.client.force_login(self.staff)
        r = self.client.get("/krakow/ulica/cicha/")
        self.assertContains(r, "Za mało transakcji")
        self.assertContains(r, "19 142")  # odesłanie do osiedla

    @override_settings(SITE_PUBLIC=True)
    def test_public_only_approved(self):
        self.assertEqual(self.client.get("/krakow/").status_code, 404)  # szkic
        Page.objects.filter(path="/krakow/").update(status="approved", needs_review=False)
        r = self.client.get("/krakow/")
        self.assertContains(r, 'content="index, follow"')
        self.assertNotContains(r, "Podgląd")
        self.assertIn("/krakow/", self.client.get("/sitemap.xml").content.decode())

    @override_settings(SITE_PUBLIC=True)
    def test_suggest_lists_only_visible(self):
        Page.objects.filter(path="/krakow/osiedle/zablocie/").update(status="approved", needs_review=False)
        names = [x["name"] for x in self.client.get("/szukaj/podpowiedzi?q=zab").json()["results"]]
        self.assertEqual(names, ["Zabłocie"])
        self.assertEqual(self.client.get("/szukaj/podpowiedzi?q=mys").json()["results"], [])

    @override_settings(SITE_PUBLIC=True)
    def test_calculator_price_param(self):
        r = self.client.get("/kalkulatory/rata-kredytu/?cena=749000")
        self.assertContains(r, 'value="749000"')
        r = self.client.get("/kalkulatory/rata-kredytu/?cena=abc")
        self.assertEqual(r.status_code, 200)
