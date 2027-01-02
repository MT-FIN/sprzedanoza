import json
from django.test import SimpleTestCase, TestCase, override_settings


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

    def test_head_allowed(self):
        # monitory i roboty sprawdzają strony zapytaniem HEAD – nie może być 405
        for public, urls in ((False, ("/", "/healthz")),
                             (True, ("/metodologia/", "/kalkulatory/", "/kalkulatory/rata-kredytu/",
                                      "/kalkulatory/zdolnosc-kredytowa/", "/kalkulatory/koszty-zakupu/", "/sprawdz-cene/"))):
            with self.settings(SITE_PUBLIC=public):
                for url in urls:
                    self.assertEqual(self.client.head(url).status_code, 200, url)
        self.assertEqual(self.client.post("/").status_code, 405)

    def test_ads_txt(self):
        with self.settings(ADSENSE_CLIENT=""):
            self.assertEqual(self.client.get("/ads.txt").status_code, 404)
        with self.settings(ADSENSE_CLIENT="ca-pub-123", ADS_MODE="off"):
            self.assertEqual(self.client.get("/ads.txt").content.decode(),
                             "google.com, pub-123, DIRECT, f08c47fec0942fa0\n")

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
from pages import costs
from pages import charts, factors  # noqa: E402
from pages.models import Page  # noqa: E402
from pages.templatetags.pl import fmt_int, fmt_pct, plural_form  # noqa: E402
from rcn.models import Feed  # noqa: E402
from stats.models import Composition, PriceStat  # noqa: E402


