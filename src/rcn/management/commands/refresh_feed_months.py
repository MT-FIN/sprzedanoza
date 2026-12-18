"""Kompletność danych per miesiąc -> FeedMonth, Feed.data_until, Feed.history_from.

Dwa niezależne problemy kompletności:
1. Usługa krajowa WFS liczy rekordy w numberMatched, ale części nie wydaje (zależnie od powiatu i okresu,
   np. Kraków przed 2021, Warszawa 2019, Wrocław przed 2021) -> porównanie pobranych z n_source.
   Przy zasilaniu z pliku GML powiatu (Feed.gml_dataset) ten problem nie występuje.
2. Opóźnienie zasilania przez powiat (ostatnie miesiące niepełne także w źródle) -> porównanie wolumenu
   z medianą poprzednich kompletnych miesięcy.
"""
import statistics
from concurrent.futures import ThreadPoolExecutor

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone

from rcn import wfs
from rcn.dates import add_months, month_end
from rcn.models import Feed, FeedMonth, ImportRun, Unit

# Pobrano ≥90% rekordów zliczonych przez źródło. Miesięczne numberMatched są zawyżone o ~3–5%: serwer liczy
# dzień graniczny w obu sąsiednich miesiącach (suma miesięcy 2023 dla Krakowa 19 482 vs 18 976 dla całego roku).
SOURCE_RATIO = 0.9
VOLUME_RATIO = 0.7  # wolumen co najmniej 70% mediany poprzednich 12 kompletnych miesięcy…
VOLUME_WINDOW = 6  # …tylko w ostatnich 6 miesiącach (opóźnienie zasilania); starsze dołki to sezonowość, np. sierpień


class Command(BaseCommand):
    help = "Przelicza kompletność miesięcy zasilania (FeedMonth) i datę „dane do”."

    def add_arguments(self, p):
        p.add_argument("--teryt", required=True)
        p.add_argument("--workers", type=int, default=6)

    def handle(self, *args, **o):
        feed = Feed.objects.get(teryt_powiat=o["teryt"])
        rows = (Unit.objects.filter(transaction__feed=feed).exclude(exclusion="removed_at_source")
                .annotate(m=TruncMonth("doc_date")).values("m")
                .annotate(n=Count("id"), n_clean=Count("id", filter=Q(is_clean=True))).order_by("m"))
        counts = {r["m"]: (r["n"], r["n_clean"]) for r in rows if r["m"]}
        # zakres: od pierwszego roku, w którym źródło cokolwiek zliczyło (z logu importów)
        years = sorted(r.date_from.year for r in ImportRun.objects.filter(feed=feed, hits__gt=0))
        if not years:
            self.stdout.write("Brak importów z danymi.")
            return
        cutoff = timezone.localdate().replace(day=1)  # bieżący miesiąc nigdy nie jest kompletny
        start = min([add_months(cutoff, 0).replace(year=years[0], month=1)] + list(counts))
        months, m = [], start
        while m <= cutoff:
            months.append(m)
            m = add_months(m, 1)

        def hits(month):
            return wfs.count_hits("lokale", feed.teryt_powiat, month.isoformat(), add_months(month, 1).isoformat())

        if feed.gml_dataset:
            # źródło powiatowe GML to cały rejestr w jednym pliku – pobrane = zliczone; zostaje kontrola wolumenu
            source = {m: counts.get(m, (0, 0))[0] for m in months}
        else:
            with ThreadPoolExecutor(o["workers"]) as ex:
                source = dict(zip(months, ex.map(hits, months)))

        with transaction.atomic():
            FeedMonth.objects.filter(feed=feed).delete()
            objs, history = [], []
            for m in months:
                n, n_clean = counts.get(m, (0, 0))
                src = source[m]
                ref = statistics.median(history[-12:]) if len(history) >= 6 else None
                recent = m >= add_months(cutoff, -VOLUME_WINDOW)
                complete = (m < cutoff and n > 0 and n >= SOURCE_RATIO * src
                            and (not recent or ref is None or n >= VOLUME_RATIO * ref))
                if complete:
                    history.append(n)
                objs.append(FeedMonth(feed=feed, month=m, n_source=src, n_raw=n, n_clean=n_clean, is_complete=complete))
            FeedMonth.objects.bulk_create(objs)

            complete_months = [x.month for x in objs if x.is_complete]
            feed.history_from = complete_months[0] if complete_months else None
            feed.data_until = month_end(complete_months[-1]) if complete_months else None
            feed.save(update_fields=["history_from", "data_until"])

        gaps = [x.month.strftime("%Y-%m") for x in objs
                if not x.is_complete and complete_months and complete_months[0] <= x.month <= complete_months[-1]]
        src_total, got_total = sum(source.values()), sum(c[0] for c in counts.values())
        self.stdout.write(self.style.SUCCESS(
            f"{feed.name}: źródło zlicza {src_total}, pobrano {got_total} ({100 * got_total / max(src_total, 1):.1f}%); "
            f"kompletnych miesięcy {len(complete_months)}; dane od {feed.history_from} do {feed.data_until}; "
            f"luki w środku: {', '.join(gaps) if gaps else 'brak'}"))
