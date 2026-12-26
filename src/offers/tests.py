import tempfile
from collections import Counter
from datetime import date
from decimal import Decimal
from io import StringIO
from pathlib import Path
from unittest import mock

from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from geo.models import SRID, Area, Dataset

from . import ingest, parsing, portal
from .management.commands.update_offers import TEMPORARY, Command
from .models import Offer, OfferPrice, Source

HEAD = ("Firma;Miejscowość adresu siedziby;Gmina lokalizacji przedsięwzięcia deweloperskiego lub zadania inwestycyjnego;"
        "Miejscowość lokalizacji przedsięwzięcia deweloperskiego lub zadania inwestycyjnego;"
        "Ulica lokalizacji przedsięwzięcia deweloperskiego lub zadania inwestycyjnego;"
        "Numer nieruchomości lokalizacji przedsięwzięcia deweloperskiego lub zadania inwestycyjnego;"
        "Długość geograficzna punktu;Szerokość geograficzna punktu;Rodzaj nieruchomości;"
        "Identyfikator lokalu mieszkalnego albo domu jednorodzinnego;"
        "Cena 1 m² powierzchni użytkowej lokalu mieszkalnego albo domu jednorodzinnego;"
        "Data i czas, od których obowiązuje cena 1 m² powierzchni użytkowej;"
        "Cena lokalu mieszkalnego albo domu jednorodzinnego lub ich części będących przedmiotem umowy;"
        "Cena pomieszczenia przynależnego;"
        "Identyfikator lokalu mieszkalnego albo domu jednorodzinnego dla pomieszczenia przynależnego")


def csv_file(*lines):
    return ("\ufeff" + "\n".join((HEAD, *lines))).encode()


def flat(unit="1A", m2="15 000,50", total="750025,00", since="2026-12-20", city="KRAKÓW", kind="Lokal mieszkalny",
         xy="20,05;50,06"):
    return f"Dom sp. z o.o.;Katowice;{city};{city};ul. Długa;5;{xy};{kind};{unit};{m2};{since};{total};X;X"


class FakeArea:
    pk = 1


CITY = {"krakow": FakeArea}
BBOX = {1: (19.79, 49.96, 20.22, 50.13)}


def read(data):
    return parsing.units(parsing.rows(data), CITY, BBOX)


