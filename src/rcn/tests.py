from datetime import date
from decimal import Decimal
from unittest import mock

from django.test import SimpleTestCase

from geo.utils import slug_pl
from rcn import wfs
from rcn.cleaning import classify
from rcn.dates import add_months, month_end

GML = b"""<?xml version='1.0' encoding="UTF-8" ?>
<wfs:FeatureCollection xmlns:ms="http://mapserver.gis.umn.edu/mapserver" xmlns:gml="http://www.opengis.net/gml/3.2"
   xmlns:wfs="http://www.opengis.net/wfs/2.0">
 <wfs:member><ms:lokale gml:id="lokale.1">
  <ms:GEOMETRIA><gml:Point srsName="urn:ogc:def:crs:EPSG::2180"><gml:pos>488259.85 634022.02</gml:pos></gml:Point></ms:GEOMETRIA>
  <ms:gid>53969066</ms:gid><ms:TERYT>1465</ms:TERYT>
  <ms:TRAN_PRZESTRZEN_NAZW>PL.PZGiK.5346.RCN</ms:TRAN_PRZESTRZEN_NAZW>
  <ms:TRAN_LOKALNY_ID_IIP>76d63aec</ms:TRAN_LOKALNY_ID_IIP>
  <ms:TRAN_WERSJA_ID gml:id="x"><gml:timePosition>2026-09-03T13:05:00Z</gml:timePosition></ms:TRAN_WERSJA_ID>
  <ms:TRAN_RODZAJ_TRANS>wolnyRynek</ms:TRAN_RODZAJ_TRANS><ms:TRAN_CENA_BRUTTO>640000</ms:TRAN_CENA_BRUTTO>
  <ms:TRAN_VAT></ms:TRAN_VAT>
  <ms:DOK_OZNACZENIE>7584/2026</ms:DOK_OZNACZENIE>
  <ms:DOK_DATA gml:id="y"><gml:timePosition>2026-03-27</gml:timePosition></ms:DOK_DATA>
  <ms:DOK_TWORCA>JAN KOWALSKI</ms:DOK_TWORCA>
  <ms:LOK_ID_LOKALU>146518_8.0307.46_BUD.26_LOK</ms:LOK_ID_LOKALU><ms:LOK_POW_UZYT>34.2</ms:LOK_POW_UZYT>
 </ms:lokale></wfs:member>
</wfs:FeatureCollection>"""


class WfsParseTests(SimpleTestCase):
    def test_parse_and_axis_order(self):
        (rec,) = wfs.parse_features(GML)
        self.assertEqual(rec["N_2180"], "488259.85")  # urn EPSG::2180: northing pierwszy
        self.assertEqual(rec["E_2180"], "634022.02")
        self.assertEqual(rec["DOK_DATA"], "2026-03-27")
        self.assertEqual(rec["TRAN_WERSJA_ID"], "2026-09-03T13:05:00Z")
        self.assertEqual(wfs.object_id(rec, "lokale"), "146518_8.0307.46_BUD.26_LOK")

    def test_strip_payload_drops_sensitive_and_empty(self):
        (rec,) = wfs.parse_features(GML)
        p = wfs.strip_payload(rec)
        self.assertNotIn("DOK_TWORCA", p)
        self.assertNotIn("DOK_OZNACZENIE", p)
        self.assertNotIn("TRAN_VAT", p)  # puste
        self.assertNotIn("gid", p)
        self.assertEqual(wfs.payload_hash(p), wfs.payload_hash(dict(reversed(list(p.items())))))

    def test_filter_contains_dates(self):
        f = wfs.build_filter("1261", "2025-01-01", "2026-01-01")
        self.assertIn("<fes:Literal>1261</fes:Literal>", f)
        self.assertIn("PropertyIsLessThan", f)


