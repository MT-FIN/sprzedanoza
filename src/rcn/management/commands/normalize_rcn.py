"""RawRecord -> Transaction + Unit (zawsze cała transakcja naraz), z regułą czyszczenia."""
import time
from decimal import Decimal

from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date

from rcn.cleaning import classify, to_decimal
from rcn.models import RULES_VERSION, Feed, RawRecord, Transaction, Unit

MARKETS = {"rynekPierwotny": "pierwotny", "rynekWtorny": "wtorny"}
TYPES = {c.value for c in Transaction.Type}
PARTIES = {c.value for c in Transaction.Party}
FUNCTIONS = {c.value for c in Unit.Function}
Q2 = Decimal("0.01")

TX_FIELDS = ["feed", "version_ts", "doc_date", "type", "market", "market_source", "seller", "buyer", "price_gross",
             "vat", "property_kind", "right_type", "units_count", "residential_units_count"]
UNIT_FIELDS = ["transaction", "lok_id", "function", "rooms", "floor", "area_m2", "aux_area_m2", "price_gross", "share",
               "address_raw", "geom", "city", "doc_date", "market", "market_source", "address_point", "street",
               "geocode_method", "geocode_distance_m", "ppm", "price_basis", "is_clean", "exclusion", "rules_version"]


def dec(v):
    d = to_decimal(v)
    return d.quantize(Q2) if d is not None else None


def int_or_none(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


class Command(BaseCommand):
    help = "Normalizuje RawRecord do Transaction/Unit i przelicza regułę czyszczenia."

    def add_arguments(self, p):
        p.add_argument("--teryt", required=True)
        p.add_argument("--all", action="store_true", help="przelicz wszystko (np. po zmianie RULES_VERSION)")
        p.add_argument("--batch", type=int, default=3000, help="transakcji na partię")

    def handle(self, *args, **o):
        feed = Feed.objects.select_related("city").get(teryt_powiat=o["teryt"])
        if not feed.city_id:
            raise CommandError("Zasilanie bez miasta.")
        raws = RawRecord.objects.filter(feed=feed, layer="lokale")
        if not o["all"]:
            stale = set(Unit.objects.filter(transaction__feed=feed, rules_version__lt=RULES_VERSION)
                        .values_list("transaction__namespace", "transaction__local_id"))
            pending = set(raws.filter(normalized_at__isnull=True).values_list("namespace", "tran_local_id"))
            keys = sorted(pending | stale)
        else:
            keys = sorted(set(raws.values_list("namespace", "tran_local_id")))
        self.stdout.write(f"Transakcji do normalizacji: {len(keys)}")
        t0 = time.time()
        for i in range(0, len(keys), o["batch"]):
            self.process(feed, keys[i:i + o["batch"]])
            self.stdout.write(f"  {min(i + o['batch'], len(keys))}/{len(keys)} ({time.time() - t0:.0f}s)")

    @transaction.atomic
    def process(self, feed, keys):
        tids = {k[1] for k in keys}
        wanted = set(keys)
        groups = {}
        for r in RawRecord.objects.filter(feed=feed, layer="lokale", tran_local_id__in=tids):
            if (r.namespace, r.tran_local_id) in wanted:
                groups.setdefault((r.namespace, r.tran_local_id), []).append(r)

        tx_objs, unit_specs = [], []
        for (ns, tid), group in groups.items():
            active = [r for r in group if r.removed_at is None]
            base = (active or group)[0].payload
            residential = sum(1 for r in active if r.payload.get("LOK_FUNKCJA") == "mieszkalna")
            market = MARKETS.get(base.get("TRAN_RODZAJ_RYNKU"))
            doc_date = parse_date(base.get("DOK_DATA", "")[:10])
            tx = Transaction(
                feed=feed, namespace=ns, local_id=tid, version_ts=group[0].version_ts, doc_date=doc_date,
                type=base.get("TRAN_RODZAJ_TRANS") if base.get("TRAN_RODZAJ_TRANS") in TYPES else "inna",
                market=market, market_source="rcn" if market else "unknown",
                seller=base.get("TRAN_SPRZEDAJACY") if base.get("TRAN_SPRZEDAJACY") in PARTIES else "",
                buyer=base.get("TRAN_KUPUJACY") if base.get("TRAN_KUPUJACY") in PARTIES else "",
                price_gross=dec(base.get("TRAN_CENA_BRUTTO")), vat=dec(base.get("TRAN_VAT")),
                property_kind=base.get("NIER_RODZAJ", ""), right_type=base.get("NIER_PRAWO", ""),
                units_count=max(len(active), 1), residential_units_count=residential)
            tx_objs.append(tx)
            unit_specs.append((tx, group, len(active), residential))

        Transaction.objects.bulk_create(tx_objs, batch_size=2000, update_conflicts=True,
                                        unique_fields=["namespace", "local_id"], update_fields=TX_FIELDS)
        units = []
        for tx, group, n_active, residential in unit_specs:
            for r in group:
                p = r.payload
                geom = Point(float(p["E_2180"]), float(p["N_2180"]), srid=2180) if p.get("N_2180") else None
                fn = p.get("LOK_FUNKCJA", "")
                res = classify(tran_type=tx.type, function=fn, share=p.get("NIER_UDZIAL", ""),
                               area_m2=p.get("LOK_POW_UZYT"), unit_price=p.get("LOK_CENA_BRUTTO"),
                               tran_price=p.get("TRAN_CENA_BRUTTO"), units_count=n_active,
                               residential_units_count=residential, has_geometry=geom is not None,
                               removed=r.removed_at is not None)
                units.append(Unit(
                    transaction=tx, raw=r, lok_id=r.object_id, function=fn if fn in FUNCTIONS else "inna",
                    rooms=int_or_none(p.get("LOK_LICZBA_IZB")), floor=int_or_none(p.get("LOK_NR_KOND")),
                    area_m2=dec(p.get("LOK_POW_UZYT")), aux_area_m2=dec(p.get("LOK_POW_PRZYN")),
                    price_gross=dec(p.get("LOK_CENA_BRUTTO")), share=p.get("NIER_UDZIAL", "")[:30],
                    address_raw=p.get("LOK_ADRES", "")[:300], geom=geom, city_id=feed.city_id, doc_date=tx.doc_date,
                    market=tx.market, market_source=tx.market_source,
                    address_point=None, street=None, geocode_method="none", geocode_distance_m=None,  # do ponownego geokodowania
                    ppm=res.ppm, price_basis=res.price_basis, is_clean=res.is_clean, exclusion=res.exclusion,
                    rules_version=RULES_VERSION))
        Unit.objects.bulk_create(units, batch_size=2000, update_conflicts=True, unique_fields=["raw"],
                                 update_fields=UNIT_FIELDS)
        RawRecord.objects.filter(id__in=[r.id for g in groups.values() for r in g]).update(normalized_at=timezone.now())
