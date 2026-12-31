"""Codzienne pobieranie cen ofertowych (scripts/offers/daily.sh, a po odblokowaniu serwera timer sprzedanoza-offers).

1. raz w tygodniu odświeża listę deweloperów, 2. wczytuje cenniki każdego zbioru z ofertami w naszych miastach: wszystkie
dni od ostatniego wczytania, a przy pierwszym razie od settings.OFFERS_HISTORY_FROM, 3. sprawdza porcję zbiorów jeszcze nieznanych (najpierw firmy z siedzibą na miejscu) – tak znajdujemy
inwestycje firm z innych miast bez obciążania portalu, 4. na końcu ponawia zbiory, których portal chwilowo nie wydał.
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
from django.db.models import Case, IntegerField, Max, Q, Value, When
from django.utils import timezone

from geo.models import Area
from offers import ingest, parsing, portal
from offers.models import Source

MAX_DAYS = 60  # najwyżej tyle zaległych dni jednego zbioru naraz
STALE = 60  # dni: starszych zbiorów (zakończone inwestycje) nie sprawdzamy, wykluczone sprawdzamy ponownie

# błędy przejściowe: portal odpowiada błędem 5xx, 429 albo przekierowaniem donikąd (302, 25.12.2026), sieć się zrywa
TEMPORARY = re.compile(r"PortalError:? (HTTP (3|5|429|408)|nieznany host|pobieranie trwa|\w*(Error|Timeout|timeout|Disconnected|Read)\b)")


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

        listed = Source.objects.aggregate(x=Max("listed_at"))["x"]
        if not o["no_discover"] and (listed is None or listed < now - timedelta(days=7)):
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
        again = self.load(known + probe, o["workers"], n, res)
        if again and any(v for (_, b), v in res.items() if b == "ok"):  # cały portal nie działa – nie ma po co
            for s in again:
                res[self.group(s), "błąd"] -= 1
            still = self.load(again, o["workers"], n, res)
            self.stdout.write(f"Druga próba: {len(again)} zbiorów, nadal z błędem portalu {len(still)}")

        self.stdout.write("Zbiory: " + ", ".join(f"{a} {b} {v}" for (a, b), v in sorted(res.items())))
        self.stdout.write("Zmiany: " + (", ".join(f"{k} {v}" for k, v in sorted(n.items())) or "brak"))
        self.stdout.write(f"Czas: {time.time() - t0:.0f}s")
        bad, all_ = res["znane", "błąd"], len(known)
        if all_ >= 10 and bad > all_ * 0.4 or known + probe and not sum(v for (_, b), v in res.items() if b == "ok"):
            raise CommandError(f"Nie wczytano {bad} z {all_} znanych zbiorów – sprawdź dane.gov.pl")

    @staticmethod
    def group(s):
        return "znane" if s.scope == Source.Scope.YES else "sprawdzane"

    def load(self, sources, workers, n, res):
        """Pobiera i zapisuje zbiory. Zwraca te, których nie wydał portal – warto spróbować jeszcze raz."""
        again = []
        with ThreadPoolExecutor(workers) as pool:
            jobs = {pool.submit(self.download, s.dataset_id, s.files_key, s.file_date): s for s in sources}
            for f in as_completed(jobs):
                s = jobs[f]
                group = self.group(s)
                s.checked_at = timezone.now()
                try:
                    days = f.result()
                except Exception as e:  # noqa: BLE001 – jeden zepsuty plik nie zatrzymuje reszty
                    s.error = f"{type(e).__name__}: {e}"[:300]
                    res[group, "błąd"] += 1
                    s.save()
                    if TEMPORARY.search(s.error):
                        again.append(s)
                    continue
                res[group, "ok"] += 1
                s.error, s.ok_at = "", s.checked_at
                if not days:
                    n["same_file"] += 1
                for result in days:
                    units, s.error = result["units"], result["error"]
                    s.n_no_id = result["no_id"]
                    if units or s.scope == Source.Scope.YES:
                        s.scope = Source.Scope.YES
                        n += ingest.apply(s, units, result["day"], complete=not result["error"])
                    elif not result["error"]:
                        s.scope = Source.Scope.YES if result["no_id"] else Source.Scope.NO
                    s.file_date, s.files_key = result["day"], result["key"]
                    n["files"] += 1
                s.save()
        return again

    def download(self, dataset_id, last_key, last_day):
        """W wątku: bez dostępu do bazy. Zwraca cenniki od najstarszego dnia; pusta lista = nic nowego."""
        days = [(date.fromisoformat(d), files) for d, files in portal.files_by_day(dataset_id)]
        newest = self.read_day(dataset_id, *days[-1], last_key)
        if newest is None:
            return []
        out = []
        if last_day or newest["units"]:
            start = last_day + timedelta(days=1) if last_day else date.fromisoformat(settings.OFFERS_HISTORY_FROM)
            for day, files in [d for d in days[:-1] if d[0] >= start][-MAX_DAYS:]:
                try:
                    out.append(self.read_day(dataset_id, day, files))
                except parsing.Unreadable:  # starszych plików często już nie ma – luka w historii, nie błąd
                    continue
        return [*out, newest]

    def read_day(self, dataset_id, day, files, last_key=None):
        key = ",".join(str(f[0]) for f in files)[:300]
        if key == last_key:
            return None
        units, no_id, errors = {}, 0, []
        for rid, url in files:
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
        units = parsing.drop_twins(units)
        return {"units": units, "no_id": no_id, "error": "; ".join(errors)[:300], "key": key, "day": day}

    def keep(self, dataset_id, rid, day, data):
        """Oryginał pliku na dysku – po poprawce odczytu można przeliczyć historię od nowa."""
        if not settings.OFFERS_RAW_DIR:
            return
        d = Path(settings.OFFERS_RAW_DIR) / re.sub(r"\D", "", str(day))
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{int(dataset_id)}-{int(rid)}.gz").write_bytes(gzip.compress(data, 6))