class CleaningTests(SimpleTestCase):
    base = dict(tran_type="wolnyRynek", function="mieszkalna", share="1/1", area_m2="50", unit_price="600000",
                tran_price="600000", units_count=1, residential_units_count=1, has_geometry=True)

    def test_clean_single_unit(self):
        r = classify(**self.base)
        self.assertTrue(r.is_clean)
        self.assertEqual(r.ppm, Decimal("12000.00"))
        self.assertEqual(r.price_basis, "unit")

    def test_transaction_price_fallback(self):
        r = classify(**{**self.base, "unit_price": ""})
        self.assertTrue(r.is_clean)
        self.assertEqual(r.price_basis, "transaction")

    def test_flat_with_garage_is_kept(self):
        r = classify(**{**self.base, "units_count": 2, "residential_units_count": 1, "tran_price": "700000"})
        self.assertTrue(r.is_clean)
        self.assertEqual(r.ppm, Decimal("12000.00"))  # cena lokalu, nie całej transakcji

    def test_multi_without_unit_price_excluded(self):
        r = classify(**{**self.base, "units_count": 2, "unit_price": ""})
        self.assertEqual(r.exclusion, "multi_unit")

    def test_two_flats_excluded(self):
        r = classify(**{**self.base, "units_count": 2, "residential_units_count": 2})
        self.assertEqual(r.exclusion, "multi_unit")

    def test_exclusion_order(self):
        self.assertEqual(classify(**{**self.base, "removed": True}).exclusion, "removed_at_source")
        self.assertEqual(classify(**{**self.base, "tran_type": "sprzedazZBonifikata"}).exclusion, "not_free_market")
        self.assertEqual(classify(**{**self.base, "function": "garaz"}).exclusion, "non_residential")
        self.assertEqual(classify(**{**self.base, "share": "1/2"}).exclusion, "fractional_share")
        self.assertEqual(classify(**{**self.base, "area_m2": "300"}).exclusion, "area_out_of_range")
        self.assertEqual(classify(**{**self.base, "area_m2": ""}).exclusion, "no_area")
        self.assertEqual(classify(**{**self.base, "unit_price": "", "tran_price": ""}).exclusion, "no_price")
        self.assertEqual(classify(**{**self.base, "unit_price": "50000"}).exclusion, "ppm_out_of_range")
        self.assertEqual(classify(**{**self.base, "has_geometry": False}).exclusion, "no_geometry")


