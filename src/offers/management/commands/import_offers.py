"""Zastąpienie ofert w bazie zawartością pliku z export_offers. Wszystko albo nic (jedna transakcja)."""
import gzip
import json
import sys

from django.core.management.base import BaseCommand, CommandError
from django.core.management.color import no_style
from django.db import connection, transaction

from geo.models import Area
from offers.models import Offer, OfferPrice, Source

MODELS = {m.__name__: m for m in (Source, Offer, OfferPrice)}


class Command(BaseCommand):
    help = "Zastępuje Source, Offer i OfferPrice danymi z pliku („-” = standardowe wejście)."

    def add_arguments(self, p):
        p.add_argument("path")
        p.add_argument("--force", action="store_true", help="także gdy plik ma dużo mniej ofert niż baza")

    @transaction.atomic
    def handle(self, *args, **o):
        before = Offer.objects.count()
        cities = dict(Area.objects.filter(kind="miasto").values_list("slug", "pk"))
        for m in (OfferPrice, Offer, Source):
            m.objects.all().delete()
        n, batch, current, end = dict.fromkeys(MODELS, 0), [], None, None
        with gzip.open(sys.stdin.buffer if o["path"] == "-" else o["path"], "rt", encoding="utf-8") as f:
            for line in f:
                name, row = json.loads(line)
                if batch and (name != current or len(batch) >= 2000):
                    MODELS[current].objects.bulk_create(batch)
                    batch = []
                if name == "end":
                    end = row
                    break
                if name == "Offer":
                    row["city_id"] = cities[row.pop("city__slug")]
                current = name
                n[name] += 1
                batch.append(MODELS[name](**row))
        if end != n:
            raise CommandError(f"Plik niepełny: {n}, oczekiwano {end}")
        if n["Offer"] < before / 2 and not o["force"]:
            raise CommandError(f"Plik ma {n['Offer']} ofert, a baza {before} – pomijam (--force, jeśli to celowe)")
        with connection.cursor() as c:
            for sql in connection.ops.sequence_reset_sql(no_style(), list(MODELS.values())):
                c.execute(sql)
        self.stdout.write(f"Wczytano: {n}")
