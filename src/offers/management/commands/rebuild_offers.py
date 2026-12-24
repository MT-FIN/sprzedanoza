"""Ponowne przeliczenie historii ofert z zapisanych plików (OFFERS_RAW_DIR), np. po poprawce odczytu.

Usuwa Offer i OfferPrice i wczytuje pliki dzień po dniu, bez łączenia się z portalem. Lista zbiorów zostaje.
"""
import gzip
import hashlib
import os
import warnings
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from geo.models import Area
from offers import ingest, parsing
from offers.models import Offer, OfferPrice, Source


def read_source(job):
    """W osobnym procesie, bez bazy: wszystkie dni jednego zbioru → [(dzień, mieszkania, czy komplet)]."""
    dataset_id, days, cities, bboxes = job
    warnings.simplefilter("ignore")
    seen, out = {}, []  # większość firm publikuje dzień po dniu ten sam plik – czytamy go raz
    for day in sorted(days):
        units, ok = {}, True
        for path in sorted(days[day], reverse=True):
            data = gzip.decompress(Path(path).read_bytes())
            digest = hashlib.sha256(data).digest()
            if digest not in seen:
                try:
                    seen[digest] = parsing.units(parsing.rows(data), cities, bboxes)[0]
                except Exception:  # noqa: BLE001
                    seen[digest] = None
            if seen[digest] is None:
                ok = False
                continue
            for k, u in seen[digest].items():
                if k not in units or u["since"] >= units[k]["since"]:
                    units[k] = u
        out.append((day, parsing.drop_twins(units), ok))
    return dataset_id, out


class Command(BaseCommand):
    help = "Buduje historię ofert od nowa z zapisanych plików."

    @transaction.atomic
    def handle(self, *args, **o):
        files = defaultdict(lambda: defaultdict(list))
        for p in Path(settings.OFFERS_RAW_DIR or "brak").glob("[0-9]*/*.gz"):
            files[int(p.name.split("-")[0])][p.parent.name].append(str(p))
        if not files:
            raise CommandError("Brak zapisanych plików (OFFERS_RAW_DIR)")
        areas = Area.objects.filter(kind="miasto", slug__in=settings.OFFERS_CITIES)
        by_pk = {a.pk: a for a in areas}
        cities = {parsing.norm(a.name): SimpleNamespace(pk=a.pk) for a in areas}
        bboxes = {a.pk: a.geom.transform(4326, clone=True).extent for a in areas}
        OfferPrice.objects.all().delete()
        Offer.objects.all().delete()
        n, sources = Counter(), Source.objects.in_bulk(files, field_name="dataset_id")
        jobs = [(i, dict(d), cities, bboxes) for i, d in files.items()]
        with ProcessPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 2))) as pool:
            for dataset_id, days in pool.map(read_source, jobs):
                s = sources[dataset_id]
                s.suspect_days = 0
                for day, units, ok in days:
                    units = {k: {**u, "city": by_pk[u["city"].pk]} for k, u in units.items()}
                    n += ingest.apply(s, units, datetime.strptime(day, "%Y%m%d").date(), complete=ok)
                    n["days"] += 1
                    n["incomplete"] += not ok
                s.save()
        self.stdout.write("Przeliczono: " + ", ".join(f"{k} {v}" for k, v in sorted(n.items())))