class UtilTests(SimpleTestCase):
    def test_slug_pl(self):
        self.assertEqual(slug_pl("Łagiewniki-Borek Fałęcki"), "lagiewniki-borek-falecki")
        self.assertEqual(slug_pl("Św. Łazarz"), "sw-lazarz")
        self.assertEqual(slug_pl("Orunia–Św. Wojciech–Lipce"), "orunia-sw-wojciech-lipce")

    def test_dates(self):
        self.assertEqual(add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(add_months(date(2026, 1, 1), -12), date(2025, 1, 1))
        self.assertEqual(month_end(date(2024, 2, 10)), date(2024, 2, 29))


GML_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<gml:FeatureCollection xmlns:rcn="https://geoportal.gov.pl/schemas/rcn/1.5" xmlns:gml="http://www.opengis.net/gml/3.2"
  xmlns:xlink="http://www.w3.org/1999/xlink" gml:id="fc">
<gml:featureMember><rcn:RCN_Transakcja gml:id="T1">
  <rcn:IdRCN><rcn:RCN_IdentyfikatorIIP><rcn:przestrzenNazw>PL.PZGiK.0000.RCiWN</rcn:przestrzenNazw>
  <rcn:lokalnyId>abc</rcn:lokalnyId><rcn:wersjaId>2026-10-01T10:00:00</rcn:wersjaId></rcn:RCN_IdentyfikatorIIP></rcn:IdRCN>
  <rcn:oznaczenieTransakcji>1</rcn:oznaczenieTransakcji><rcn:rodzajTransakcji>1</rcn:rodzajTransakcji>
  <rcn:rodzajRynku>2</rcn:rodzajRynku><rcn:stronaSprzedajaca>3</rcn:stronaSprzedajaca>
  <rcn:stronaKupujaca>3</rcn:stronaKupujaca><rcn:cenaTransakcjiBrutto>508000.00</rcn:cenaTransakcjiBrutto>
  <rcn:podstawaPrawna xlink:href="D1"/><rcn:nieruchomosc xlink:href="N1"/>
</rcn:RCN_Transakcja></gml:featureMember>
<gml:featureMember><rcn:RCN_Dokument gml:id="D1"><rcn:oznaczenieDokumentu>1/2026</rcn:oznaczenieDokumentu>
  <rcn:dataSporzadzeniaDokumentu>2026-09-15</rcn:dataSporzadzeniaDokumentu>
  <rcn:tworcaDokumentu>NOTARIUSZ</rcn:tworcaDokumentu></rcn:RCN_Dokument></gml:featureMember>
<gml:featureMember><rcn:RCN_Nieruchomosc gml:id="N1"><rcn:rodzajNieruchomosci>4</rcn:rodzajNieruchomosci>
  <rcn:rodzajPrawaDoNieruchomosci>3</rcn:rodzajPrawaDoNieruchomosci>
  <rcn:udzialWPrawieDoNieruchomosci>1/1</rcn:udzialWPrawieDoNieruchomosci>
  <rcn:cenaNieruchomosciBrutto>508000.00</rcn:cenaNieruchomosciBrutto><rcn:lokal xlink:href="L1"/>
</rcn:RCN_Nieruchomosc></gml:featureMember>
<gml:featureMember><rcn:RCN_Lokal gml:id="L1"><rcn:idLokalu>226101_1.0091.91_BUD.76_LOK</rcn:idLokalu>
  <rcn:georeferencja><gml:Point gml:id="p" srsName="urn:ogc:def:crs:EPSG::2177">
  <gml:pos>6025237.21 6543475.69</gml:pos></gml:Point></rcn:georeferencja>
  <rcn:funkcjaLokalu>1</rcn:funkcjaLokalu><rcn:liczbaIzb>3</rcn:liczbaIzb><rcn:nrKondygnacji>3</rcn:nrKondygnacji>
  <rcn:powUzytkowaLokalu uom="m2">51.50</rcn:powUzytkowaLokalu><rcn:cenaLokaluBrutto>508000.00</rcn:cenaLokaluBrutto>
  <rcn:adresBudynkuZLokalem xlink:href="A1"/></rcn:RCN_Lokal></gml:featureMember>
<gml:featureMember><rcn:RCN_Adres gml:id="A1"><rcn:miejscowosc>Gdańsk</rcn:miejscowosc>
  <rcn:ulica>Przemyska</rcn:ulica><rcn:numerPorzadkowy>37B</rcn:numerPorzadkowy></rcn:RCN_Adres></gml:featureMember>
</gml:FeatureCollection>"""


class GmlParseTests(SimpleTestCase):
    def test_flattens_to_wfs_fields(self):
        import io
        from rcn import gml
        [r] = gml.parse(io.BytesIO(GML_SAMPLE.encode()), "2261")
        self.assertEqual((r["TRAN_LOKALNY_ID_IIP"], r["LOK_ID_LOKALU"]), ("abc", "226101_1.0091.91_BUD.76_LOK"))
        self.assertEqual((r["TRAN_RODZAJ_TRANS"], r["TRAN_RODZAJ_RYNKU"], r["TRAN_KUPUJACY"]),
                         ("wolnyRynek", "rynekWtorny", "osobaFizyczna"))
        self.assertEqual((r["NIER_RODZAJ"], r["NIER_PRAWO"], r["LOK_FUNKCJA"]),
                         ("nieruchomoscLokalowa", "wlasnoscLokaluWrazZPrawemZwiazanym", "mieszkalna"))
        self.assertEqual((r["TRAN_CENA_BRUTTO"], r["LOK_POW_UZYT"], r["DOK_DATA"]), ("508000", "51.5", "2026-09-15"))
        self.assertEqual(r["LOK_ADRES"], "MSC:Gdańsk;UL:Przemyska;NR_PORZ:37B")
        self.assertNotIn("DOK_TWORCA", r)
        # EPSG:2177 (N, E) -> EPSG:2180; ten sam lokal w WFS GUGiK: E 478478.805442, N 721327.691249
        self.assertAlmostEqual(float(r["E_2180"]), 478478.8054, places=2)
        self.assertAlmostEqual(float(r["N_2180"]), 721327.6912, places=2)

    def test_skips_transaction_without_document(self):
        import io
        from rcn import gml
        self.assertEqual(gml.parse(io.BytesIO(GML_SAMPLE.replace('xlink:href="D1"', 'xlink:href="X"').encode()), "2261"), [])


HITS = b'<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" numberMatched="7"/>'
BUSY = (b'<ows:ExceptionReport xmlns:ows="http://www.opengis.net/ows/1.1"><ows:Exception>'
        b'<ows:ExceptionText>msPostGISLayerOpen(): Query error</ows:ExceptionText></ows:Exception></ows:ExceptionReport>')
EMPTY = b'<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0"/>'


@mock.patch("rcn.wfs.time.sleep")
class WfsBadReplyTests(SimpleTestCase):
    """Przeciążona usługa odpowiada kodem 200 bez wyniku (21.12.2026 przerwało to aktualizację wszystkich miast)."""

    def test_count_retries_until_number(self, sleep):
        with mock.patch("rcn.wfs._get", side_effect=[BUSY, b"<html", EMPTY, HITS]):
            self.assertEqual(wfs.count_hits("lokale", "1261"), 7)
        self.assertEqual(sleep.call_count, 3)

    def test_count_gives_reason(self, sleep):
        with mock.patch("rcn.wfs._get", return_value=BUSY), self.assertRaisesMessage(RuntimeError, "Query error"):
            wfs.count_hits("lokale", "1261")

    def test_short_page_is_retried_and_best_kept(self, sleep):
        with mock.patch("rcn.wfs._get", side_effect=[EMPTY, GML]) as get:
            self.assertEqual(len(wfs.fetch_page("lokale", "1465", None, None, 0, expected=1)), 1)
            self.assertEqual(get.call_count, 2)
        with mock.patch("rcn.wfs._get", side_effect=[GML, EMPTY, BUSY]):  # rekordy, których usługa nigdy nie wydaje
            self.assertEqual(len(wfs.fetch_page("lokale", "1465", None, None, 0, expected=2)), 1)
        with mock.patch("rcn.wfs._get", return_value=BUSY), self.assertRaises(RuntimeError):
            wfs.fetch_page("lokale", "1465", None, None, 0, expected=1)