class ParsingTests(SimpleTestCase):
    def test_common_format(self):
        units, no_id = read(csv_file(flat(), flat("2B", city="Katowice"), flat("X"), flat("G1", kind="Garaż")))
        self.assertEqual(list(units), ["dluga|5|1a"])
        u = units["dluga|5|1a"]
        self.assertEqual((u["price_m2"], u["price_total"]), (Decimal("15000.50"), Decimal("750025.00")))
        self.assertEqual((u["lat"], u["lon"], no_id), (50.06, 20.05, 1))

    def test_swapped_coordinates_and_outside_city(self):
        self.assertEqual(read(csv_file(flat(xy="50,06;20,05")))[0]["dluga|5|1a"]["lat"], 50.06)
        self.assertIsNone(read(csv_file(flat(xy="19,00;52,00")))[0]["dluga|5|1a"]["lat"])

    def test_repeated_unit_keeps_newest_price(self):
        for lines in ((flat(m2="14000"), flat(m2="13000", since="2026-11-01")),
                      (flat(m2="13000", since="01.11.2026"), flat(m2="14000"))):
            self.assertEqual(read(csv_file(*lines))[0]["dluga|5|1a"]["price_m2"], 14000)

    def test_storage_priced_as_flat_is_skipped(self):
        self.assertEqual(read(csv_file(flat(m2="60000", total="300000")))[0], {})

    def test_json_uses_last_day(self):
        day = lambda p: ('{"L1": {"lokalizacja_przedsiewziecia_miejscowosc": "Kraków", "dane_lokalu_identyfikator_lokalu":'  # noqa: E731
                         f' "L1", "dane_lokalu_cena_m2_powierzchni": "{p}", "dane_lokalu_cena_lokalu_lub_czesci": "900000"}}}}')
        data = f'{{"2026.12.22": {day(16000)}, "2026.12.23": {day(15500)}}}'.encode()
        self.assertEqual([u["price_m2"] for u in read(data)[0].values()], [15500])

    def test_same_flat_in_two_formats(self):
        u = lambda total=500000: {"price_m2": 15000, "price_total": total}  # noqa: E731
        uid = " 53d4b1b6 7d13 4fbb 8a97 5c3d55f89921"
        self.assertEqual(list(parsing.drop_twins({"dluga|5|d3": u(), "dluga|5|d3" + uid: u(), "dluga||d3": u()})),
                         ["dluga|5|d3" + uid])
        self.assertEqual(len(parsing.drop_twins({"dluga|5|d3" + uid: u(), "dluga|7 9|d3" + uid: u()})), 1)
        self.assertEqual(len(parsing.drop_twins({"dluga|5|1": u(), "dluga|7|1": u(), "dluga|5|2": u()})), 3)

    def test_unreadable(self):
        for data in (b"", b"<!doctype html><html></html>", b"%PDF-1.7", b"a;b\n1;2",
                     b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><x/>'):
            with self.assertRaises(parsing.Unreadable):
                parsing.rows(data)

    def test_private_addresses_are_refused(self):
        for url in ("http://127.0.0.1/x", "http://169.254.169.254/latest", "file:///etc/passwd", "http://10.0.0.1/a.csv"):
            with self.assertRaises(portal.PortalError):
                portal._check(url)


class IngestTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # kwadrat wokół Krakowa w EPSG:2180
        ds = Dataset.objects.create(code="t", name="t", licence="x", attribution="x", publication_allowed=True)
        cls.city = Area.objects.create(kind="miasto", name="Kraków", slug="krakow", dataset=ds, geom=MultiPolygon(
            Polygon.from_bbox((555000, 233000, 585000, 255000)), srid=SRID))

    def setUp(self):
        self.src = Source.objects.create(dataset_id=1, title="Ceny", modified=timezone.now().replace(microsecond=0))

    def units(self, prices, prefix="u"):
        return {f"dluga|5|{prefix}{i}": {"city": self.city, "street": "Długa", "number": "5", "unit": f"{prefix}{i}",
                                         "kind": "", "lat": None, "lon": None, "since": "", "price_m2": Decimal(p),
                                         "price_total": Decimal(p) * 50} for i, p in prices.items()}

    def apply(self, day, prices, **kw):
        return ingest.apply(self.src, self.units(prices, kw.pop("prefix", "u")), date(2026, 12, day), **kw)

    def test_price_history(self):
        self.apply(1, {1: 15000, 2: 16000})
        n = self.apply(2, {1: 14500, 2: 16000})
        self.assertEqual((n["price_down"], n["price_up"], n["new"]), (1, 0, 0))
        self.assertEqual(list(OfferPrice.objects.filter(offer__unit="u1").order_by("date").values_list("price_m2", flat=True)),
                         [15000, 14500])
        self.assertEqual(OfferPrice.objects.count(), 3)

    def test_gone_after_two_files_and_return(self):
        self.apply(1, {1: 15000, 2: 16000, 3: 17000})
        self.apply(2, {1: 15000, 2: 16000})
        self.assertIsNone(Offer.objects.get(unit="u3").gone_on)
        self.apply(3, {1: 15000, 2: 16000})
        self.assertEqual(Offer.objects.get(unit="u3").gone_on, date(2026, 12, 3))
        self.assertEqual(self.apply(4, {1: 15000, 2: 16000, 3: 17000})["returned"], 1)
        self.assertIsNone(Offer.objects.get(unit="u3").gone_on)

    def test_renumbered_units_keep_history(self):
        self.apply(1, {1: 15000, 2: 16000})
        n = self.apply(2, {1: 15000, 2: 16000}, prefix="nowy-")
        self.assertEqual((n["renamed"], n["new"], Offer.objects.count()), (2, 0, 2))
        self.assertEqual(Offer.objects.get(unit="nowy-1").first_seen, date(2026, 12, 1))

    def test_changed_address_keeps_history_even_when_price_changes(self):
        self.apply(1, {1: 15000, 2: 15000})
        new = {k.replace("dluga|5", "dluga|5 7"): u for k, u in self.units({1: 14000, 2: 15000}).items()}
        n = ingest.apply(self.src, new, date(2026, 12, 2))
        self.assertEqual((n["renamed"], n["price_down"], Offer.objects.count()), (2, 1, 2))

    def test_unmatched_renumbering_is_not_counted_as_gone(self):
        self.apply(1, {i: 15000 for i in range(8)})
        n = self.apply(2, {i: 15000 for i in range(8)}, prefix="nowy-")
        self.assertEqual((n["renumbered"], n["gone"]), (8, 0))
        self.assertEqual(Offer.objects.filter(gone_on=None).count(), 8)

    def test_missing_total_is_not_a_price_change(self):
        self.apply(1, {1: 15000})
        units = self.units({1: 15000})
        units["dluga|5|u1"]["price_total"] = None
        ingest.apply(self.src, units, date(2026, 12, 2))
        self.assertEqual((OfferPrice.objects.count(), Offer.objects.get().price_total), (1, 750000))

    def test_incomplete_file_does_not_remove_offers(self):
        full = {i: 15000 + i for i in range(20)}
        self.apply(1, full)
        for day in (2, 3):
            self.assertEqual(self.apply(day, {0: 15000})["suspicious"], 1)
        self.assertEqual(Offer.objects.filter(missing=0).count(), 20)
        for day in (4, 5):  # brak trwa – to jednak prawda
            self.apply(day, {0: 15000})
        self.assertEqual(Offer.objects.filter(gone_on=None).count(), 1)

    @override_settings(OFFERS_CITIES=["krakow"], OFFERS_RAW_DIR="")
    def test_command(self):
        other = Source.objects.create(dataset_id=2, title="Ceny", modified=timezone.now())
        broken = Source.objects.create(dataset_id=3, title="Ceny", modified=timezone.now())
        files = {1: csv_file(flat()), 2: csv_file(flat(city="Katowice")), 3: b"%PDF"}
        run = lambda: call_command("update_offers", "--no-discover", "--workers", "1", stdout=StringIO(), stderr=StringIO())  # noqa: E731
        with mock.patch.object(portal, "files_by_day", lambda i: [("2026-12-24", [(i, str(i))])]), \
                mock.patch.object(portal, "fetch", lambda url: files[int(url)]):
            run()
            run()
        for s in (self.src, other, broken):
            s.refresh_from_db()
        self.assertEqual([self.src.scope, other.scope, broken.scope], ["yes", "no", "unknown"])
        self.assertIn("Unreadable", broken.error)
        self.assertEqual((Offer.objects.count(), OfferPrice.objects.count(), self.src.file_date),
                         (1, 1, date(2026, 12, 24)))

    @override_settings(OFFERS_CITIES=["krakow"], OFFERS_RAW_DIR="", OFFERS_HISTORY_FROM="2026-12-01")
    def test_history_is_filled_in_and_gaps_are_caught_up(self):
        files = {"a": csv_file(flat(m2="16000")), "b": csv_file(flat(m2="15000")), "c": csv_file(flat(m2="14000"))}
        days = [("2026-11-30", [(1, "a")]), ("2026-12-01", [(2, "a")]), ("2026-12-02", [(3, "brak")]),
                ("2026-12-03", [(4, "b")]), ("2026-12-04", [(5, "b")])]

        def fetch(url):
            if url == "brak":
                raise portal.PortalError("HTTP 404")
            return files[url]
        run = lambda: call_command("update_offers", "--no-discover", "--workers", "1", stdout=StringIO(), stderr=StringIO())  # noqa: E731
        hist = lambda: [(p.date.day, int(p.price_m2)) for p in OfferPrice.objects.order_by("date")]  # noqa: E731
        with mock.patch.object(portal, "files_by_day", lambda i: days), mock.patch.object(portal, "fetch", fetch):
            run()
            self.assertEqual(hist(), [(1, 16000), (3, 15000)])
            days += [("2026-12-05", [(6, "c")]), ("2026-12-06", [(7, "b")])]
            run()
        self.assertEqual(hist(), [(1, 16000), (3, 15000), (5, 14000), (6, 15000)])
        o = Offer.objects.get()
        self.assertEqual((o.first_seen, o.last_seen), (date(2026, 12, 1), date(2026, 12, 6)))

    def test_rebuild_from_saved_files(self):
        with tempfile.TemporaryDirectory() as d, \
                override_settings(OFFERS_CITIES=["krakow"], OFFERS_RAW_DIR=d):
            for day, m2 in ((1, "15000"), (2, "15000"), (3, "14000")):
                Command().keep(1, day, date(2026, 12, day), csv_file(flat(m2=m2)))
            self.apply(1, {7: 9000})
            call_command("rebuild_offers", stdout=StringIO())
        self.assertEqual([(p.date.day, int(p.price_m2)) for p in OfferPrice.objects.order_by("date")], [(1, 15000), (3, 14000)])

    def test_export_and_import(self):
        self.apply(1, {i: 15000 + i for i in range(6)})
        self.apply(2, {i: 14000 + i for i in range(6)})
        state = lambda: (list(Source.objects.values()), list(Offer.objects.order_by("pk").values()),  # noqa: E731
                         list(OfferPrice.objects.order_by("pk").values()))
        before = state()
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "o.gz")
            call_command("export_offers", path, stdout=StringIO())
            Offer.objects.filter(unit="u1").delete()
            call_command("import_offers", path, stdout=StringIO())
            self.assertEqual(state(), before)
            self.apply(3, {i: 14000 + i for i in range(20)})  # po imporcie numeracja musi iść dalej
            with self.assertRaises(CommandError):
                call_command("import_offers", path, stdout=StringIO())
            self.assertEqual(Offer.objects.count(), 20)

    @override_settings(OFFERS_CITIES=["krakow"])
    def test_command_fails_without_developer_list(self):
        Source.objects.all().delete()
        with mock.patch.object(portal, "fetch", side_effect=portal.PortalError("timeout")), \
                self.assertRaises(CommandError):
            call_command("update_offers", stdout=StringIO(), stderr=StringIO())

    @override_settings(OFFERS_CITIES=["krakow"], OFFERS_RAW_DIR="")
    def test_second_try_for_temporary_errors(self):
        """Portal potrafi chwilowo nie wydać świeżych plików (HTTP 302); 404 i zły format powtórki nie dostają."""
        for i in (1, 2, 3):
            Source.objects.update_or_create(dataset_id=i, defaults={"scope": Source.Scope.YES, "modified": timezone.now()})
        good, calls, out = csv_file(flat()), Counter(), StringIO()

        def fetch(url):
            calls[url] += 1
            if url == "2":
                raise portal.PortalError("HTTP 404")
            if url == "1" and calls[url] == 1:
                raise portal.PortalError("HTTP 302")
            return good

        with mock.patch.object(portal, "files_by_day", lambda i: [("2026-12-25", [(i, str(i))])]), \
                mock.patch.object(portal, "fetch", fetch):
            call_command("update_offers", "--no-discover", "--workers", "1", stdout=out, stderr=StringIO())
        self.assertEqual((calls["1"], calls["2"], calls["3"]), (2, 1, 1))
        self.assertIn("Druga próba: 1 zbiorów, nadal z błędem portalu 0", out.getvalue())
        self.assertIn("znane błąd 1, znane ok 2", out.getvalue())
        self.assertEqual(Source.objects.get(dataset_id=1).error, "")
        for text, retry in (("PortalError: HTTP 503", True), ("PortalError: URLError: <urlopen error timed out>", True),
                            ("PortalError: TimeoutError: The read", True), ("PortalError: IncompleteRead", True),
                            ("Unreadable: plik 1: PortalError HTTP 302", True), ("PortalError: zbiór bez plików", False),
                            ("Unreadable: plik 1: Unreadable stary format XLS", False), ("PortalError: HTTP 404", False)):
            self.assertEqual(bool(TEMPORARY.search(text)), retry, text)

    @override_settings(OFFERS_CITIES=["krakow"])
    def test_command_fails_when_portal_is_down(self):
        with mock.patch.object(portal, "files_by_day", side_effect=portal.PortalError("HTTP 503")), \
                self.assertRaises(CommandError):
            call_command("update_offers", "--no-discover", "--workers", "1", stdout=StringIO(), stderr=StringIO())
