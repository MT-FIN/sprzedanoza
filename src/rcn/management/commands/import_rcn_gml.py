"""Import RCN z pliku GML powiatu (zamiast krajowego WFS) do rcn.RawRecord.

Plik zawiera cały rejestr, więc jeden przebieg jest pełny (ImportRun OK na całym zakresie dat) i wykrywa też
rekordy usunięte ze źródła (brak w 2 kolejnych przebiegach -> removed_at), jak przy WFS.

  manage.py import_rcn_gml --teryt 2261                  # najnowszy plik ze zbioru Feed.gml_dataset
  manage.py import_rcn_gml --teryt 2261 --file RCN.zip   # plik lokalny (ZIP z jednym .gml albo .gml)
"""
import shutil
import tempfile
import time
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.dateparse import parse_date

from rcn import gml
from rcn.management.commands.fetch_rcn import Command as FetchCommand
from rcn.models import Feed, ImportRun

BATCH = 5000


class Command(BaseCommand):
    help = "Import RCN z pliku GML powiatu (np. Otwarte Dane Gdańsk) do RawRecord."

    def add_arguments(self, p):
        p.add_argument("--teryt", required=True)
        p.add_argument("--file", help="lokalny plik .zip/.gml zamiast pobierania ze zbioru Feed.gml_dataset")
        p.add_argument("--force", action="store_true", help="importuj, nawet jeśli plik się nie zmienił")

    def handle(self, *args, **o):
        feed = Feed.objects.get(teryt_powiat=o["teryt"])
        if feed.city_id is None:
            raise CommandError("Zasilanie nie ma przypisanego miasta.")
        tmp = None
        try:
            if o["file"]:
                path, marker = Path(o["file"]), ""
            else:
                if not feed.gml_dataset:
                    raise CommandError("Zasilanie nie ma ustawionego gml_dataset – podaj --file.")
                res = gml.latest_resource(feed.gml_dataset)
                marker = f"{res['url']} @ {res['last_modified']}"
                if marker == feed.gml_resource and not o["force"]:
                    self.stdout.write(f"{feed.name}: plik bez zmian od ostatniego importu ({res['last_modified']}).")
                    return
                tmp = Path(tempfile.mkdtemp(prefix="rcn-gml-"))
                path = tmp / Path(res["url"]).name
                t0 = time.time()
                req = urllib.request.Request(res["url"], headers={"User-Agent": settings.HTTP_USER_AGENT})
                with urllib.request.urlopen(req, timeout=600) as r, open(path, "wb") as f:
                    shutil.copyfileobj(r, f, 1 << 20)
                self.stdout.write(f"Pobrano {res['name']} ({path.stat().st_size / 1e6:.0f} MB, {time.time() - t0:.0f}s)")

            t0 = time.time()
            recs = self.read(path, feed.teryt_powiat)
            self.stdout.write(f"Odczytano {len(recs)} lokali w transakcjach ({time.time() - t0:.0f}s)")
            self.store(feed, recs)
            if marker:
                feed.gml_resource = marker
                feed.save(update_fields=["gml_resource"])
        finally:
            if tmp:
                shutil.rmtree(tmp, ignore_errors=True)

    @staticmethod
    def read(path: Path, teryt: str) -> list[dict]:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                names = [n for n in z.namelist() if n.lower().endswith(".gml")]
                if len(names) != 1:
                    raise CommandError(f"Oczekiwano jednego pliku .gml w archiwum, jest: {names}")
                with z.open(names[0]) as f:
                    return gml.parse(f, teryt)
        with open(path, "rb") as f:
            return gml.parse(f, teryt)

    def store(self, feed, recs):
        dates = [d for d in (parse_date(r["DOK_DATA"][:10]) for r in recs if r.get("DOK_DATA")) if d]
        if not dates:
            raise CommandError("Plik nie zawiera transakcji z datą.")
        # cały plik = pełny przebieg; okno do jutra, żeby objąć wszystkie daty (także błędne z przyszłości)
        w_from, w_to = min(dates), max(max(dates), timezone.localdate()) + timedelta(days=1)
        run = ImportRun.objects.create(feed=feed, layer="lokale", date_from=w_from, date_to=w_to, hits=len(recs))
        fetch = FetchCommand(stdout=self.stdout, stderr=self.stderr)
        try:
            for i in range(0, len(recs), BATCH):
                batch = recs[i:i + BATCH]
                fetch.store(feed, "lokale", run, batch)
                run.fetched += len(batch)
            run.status = ImportRun.Status.OK
            fetch.mark_missing(feed, "lokale", run, date(1900, 1, 1), date(2100, 1, 1))
        except Exception as e:
            run.status, run.error = ImportRun.Status.FAILED, str(e)
            raise
        finally:
            run.finished_at = timezone.now()
            run.save()
        self.stdout.write(self.style.SUCCESS(
            f"{feed.name}: {run.fetched} rekordów (nowe {run.inserted}, zmienione {run.updated}); "
            f"daty {w_from} – {max(dates)}"))
