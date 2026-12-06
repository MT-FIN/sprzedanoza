from datetime import date
from decimal import Decimal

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

    def test_dates(self):
        self.assertEqual(add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(add_months(date(2026, 1, 1), -12), date(2025, 1, 1))
        self.assertEqual(month_end(date(2024, 2, 10)), date(2024, 2, 29))
