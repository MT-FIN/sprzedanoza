"""Pobiera rekordy RCN z WFS do rcn.RawRecord (upsert po kluczu naturalnym) w oknach rocznych.

Okno z kompletnym pobraniem (fetched == hits) służy też do wykrywania rekordów usuniętych ze źródła:
brak w 2 kolejnych pełnych przebiegach -> removed_at.
"""
import time
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from geo.models import Area
from rcn import wfs
from rcn.dates import add_months
from rcn.models import Feed, ImportRun, RawRecord


def year_windows(d_from: date, d_to: date):
    cur = d_from
    while cur < d_to:
        nxt = min(date(cur.year + 1, 1, 1), d_to)
        yield cur, nxt
        cur = nxt


class Command(BaseCommand):
    help = "Import RCN (WFS GUGiK) dla powiatu do RawRecord."

    def add_arguments(self, p):
        p.add_argument("--teryt", required=True, help="TERYT powiatu, np. 1261")
        p.add_argument("--city", help="slug miasta (geo.Area) do powiązania z zasilaniem")
        p.add_argument("--from", dest="date_from", help="RRRR-MM-DD; domyślnie 12 mies. przed data_until albo 2000-01-01")
        p.add_argument("--to", dest="date_to", help="RRRR-MM-DD (wyłącznie); domyślnie pierwszy dzień przyszłego miesiąca")
        p.add_argument("--layer", default="lokale", choices=["lokale"])

    def handle(self, *args, **o):
        feed, _ = Feed.objects.get_or_create(teryt_powiat=o["teryt"], defaults={"name": o["teryt"]})
        if o["city"]:
            city = Area.objects.get(kind=Area.Kind.CITY, slug=o["city"])
            if feed.city_id != city.id:
                feed.city, feed.name = city, city.name
                feed.save(update_fields=["city", "name"])
        if feed.city_id is None:
            raise CommandError("Zasilanie nie ma przypisanego miasta – podaj --city.")

        today = timezone.localdate()
        d_to = parse_date(o["date_to"]) if o["date_to"] else add_months(today.replace(day=1), 1)
        if o["date_from"]:
            d_from = parse_date(o["date_from"])
        elif feed.data_until:
            d_from = add_months(feed.data_until.replace(day=1), -12)  # wpisy dochodzą z opóźnieniem
        else:
            d_from = date(2000, 1, 1)

        for w_from, w_to in year_windows(d_from, d_to):
            self.import_window(feed, o["layer"], w_from, w_to)

    def import_window(self, feed, layer, w_from, w_to):
        run = ImportRun.objects.create(feed=feed, layer=layer, date_from=w_from, date_to=w_to)
        t0 = time.time()
        try:
            run.hits = wfs.count_hits(layer, feed.teryt_powiat, w_from.isoformat(), w_to.isoformat())
            start = 0
            while start < run.hits:
                recs = wfs.fetch_page(layer, feed.teryt_powiat, w_from.isoformat(), w_to.isoformat(), start,
                                      expected=min(wfs.PAGE_SIZE, run.hits - start))
                self.store(feed, layer, run, recs)
                run.fetched += len(recs)
                start += wfs.PAGE_SIZE
                time.sleep(1)  # uprzejmość wobec usługi
            run.status = ImportRun.Status.OK if run.fetched >= run.hits else ImportRun.Status.PARTIAL
            if run.status == ImportRun.Status.OK:
                self.mark_missing(feed, layer, run, w_from, w_to)
        except Exception as e:
            run.status, run.error = ImportRun.Status.FAILED, str(e)
            raise
        finally:
            run.finished_at = timezone.now()
            run.save()
        self.stdout.write(f"{w_from}–{w_to}: {run.fetched}/{run.hits} (nowe {run.inserted}, zmienione {run.updated}) "
                          f"[{run.status}] {time.time() - t0:.0f}s")

    @transaction.atomic
    def store(self, feed, layer, run, recs):
        rows = {}
        for rec in recs:
            ns, tid, oid = rec.get("TRAN_PRZESTRZEN_NAZW", ""), rec.get("TRAN_LOKALNY_ID_IIP", ""), wfs.object_id(rec, layer)
            if not (ns and tid and oid):
                continue
            payload = wfs.strip_payload(rec)
            rows[(ns, tid, oid)] = (rec, payload, wfs.payload_hash(payload))
        if not rows:
            return
        if not feed.namespace:
            feed.namespace = next(iter(rows))[0]
            feed.save(update_fields=["namespace"])

        existing = {(r.namespace, r.tran_local_id, r.object_id): r for r in RawRecord.objects.filter(
            layer=layer, tran_local_id__in={k[1] for k in rows}).only(
            "id", "namespace", "tran_local_id", "object_id", "payload_hash", "removed_at")}
        new, changed, unchanged, restored = [], [], [], []
        for key, (rec, payload, h) in rows.items():
            fields = dict(version_ts=parse_datetime(rec.get("TRAN_WERSJA_ID", "")) if rec.get("TRAN_WERSJA_ID") else None,
                          doc_date=parse_date(rec.get("DOK_DATA", "")[:10]) if rec.get("DOK_DATA") else None,
                          payload=payload, payload_hash=h, source_gid=int(rec.get("gid") or 0))
            old = existing.get(key)
            if old is None:
                new.append(RawRecord(feed=feed, layer=layer, namespace=key[0], tran_local_id=key[1], object_id=key[2],
                                     first_run=run, last_run=run, **fields))
            elif old.payload_hash != h:
                for k, v in fields.items():
                    setattr(old, k, v)
                old.last_run, old.missing_count, old.removed_at, old.normalized_at = run, 0, None, None
                changed.append(old)
            else:
                unchanged.append(old.id)
                if old.removed_at:
                    restored.append(old.id)
        RawRecord.objects.bulk_create(new, batch_size=2000)
        RawRecord.objects.bulk_update(changed, ["version_ts", "doc_date", "payload", "payload_hash", "source_gid",
                                                "last_run", "missing_count", "removed_at", "normalized_at"], batch_size=2000)
        RawRecord.objects.filter(id__in=unchanged).update(last_run=run, missing_count=0)
        RawRecord.objects.filter(id__in=restored).update(removed_at=None, normalized_at=None)
        run.inserted += len(new)
        run.updated += len(changed)

    @transaction.atomic
    def mark_missing(self, feed, layer, run, w_from, w_to):
        window = RawRecord.objects.filter(feed=feed, layer=layer, doc_date__gte=w_from, doc_date__lt=w_to)
        window.exclude(last_run=run).update(missing_count=F("missing_count") + 1)
        n = window.filter(missing_count__gte=2, removed_at__isnull=True).update(
            removed_at=timezone.now(), normalized_at=None)
        if n:
            self.stdout.write(self.style.WARNING(f"  {n} rekordów oznaczonych jako usunięte ze źródła"))