class FormattingTests(TestCase):
    def test_numbers(self):
        self.assertEqual(fmt_int(1057), "1057")
        self.assertEqual(fmt_int(14983), "14 983")
        self.assertEqual(fmt_int(1272203), "1 272 203")
        self.assertEqual(fmt_pct(2.44), "+2,4%")
        self.assertEqual(fmt_pct(-13.3), "−13,3%")
        from pages.templatetags.pl import pl_amount
        self.assertEqual(pl_amount(749_000), ("749", "tys. zł"))
        self.assertEqual(pl_amount(1_196_250), ("1,2", "mln zł"))
        self.assertEqual(fmt_pct(0.01), "0,0%")

    def test_is_stale(self):
        from datetime import timedelta
        from pages.templatetags.pl import STALE_DAYS, is_stale
        today = date.today()
        self.assertFalse(is_stale(today - timedelta(days=STALE_DAYS)))
        self.assertTrue(is_stale(today - timedelta(days=STALE_DAYS + 1)))
        self.assertFalse(is_stale(None))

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
         market="all", segment="all"):
    return PriceStat.objects.create(
        area=area, street=street, period=period, period_start=start, period_end=until, market=market, n=n,
        segment=segment,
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

    def test_street_index_and_crumbs(self):
        """Spis A–Z prowadzi do każdej widocznej ulicy; okruszki pomijają obszary bez strony (dawniej link do 404)."""
        self.client.force_login(self.staff)
        r = self.client.get("/krakow/ulice/")
        self.assertContains(r, 'href="/krakow/ulica/mysliwska/"')
        self.assertContains(r, "ulice od A do Z")
        self.assertContains(self.client.get("/krakow/osiedle/zablocie/"), 'href="/krakow/ulice/"')
        self.assertContains(self.client.get("/krakow/ulica/mysliwska/"), 'href="/krakow/osiedle/zablocie/"')
        Page.objects.filter(path="/krakow/osiedle/zablocie/").update(eligible=False)
        self.assertNotContains(self.client.get("/krakow/ulica/mysliwska/"), "/krakow/osiedle/zablocie/")

    def test_street_index_public_only_with_city(self):
        with override_settings(SITE_PUBLIC=True):
            self.assertEqual(self.client.get("/krakow/ulice/").status_code, 404)
            self.assertNotIn(b"/ulice/", self.client.get("/sitemap.xml").content)
            Page.objects.filter(path__in=["/krakow/", "/krakow/ulica/mysliwska/"]).update(status="approved", needs_review=False)
            cache.clear()
            caches["pages"].clear()  # update() omija sygnał, który czyści gotowe strony
            self.assertContains(self.client.get("/krakow/ulice/"), "index, follow")
            self.assertIn(b"/krakow/ulice/", self.client.get("/sitemap.xml").content)

    def test_polish_order(self):
        from .data import az_key
        self.assertEqual(sorted(["Żabia", "Łąkowa", "Lipowa", "Zielna", "Ćwikowa", "Cicha"], key=az_key),
                         ["Cicha", "Ćwikowa", "Lipowa", "Łąkowa", "Zielna", "Żabia"])

    def test_size_buckets(self):
        self.client.force_login(self.staff)
        r = self.client.get("/krakow/dzielnica/podgorze/")
        self.assertNotContains(r, "Ceny według metrażu")  # brak koszyków – brak sekcji
        for seg, med in (("size_lt35", 18500), ("size_50_70", 15100), ("size_70plus", 14200)):
            stat(area=self.district, med=med, n=30, segment=seg)
        r = self.client.get("/krakow/dzielnica/podgorze/")
        self.assertContains(r, "Ceny według metrażu w Podgórzu")
        self.assertContains(r, "do 35\u00a0m²")
        self.assertNotContains(r, "35–50\u00a0m²")  # koszyka bez danych nie pokazujemy
        self.assertContains(r, "o 30% więcej")  # 18 500 wobec 14 200
        # szacunek 50 m² z mediany koszyka 50–70 m²: 15 100 × 50 = 755 tys. zł
        self.assertContains(r, '<span data-est>755</span>')
        self.assertContains(r, '<span data-bucket>50–70\u00a0m²</span>')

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
        self.assertContains(r, 'class="hmap"')  # i mała w nagłówku miasta
        self.assertContains(r, 'data-short="dzielnice,dzielnic"')
        self.assertContains(r, 'data-name="Podgórze"', count=3)  # mapa, kafelek, wiersz tabeli
        self.assertContains(r, "granice © OpenStreetMap")
        self.assertContains(r, "mediana Krakowa, 14\u00a0983")  # dopełniacz, nie „mediana Kraków”
        r = self.client.get("/krakow/osiedle/zablocie/")
        self.assertContains(r, "Ceny mieszkań na Zabłociu")
        self.assertContains(r, "vs Podgórze")
        r = self.client.get("/krakow/ulica/mysliwska/")
        self.assertContains(r, "przy ul. Myśliwskiej")
        self.assertContains(r, "Okno 24 mies.")

    def test_afford(self):
        self.client.force_login(self.staff)
        r = self.client.get("/gdzie-mnie-stac/")
        self.assertContains(r, "Gdzie mnie stać na mieszkanie?")
        # 700 000 / 50 = 14 000: mediana Podgórza 15 892, Q1 14 892 – za drogo; Dębniki bez statystyki
        r = self.client.get("/gdzie-mnie-stac/?miasto=krakow&budzet=700000&metraz=50&poziom=dzielnica")
        self.assertContains(r, 'content="noindex, follow"')
        self.assertEqual([(x["name"], x["st"]) for x in r.context["res"]["rows"]], [("Podgórze", "no")])
        self.assertTrue(r.context["res"]["no_data"])
        for budget, st in ((750000, "edge"), (800000, "yes")):
            r = self.client.get(f"/gdzie-mnie-stac/?budzet={budget}&metraz=50&poziom=dzielnica")
            self.assertEqual(r.context["res"]["rows"][0]["st"], st)
        self.assertContains(r, "w 1 z 1 dzielnic Krakowa")
        # koszyk metrażu ma pierwszeństwo przed medianą obszaru, ale tylko w swoim zakresie
        stat(area=self.district, med=18500, n=30, segment="size_lt35")
        self.assertEqual(self.client.get("/gdzie-mnie-stac/?metraz=30&poziom=dzielnica").context["res"]["rows"][0]["ppm"], 18500)
        self.assertEqual(self.client.get("/gdzie-mnie-stac/?metraz=35&poziom=dzielnica").context["res"]["rows"][0]["ppm"], 15892)
        # osiedla, śmieci w parametrach, rynek bez statystyk
        r = self.client.get("/gdzie-mnie-stac/?poziom=osiedle&budzet=99999999999&metraz=abc&miasto=xx")
        self.assertEqual([x["name"] for x in r.context["res"]["rows"]], ["Zabłocie"])
        self.assertEqual((r.context["budget"], r.context["m2"]), (5_000_000, 50))
        self.assertContains(self.client.get("/gdzie-mnie-stac/?rynek=pierwotny"), "za mało transakcji")

    def test_afford_hidden_before_launch(self):
        self.assertEqual(self.client.get("/gdzie-mnie-stac/").status_code, 404)

    def test_plan(self):
        self.assertEqual(self.client.get("/plan-zakupu/").status_code, 404)  # przed startem
        self.client.force_login(self.staff)
        r = self.client.get("/plan-zakupu/")
        self.assertContains(r, "Ile możesz wydać?")
        self.assertContains(r, "liczymy 0,3 pkt proc. drożej")
        city = json.loads(r.context["data_json"].replace("<\\/", "</"))[0]
        self.assertEqual((city["slug"], city["until"]), ("krakow", "30.09.2026"))
        rows = {a["t"]: a for a in city["areas"]}
        self.assertEqual(rows["Podgórze"]["a"], [15892, 14892])
        self.assertEqual(rows["Podgórze"]["p"], 0)  # brak statystyki rynku pierwotnego
        self.assertNotIn("Dębniki", rows)  # za mało transakcji
        self.assertEqual(rows["Zabłocie"]["d"], 0)
        self.assertEqual(json.loads(r.context["conf_json"])["city"], "krakow")

    def test_formalities(self):
        from unittest.mock import patch

        from config.middleware import page_cache
        from pages import formalities
        keys = [i[0] for s in formalities.STAGES for i in s["items"]]
        self.assertEqual(len(keys), len(set(keys)))  # klucze są w zapisach użytkowników
        with override_settings(SITE_PUBLIC=True), patch.object(formalities, "PUBLISHED", None):
            self.assertEqual(self.client.get(formalities.PATH).status_code, 404)  # wycofana = tylko podgląd
            self.assertNotContains(self.client.get("/sitemap.xml"), formalities.PATH)
            Page.objects.filter(path="/krakow/").update(status="approved", eligible=True)
            self.assertNotContains(self.client.get("/plan-zakupu/"), formalities.PATH)  # szkic bez linków
            page_cache().clear()  # mapa strony z poprzedniego zapytania
            with patch.object(formalities, "PUBLISHED", date(2027, 2, 1)):
                self.assertContains(self.client.get(formalities.PATH), 'content="index, follow"')
                self.assertContains(self.client.get("/sitemap.xml"), formalities.PATH)
        self.client.force_login(self.staff)
        with patch.object(formalities, "PUBLISHED", None):
            self.assertContains(self.client.get(formalities.PATH), "nie jest jeszcze zatwierdzona")
        r = self.client.get(formalities.PATH)
        self.assertNotContains(r, "nie jest jeszcze zatwierdzona")
        self.assertContains(r, 'data-k="kw-wzmianka"')
        self.assertContains(self.client.get("/plan-zakupu/"), formalities.PATH)

    def test_compare(self):
        self.client.force_login(self.staff)
        base = "/porownaj/?o=krakow/dzielnica/podgorze&o=krakow"
        r = self.client.get(base)
        self.assertContains(r, 'content="noindex, follow"')
        res = r.context["res"]
        self.assertEqual([i["name"] for i in res["items"]], ["Podgórze", "Kraków"])
        self.assertContains(r, "Podgórze: o 6% drożej niż Kraków")  # 15 892 wobec 14 983
        self.assertEqual(res["period"], "Q")
        # osiedle nie ma kwartałów – wykres roczny; powtórzenia i nieznane miejsca pomijamy
        r = self.client.get(base + "&o=krakow/osiedle/zablocie&o=krakow&o=krakow/dzielnica/nie-ma&o=../x")
        self.assertEqual((len(r.context["res"]["items"]), r.context["res"]["period"]), (3, "Y"))
        self.assertContains(r, "Pominęliśmy miejsce")
        # wpis bez podpowiedzi przekierowuje na adres z wybraną okolicą
        r = self.client.get("/porownaj/?o=krakow&dodaj=zabł")
        self.assertRedirects(r, "/porownaj/?o=krakow&o=krakow/osiedle/zablocie")
        self.assertContains(self.client.get("/porownaj/?o=krakow&dodaj=<b>xx"), "Nie znaleźliśmy „&lt;b&gt;xx”")
        self.assertContains(self.client.get("/porownaj/"), "Przykład – wpisz swoje okolice")
        self.assertNotContains(self.client.get("/szukaj/podpowiedzi?typ=obszar&q=mysl"), "ulica")
        self.assertContains(self.client.get("/krakow/osiedle/zablocie/"), 'href="/porownaj/?o=krakow/osiedle/zablocie"')

    @override_settings(SITE_PUBLIC=True)
    def test_compare_only_public_places(self):
        self.assertEqual(self.client.get("/porownaj/").status_code, 404)
        Page.objects.filter(path="/krakow/").update(status="approved")
        r = self.client.get("/porownaj/?o=krakow&o=krakow/dzielnica/podgorze")
        self.assertEqual([i["name"] for i in r.context["res"]["items"]], ["Kraków"])
        self.assertNotContains(r, "Podgórze")
        self.assertContains(self.client.get("/porownaj/"), 'content="index, follow"')

    @override_settings(SITE_PUBLIC=True)
    def test_afford_public_links_only_approved(self):
        self.assertEqual(self.client.get("/gdzie-mnie-stac/?metraz=40").status_code, 404)  # żadne miasto nie jest zatwierdzone
        Page.objects.filter(path="/krakow/").update(status="approved")
        r = self.client.get("/gdzie-mnie-stac/?poziom=dzielnica")
        self.assertContains(r, "Podgórze")
        self.assertNotContains(r, 'href="/krakow/dzielnica/podgorze/"')

    def test_price_factors_block(self):
        until, start = date(2026, 9, 30), date(2025, 10, 1)
        for kw, n_p in (({"area": self.district}, 30), ({"area": self.nb}, 80)):
            Composition.objects.create(period="R12", period_start=start, period_end=until, n=100, n_primary=n_p,
                                       n_secondary=100 - n_p, n_small=5, n_large=15, n_top_address=10,
                                       median_area_m2=48, rules_version=1, **kw)
        stat(area=self.nb, market="pierwotny", med=21000, n=80)
        stat(area=self.nb, market="wtorny", med=16000, n=20)
        self.client.force_login(self.staff)
        r = self.client.get("/krakow/osiedle/zablocie/")
        self.assertContains(r, "Co wpływa na cenę na Zabłociu")
        self.assertContains(r, "Rynek pierwotny to 80% transakcji, wobec 30% w Podgórzu")
        self.assertContains(r, "podnosi medianę")
        r = self.client.get("/krakow/ulica/mysliwska/")  # brak składu dla ulicy – bez bloku
        self.assertNotContains(r, "Co wpływa na cenę")

    def test_retired_page_redirects_and_stays_retired(self):
        from io import StringIO
        from django.core.management import call_command
        call_command("retire_page", "/krakow/osiedle/zablocie/", to="/krakow/dzielnica/podgorze/", stdout=StringIO())
        self.client.force_login(self.staff)
        r = self.client.get("/krakow/osiedle/zablocie/")
        self.assertEqual(r.status_code, 301)
        self.assertEqual(r["Location"], "/krakow/dzielnica/podgorze/")
        self.assertNotContains(self.client.get("/krakow/dzielnica/podgorze/"), 'href="/krakow/osiedle/zablocie/"')
        call_command("refresh_pages", city="krakow", stdout=StringIO())  # nie zakłada strony ponownie
        self.assertEqual(Page.objects.filter(area=self.nb).exclude(status="retired").count(), 0)

    def test_slug_change_moves_page_with_301(self):
        from io import StringIO
        from django.core.management import call_command
        page = Page.objects.get(area=self.district)
        page.status = Page.Status.APPROVED
        page.save()
        Area.objects.filter(pk=self.district.pk).update(slug="podgorze-nowe")
        call_command("refresh_pages", city="krakow", stdout=StringIO())
        page.refresh_from_db()
        self.assertEqual((page.path, page.status), ("/krakow/dzielnica/podgorze-nowe/", "approved"))
        old = Page.objects.get(path="/krakow/dzielnica/podgorze/")
        self.assertEqual((old.status, old.redirect_to_id), ("retired", page.id))
        self.client.force_login(self.staff)
        r = self.client.get("/krakow/dzielnica/podgorze/")
        self.assertEqual((r.status_code, r["Location"]), (301, "/krakow/dzielnica/podgorze-nowe/"))

    def test_capacity_districts(self):
        self.client.force_login(self.staff)
        r = self.client.get("/kalkulatory/zdolnosc-kredytowa/")
        self.assertContains(r, "Ile m² kupisz w Krakowie – dzielnica po dzielnicy")
        self.assertContains(r, 'href="/krakow/dzielnica/podgorze/">Podgórze</a>')
        self.assertContains(r, '<span data-out-m2>73</span> m²')  # 1 164 051 zł / 15 892 zł/m²
        self.assertNotContains(r, "Dębniki")  # bez statystyki – poza tabelą

    def test_street_without_stat_shows_fallback(self):
        self.client.force_login(self.staff)
        r = self.client.get("/krakow/ulica/cicha/")
        self.assertContains(r, "Za mało transakcji")
        self.assertContains(r, "19 142")  # odesłanie do osiedla

    def test_concentration_note(self):
        self.client.force_login(self.staff)
        r = self.client.get("/krakow/ulica/mysliwska/")
        self.assertNotContains(r, "spod jednego adresu")
        Composition.objects.create(street=self.street, period="R24", period_start=date(2024, 10, 1),
                                   period_end=date(2026, 9, 30), n=40, n_primary=30, n_secondary=10, n_small=2,
                                   n_large=0, n_top_address=31, median_area_m2=50, rules_version=1)
        r = self.client.get("/krakow/ulica/mysliwska/")
        self.assertContains(r, "78% transakcji to lokale spod jednego adresu")
        self.assertContains(r, "najpewniej jedna inwestycja deweloperska (75% transakcji z rynku pierwotnego)")

    def test_uniform_price_note(self):
        self.client.force_login(self.staff)
        self.assertNotContains(self.client.get("/krakow/ulica/mysliwska/"), "Ceny są prawie jednakowe")
        PriceStat.objects.filter(street=self.street).update(p10_ppm=6030, p25_ppm=6060, median_ppm=6100,
                                                            p75_ppm=6140, p90_ppm=6190)
        r = self.client.get("/krakow/ulica/mysliwska/")
        self.assertContains(r, "80% transakcji mieści się w przedziale 6030–6190 zł/m²")
        self.assertContains(r, "różnica ok. 3%")

    @override_settings(SITE_PUBLIC=True)
    def test_public_only_approved(self):
        self.assertEqual(self.client.get("/krakow/").status_code, 404)  # szkic
        Page.objects.filter(path="/krakow/").update(status="approved", needs_review=False)
        r = self.client.get("/krakow/")
        self.assertContains(r, 'content="index, follow"')
        self.assertNotContains(r, "Podgląd")
        self.assertIn("/krakow/", self.client.get("/sitemap.xml").content.decode())

    @override_settings(SITE_PUBLIC=True)
    def test_approved_page_below_threshold_hidden(self):
        Page.objects.filter(path="/krakow/osiedle/zablocie/").update(status="approved", needs_review=False)
        self.assertEqual(self.client.get("/krakow/osiedle/zablocie/").status_code, 200)
        Page.objects.filter(path="/krakow/osiedle/zablocie/").update(eligible=False)
        from config.middleware import clear_page_cache
        clear_page_cache()
        self.assertEqual(self.client.get("/krakow/osiedle/zablocie/").status_code, 404)

    @override_settings(SITE_PUBLIC=True)
    def test_suggest_lists_only_visible(self):
        Page.objects.filter(path="/krakow/osiedle/zablocie/").update(status="approved", needs_review=False)
        names = [x["name"] for x in self.client.get("/szukaj/podpowiedzi?q=zab").json()["results"]]
        self.assertEqual(names, ["Zabłocie"])
        self.assertEqual(self.client.get("/szukaj/podpowiedzi?q=mys").json()["results"], [])

    def test_search_index_queries_do_not_grow_with_places(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        from pages import data
        stat(street=self.quiet, period="R24", n=40, med=13000, start=date(2024, 10, 1))
        with CaptureQueriesContext(connection) as two:
            self.assertEqual(sum(e["type"] == "ulica" for e in data.search_index(True)), 2)
        Page.objects.filter(kind__in=["ulica", "osiedle"]).delete()
        with CaptureQueriesContext(connection) as none:
            self.assertEqual(sum(e["type"] == "ulica" for e in data.search_index(True)), 0)
        self.assertEqual(len(two), len(none))

    def test_street_map_uses_building_addresses(self):
        from django.contrib.gis.geos import Point

        from geo.models import AddressPoint
        from pages import streetmap
        self.assertIsNone(streetmap.street_map(self.street))  # bez adresów nie ma mapki
        self.client.force_login(self.staff)
        self.assertNotContains(self.client.get("/krakow/ulica/mysliwska/"), "st-map")
        ds = Dataset.objects.get(code="t")
        for i in range(12):
            AddressPoint.objects.create(prg_id=f"m{i}", street=self.street, simc="1", number=str(i), dataset=ds,
                                        geom=Point(200 + 50 * i, 500 + 20 * (i % 2), srid=2180))
        m = streetmap.street_map(self.street)
        self.assertEqual(m["line"].count("M"), 1)  # jeden ciągły pas, bez osobnych punktów
        self.assertIn("Zabłocie", [x["name"] for x in m["labels"]])
        self.assertIsNotNone(m["home"])
        self.assertContains(self.client.get("/krakow/ulica/mysliwska/"), "nie miejsca transakcji")
        AddressPoint.objects.create(prg_id="far", street=self.street, simc="1", number="99", dataset=ds,
                                    geom=Point(3000, 3000, srid=2180))
        self.assertEqual(streetmap.street_map(self.street)["line"].count("M"), 2)  # odległej części nie łączymy

    @override_settings(SITE_PUBLIC=True)
    def test_share_images(self):
        from pages import data, og
        site = data.Site(self.city, True)
        area = og.for_page(Page.objects.get(path="/krakow/osiedle/zablocie/"), site)
        self.assertEqual(area["title"], "Ceny mieszkań na Zabłociu")
        self.assertEqual([r["name"] for r in area["bars"]["rows"]], ["Zabłocie", "Podgórze", "Kraków"])
        street = og.for_page(Page.objects.get(path="/krakow/ulica/mysliwska/"), site)
        self.assertIn("24 miesięcy", street["note"])
        self.assertIsNone(og.for_page(Page.objects.get(path="/krakow/ulica/cicha/"), site))  # za mało transakcji
        self.assertEqual(self.client.get("/obraz/krakow.png").status_code, 404)  # szkic
        Page.objects.filter(path="/krakow/").update(status="approved", needs_review=False)
        page = self.client.get("/krakow/")
        self.assertContains(page, 'og:image" content="https://sprzedanoza.pl/obraz/krakow.png?v=260930-14983-')
        self.assertContains(page, "side-now")
        self.assertContains(self.client.get("/metodologia/"), "/obraz/start.png?v=")
        for url in ("/obraz/krakow.png", "/obraz/start.png"):
            r = self.client.get(url)
            self.assertEqual((r.status_code, r["Content-Type"]), (200, "image/png"))
            self.assertEqual(r.content[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual((int.from_bytes(r.content[16:20]), int.from_bytes(r.content[20:24])), (1200, 630))

    @override_settings(SITE_PUBLIC=True)
    def test_nearby_place(self):
        from django.contrib.gis.geos import Point
        for a, size in ((self.city, 4000), (self.district, 2000), (self.nb, 1000)):  # fikstura leży poza Polską
            Area.objects.filter(pk=a.pk).update(geom=square(567000, 243000, size))
        Page.objects.filter(path__in=["/krakow/", "/krakow/dzielnica/podgorze/"]).update(
            status="approved", needs_review=False)

        def ask(x, y, acc=20):
            p = Point(x, y, srid=2180)
            p.transform(4326)
            r = self.client.post("/szukaj/w-poblizu", {"lat": p.y, "lon": p.x, "acc": acc}, "application/json")
            self.assertEqual(r["Cache-Control"], "private, no-store")
            return r.json()
        self.assertEqual(ask(567500, 243500)["result"]["url"], "/krakow/dzielnica/podgorze/")  # osiedle to szkic
        Page.objects.filter(path="/krakow/osiedle/zablocie/").update(status="approved", needs_review=False)
        cache.clear()
        hit = ask(567500, 243500)["result"]
        self.assertEqual(hit["name"], "Zabłocie")
        self.assertNotIn("_k", hit)
        self.assertEqual(ask(567500, 243500, acc=5000)["result"]["url"], "/krakow/")  # słaba dokładność
        self.assertEqual(ask(570500, 246500)["result"]["url"], "/krakow/")
        self.assertEqual(ask(581000, 245000), {"result": None, "nearest": {
            "name": "Kraków", "url": "/krakow/", "km": 10}})
        out = self.client.post("/szukaj/w-poblizu", {"lat": 51.5, "lon": -0.1}, "application/json").json()
        self.assertEqual(out, {"result": None, "nearest": None})
        for bad in ("", "[]", "{", '{"lat": "x", "lon": 1}', '{"lat": NaN, "lon": 19}'):
            self.assertEqual(self.client.post("/szukaj/w-poblizu", bad, "application/json").status_code, 400, bad)
        self.assertEqual(self.client.get("/szukaj/w-poblizu").status_code, 405)

    @override_settings(SITE_PUBLIC=True)
    def test_empty_search_suggests_visible_cities(self):
        Page.objects.filter(path="/krakow/").update(status="draft")
        self.assertEqual(self.client.get("/szukaj/podpowiedzi?q=").json(), {"results": [], "suggested": []})
        from django.core.cache import cache
        cache.clear()
        Page.objects.filter(path="/krakow/").update(status="approved", needs_review=False)
        got = self.client.get("/szukaj/podpowiedzi?typ=obszar&q=").json()["suggested"]
        self.assertEqual([(x["name"], x["url"], x["type"]) for x in got], [("Kraków", "/krakow/", "miasto")])
        self.assertGreater(got[0]["n"], 0)
        self.assertContains(self.client.get("/krakow/"), 'data-seen="/krakow/" data-name="Kraków" data-type="miasto"')
        self.assertNotContains(self.client.get("/szukaj/"), "data-seen=")

    @override_settings(SITE_PUBLIC=True)
    def test_calculator_price_param(self):
        r = self.client.get("/kalkulatory/rata-kredytu/?cena=749000")
        self.assertContains(r, 'value="749000"')
        r = self.client.get("/kalkulatory/rata-kredytu/?cena=abc")
        self.assertEqual(r.status_code, 200)

    @override_settings(SITE_PUBLIC=True)
    def test_mortgage_result_without_js(self):
        r = self.client.get("/kalkulatory/rata-kredytu/?cena=750000")
        # 600 000 zł kredytu, 25 lat, 6% → rata 3866 zł, RRSO 6,17%
        self.assertRegex(r.content.decode(), r'data-out="inst">3\D?866<')
        self.assertContains(r, 'data-out="rrso">6,17%')
        self.assertContains(r, "25. rok</th>")  # harmonogram roczny bez JavaScriptu
        self.assertContains(r, "Raty równe czy malejące?")
        self.assertContains(r, '"@type": "FAQPage"')


    @override_settings(SITE_PUBLIC=True, CACHES={
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
        "pages": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "pages-test"}})
    def test_public_page_cache(self):
        from config.middleware import clear_page_cache
        clear_page_cache()
        Page.objects.filter(path="/krakow/").update(status="approved", needs_review=False)
        self.assertEqual(self.client.get("/krakow/")["X-Page-Cache"], "miss")
        r = self.client.get("/krakow/")
        self.assertEqual(r["X-Page-Cache"], "hit")
        self.assertContains(r, "Kraków")
        self.assertNotIn("X-Page-Cache", self.client.get("/kalkulatory/rata-kredytu/?cena=749000"))  # parametry
        self.assertNotIn("X-Page-Cache", self.client.get("/szukaj/?q=zab"))
        self.assertEqual(self.client.get("/nie-ma/ulica/takiej/").status_code, 404)
        self.assertNotIn("X-Page-Cache", self.client.get("/nie-ma/ulica/takiej/"))  # 404 nie trafia do pamięci
        page = Page.objects.get(path="/krakow/")
        page.save()  # zapis w panelu czyści pamięć
        self.assertEqual(self.client.get("/krakow/")["X-Page-Cache"], "miss")
        self.client.force_login(self.staff)  # zalogowani (podgląd szkiców) zawsze bez pamięci
        self.assertNotIn("X-Page-Cache", self.client.get("/krakow/"))

    def test_page_cache_off_before_launch(self):
        self.assertNotIn("X-Page-Cache", self.client.get("/kalkulatory/"))

    def test_not_found_pages(self):
        r = self.client.get("/nie-ma-takiej/ulica/strony/")  # przed startem: minimalna strona
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "w przygotowaniu", status_code=404)
        with override_settings(SITE_PUBLIC=True):
            r = self.client.get("/nie-ma-takiej/ulica/strony/")
            self.assertContains(r, "Nie ma takiej strony", status_code=404)
            self.assertContains(r, 'content="noindex, follow"', status_code=404)
            self.assertNotContains(r, 'href="/krakow/"', status_code=404)  # szkic miasta – bez linku
            Page.objects.filter(path="/krakow/").update(status="approved", needs_review=False)
            self.assertContains(self.client.get("/x/ulica/y/"), 'href="/krakow/"', status_code=404)


class CostsTests(TestCase):
    """Wartości policzone ręcznie z § 3 i § 6 rozporządzenia o taksie (stan po 5.11.2026)."""

    def test_loan_plan(self):
        equal = costs.loan_plan(600_000, 25, 6.0)
        self.assertEqual(len(equal), 300)
        self.assertAlmostEqual(equal[0]["pay"], costs.annuity(600_000, 6.0, 25), places=6)
        self.assertAlmostEqual(equal[-1]["pay"], equal[0]["pay"], places=4)
        self.assertAlmostEqual(sum(r["cap"] for r in equal), 600_000, places=2)
        falling = costs.loan_plan(600_000, 25, 6.0, kind="malejace")
        self.assertAlmostEqual(falling[0]["pay"], 5000)  # 2000 kapitału + 3000 odsetek
        self.assertAlmostEqual(sum(r["int"] for r in falling), 600_000 * 0.005 * 301 / 2, places=2)

    def test_loan_overpayments(self):
        def interest(rows):
            return sum(r["int"] for r in rows)
        base = costs.loan_plan(600_000, 25, 6.0)
        for kind in ("rowne", "malejace"):
            base = costs.loan_plan(600_000, 25, 6.0, kind=kind)
            shorter = costs.loan_plan(600_000, 25, 6.0, kind=kind, over=500)
            lower = costs.loan_plan(600_000, 25, 6.0, kind=kind, over=500, keep="rata")
            self.assertLess(len(shorter), 300)
            self.assertLess(interest(shorter), interest(lower))  # skrócenie okresu oszczędza więcej
            self.assertLess(interest(lower), interest(base))
            for rows in (shorter, lower):
                self.assertAlmostEqual(sum(r["cap"] + r["over"] for r in rows), 600_000, places=2)
        once = costs.loan_plan(600_000, 25, 6.0, once=100_000, once_year=3)
        self.assertEqual([r["m"] for r in once if r["over"]], [36])
        self.assertAlmostEqual(once[40]["pay"], once[0]["pay"], places=6)  # rata z umowy bez zmian

    def test_loan_rate_change(self):
        rows = costs.loan_plan(600_000, 25, 6.0, fix=5, rate2=8.0)
        self.assertAlmostEqual(rows[59]["pay"], rows[0]["pay"], places=6)
        self.assertAlmostEqual(rows[60]["pay"], costs.annuity(rows[59]["bal"], 8.0, 20), places=4)
        self.assertAlmostEqual(rows[-1]["bal"], 0)

    def test_rrso(self):
        rows = costs.loan_plan(600_000, 25, 6.0)
        self.assertAlmostEqual(costs.rrso(rows, 600_000), ((1 + 0.005) ** 12 - 1) * 100, places=4)
        self.assertGreater(costs.rrso(rows, 600_000, 2, 100), 6.5)

    def test_taksa(self):
        from pages.costs import taksa
        self.assertEqual(taksa(3000), 100)
        self.assertAlmostEqual(taksa(5000), 160)
        self.assertAlmostEqual(taksa(600_000), 3170)
        self.assertAlmostEqual(taksa(2_500_000), 8020)
        self.assertAlmostEqual(taksa(6_000_000), 15770)   # próg dodany w 2026
        self.assertEqual(taksa(20_000_000), 25000)       # pułap

    def test_secondary_market(self):
        from pages.costs import purchase_costs
        self.assertEqual(purchase_costs(600_000)["total"], 14873)  # 12000 + 1950 + 369 + 354 + 200
        self.assertEqual(purchase_costs(600_000, first_home=True)["total"], 2873)
        self.assertEqual(purchase_costs(600_000, mortgage=True)["total"], 15092)
        self.assertEqual(purchase_costs(600_000, agent_pct=2)["total"], 14873 + 14760)

    def test_primary_market(self):
        from pages.costs import purchase_costs
        r = purchase_costs(600_000, "pierwotny")
        self.assertEqual(r["total"], 975 + 362 + 75 + 1950 + 369 + 354 + 300)
        self.assertNotIn("PCC 2% od ceny", str(r))

    def test_start_plan(self):
        from pages.costs import purchase_costs, start_plan
        for market in ("wtorny", "pierwotny"):
            for mortgage in (True, False):
                for first in (True, False):
                    p = start_plan(613_457, market, first, mortgage, down=10, agent_pct=1.5, notary_off=30,
                                   bank_pct=2, reno=25_000)
                    self.assertEqual(sum(s["sum"] for s in p["stages"]), p["cash"])  # kroki = cała gotówka
                    self.assertEqual(sum(g["sum"] for g in p["groups"]), p["fees"])
                    self.assertEqual(p["cash"] + p["loan"], 613_457 + p["fees"] + 25_000)
        p = start_plan(600_000, agent_pct=2, bank_pct=2)
        self.assertEqual((p["own"], p["bank"], p["buy"]), (120_000, 9_600 + 800, 29_852))
        self.assertEqual(p["stages"][0]["sum"], 60_000 + 14_760)
        # zniżka obejmuje taksę (1950 zł z VAT), a nie wypisy i wniosek
        self.assertEqual(purchase_costs(600_000, notary_off=100)["total"], 14_873 - 1950)
        # zwolnienie z PCC działa tylko na rynku wtórnym
        self.assertEqual(start_plan(600_000, "pierwotny", True)["fees"], start_plan(600_000, "pierwotny")["fees"])

    def test_rent(self):
        from pages.costs import rent_metrics, rent_tax
        self.assertEqual(rent_tax(120_000), 11_000)
        m = rent_metrics(600_000, 14873, 30000, 3000, 600, 1, 1500)
        self.assertEqual((m["income"], round(m["tax"]), m["costs"]), (33000, 2805, 2100))
        self.assertAlmostEqual(m["gross"], 6.0)
        self.assertAlmostEqual(m["net"], 28095 / 644873 * 100)
        k = rent_metrics(600_000, 14873, 30000, 3000, 600, 1, 1500, mortgage=True, down=20, rate=7, years=25)
        self.assertAlmostEqual(k["inst"], 3392.5, delta=1)
        self.assertLess(k["cashflow"], 0)

    def test_rent_plan(self):
        from pages.costs import debt_after, rent_needed, rent_plan
        p = dict(price=600_000, buy=14_873, reno=30_000, rent=3000, admin=600, vacancy=1, other=1500, horizon=10)
        # bez wzrostów i bez oprocentowania: zysk = 10 × dochód netto − koszty zakupu i remont
        flat = rent_plan(**p, grow_rent=0, grow_price=0, alt=0)
        self.assertAlmostEqual(flat["flat_gain"], 10 * 28_095 - 44_873)
        self.assertAlmostEqual(flat["bonds_gain"], 0)
        # obligacje: procent składany po 19% podatku
        r = rent_plan(**p)
        self.assertAlmostEqual(r["bonds_gain"], 644_873 * (1.03726 ** 10 - 1), places=2)
        self.assertAlmostEqual(r["alt_net"], 3.726)
        # z kredytem: dopłaty do raty trafiają także na obligacje, a IRR równy stopie obligacji oznacza remis
        k = {**p, "mortgage": True}
        m = rent_plan(**k)
        self.assertLess(m["rows"][0]["cash"], 0)
        self.assertAlmostEqual(m["own"], 120_000 + 44_873)
        need = rent_needed(k, "bonds")
        even = rent_plan(**{**k, "rent": need})
        self.assertAlmostEqual(even["flat_gain"], even["bonds_gain"], delta=1)
        self.assertAlmostEqual(even["irr"], even["alt_net"], places=3)
        self.assertAlmostEqual(rent_plan(**{**k, "rent": rent_needed(k, "zero")})["rows"][0]["cash"], 0, delta=0.01)
        self.assertEqual(debt_after(480_000, 6, 25, 300), 0)
        self.assertAlmostEqual(debt_after(480_000, 6, 25, 0), 480_000)
        self.assertEqual(rent_plan(**{**k, "years": 5})["rows"][5]["pay"], 0)  # po spłacie kredytu bez rat

    @override_settings(SITE_PUBLIC=True)
    def test_pages(self):
        r = self.client.get("/kalkulatory/koszty-zakupu/?cena=600000")
        self.assertContains(r, "30 652")  # 14 873 + prowizja 14 760 + hipoteka 219 + bank 800
        self.assertContains(r, "180 652")  # + wkład 120 000 + remont 30 000
        self.assertContains(r, "js/costs.js")
        self.assertContains(r, '"FAQPage"')
        r = self.client.get("/kalkulatory/koszty-zakupu/?cena=600000&rynek=pierwotny")
        self.assertContains(r, "Założenie księgi wieczystej")
        r = self.client.get("/kalkulatory/oplacalnosc-najmu/?cena=600000")
        self.assertContains(r, "Rentowność netto")
        self.assertContains(r, "data-rent-plan")
        self.assertContains(r, "js/rent.js")
        self.assertEqual(self.client.get("/sitemap.xml").content.count(b"/kalkulatory/"), 5)
        r = self.client.get("/kalkulatory/")  # strona zbiorcza zamiast przekierowania
        self.assertEqual(r.status_code, 200)
        for url in ("/kalkulatory/rata-kredytu/", "/kalkulatory/zdolnosc-kredytowa/", "/kalkulatory/koszty-zakupu/",
                    "/kalkulatory/oplacalnosc-najmu/"):
            self.assertContains(r, f'href="{url}"')
        # przykłady na kartach liczone tymi samymi funkcjami co kalkulatory (cena domyślna 750 tys. bez danych)
        self.assertContains(r, "<b>3866 zł/mies.</b>")
        self.assertContains(r, "<b>931 000 zł</b>")
        self.assertContains(r, "Policz koszty")
        r = self.client.get("/kalkulatory/zdolnosc-kredytowa/?dochod=abc")  # zły parametr – wartość domyślna
        self.assertContains(r, "Kalkulator zdolności kredytowej")
        self.assertContains(r, "931\u00a0000")  # wynik jest w HTML także bez JavaScriptu
        self.assertContains(r, '"FAQPage"')
        self.assertContains(r, 'aria-current="page">Zdolność kredytowa')

    def test_capacity(self):
        c = costs.credit_capacity(12000)
        self.assertEqual(c["by"], "share")
        self.assertAlmostEqual(c["inst"], 6000)
        self.assertAlmostEqual(c["budget"], c["loan"] / 0.8)
        c = costs.credit_capacity(8000, adults=2, kids=2)  # decydują koszty utrzymania przy 8,5%
        self.assertEqual(c["by"], "living")
        self.assertAlmostEqual(costs.annuity(c["loan"], 8.5, 25), 8000 - 6523)
        self.assertEqual(costs.credit_capacity(5000, debts=3000)["loan"], 0)
        # limity liczą się jak rata 5%, a okres ponad 25 lat nie zwiększa kwoty
        self.assertAlmostEqual(costs.credit_capacity(12000, limits=10000)["loan"],
                               costs.credit_capacity(12000, debts=500)["loan"])
        self.assertAlmostEqual(costs.credit_capacity(12000, years=35)["loan"], costs.credit_capacity(12000)["loan"])

    def test_capacity_close_to_banks(self):
        # min, mediana i maks. w 11 bankach, XII 2026, stała stopa (doradcawrocław.pl) – opis na stronie: o 5–8% ponad medianę
        for income, adults, kids, low, median, high in (
                (7147, 1, 0, 443_826, 528_907, 583_288), (10556, 2, 0, 587_484, 773_574, 876_083),
                (13964, 2, 1, 939_000, 1_006_553, 1_193_702), (13964, 2, 2, 786_000, 869_826, 1_049_617)):
            loan = costs.credit_capacity(income, adults, kids)["loan"]
            self.assertTrue(low < loan < high, (income, kids, loan))
            self.assertTrue(1.045 <= loan / median <= 1.085, (income, kids, loan / median))

    def test_income_needed(self):
        for _, adults, kids in (("", 1, 0), ("", 2, 0), ("", 2, 2)):
            need = costs.income_needed(500_000, adults, kids)
            self.assertGreaterEqual(costs.credit_capacity(need, adults, kids)["loan"], 500_000)
            self.assertLess(costs.credit_capacity(need - 100, adults, kids)["loan"], 500_000)

    def test_hidden_before_launch(self):
        for p in ("/kalkulatory/", "/kalkulatory/zdolnosc-kredytowa/", "/kalkulatory/koszty-zakupu/",
                  "/kalkulatory/oplacalnosc-najmu/"):
            self.assertEqual(self.client.get(p).status_code, 404, p)


OPERATOR = {"OPERATOR_NAME": "Jan Testowy", "OPERATOR_ADDRESS": "ul. Próbna 1, 00-001 Warszawa",
            "OPERATOR_ID": "NIP 0000000000", "CONTACT_EMAIL": "kontakt@example.com"}


class InfoPagesTests(TestCase):
    @override_settings(SITE_PUBLIC=True, OPERATOR_NAME="", CONTACT_EMAIL="")
    def test_hidden_without_operator(self):
        for p in ("/polityka-prywatnosci/", "/kontakt/"):
            self.assertEqual(self.client.get(p).status_code, 404)
        self.assertNotContains(self.client.get("/metodologia/"), "/polityka-prywatnosci/")
        self.assertNotIn(b"/kontakt/", self.client.get("/sitemap.xml").content)

    @override_settings(SITE_PUBLIC=True, ADS_MODE="placeholder", **OPERATOR)
    def test_public_with_operator(self):
        r = self.client.get("/polityka-prywatnosci/")
        self.assertContains(r, "Jan Testowy, ul. Próbna 1, 00-001 Warszawa, NIP 0000000000")
        self.assertContains(r, "mailto:kontakt@example.com")
        self.assertContains(r, "przez 14 dni")
        self.assertNotContains(r, "Google Ireland")  # bez AdSense bez sekcji o reklamach
        self.assertNotContains(r, "Podgląd: brak danych")
        r = self.client.get("/kontakt/")
        self.assertContains(r, "kontakt@example.com")
        self.assertContains(self.client.get("/metodologia/"), 'href="/polityka-prywatnosci/"')
        self.assertIn(b"/kontakt/", self.client.get("/sitemap.xml").content)

    @override_settings(SITE_PUBLIC=True, ADS_MODE="adsense", **OPERATOR)
    def test_ads_section(self):
        self.assertContains(self.client.get("/polityka-prywatnosci/"), "Google Ireland")


class PriceFactorsTests(TestCase):
    """Reguły bloku „Co wpływa na cenę” – zdania muszą wynikać z liczb i mieć właściwy kierunek."""

    def comp(self, n=100, primary=50, small=5, large=15, top=5, m2=48):
        return Composition(period="R12", period_start=date(2025, 10, 1), period_end=date(2026, 9, 30), n=n,
                           n_primary=primary, n_secondary=n - primary, n_small=small, n_large=large,
                           n_top_address=top, median_area_m2=m2, rules_version=1)

    def mk(self, p=None, w=None):
        from pages.data import Stat
        return {k: Stat(v, v - 1000, v + 1000, 50) for k, v in (("pierwotny", p), ("wtorny", w)) if v}

    SEG = {"m2_lt30": {"median": 17078, "diff": 14.0, "n": 862}, "rooms_4plus": {"median": 13454, "diff": -10.2, "n": 2626}}

    def build(self, here, ref=None, **kw):
        args = dict(ref_label="Podgórze" if ref else None, ref_loc="w Podgórzu" if ref else None,
                    city_loc="w Krakowie", segments=self.SEG, markets_here={}, markets_ref={})
        args.update(kw)
        return factors.build(here=here, ref=ref, **args)

    def texts(self, f):
        return " ".join(n["text"] for n in f["notes"])

    def test_too_few(self):
        self.assertIsNone(self.build(self.comp(n=19, primary=5, small=1, large=1, top=1)))

    def test_market_direction(self):
        f = self.build(self.comp(primary=80), self.comp(primary=30), markets_here=self.mk(21000, 16000))
        self.assertIn("Rynek pierwotny to 80% transakcji, wobec 30% w Podgórzu", self.texts(f))
        self.assertIn("są tu o 31% droższe", self.texts(f))
        self.assertIn("podnosi medianę", self.texts(f))
        # tańszy rynek pierwotny przy większym udziale obniża medianę; różnica z obszaru odniesienia
        f = self.build(self.comp(primary=80), self.comp(primary=30), markets_ref=self.mk(9000, 14000))
        self.assertIn("W Podgórzu mieszkania od dewelopera są o 36% tańsze", self.texts(f))
        self.assertIn("obniża medianę", self.texts(f))
        self.assertTrue(f["rows"][0]["on"])
        # mediana wyższa niż w okolicy mimo tańszego rynku pierwotnego – bez mylącego „obniża medianę”
        f = self.build(self.comp(primary=80), self.comp(primary=30), markets_ref=self.mk(9000, 14000), level=17.0)
        self.assertIn("a mimo to mediana jest tu wyższa niż w Podgórzu", self.texts(f))
        self.assertNotIn("obniża", self.texts(f))
        f = self.build(self.comp(primary=80), self.comp(primary=30), markets_ref=self.mk(9000, 14000), level=-17.0)
        self.assertIn("obniża medianę", self.texts(f))

    def test_single_address_without_developer_sales(self):
        t = self.texts(self.build(self.comp(primary=0, top=45), self.comp(primary=0)))
        self.assertIn("zwykle to jeden większy budynek", t)
        self.assertNotIn("inwestycja", t)

    def test_all_secondary_and_all_large(self):
        f = self.build(self.comp(primary=0, large=100, m2=130), self.comp(primary=40, large=20),
                       markets_ref=self.mk(20000, 15000))
        t = self.texts(f)
        self.assertIn("Wszystkie transakcje dotyczą rynku wtórnego, a w Podgórzu rynek pierwotny to 40%", t)
        self.assertIn("Wszystkie transakcje dotyczą lokali z co najmniej 4 izbami", t)
        self.assertNotIn("0%", t.replace("40%", "").replace("20%", "").replace("10%", ""))

    def test_small_units_and_single_address(self):
        f = self.build(self.comp(small=30, top=70), self.comp(small=6))
        t = self.texts(f)
        self.assertIn("Mieszkania poniżej 30 m² to 30% transakcji (wobec 6% w Podgórzu)", t)
        self.assertIn("17 078 zł/m², o 14% więcej", t)
        self.assertIn("70% transakcji dotyczyło lokali pod jednym adresem", t)
        self.assertIn("przede wszystkim ten budynek", t)

    def test_typical_mix_says_location(self):
        f = self.build(self.comp(), self.comp())
        self.assertEqual(f["notes"], [])
        self.assertIn("zbliżony do średniej w Podgórzu", f["plain"])

    def test_yoy_split_by_market(self):
        f = self.build(self.comp(primary=40), self.comp(primary=40), prev=self.comp(primary=90), yoy=33.0,
                       markets_here=self.mk(17000, 14000), markets_prev=self.mk(12000, 13000))
        t = f["notes"][0]["text"]
        self.assertIn("Mediana zmieniła się o +33% rok do roku. Udział rynku pierwotnego: 90% → 40%.", t)
        self.assertIn("na rynku wtórnym +8% i na rynku pierwotnym +42%", t)
        self.assertIn("Przy niezmienionym składzie transakcji zmiana wyniosłaby ok. +21%", t)

    def test_review_fixes(self):
        # duże lokale w centrum (36%, 61 m²) – bez zgadywania o szeregowcach; przy 85% i 84 m² – z
        f = self.build(self.comp(large=36, m2=61), self.comp(large=13, m2=55))
        self.assertIn("z co najmniej 4 izbami to 36%", self.texts(f))
        self.assertNotIn("szeregowej", self.texts(f))
        self.assertIn("szeregowej", self.texts(self.build(self.comp(large=85, m2=84), self.comp(large=18))))
        # metraż 92 vs 58 m² – osobna notatka zamiast „skład zbliżony do średniej”
        f = self.build(self.comp(m2=92), self.comp(m2=58))
        self.assertIsNone(f["plain"])
        self.assertIn("Typowy metraż wynosi 92 m², wobec 58 m² w Podgórzu", self.texts(f))
        self.assertIn("obniża medianę", self.texts(f))
        self.assertTrue(f["rows"][1]["on"])
        # r/r przy niezmienionym udziale rynku pierwotnego (100% → 100%) – bez tego zdania
        f = self.build(self.comp(primary=100), self.comp(primary=75), prev=self.comp(primary=100), yoy=9,
                       markets_here=self.mk(11000, None), markets_prev=self.mk(10100, None))
        self.assertIn("Mediana zmieniła się o +9% rok do roku.", self.texts(f))
        self.assertNotIn("100% → 100%", self.texts(f))

    def test_city_without_reference(self):
        f = self.build(self.comp(primary=53, small=6, large=19), markets_here=self.mk(15098, 14809))
        t = self.texts(f)
        self.assertIn("Lokale poniżej 30 m² kosztowały w medianie 17 078 zł/m² (+14% wobec całego miasta)", t)
        self.assertIn("prawie tyle samo co używane", t)
        self.assertIsNone(f["plain"])
        self.assertIsNone(f["rows"][0]["ref"])


# --- sprawdź cenę mieszkania ---------------------------------------------------------------------
import itertools  # noqa: E402
import random  # noqa: E402
from decimal import Decimal  # noqa: E402

from pages import checker  # noqa: E402
from rcn.models import RawRecord, Transaction, Unit  # noqa: E402

_ids = itertools.count(1)


def unit(city, nb, district, street, ppm, m2=50, floor=2, market="wtorny", d=date(2026, 6, 15)):
    feed = Feed.objects.get(city=city)
    i = next(_ids)
    tr = Transaction.objects.create(feed=feed, namespace="t", local_id=str(i), doc_date=d, type="wolnyRynek",
                                    market=market, market_source="rcn", property_kind="nieruchomoscLokalowa")
    raw = RawRecord.objects.create(feed=feed, layer="lokale", namespace="t", tran_local_id=str(i), object_id=str(i),
                                   source_gid=i, doc_date=d, payload={}, payload_hash=str(i))
    return Unit.objects.create(transaction=tr, raw=raw, lok_id=str(i), area_m2=Decimal(m2), floor=floor,
                               price_gross=Decimal(ppm * m2), city=city, doc_date=d, market=market,
                               market_source="rcn", street=street, neighbourhood=nb, district=district,
                               ppm=Decimal(ppm), is_clean=True)


@override_settings(SITE_PUBLIC=True)
class PriceCheckTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        cls.city = Area.objects.create(kind="miasto", name="Kraków", slug="krakow", geom=square(0, 0, 4000),
                                       dataset=ds, name_locative="w Krakowie")
        cls.ds = Area.objects.create(kind="dzielnica", name="Podgórze", slug="podgorze", parent=cls.city,
                                     city=cls.city, geom=square(0, 0, 2000), dataset=ds, name_locative="w Podgórzu")
        cls.nb = Area.objects.create(kind="osiedle", name="Zabłocie", slug="zablocie", parent=cls.ds, city=cls.city,
                                     geom=square(0, 0), dataset=ds, name_locative="na Zabłociu")
        kw = dict(city=cls.city, simc="1", dataset=ds, main_neighbourhood=cls.nb, main_district=cls.ds, prefix="ul.")
        cls.busy = Street.objects.create(ulic="1", name="Myśliwska", slug="mysliwska", **kw)
        cls.quiet = Street.objects.create(ulic="2", name="Cicha", slug="cicha", **kw)
        Feed.objects.create(teryt_powiat="1261", name="Kraków", city=cls.city, data_until=date(2026, 9, 30))
        cls.city_page = Page.objects.create(path="/krakow/", kind="miasto", area=cls.city, status="approved",
                                            eligible=True, eligibility_n=40)
        rnd = random.Random(1)
        for i in range(30):  # ulica z wystarczającą liczbą transakcji: 15 000 ± 1 500 zł/m²
            unit(cls.city, cls.nb, cls.ds, cls.busy, 13500 + 100 * i, m2=rnd.choice([40, 50, 60]))
        for i in range(5):  # cicha ulica – za mało, porównanie z osiedlem
            unit(cls.city, cls.nb, cls.ds, cls.quiet, 16000 + 100 * i)

    def setUp(self):
        from config.middleware import clear_page_cache
        cache.clear()
        clear_page_cache()  # tu są też korekty „Sprawdź cenę”

    def test_check_street_and_fallback(self):
        r = checker.check(target=self.busy, until=date(2026, 9, 30), market="wtorny", price=750_000, m2=50)
        self.assertEqual(r["place"].kind, "ulica")
        self.assertEqual(r["n"], 30)
        self.assertEqual(r["verdict"], "typical")
        self.assertAlmostEqual(r["q"][50], 14950, delta=200)
        r = checker.check(target=self.quiet, until=date(2026, 9, 30), market="wtorny", price=750_000, m2=50)
        self.assertEqual(r["place"].kind, "osiedle")  # 5 transakcji na ulicy to za mało
        self.assertEqual([p.kind for p in r["skipped"]], ["ulica"])
        self.assertEqual(r["n"], 35)
        r = checker.check(target=self.busy, until=date(2026, 9, 30), market="pierwotny", price=750_000, m2=50)
        self.assertIn("Za mało", r["error"])  # nigdzie 20 transakcji z rynku pierwotnego

    def test_verdicts_and_modifiers(self):
        cheap = checker.check(target=self.busy, until=date(2026, 9, 30), market="wtorny", price=500_000, m2=50)
        self.assertEqual((cheap["verdict"], cheap["side"]), ("much-lower", "lo"))
        dear = checker.check(target=self.busy, until=date(2026, 9, 30), market="wtorny", price=1_000_000, m2=50)
        self.assertEqual((dear["verdict"], dear["side"]), ("much-higher", "hi"))
        # stan „do remontu” obniża oczekiwaną cenę o 12%, miejsce postojowe odejmujemy od ceny oferty
        base = checker.check(target=self.busy, until=date(2026, 9, 30), market="wtorny", price=750_000, m2=50)
        reno = checker.check(target=self.busy, until=date(2026, 9, 30), market="wtorny", price=750_000, m2=50,
                             condition="remont", extras=50_000)
        self.assertAlmostEqual(reno["q"][50], base["q"][50] * 0.88, delta=1)
        self.assertAlmostEqual(reno["offer_ppm"], 14000)
        self.assertEqual(reno["modifiers"][-1]["src"], "szacunek")

    def test_resolve(self):
        self.assertEqual(checker.resolve("/krakow/ulica/cicha/"), self.quiet)
        self.assertEqual(checker.resolve("/krakow/osiedle/zablocie/"), self.nb)
        self.assertEqual(checker.resolve("/krakow/"), self.city)
        for bad in ("", "/x/", "/krakow/ulica/", "/krakow/zespol/zablocie/", "/krakow/ulica/nie-ma/"):
            self.assertIsNone(checker.resolve(bad), bad)

    def test_page(self):
        r = self.client.get("/sprawdz-cene/")
        self.assertContains(r, "Sprawdź cenę mieszkania z ogłoszenia")
        self.assertContains(r, 'content="index, follow"')
        self.assertNotContains(r, 'class="errs"')
        r = self.client.get("/sprawdz-cene/?gdzie=/krakow/ulica/cicha/")  # link ze strony ulicy: bez błędów
        self.assertContains(r, 'value="ul. Cicha"')
        self.assertNotContains(r, 'class="errs"')
        r = self.client.get("/sprawdz-cene/?miejsce=mysliw&rynek=wtorny&cena=750+000&metraz=50&pietro=0&stan=dobry")
        self.assertContains(r, "W typowym przedziale cen")  # miejsce dopasowane bez JS
        self.assertContains(r, "chk-badge")
        self.assertContains(r, 'content="noindex, follow"')
        self.assertContains(r, "30 transakcji")
        r = self.client.get("/sprawdz-cene/?miejsce=&rynek=wtorny&cena=abc&metraz=500")
        self.assertContains(r, "Nieprawidłowa wartość: cenę z ogłoszenia.")
        self.assertContains(r, "Metraż spoza zakresu")
        self.assertContains(r, "Wybierz miejsce")
        self.assertNotIn("X-Page-Cache", r)  # parametry – bez pamięci podręcznej

    def test_suggest(self):
        names = [x["name"] for x in self.client.get("/sprawdz-cene/miejsca?q=cich").json()["results"]]
        self.assertEqual(names, ["ul. Cicha"])  # ulica bez własnej strony, ale z transakcjami
        names = [x["name"] for x in self.client.get("/sprawdz-cene/miejsca?q=zab").json()["results"]]
        self.assertEqual(names, ["Zabłocie"])

    def test_suggest_inflected_and_city(self):
        for q in ("Cichej", "Kraków Cicha", "ul. Cichej, Kraków", "krakow zabł"):
            r = self.client.get("/sprawdz-cene/miejsca", {"q": q}).json()["results"]
            self.assertEqual(len(r), 1, q)
        self.assertEqual(self.client.get("/sprawdz-cene/miejsca?q=krak").json()["results"][0]["path"], "/krakow/")
        self.assertEqual(self.client.get("/sprawdz-cene/miejsca", {"q": "Warszawa Cicha"}).json()["results"], [])

    def test_suggest_city_filter(self):
        self.assertEqual(len(self.client.get("/sprawdz-cene/miejsca?q=zab&miasto=krakow").json()["results"]), 1)
        self.assertEqual(self.client.get("/sprawdz-cene/miejsca?q=zab&miasto=warszawa").json()["results"], [])

    def test_offers(self):
        r = self.client.get("/porownaj-oferty/")
        self.assertContains(r, "Porównaj oferty mieszkań")
        self.assertContains(r, 'content="index, follow"')
        q = "/porownaj-oferty/wynik?gdzie=/krakow/ulica/mysliwska/&rynek=wtorny&metraz=50&stan=dobry&cena="
        r = self.client.get(q + "750000")
        d = r.json()
        self.assertEqual((d["name"], d["city"], d["verdict"], d["n_txt"]), ("ul. Myśliwska", "Kraków", "typical", "30 transakcji"))
        self.assertLess(abs(d["diff"]), 3)
        self.assertEqual(r["X-Robots-Tag"], "noindex")
        self.assertNotIn("X-Page-Cache", r)
        self.assertIn("errors", self.client.get(q + "abc").json())
        self.assertIn("errors", self.client.get("/porownaj-oferty/wynik").json())
        self.assertIn("Za mało", self.client.get((q + "750000").replace("wtorny", "pierwotny")).json()["errors"][0])
        r = self.client.get("/sprawdz-cene/?gdzie=/krakow/ulica/mysliwska/&rynek=wtorny&cena=750000&metraz=50")
        self.assertEqual(json.loads(r.context["res"]["offer_json"])["path"], "/krakow/ulica/mysliwska/")
        self.assertContains(r, "Dodaj do porównania ofert")

    def test_capacity_city_param_ignores_hidden_city(self):
        r = self.client.get("/kalkulatory/zdolnosc-kredytowa/?miasto=warszawa")
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, 'aria-label="Miasto"')  # tylko jedno widoczne miasto – bez przełącznika

    def test_city_without_approved_page_hidden(self):
        Page.objects.filter(pk=self.city_page.pk).update(status="draft")
        self.assertEqual(self.client.get("/sprawdz-cene/miejsca?q=zab").json()["results"], [])
        r = self.client.get("/sprawdz-cene/?gdzie=/krakow/ulica/mysliwska/&rynek=wtorny&cena=750000&metraz=50")
        self.assertContains(r, "Wybierz miejsce z listy podpowiedzi")
        self.assertNotContains(self.client.get("/"), 'class="city-card"')

    def test_warm(self):
        checker.warm()
        self.assertIsNotNone(checker.store().get(f"checker-factors:{self.city.id}:2026-09-30"))

    @override_settings(SITE_PUBLIC=False)
    def test_hidden_before_launch(self):
        self.assertEqual(self.client.get("/sprawdz-cene/").status_code, 404)
        self.assertEqual(self.client.get("/sprawdz-cene/miejsca?q=zab").status_code, 404)
        self.assertEqual(self.client.get("/porownaj-oferty/").status_code, 404)
        self.assertEqual(self.client.get("/porownaj-oferty/wynik").status_code, 404)


class AdminApproveTests(TestCase):
    def test_approve_skips_retired(self):
        from django.contrib.admin.sites import AdminSite
        from django.test import RequestFactory
        from pages.admin import PageAdmin
        city = Area.objects.create(kind="miasto", name="Kraków", slug="krakow", geom=square(0, 0),
                                   dataset=Dataset.objects.create(code="t", name="t", licence="x", attribution="x",
                                                                  publication_allowed=True))
        target = Page.objects.create(path="/krakow/", kind="miasto", area=city)
        old = Page.objects.create(path="/krakow/osiedle/x/", kind="osiedle", area=city, status="retired",
                                  redirect_to=target)
        req = RequestFactory().post("/")
        req.user = get_user_model().objects.create_user("a", is_staff=True)
        admin_ = PageAdmin(Page, AdminSite())
        admin_.message_user = lambda *a, **k: None
        admin_.approve(req, Page.objects.all())
        old.refresh_from_db(), target.refresh_from_db()
        self.assertEqual((old.status, target.status), ("retired", "approved"))



class StreetNameTests(TestCase):
    def test_type_word_stripped(self):
        from geo.grammar import strip_street_type
        self.assertEqual(strip_street_type("ulica Prosta"), "Prosta")
        self.assertEqual(strip_street_type("Aleje Jerozolimskie"), "Jerozolimskie")
        self.assertEqual(strip_street_type("Osiedle Piastów"), "Osiedle Piastów")
        self.assertEqual(street_phrase("ul.", strip_street_type("ulica Mokotowska")), "przy ul. Mokotowskiej")
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        city = Area.objects.create(kind="miasto", name="Warszawa", slug="warszawa", geom=square(0, 0), dataset=ds)
        st = Street(city=city, simc="1", ulic="1", name="Aleja Pokoju", prefix="al.", slug="aleja-pokoju", dataset=ds)
        self.assertEqual((st.label, st.phrase), ("al. Pokoju", "przy al. Pokoju"))
        from geo.management.commands.load_prg_addresses import street_name_prefix
        name, prefix = street_name_prefix("ul. Trzmielowicka")  # PRG Wrocławia
        st = Street(city=city, simc="1", ulic="2", name=name, prefix=prefix, slug="trzmielowicka", dataset=ds)
        self.assertEqual((st.label, st.phrase), ("ul. Trzmielowicka", "przy ul. Trzmielowickiej"))
        self.assertEqual(street_name_prefix("al. gen. Józefa Hallera"), ("al. gen. Józefa Hallera", "al."))
        self.assertEqual(street_name_prefix("wybrzeże Wyspiańskiego"), ("Wybrzeże Wyspiańskiego", ""))


class AdsenseMetaTests(TestCase):
    def test_meta_tag_without_ads(self):
        from django.test import override_settings
        with override_settings(ADSENSE_CLIENT="ca-pub-123", ADS_MODE="off", SITE_PUBLIC=True):
            r = self.client.get("/metodologia/")
        self.assertContains(r, '<meta name="google-adsense-account" content="ca-pub-123">')
        self.assertNotContains(r, "adsbygoogle")
        with override_settings(ADSENSE_CLIENT="", SITE_PUBLIC=True):
            r = self.client.get("/metodologia/")
        self.assertNotContains(r, "google-adsense-account")


class SplitStreetsTests(TestCase):
    def test_far_part_becomes_own_street(self):
        from django.contrib.gis.geos import Point
        from django.core.management import call_command
        from geo.models import AddressPoint
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        city = Area.objects.create(kind="miasto", name="Warszawa", slug="warszawa", geom=square(0, 0, 20000), dataset=ds)
        centre = Area.objects.create(kind="dzielnica", name="Śródmieście", slug="srodmiescie", parent=city, city=city,
                                     geom=square(5000, 5000, 10000), dataset=ds, name_locative="w Śródmieściu")
        far = Area.objects.create(kind="dzielnica", name="Wesoła", slug="wesola", parent=city, city=city,
                                  geom=square(15000, 15000, 5000), dataset=ds, name_locative="w Wesołej")
        Feed.objects.create(teryt_powiat="1465", name="Warszawa", city=city, data_until=date(2026, 5, 31))
        st = Street.objects.create(city=city, simc="1", ulic="9", name="ulica Wspólna", prefix="ul.", slug="wspolna",
                                   dataset=ds)
        pts = {}
        for i, (x, y) in enumerate([(9000, 9000), (9100, 9000), (19000, 19000), (19100, 19000)]):
            pts[i] = AddressPoint.objects.create(prg_id=f"p{i}", street=st, simc="1", number=str(i),
                                                 geom=Point(x, y, srid=2180), dataset=ds)
        units = [unit(city, None, centre if i < 2 else far, st, 15000) for i in range(4)]
        for i, u in enumerate(units):
            Unit.objects.filter(pk=u.pk).update(address_point=pts[i])
        call_command("split_streets", city="warszawa")
        call_command("split_streets", city="warszawa")  # drugi raz nic nie zmienia
        parts = list(Street.objects.filter(city=city, ulic="9").order_by("part"))
        self.assertEqual([(s.part, s.slug) for s in parts], [(0, "wspolna"), (1, "wspolna-wesola")])
        self.assertEqual(parts[1].phrase, "przy ul. Wspólnej w Wesołej")
        self.assertEqual(parts[0].phrase, "przy ul. Wspólnej")
        self.assertEqual(Unit.objects.filter(street=parts[1]).count(), 2)
        self.assertEqual(Unit.objects.filter(street=parts[0]).count(), 2)


class NameVsTests(SimpleTestCase):
    def test_same_name_gets_kind(self):
        from types import SimpleNamespace as NS
        from pages.data import name_vs
        vs = [{"area": NS(label="Stare Miasto", kind="osiedle")}, {"area": NS(label="Stare Miasto", kind="dzielnica")}]
        name_vs(vs)
        self.assertEqual([v["name"] for v in vs], ["osiedle Stare Miasto", "dzielnica Stare Miasto"])
        vs = [{"area": NS(label="Wawer", kind="dzielnica")}, {"area": NS(label="Warszawa", kind="miasto")}]
        name_vs(vs, own="Wawer")
        self.assertEqual([v["name"] for v in vs], ["dzielnica Wawer", "Warszawa"])


class StreetPhraseTests(SimpleTestCase):
    def test_avenues_and_noun_genitives(self):
        from geo.grammar import street_phrase
        self.assertEqual(street_phrase("al.", "Grunwaldzka"), "przy al. Grunwaldzkiej")
        self.assertEqual(street_phrase("ul.", "Pawia"), "przy ul. Pawiej")
        self.assertEqual(street_phrase("al.", "Wyzwolenia"), "przy al. Wyzwolenia")
        self.assertEqual(street_phrase("ul.", "Mangalia"), "przy ul. Mangalia")
        self.assertEqual(street_phrase("al.", "Pokoju"), "przy al. Pokoju")


# --- ranking dzielnic i raport cen --------------------------------------------------------------
from django.core.management import CommandError, call_command  # noqa: E402

from pages.data import Site  # noqa: E402
from pages.models import Report  # noqa: E402
from pages.rankings import city_snapshot  # noqa: E402


def comp(area, n=200, top=10, until=date(2026, 9, 30), start=date(2025, 10, 1)):
    return Composition.objects.create(area=area, period="R12", period_start=start, period_end=until, n=n,
                                      n_primary=n // 2, n_secondary=n - n // 2, n_small=10, n_large=10,
                                      n_top_address=top, median_area_m2=50, rules_version=1)


@override_settings(SITE_PUBLIC=False)
class RankingReportTests(TestCase):
    PREV = dict(until=date(2025, 9, 30), start=date(2024, 10, 1))

    @classmethod
    def setUpTestData(cls):
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        cls.city = Area.objects.create(kind="miasto", name="Kraków", slug="krakow", geom=square(0, 0, 9000),
                                       dataset=ds, name_locative="w Krakowie")
        Feed.objects.create(teryt_powiat="1261", name="Kraków", city=cls.city, data_until=date(2026, 9, 30))
        stat(area=cls.city, med=15000, n=5000)
        stat(area=cls.city, med=14500, n=5000, **cls.PREV)
        stat(area=cls.city, med=15200, n=3000, market="wtorny")
        stat(area=cls.city, med=15000, n=3000, market="wtorny", **cls.PREV)
        comp(cls.city, n=5000)
        comp(cls.city, n=5000, **cls.PREV)
        cls.areas = []
        # (nazwa, mediana, wtórny teraz, wtórny rok wcześniej, n wtórnego, udział jednego adresu)
        spec = [("Inwestycja", 25000, 20000, 20000, 150, 0.7), ("Stare Miasto", 20000, 21000, 20000, 150, 0.1),
                ("Grzegórzki", 18000, 18000, 18500, 150, 0.1), ("Podgórze", 15000, 15000, 14000, 150, 0.1),
                ("Dębniki", 14000, 14000, 13900, 150, 0.1), ("Bieżanów", 13000, 13000, 12500, 150, 0.1),
                ("Nowa Huta", 12000, 12000, 11000, 40, 0.1)]
        for i, (name, med, sec, sec_prev, sec_n, top) in enumerate(spec):
            a = Area.objects.create(kind="dzielnica", name=name, slug=name.lower().replace(" ", "-"),
                                    parent=cls.city, city=cls.city, geom=square(i * 1000, 0), dataset=ds)
            cls.areas.append(a)
            stat(area=a, med=med, n=300)
            stat(area=a, med=med - 300, n=300, **cls.PREV)
            stat(area=a, med=sec, n=sec_n, market="wtorny")
            stat(area=a, med=sec_prev, n=sec_n, market="wtorny", **cls.PREV)
            comp(a, n=300, top=int(300 * top))
            comp(a, n=300, **cls.PREV)
        for q, med in enumerate((14000, 14200, 14500, 14800, 15000)):
            m = 1 + 3 * ((q + 2) % 4)
            y = 2025 if q < 3 else 2026
            stat(area=cls.city, period="Q", med=med, n=1200, start=date(y, m, 1), until=date(y, m + 2, 28))
        cls.staff = get_user_model().objects.create_user("obsluga", password="x", is_staff=True)

    def setUp(self):
        cache.clear()

    def test_refresh_pages_creates_ranking_draft(self):
        call_command("refresh_pages", city="krakow", stdout=open("/dev/null", "w"))
        page = Page.objects.get(path="/krakow/ranking/")
        self.assertEqual((page.kind, page.status, page.eligible), ("ranking", "draft", True))
        self.assertEqual(page.eligibility_n, 7)

    def test_ranking_page(self):
        Page.objects.create(path="/krakow/ranking/", kind="ranking", eligible=True, eligibility_n=7)
        self.client.force_login(self.staff)
        r = self.client.get("/krakow/ranking/")
        self.assertContains(r, "Najdroższe i najtańsze dzielnice Krakowa")
        # obszar zdominowany przez jeden adres jest w tabeli, ale nie w nagłówku „najdrożej”
        self.assertContains(r, "70% transakcji spod jednego adresu")
        self.assertContains(r, "Najdrożej jest w dzielnicy Stare Miasto")
        self.assertContains(r, "Pomijamy tu obszary")
        # zmiana r/r z rynku wtórnego tylko przy ≥ 100 transakcjach w obu latach (Nowa Huta ma 40)
        self.assertContains(r, "+5,0%")  # Stare Miasto 21 000 wobec 20 000
        self.assertContains(r, "Gdzie mieszkania drożeją")
        rows = r.context["districts"]["rows"]
        self.assertIsNone(next(x for x in rows if x["name"] == "Nowa Huta")["yoy"])
        self.assertContains(r, 'data-yoy="" data-up="0"')  # brak zmiany r/r: pusta wartość, sortowana na koniec
        self.assertContains(r, '"@type": "FAQPage"')

    def test_yoy_hidden_when_market_unknown(self):
        """Poznań: rok wcześniej rejestr nie podawał rodzaju rynku – mediana z reszty nie nadaje się do porównań."""
        site = Site(self.city, preview=True)
        self.assertEqual(city_snapshot(self.city)["sec_yoy"], 1.3)
        Composition.objects.filter(period_end=self.PREV["until"]).update(n_primary=20, n_secondary=120)
        self.assertEqual(site.r12_prev(self.areas, market="wtorny"), {})
        self.assertEqual(len(site.r12_prev(self.areas)), 7)  # wszystkie transakcje razem – bez zmian
        snap = city_snapshot(self.city)
        self.assertIsNone(snap["sec_yoy"])
        self.assertIsNotNone(snap["yoy"])
        self.assertEqual(snap["movers"], [])

    def test_table_filters_match_row_data(self):
        """Filtr bez danych w wierszach ukryłby całą tabelę – każda lista musi mieć swoje data-*."""
        Page.objects.create(path="/krakow/", kind="miasto", area=self.city, eligible=True, status="approved")
        self.client.force_login(self.staff)
        r = self.client.get("/krakow/")
        self.assertContains(r, 'data-sort="median"')
        # warstwy mapy i filtr zmiany r/r mają pokrycie w wierszach tabeli
        self.assertEqual([x["key"] for x in r.context["layers"]], ["median", "yoy"])  # transakcji wszędzie po tyle samo
        self.assertContains(r, 'data-sort="yoy"')
        self.assertContains(r, 'data-yoy="5.00"')
        rows = {x["name"]: x["yoy"] for x in r.context["ranking"]["rows"]}
        self.assertAlmostEqual(rows["Stare Miasto"], 5.0)
        self.assertIsNone(rows["Nowa Huta"])  # 40 transakcji – za mało na zmianę r/r
        self.assertNotIn(None, r.context["layers"][1]["values"].values())

    @override_settings(SITE_PUBLIC=True)
    def test_home_map(self):
        """Miasto z zatwierdzoną stroną jest linkiem na mapie, pozostałe – „w przygotowaniu”."""
        page = Page.objects.create(path="/krakow/", kind="miasto", area=self.city, eligible=True, status="approved")
        r = self.client.get("/")
        self.assertContains(r, '<a href="/krakow/"><span class="pl-tag"><b>Kraków</b>')
        self.assertContains(r, "<small>w przygotowaniu</small>", count=17)
        self.assertEqual(sum(x["on"] for x in r.context["poland"]["regions"]), 1)
        self.assertContains(r, 'class="tool', count=4)
        self.assertContains(r, "01 / Narzędzia")
        self.assertContains(r, "02 / Miasta")
        # karta miasta: wykres kwartałów i skrajne okolice bez obszaru zdominowanego przez jeden adres
        card = r.context["cities"][0]
        self.assertEqual([x["name"] for _, x in card["extremes"]], ["Stare Miasto", "Nowa Huta"])
        self.assertContains(r, "<polyline", count=1)
        page.status = "draft"
        page.save()
        cache.clear()
        caches["pages"].clear()
        r = self.client.get("/")
        self.assertContains(r, "<small>w przygotowaniu</small>", count=18)

    @override_settings(SITE_PUBLIC=True)
    def test_ranking_draft_hidden_publicly(self):
        Page.objects.create(path="/krakow/ranking/", kind="ranking", eligible=True, eligibility_n=7)
        self.assertEqual(self.client.get("/krakow/ranking/").status_code, 404)

    def test_report_is_frozen(self):
        Page.objects.create(path="/krakow/", kind="miasto", area=self.city, eligible=True, status="approved")
        call_command("build_report", edition="2026-12", stdout=open("/dev/null", "w"))
        report = Report.objects.get()
        self.assertEqual(report.slug, "ceny-mieszkan-grudzien-2026")
        page = Page.objects.get(path=report.path)
        self.assertEqual((page.kind, page.status), ("raport", "draft"))
        self.assertEqual(report.payload["cities"][0]["all"]["median"], 15000)
        with self.assertRaises(CommandError):  # bez --force istniejącej edycji nie nadpisujemy
            call_command("build_report", edition="2026-12", stdout=open("/dev/null", "w"))
        PriceStat.objects.filter(area=self.city, period="R12", market="all", period_end=date(2026, 9, 30)) \
            .update(median_ppm=99999)
        self.client.force_login(self.staff)
        r = self.client.get(report.path)
        self.assertContains(r, "Ceny mieszkań w 1 mieście – raport, grudzień 2026")
        self.assertContains(r, "15\u00a0000")  # liczba z chwili wydania, nie z bieżącej statystyki
        report_html = r.content.decode().split("</header>", 1)[1]  # w menu nad raportem jest cena bieżąca
        self.assertNotIn("99\u00a0999", report_html)
        self.assertContains(r, "Jak cytować")
        # sortowanie, wybór miast i dane do przerysowania wykresu (interact.js)
        self.assertContains(r, 'id="miasta-t" data-sortable')
        self.assertContains(r, 'data-city="krakow" data-name="Kraków" data-median="15000"')
        data = r.context["chart"]["data"]
        self.assertEqual((len(data["labels"]), data["series"][0]["slug"]), (5, "krakow"))
        self.assertEqual(data["series"][0]["v"], [14500, 14000, 14200, 14800, 15000])  # chronologicznie
        page.status, page.needs_review = "approved", False
        page.save()
        call_command("build_report", edition="2026-12", force=True, stdout=open("/dev/null", "w"))
        page.refresh_from_db()
        self.assertTrue(page.needs_review)  # przeliczone liczby wracają do przeglądu

    def test_press_page(self):
        from unittest.mock import patch
        from config.middleware import page_cache
        from pages import press
        Page.objects.create(path="/krakow/", kind="miasto", area=self.city, eligible=True, status="approved")
        call_command("build_report", edition="2026-12", stdout=open("/dev/null", "w"))
        report = Report.objects.get()
        report.payload["cities"][0]["sizes"] = [["size_lt35", "do 35 m²", 17000, 50], ["size_70plus", "70 m²", 14000, 60]]
        city = report.payload["cities"][0]
        city["sec_yoy"] = -1.7
        mover = {"name": "Rakowice", "path": "/krakow/osiedle/rakowice/", "city": city["name"], "yoy": 11.2}
        report.payload.update(movers_up=[mover], movers_down=[{**mover, "name": "Azory", "yoy": -5.9}])
        report.save()
        self.assertIn("−1,7%", press.items(report)[1]["alt"])
        g = press.graphic(report, "najwieksze-zmiany")
        self.assertIn(press.PERIOD, g["sub"])
        self.assertNotIn("bez ", g["sub2"])
        city["sec_yoy"] = None  # brak danych jest nazwany, nie wygląda jak zero
        self.assertIn("brak porównania", press.items(report)[1]["alt"])
        from pages import press_draw
        self.assertEqual(press_draw.render(press.graphic(report, "zmiana-rok-do-roku"), press.LIGHT)[:4], b"\x89PNG")
        report.payload["movers_down"] = []
        self.assertIsNone(press.graphic(report, "najwieksze-zmiany"))
        report.refresh_from_db()
        urls = [press.PATH, press.PATH + press.CSV_NAME] + [f"{press.PATH}{s}.png" for s in press.files()]
        with override_settings(SITE_PUBLIC=True, **OPERATOR):
            Page.objects.filter(path=report.path).update(status="approved", needs_review=False)
            with patch.object(press, "PUBLISHED", None):
                for u in urls:  # przed publikacją strona i pliki nie istnieją dla odwiedzających
                    self.assertEqual(self.client.get(u).status_code, 404, u)
                self.assertNotContains(self.client.get("/metodologia/"), press.PATH)
            with patch.object(press, "PUBLISHED", date(2027, 1, 1)):
                page_cache().clear()
                r = self.client.get(press.PATH)
                self.assertContains(r, "index, follow")
                self.assertContains(r, "mailto:kontakt@example.com")
                self.assertContains(r, f"https://sprzedanoza.pl{report.path}" if "sprzedanoza" in r.context["report_full"]
                                    else r.context["report_full"])
                self.assertContains(self.client.get("/metodologia/"), f'href="{press.PATH}"')
                self.assertIn(press.PATH.encode(), self.client.get("/sitemap.xml").content)
                for u in urls[2:]:
                    r = self.client.get(u)
                    self.assertEqual((r.status_code, r["Content-Type"], r.content[:4]), (200, "image/png", b"\x89PNG"), u)
                light = self.client.get(f"{press.PATH}ceny-za-metr.png").content
                self.assertNotEqual(light, self.client.get(f"{press.PATH}ceny-za-metr-ciemna.png").content)
                # ?styl= działa tylko w podglądzie, mapa nie ma wersji ciemnej
                self.assertEqual(light, self.client.get(f"{press.PATH}ceny-za-metr.png?styl=metki").content)
                self.assertEqual(self.client.get(f"{press.PATH}mapa-cen-ciemna.png").status_code, 404)
                table = self.client.get(urls[1]).content.decode("utf-8-sig").splitlines()
                self.assertEqual(table[1].split(";")[:3], ["Kraków", "15000", "3,4"])
                self.assertEqual(self.client.get(press.PATH + "inne.png").status_code, 404)
                Page.objects.filter(path=report.path).update(status="draft")  # bez raportu nie ma czego cytować
                page_cache().clear()
                self.assertEqual(self.client.get(press.PATH).status_code, 404)


class MultiLineTests(SimpleTestCase):
    def test_end_labels_do_not_overlap(self):
        keys = ["2026-01-01", "2026-04-01"]
        labels = {k: (k, "I", "2026") for k in keys}
        series = [{"name": "A", "color": "#000", "values": {k: (13000, 10) for k in keys}},
                  {"name": "B", "color": "#111", "values": {k: (13010, 10) for k in keys}},
                  {"name": "C", "color": "#222", "values": {keys[0]: (16000, 10)}}]
        ch = charts.multi_line(series, keys, labels)
        tops = sorted(float(e["top"]) for e in ch["ends"])
        self.assertTrue(all(b - a >= 7 for a, b in zip(tops, tops[1:])))
        self.assertEqual(ch["data"]["series"][2]["v"], [16000, None])
        self.assertEqual(len(ch["series"][2]["dots"]), 1)  # seria bez ostatniego kwartału kończy się wcześniej
        self.assertEqual([r["name"] for r in ch["cols"][0]["rows"]], ["C", "B", "A"])


class IconTests(TestCase):
    @override_settings(SITE_PUBLIC=True)
    def test_icons_at_stable_urls(self):
        for name, ctype in (("favicon.ico", "image/x-icon"), ("favicon-48.png", "image/png"),
                            ("favicon-96.png", "image/png"), ("favicon-192.png", "image/png"),
                            ("apple-touch-icon.png", "image/png")):
            r = self.client.get("/" + name)
            self.assertEqual((r.status_code, r["Content-Type"]), (200, ctype))
            self.assertGreater(len(r.content), 500)
            self.assertContains(self.client.get("/kalkulatory/"), f'href="/{name}"')


from datetime import UTC, datetime, timedelta  # noqa: E402

from django.core.cache import caches  # noqa: E402

from pages import news  # noqa: E402


class NewsSummaryTests(SimpleTestCase):
    def rows(self, n, age=0, addr=None):
        return [(age, Decimal(15000 + i), "wtorny", date(2026, 9, 15), addr or i + 1) for i in range(n)]

    def test_window_and_threshold(self):
        self.assertIsNone(news.summary(self.rows(9)))  # poniżej 10 aktów nic nie publikujemy
        s = news.summary(self.rows(10))
        self.assertEqual((s["n"], s["weeks"], s["docs"], s["bars"]), (10, 4, "we wrześniu 2026", None))
        s = news.summary(self.rows(9) + self.rows(5, age=40))  # za mało w 4 tygodniach – bierzemy 12
        self.assertEqual((s["n"], s["weeks"]), (14, 12))
        self.assertIsNone(news.summary(self.rows(9) + self.rows(5, age=90)))

    def test_concentration_and_bars(self):
        s = news.summary(self.rows(20, addr=99) + self.rows(12, age=8))
        self.assertAlmostEqual(s["conc"], 20 / 32)
        self.assertEqual((len(s["bars"]), s["bars"][-1], s["bars"][-2]), (12, 20, 12))

    def test_doc_span(self):
        self.assertEqual(news.doc_span(date(2025, 11, 3), date(2026, 2, 1)), "od listopada 2025 do lutego 2026")


class NewsBlockTests(TestCase):
    def test_block_on_city_page(self):
        caches["pages"].clear()
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        city = Area.objects.create(kind="miasto", name="Kraków", slug="krakow", geom=square(0, 0, 4000), dataset=ds,
                                   name_locative="w Krakowie")
        feed = Feed.objects.create(teryt_powiat="1261", name="Kraków", city=city, data_until=date(2026, 9, 30))
        stat(area=city)
        Page.objects.create(path="/krakow/", kind="miasto", area=city, eligible=True)

        def add(i, ver, doc):
            t = Transaction.objects.create(feed=feed, namespace="n", local_id=str(i), doc_date=doc, type="wolnyRynek",
                                           market_source="rcn", property_kind="nieruchomoscLokalowa", version_ts=ver)
            raw = RawRecord.objects.create(feed=feed, layer="lokale", namespace="n", tran_local_id=str(i),
                                           object_id=str(i), source_gid=i, payload={}, payload_hash="x")
            Unit.objects.create(transaction=t, raw=raw, lok_id=str(i), city=city, doc_date=doc, ppm=15000,
                                is_clean=True)
        end = datetime(2026, 11, 20, 12, tzinfo=UTC)
        for i in range(12):
            add(i, end - timedelta(days=i), date(2026, 9, 1))
        for i in range(12, 15):
            add(i, end, date(2015, 1, 1))  # poprawka starego aktu – nie liczymy
        self.client.force_login(get_user_model().objects.create_user("o", password="x", is_staff=True))
        r = self.client.get("/krakow/")
        self.assertContains(r, "Co nowego w Krakowie")
        self.assertEqual((r.context["news"]["n"], r.context["news"]["end"]), (12, date(2026, 11, 20)))
        self.assertContains(self.client.get("/"), "Co ostatnio trafiło do rejestru")
        caches["pages"].clear()


class FavsTests(TestCase):
    """Moje okolice: serwer oddaje aktualne dane tylko dla widocznych stron, listę trzyma przeglądarka."""

    @classmethod
    def setUpTestData(cls):
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        cls.city = Area.objects.create(kind="miasto", name="Kraków", slug="krakow", geom=square(0, 0, 4000), dataset=ds,
                                       name_locative="w Krakowie")
        cls.d = Area.objects.create(kind="dzielnica", name="Podgórze", slug="podgorze", parent=cls.city, city=cls.city,
                                    geom=square(0, 0, 1000), dataset=ds)
        Feed.objects.create(teryt_powiat="1261", name="Kraków", city=cls.city, data_until=date(2026, 9, 30))
        prev = dict(until=date(2025, 9, 30), start=date(2024, 10, 1))
        for a, med in ((cls.city, 15000), (cls.d, 16000)):
            stat(area=a, med=med, n=300)
            stat(area=a, med=med, n=150, market="wtorny")
        stat(area=cls.d, med=15000, n=150, market="wtorny", **prev)
        comp(cls.d, n=300)
        comp(cls.d, n=300, **prev)
        Page.objects.create(path="/krakow/", kind="miasto", area=cls.city, eligible=True, status="approved")
        cls.page = Page.objects.create(path="/krakow/dzielnica/podgorze/", kind="dzielnica", area=cls.d, eligible=True,
                                       status="approved")

    def setUp(self):
        cache.clear()
        caches["pages"].clear()
        self.addCleanup(caches["pages"].clear)

    def get(self, *paths):
        r = self.client.get("/moje-okolice/dane", {"p": paths})
        self.assertEqual(r["Cache-Control"], "private, no-store")
        self.assertNotIn("X-Page-Cache", r)
        return r.json()["places"]

    @override_settings(SITE_PUBLIC=True)
    def test_data(self):
        d, c = self.get("/krakow/dzielnica/podgorze/", "/krakow/", "/krakow/")  # powtórzenie pomijamy
        self.assertEqual((d["name"], d["sub"], d["median"], d["n"], d["window"], d["until"]),
                         ("Podgórze", "dzielnica · Kraków", 16000, 300, 12, "2026-09-30"))
        self.assertAlmostEqual(d["yoy"], 6.7)
        self.assertEqual((c["sub"], c["yoy"]), ("miasto", None))

    @override_settings(SITE_PUBLIC=True)
    def test_unknown_and_hidden_places_are_skipped(self):
        self.assertEqual(self.get("/nie-ma/", "/krakow/ulica/nie-ma/", "https://zle.pl/", "/krakow/../", ""), [])
        Page.objects.filter(id=self.page.id).update(status="draft")
        self.assertEqual(self.get("/krakow/dzielnica/podgorze/"), [])

    @override_settings(SITE_PUBLIC=True)
    def test_page_and_star(self):
        r = self.client.get("/moje-okolice/")
        self.assertContains(r, "noindex, follow")
        self.assertContains(r, 'data-fav-quick="/krakow/"')
        self.assertNotContains(self.client.get("/sitemap.xml"), "moje-okolice")
        r = self.client.get("/krakow/dzielnica/podgorze/")
        self.assertContains(r, 'data-fav="/krakow/dzielnica/podgorze/" data-name="Podgórze" data-median="16000" '
                               'data-until="2026-09-30"')

    @override_settings(SITE_PUBLIC=False)
    def test_closed_before_launch(self):
        self.assertEqual(self.client.get("/moje-okolice/").status_code, 404)
        self.assertEqual(self.client.get("/moje-okolice/dane").status_code, 404)


class QuizTests(TestCase):
    """Quiz „Zgadnij cenę”: tylko widoczne okolice z dość liczną próbą, bez jednej dominującej inwestycji."""

    @classmethod
    def setUpTestData(cls):
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        cls.city = Area.objects.create(kind="miasto", name="Kraków", slug="krakow", geom=square(0, 0, 9000), dataset=ds,
                                       name_locative="w Krakowie")
        Feed.objects.create(teryt_powiat="1261", name="Kraków", city=cls.city, data_until=date(2026, 9, 30))
        stat(area=cls.city, med=15000, n=900)
        Page.objects.create(path="/krakow/", kind="miasto", area=cls.city, eligible=True, status="approved")
        cls.d = []
        for i in range(11):  # 0: za mało transakcji, 1: jedna inwestycja, 2: szkic
            a = Area.objects.create(kind="dzielnica", name=f"D{i}", slug=f"d{i}", parent=cls.city, city=cls.city,
                                    geom=square(i * 800, 0, 800), dataset=ds)
            stat(area=a, med=10000 + i * 1000, n=12 if i == 0 else 100)
            Page.objects.create(path=f"/krakow/dzielnica/d{i}/", kind="dzielnica", area=a, eligible=True,
                                status="draft" if i == 2 else "approved")
            cls.d.append(a)
        Composition.objects.create(area=cls.d[1], period="R12", period_start=date(2025, 10, 1),
                                   period_end=date(2026, 9, 30), n=100, n_top_address=90, n_primary=90,
                                   n_secondary=10, n_small=0, n_large=0, median_area_m2=50, rules_version=1)

    def setUp(self):
        cache.clear()
        caches["pages"].clear()
        self.addCleanup(caches["pages"].clear)

    @override_settings(SITE_PUBLIC=True)
    def test_data(self):
        j = self.client.get("/zgadnij-cene/dane?miasto=krakow").json()
        self.assertEqual(sorted(p["name"] for p in j["places"]), sorted(f"D{i}" for i in range(3, 11)))
        self.assertEqual((j["median"], j["lo"], j["hi"], j["until"]), (15000, 9000, 24000, "2026-09-30"))
        p = next(p for p in j["places"] if p["name"] == "D5")
        self.assertEqual((p["median"], p["n"], p["url"]), (15000, 100, "/krakow/dzielnica/d5/"))
        self.assertIsNone(p["d"])  # dzielnica: obrys jest w tle mapy, razem z obszarami, o które nie pytamy
        self.assertEqual(len(j["shapes"]), 11)
        self.assertTrue(all(s["d"].startswith("M") for s in j["shapes"]))
        for bad in ("?miasto=nie-ma", ""):
            self.assertEqual(self.client.get("/zgadnij-cene/dane" + bad).status_code, 404)

    @override_settings(SITE_PUBLIC=True)
    def test_page(self):
        r = self.client.get("/zgadnij-cene/")
        self.assertContains(r, 'value="krakow" data-name="Kraków"')
        self.assertContains(r, "Myślisz, że znasz ceny w Krakowie?")
        self.assertNotContains(r, "piec-miast")  # tryb 5 miast dopiero od pięciu miast
        self.assertContains(r, "index, follow")
        self.assertContains(r, "og-quiz")
        r = self.client.get("/zgadnij-cene/?miasto=krakow&gra=1-2-3-4-5&wynik=346")
        self.assertContains(r, "noindex, follow")
        self.assertContains(r, "Mam 346/500 w quizie")
        self.assertContains(r, "og-quiz-kupujacy")
        self.assertContains(self.client.get("/zgadnij-cene/?wynik=9999"), "Mam 500/500")

    @override_settings(SITE_PUBLIC=True)
    def test_neighbourhoods_have_own_outline(self):
        d = self.d[5]
        a = Area.objects.create(kind="osiedle", name="Zabłocie", slug="zablocie", parent=d, city=self.city,
                                geom=square(4000, 0, 300), dataset=d.dataset, name_locative="na Zabłociu")
        stat(area=a, med=19000, n=40)
        Page.objects.create(path="/krakow/osiedle/zablocie/", kind="osiedle", area=a, eligible=True, status="approved")
        j = self.client.get("/zgadnij-cene/dane?miasto=krakow").json()
        p = next(p for p in j["places"] if p["name"] == "Zabłocie")
        self.assertEqual((p["type"], p["loc"]), ("osiedle w dzielnicy D5", "na Zabłociu"))
        self.assertTrue(p["d"].startswith("M"))
        self.assertEqual(len(j["shapes"]), 11)

    @override_settings(SITE_PUBLIC=True)
    def test_sitemap(self):
        self.assertContains(self.client.get("/sitemap.xml"), "/zgadnij-cene/<")

    @override_settings(SITE_PUBLIC=True)
    def test_too_few_places(self):
        Page.objects.filter(area__in=self.d[3:8]).update(status="draft")
        self.assertEqual(self.client.get("/zgadnij-cene/").status_code, 404)

    def post(self, url, **body):
        return self.client.post("/zgadnij-cene/" + url, body, content_type="application/json")

    def duel(self, **extra):
        """Gracz a trafia w pierwsze dwie okolice, w pozostałych myli się o ponad 25%."""
        ids = [a.id for a in self.d[3:8]]  # mediany 13–17 tys.
        return self.post("pojedynek", **{"miasto": "krakow", "gra": ids, "imie": "Miłosz",
                                         "odpowiedzi": [13000, 14000, 30000, 30000, 30000], **extra})

    @override_settings(SITE_PUBLIC=True)
    def test_duel(self):
        from pages.models import Duel
        r = self.duel()
        self.assertEqual(r.status_code, 200, r.content)
        url, code = r.json()["url"], r.json()["kod"]
        page = self.client.get(url)
        self.assertContains(page, "Miłosz wyzywa Cię na pojedynek")
        self.assertContains(page, "noindex, follow")
        self.assertEqual(page["Cache-Control"], "private, no-store")
        # aktualizacja cen w trakcie pojedynku nie zmienia odpowiedzi
        PriceStat.objects.filter(area=self.d[5]).update(median_ppm=99000)
        good = [13000, 14000, 15000, 30000, 30000]
        r = self.post(f"pojedynek/{code}/wynik", imie="Kasia", odpowiedzi=good)
        self.assertEqual(r.json(), {"url": url, "przyjete": True})
        late = self.post(f"pojedynek/{code}/wynik", imie="Trzeci", odpowiedzi=good)
        self.assertFalse(late.json()["przyjete"])
        page = self.client.get(url)
        self.assertContains(page, "Wygrywa Kasia")
        self.assertContains(page, "🟩🟩🟩⬜⬜")
        self.assertNotContains(page, "Trzeci")
        d = self.client.get(f"/zgadnij-cene/pojedynki?kody={code},zle,abcdefgh").json()["pojedynki"]
        self.assertEqual([(x["pa"], x["pb"], x["w"], x["dalej"]) for x in d], [(200, 300, "b", "")])
        # rewanż: wyzywa przegrany (a) i wygrywa; drugi rewanż do tego samego pojedynku jest już osobną serią
        PriceStat.objects.filter(area=self.d[5]).update(median_ppm=15000)
        cache.clear()
        again = self.duel(rewanz=code, strona="b", imie="Kasia").json()
        self.post(f"pojedynek/{again['kod']}/wynik", imie="Miłosz", odpowiedzi=good)
        self.assertContains(self.client.get(again["url"]), "Kasia 1&nbsp;:&nbsp;1 Miłosz")
        self.assertContains(self.client.get(url), again["url"])
        other = self.duel(rewanz=code, strona="a").json()["kod"]
        self.assertIsNone(Duel.objects.get(code=other).parent)
        self.assertNotContains(self.client.get("/sitemap.xml"), "pojedynek")

    @override_settings(SITE_PUBLIC=True)
    def test_duel_match(self):
        from pages.models import Duel
        good, a_same = [13000, 14000, 15000, 16000, 17000], [13000, 14000, 30000, 30000, 30000]
        one = self.duel(do=2).json()
        self.assertContains(self.client.get(one["url"]), "Miłosz wyzywa Cię na mecz do 2 wygranych")
        self.post(f"pojedynek/{one['kod']}/wynik", imie="Kasia", odpowiedzi=good)
        page = self.client.get(one["url"])
        self.assertContains(page, "Starcie wygrywa Kasia")
        self.assertContains(page, "0&nbsp;:&nbsp;1")
        self.assertContains(page, "Następne starcie zaczyna Kasia")
        # następne starcie zaczyna gracz b, w tym samym mieście
        self.assertEqual(self.duel(rewanz=one["kod"], strona="a").status_code, 400)
        self.assertEqual(self.duel(rewanz=one["kod"], strona="b", miasto="piec-miast").status_code, 400)
        start = f"/zgadnij-cene/?rewanz={one['kod']}"
        self.assertEqual(self.client.get(start).status_code, 200)
        two = self.duel(rewanz=one["kod"], strona="b", imie="Ktoś inny").json()
        self.assertRedirects(self.client.get(start), two["url"])
        self.assertEqual(self.duel(rewanz=one["kod"], strona="b").status_code, 400)
        d = Duel.objects.get(code=two["kod"])
        self.assertEqual((d.a_name, d.b_name, d.target, d.leg, d.a_before, d.b_before), ("Kasia", "Miłosz", 2, 2, 1, 0))
        self.assertContains(self.client.get(two["url"]), "Grasz jako <b>Miłosz</b>")
        # remis nie daje punktu, mecz trwa dalej także po skasowaniu starszych starć
        self.post(f"pojedynek/{two['kod']}/wynik", odpowiedzi=a_same)
        self.assertContains(self.client.get(two["url"]), "Remis, nikt nie dostaje punktu")
        Duel.objects.filter(code=one["kod"]).delete()
        three = self.duel(rewanz=two["kod"], strona="b").json()
        self.post(f"pojedynek/{three['kod']}/wynik", odpowiedzi=good)
        page = self.client.get(three["url"])
        self.assertContains(page, "Cały mecz wygrywa Kasia")
        self.assertContains(page, "0&nbsp;:&nbsp;2")
        info = self.client.get(f"/zgadnij-cene/pojedynki?kody={three['kod']}").json()["pojedynki"][0]
        self.assertEqual(info["mecz"], {"a": 0, "b": 2, "do": 2, "koniec": "b"})
        # po meczu rewanż to nowy mecz od zera
        new = Duel.objects.get(code=self.duel(rewanz=three["kod"], strona="a", do=3).json()["kod"])
        self.assertEqual((new.target, new.leg, new.a_before, new.b_before, new.b_name), (3, 1, 0, 0, ""))
        for wrong in (0, 4, "2", True, None):
            self.assertEqual(self.duel(do=wrong).status_code, 400, wrong)

    @override_settings(SITE_PUBLIC=True)
    def test_duel_rejects_bad_input(self):
        from pages.models import Duel
        hidden = [self.d[2].id] + [a.id for a in self.d[3:7]]  # d2 to szkic
        for extra in ({"gra": hidden}, {"gra": [1, 2, 3]}, {"gra": [self.d[3].id] * 5}, {"gra": "x"}, {"miasto": "nie-ma"},
                      {"odpowiedzi": [1, 2, 3, 4, 5]}, {"odpowiedzi": [True] * 5}, {"odpowiedzi": None}, {"imie": "K"},
                      {"imie": "<b>x</b>"}, {"imie": "www.spam.pl"}, {"imie": "KurWa"}, {"imie": "k u r w a"}, {"imie": "ch0j chuj"},
                      {"imie": None}, {"imie": "a" * 17}, {"imie": "12345"}):
            self.assertEqual(self.duel(**extra).status_code, 400, extra)
        self.assertEqual(Duel.objects.count(), 0)
        r = self.client.post("/zgadnij-cene/pojedynek", "{}", content_type="text/plain")
        self.assertEqual(r.status_code, 400)
        for name in ("Zażółć Gęślą", "Anna-Maria", "Kasia 2", "Jebsen", "Nazim"):
            self.assertEqual(self.post("pseudonim", imie=name).status_code, 200, name)
        self.assertEqual(self.client.get("/zgadnij-cene/pojedynek").status_code, 405)

    @override_settings(SITE_PUBLIC=True)
    def test_duel_expires(self):
        from datetime import timedelta
        from django.utils import timezone
        from pages.models import Duel
        r = self.duel().json()
        Duel.objects.update(created_at=timezone.now() - timedelta(days=31))
        page = self.client.get(r["url"])
        self.assertContains(page, "Tego pojedynku już nie ma", status_code=404)
        self.assertEqual(self.post(f"pojedynek/{r['kod']}/wynik", imie="Kasia", odpowiedzi=[13000] * 5).status_code, 400)
        call_command("purge_duels", stdout=open("/dev/null", "w"))
        self.assertEqual(Duel.objects.count(), 0)

    def test_duel_points_match_browser(self):
        from pages import duels
        self.assertEqual([duels.points(g, 10000) for g in (10000, 10100, 11250, 7500, 12500, 9001)], [100, 96, 50, 0, 0, 60])
        self.assertEqual(duels.square(75) + duels.square(50) + duels.square(1) + duels.square(0), "🟩🟨🟧⬜")

    @override_settings(SITE_PUBLIC=False)
    def test_hidden_before_launch(self):
        self.assertEqual(self.duel().status_code, 404)
        self.assertEqual(self.client.get("/zgadnij-cene/").status_code, 404)
        self.assertEqual(self.client.get("/zgadnij-cene/dane?miasto=krakow").status_code, 404)


@override_settings(SITE_PUBLIC=True)
class StreetBuildingsTests(TestCase):
    """Tabela budynków: od 10 transakcji, numer z rejestru potwierdzony w PRG, na produkcji wyłączona."""
    def setUp(self):
        from django.contrib.gis.geos import Point
        from django.core.cache import caches
        from geo.models import AddressPoint
        caches["pages"].clear()
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        city = Area.objects.create(kind="miasto", name="Kraków", slug="krakow", geom=square(0, 0, 4000), dataset=ds,
                                   name_locative="w Krakowie")
        Feed.objects.create(teryt_powiat="1261", name="Kraków", city=city, data_until=date(2026, 6, 30))
        self.st = Street.objects.create(city=city, simc="1", ulic="1", name="ulica Testowa", prefix="ul.",
                                        slug="testowa", dataset=ds)
        for i, number in enumerate(["2", "10a", "12"]):
            AddressPoint.objects.create(prg_id=f"b{i}", street=self.st, simc="1", number=number,
                                        geom=Point(10 * i, 0, srid=2180), dataset=ds)
        plan = [("10A", "Testowa", 10, 13000), ("2", "Testowa", 11, 12000), ("12", "Testowa", 9, 77001),
                ("99", "Testowa", 10, 77002), ("12", "Inna", 10, 77003)]
        for number, name, n, ppm in plan:
            for _ in range(n):
                u = unit(city, None, None, self.st, ppm)
                Unit.objects.filter(pk=u.pk).update(address_raw=f"MSC:Kraków;UL:{name};NR_PORZ:{number};NR_LOK:7654")
        PriceStat.objects.create(street=self.st, period="R24", period_start=date(2024, 7, 1),
                                 period_end=date(2026, 6, 30), n=50, median_ppm=13000, p25_ppm=12000, p75_ppm=14000,
                                 mean_ppm=13000, median_price=650000, median_area_m2=50, rules_version=1)
        Page.objects.create(path="/krakow/", kind="miasto", area=city, status="approved", eligible=True)
        Page.objects.create(path="/krakow/ulica/testowa/", kind="ulica", street=self.st, status="approved", eligible=True)

    def test_rows(self):
        from .buildings import street_buildings
        b = street_buildings(self.st, date(2026, 6, 30))
        self.assertEqual([(r["number"], r["n"], r["median"]) for r in b["rows"]], [("2", 11, 12000), ("10A", 10, 13000)])
        self.assertAlmostEqual(b["rows"][0]["diff"], -7.69, places=2)  # procenty, nie ułamek

    def test_visible_only_when_enabled(self):
        from django.core.cache import caches
        with override_settings(BUILDINGS_ENABLED=False):
            self.assertNotContains(self.client.get("/krakow/ulica/testowa/"), "Ceny według budynków")
        caches["pages"].clear()
        with override_settings(BUILDINGS_ENABLED=True):
            r = self.client.get("/krakow/ulica/testowa/")
        self.assertContains(r, "Ceny według budynków")
        for hidden in ("7654", "NR_PORZ", "77001", "77\xa0001"):
            self.assertNotContains(r, hidden)


class IndexNowTests(TestCase):
    def setUp(self):
        now = datetime.now(UTC)
        for path, status, days in (("/a/", "approved", 0), ("/b/", "approved", 5), ("/c/", "draft", 0)):
            Page.objects.create(path=path, kind="raport", status=status, eligible=True, needs_review=False,
                                approved_at=now - timedelta(days=30), eligibility_checked_at=now - timedelta(days=days))

    @override_settings(SITE_PUBLIC=True, SITE_URL="https://sprzedanoza.pl")
    def test_changed_urls_and_payload(self):
        import json
        from unittest import mock

        from django.conf import settings

        from pages import indexnow
        self.assertEqual(indexnow.urls(days=1), ["https://sprzedanoza.pl/a/"])
        self.assertIn("https://sprzedanoza.pl/b/", indexnow.urls())
        self.assertNotIn("https://sprzedanoza.pl/c/", indexnow.urls())
        with mock.patch("pages.indexnow.urllib.request.urlopen") as send:
            send.return_value.__enter__.return_value.status = 200
            call_command("indexnow", stdout=open("/dev/null", "w"))
        sent = json.loads(send.call_args.args[0].data)
        self.assertEqual((sent["host"], sent["urlList"]), ("sprzedanoza.pl", ["https://sprzedanoza.pl/a/"]))
        self.assertEqual(self.client.get(f"/{settings.INDEXNOW_KEY}.txt").content.decode(), sent["key"])
        self.assertContains(self.client.get("/sitemap.xml"),
                            f"/a/</loc><lastmod>{datetime.now(UTC).date().isoformat()}<")

    @override_settings(SITE_PUBLIC=False)
    def test_never_sends_from_private_site(self):
        from pages import indexnow
        self.assertEqual(indexnow.urls(), [])
        with self.assertRaises(RuntimeError):
            indexnow.submit(["https://sprzedanoza.pl/"])


class GuidesTests(TestCase):
    """Poradniki i „O serwisie”: do publikacji tylko w podglądzie, potem publiczne z mapą strony."""

    @classmethod
    def setUpTestData(cls):
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        for i, (name, slug, med) in enumerate((("Kraków", "krakow", 15000), ("Poznań", "poznan", 12000))):
            c = Area.objects.create(kind="miasto", name=name, slug=slug, geom=square(i * 9000, 0), dataset=ds)
            d = Area.objects.create(kind="dzielnica", name="Nowa", slug="nowa", parent=c, city=c,
                                    geom=square(i * 9000, 0), dataset=ds)
            Feed.objects.create(teryt_powiat=f"126{i}", name=name, city=c, data_until=date(2026, 9, 30))
            for path, kind, area in ((f"/{slug}/", "miasto", c), (f"/{slug}/dzielnica/nowa/", "dzielnica", d)):
                Page.objects.create(kind=kind, path=path, area=area, status="approved", eligible=True, eligibility_n=300)
            for a in (c, d):
                stat(area=a, med=med, n=300)  # stat(): mieszkanie 50 m²
                stat(area=a, med=med * 1.2, segment="size_lt35", n=40)
                big = stat(area=a, med=med, segment="size_35_50", n=90)
                PriceStat.objects.filter(pk=big.pk).update(median_area_m2=60, median_price=med * 70)
                stat(area=a, med=med * .9, segment="size_70plus", n=50)
            # +20% ogółem, wtórny −2%, bo udział nowych mieszkań wzrósł z 10% do 60%
            stat(area=d, med=med / 1.2, n=300, until=date(2025, 9, 30), start=date(2024, 10, 1))
            stat(area=d, med=med * .98, n=120, market="wtorny")
            stat(area=d, med=med * 1.1, n=180, market="pierwotny")
            stat(area=d, med=med, n=270, market="wtorny", until=date(2025, 9, 30), start=date(2024, 10, 1))
            for until, start, prim, top in ((date(2026, 9, 30), date(2025, 10, 1), 180, 170),
                                            (date(2025, 9, 30), date(2024, 10, 1), 30, 10)):
                Composition.objects.create(area=d, period="R12", period_start=start, period_end=until, n=300,
                                           n_primary=prim, n_secondary=300 - prim, n_small=40, n_large=20,
                                           n_top_address=top, median_area_m2=50, rules_version=1)

    PATHS = ("/poradniki/", "/poradniki/ile-kosztuje-kawalerka/", "/poradniki/jak-czytac-ceny-transakcyjne/",
             "/o-serwisie/")

    @override_settings(SITE_PUBLIC=True, **OPERATOR)
    def test_unpublished_hidden(self):
        from dataclasses import replace
        from unittest.mock import patch
        from pages import guides
        drafts = tuple(replace(g, published=None) for g in guides.GUIDES)
        with patch.object(guides, "GUIDES", drafts), patch.object(guides, "ABOUT_PUBLISHED", None):
            for p in self.PATHS:
                self.assertEqual(self.client.get(p).status_code, 404, p)
                self.assertNotContains(self.client.get("/metodologia/"), f'href="{p}"')
                self.assertNotIn(p.encode(), self.client.get("/sitemap.xml").content)
            self.client.force_login(get_user_model().objects.create_user("s", password="x", is_staff=True))
            for p in self.PATHS:
                self.assertContains(self.client.get(p), "noindex, follow")

    @override_settings(SITE_PUBLIC=True, **OPERATOR)
    def test_published(self):
        from dataclasses import replace
        from unittest.mock import patch
        from pages import guides
        day = date(2027, 1, 4)
        with patch.object(guides, "GUIDES", tuple(replace(g, published=day) for g in guides.GUIDES)), \
                patch.object(guides, "ABOUT_PUBLISHED", day):
            for p in self.PATHS:
                self.assertContains(self.client.get(p), "index, follow")
                self.assertContains(self.client.get("/metodologia/"), 'href="/poradniki/"')
                self.assertIn(p.encode(), self.client.get("/sitemap.xml").content)
            self.assertContains(self.client.get("/o-serwisie/"), "Miłosz Tamulewicz")
            r = self.client.get(self.PATHS[1])
            self.assertContains(r, '"datePublished": "2027-01-04"')
            self.assertContains(r, "od 720\u00a0tys. zł (Poznań) do 900\u00a0tys. zł (Kraków)")
            self.assertContains(r, f"ok. {fmt_int(15000)} zł")  # dopłata 150 tys. za 10 m² więcej
            r = self.client.get(self.PATHS[2])
            self.assertContains(r, "wzrosła tam w rok o 20%")
            self.assertContains(r, "−2,0%")
            self.assertContains(r, "rok wcześniej 10% transakcji, a teraz 60%")
            self.assertContains(r, "57% spod jednego adresu")

    def test_no_data(self):
        PriceStat.objects.all().delete()
        with self.settings(DEBUG=True):
            for p in self.PATHS[1:3]:
                self.assertEqual(self.client.get(p).status_code, 404)


class MenuTests(TestCase):
    """Rozwijane menu: tylko widoczne miasta i strony, podświetlona grupa, odświeżenie po zatwierdzeniu."""

    @classmethod
    def setUpTestData(cls):
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        for i, (name, slug, status) in enumerate((("Kraków", "krakow", "approved"), ("Poznań", "poznan", "draft"))):
            c = Area.objects.create(kind="miasto", name=name, slug=slug, geom=square(i * 9000, 0), dataset=ds)
            Feed.objects.create(teryt_powiat=f"126{i}", name=name, city=c, data_until=date(2026, 9, 30))
            Page.objects.create(kind="miasto", path=f"/{slug}/", area=c, status=status, eligible=True, eligibility_n=300)
            stat(area=c, med=15000, n=300)

    def nav(self, path):
        html = self.client.get(path).content.decode()
        return html[html.index("data-nav"):].split("</nav>")[0]

    @override_settings(SITE_PUBLIC=True)
    def test_public(self):
        nav = self.nav("/kalkulatory/koszty-zakupu/")
        self.assertIn('href="/krakow/"', nav)
        self.assertNotIn("poznan", nav)  # szkic
        self.assertNotIn("/krakow/ranking/", nav)  # nie ma takiej strony
        self.assertNotIn("/krakow/ulice/", nav)
        self.assertNotIn("/raporty/", nav)
        for p in ("rata-kredytu", "zdolnosc-kredytowa", "koszty-zakupu", "oplacalnosc-najmu"):
            self.assertIn(f'href="/kalkulatory/{p}/"', nav)
        for path, panel in (("/kalkulatory/koszty-zakupu/", "nv-kalk"), ("/krakow/", "nv-ceny"),
                            ("/metodologia/", "nv-wiedza"), ("/sprawdz-cene/", "nv-narz")):
            nav = self.nav(path)
            self.assertEqual(nav.count('class="nv on"'), 1, path)
            self.assertIn(panel, nav.split('class="nv on"')[1].split('class="nv-p')[0], path)

    @override_settings(SITE_PUBLIC=True)
    def test_refreshed_after_approval(self):
        self.assertNotIn("poznan", self.nav("/metodologia/"))
        page = Page.objects.get(path="/poznan/")
        page.status = "approved"
        page.save()
        self.assertIn('href="/poznan/"', self.nav("/metodologia/"))
