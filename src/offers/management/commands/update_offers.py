"""Codzienne pobieranie cen ofertowych (timer sprzedanoza-offers).

1. raz w tygodniu odświeża listę deweloperów, 2. wczytuje najnowszy cennik każdego zbioru z ofertami w naszych
miastach, 3. sprawdza porcję zbiorów jeszcze nieznanych (najpierw firmy z siedzibą na miejscu) – tak znajdujemy
inwestycje firm z innych miast bez obciążania portalu.
"""
import gzip
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Case, IntegerField, Q, Value, When
from django.utils import timezone

from geo.models import Area
from offers import ingest, parsing, portal
from offers.models import Source

STALE = 60  # dni: starszych zbiorów (zakończone inwestycje) nie sprawdzamy, wykluczone sprawdzamy ponownie


class Command(BaseCommand):
    help = "Wczytuje najnowsze cenniki deweloperów i zapisuje zmiany cen."

    def add_arguments(self, p):
        p.add_argument("--city", action="append", help="slug miasta (domyślnie settings.OFFERS_CITIES)")
        p.add_argument("--probe", type=int, default=300, help="ile nieznanych zbiorów sprawdzić (domyślnie 300)")
        p.add_argument("--limit", type=int, help="najwyżej tyle zbiorów z ofertami (do testów)")
        p.add_argument("--workers", type=int, default=3)
        p.add_argument("--no-discover", action="store_true")

    def handle(self, *args, **o):
        slugs = o["city"] or settings.OFFERS_CITIES
        areas = list(Area.objects.filter(kind="miasto", slug__in=slugs))
        if len(areas) != len(set(slugs)):
            raise CommandError(f"Nie znaleziono wszystkich miast: {slugs}")
        self.cities = {parsing.norm(a.name): a for a in areas}
        self.bboxes = {a.pk: a.geom.transform(4326, clone=True).extent for a in areas if a.geom}
        now = timezone.now()

        if not o["no_discover"] and (date.today().weekday() == 6 or not Source.objects.exists()):
            try:
                call_command("discover_offers", stdout=self.stdout)
            except portal.PortalError as e:  # stara lista wystarczy
                self.stderr.write(f"Lista deweloperów: {e}")
                if not Source.objects.exists():
                    raise CommandError("Brak listy deweloperów – nie ma czego pobierać") from e

        known = list(Source.objects.filter(scope=Source.Scope.YES).order_by("checked_at")[:o["limit"]])
        cut = now - timedelta(days=STALE)
        local = Case(When(hq_city__in=[a.name for a in areas], then=Value(0)), default=Value(1),
                     output_field=IntegerField())
        probe = list(Source.objects.filter(modified__gte=cut)
                     .filter(Q(scope=Source.Scope.UNKNOWN) & (Q(checked_at=None) | Q(checked_at__lt=now - timedelta(days=7)))
                             | Q(scope=Source.Scope.NO, checked_at__lt=cut))
                     .order_by(local, "checked_at", "-modified")[:o["probe"]])

        t0, n, res = time.time(), Counter(), Counter()
        with ThreadPoolExecutor(o["workers"]) as pool:
            jobs = {pool.submit(self.download, s.dataset_id, s.files_key): s for s in known + probe}
            for f in as_completed(jobs):
                s = jobs[f]
                group = "znane" if s.scope == Source.Scope.YES else "sprawdzane"
                s.checked_at = timezone.now()
                try:
                    result = f.result()
                except Exception as e:  # noqa: BLE001 – jeden zepsuty plik nie zatrzymuje reszty
                    s.error = f"{type(e).__name__}: {e}"[:300]
                    res[group, "błąd"] += 1
                    s.save()
                    continue
                res[group, "ok"] += 1
                s.error, s.ok_at = result["error"], s.checked_at
                if result["units"] is not None:
                    units = result["units"]
                    s.n_no_id = result["no_id"]
                    if units or s.scope == Source.Scope.YES:
                        s.scope = Source.Scope.YES
                        n += ingest.apply(s, units, result["day"], complete=not result["error"])
                    elif not result["error"]:
                        s.scope = Source.Scope.YES if result["no_id"] else Source.Scope.NO
                    s.file_date, s.files_key = result["day"], result["key"]
                else:
                    n["same_file"] += 1
                s.save()

        self.stdout.write("Zbiory: " + ", ".join(f"{a} {b} {v}" for (a, b), v in sorted(res.items())))
        self.stdout.write("Zmiany: " + (", ".join(f"{k} {v}" for k, v in sorted(n.items())) or "brak"))
        self.stdout.write(f"Czas: {time.time() - t0:.0f}s")
        bad, all_ = res["znane", "błąd"], len(known)
        if all_ >= 10 and bad > all_ * 0.4 or known + probe and not sum(v for (_, b), v in res.items() if b == "ok"):
            raise CommandError(f"Nie wczytano {bad} z {all_} znanych zbiorów – sprawdź dane.gov.pl")

    def download(self, dataset_id, last_key):
        """W wątku: bez dostępu do bazy."""
        files = portal.latest_files(dataset_id)
        key = ",".join(str(f[0]) for f in files)[:300]
        day = date.fromisoformat(files[0][1])
        out = {"units": None, "no_id": 0, "error": "", "key": key, "day": day}
        if key == last_key:
            return out
        units, no_id, errors = {}, 0, []
        for rid, _, url in files:
            try:
                data = portal.fetch(url)
                got, skipped = parsing.units(parsing.rows(data), self.cities, self.bboxes)
            except Exception as e:  # noqa: BLE001 – plik od dewelopera może być dowolnie zepsuty
                errors.append(f"plik {rid}: {type(e).__name__} {e}"[:140])
                continue
            for k, u in got.items():
                if k not in units or u["since"] >= units[k]["since"]:
                    units[k] = u
            no_id += skipped
            if got or skipped:
                self.keep(dataset_id, rid, day, data)
        if len(errors) == len(files):
            raise parsing.Unreadable("; ".join(errors))
        return {**out, "units": units, "no_id": no_id, "error": "; ".join(errors)[:300]}

    def keep(self, dataset_id, rid, day, data):
        """Oryginał pliku na dysku – po poprawce odczytu można przeliczyć historię od nowa."""
        if not settings.OFFERS_RAW_DIR:
            return
        d = Path(settings.OFFERS_RAW_DIR) / re.sub(r"\D", "", str(day))
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{int(dataset_id)}-{int(rid)}.gz").write_bytes(gzip.compress(data, 6))
