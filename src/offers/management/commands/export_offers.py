"""Zapis zebranych ofert do pliku (JSON Lines, gzip) – do przeniesienia na serwer poleceniem import_offers."""
import gzip
import json

from django.core.management.base import BaseCommand
from django.core.serializers.json import DjangoJSONEncoder

from offers.models import Offer, OfferPrice, Source


class Command(BaseCommand):
    help = "Zapisuje Source, Offer i OfferPrice do pliku .gz."

    def add_arguments(self, p):
        p.add_argument("path")

    def handle(self, *args, **o):
        enc = DjangoJSONEncoder(ensure_ascii=False).encode
        n = {}
        with gzip.open(o["path"], "wt", encoding="utf-8") as f:
            for model in (Source, Offer, OfferPrice):
                qs = model.objects.order_by("pk")
                if model is Offer:
                    names = [x.attname for x in Offer._meta.fields if x.name != "city"] + ["city__slug"]
                else:
                    names = [x.attname for x in model._meta.fields]
                n[model.__name__] = 0
                for row in qs.values(*names).iterator(chunk_size=5000):
                    f.write(enc([model.__name__, row]) + "\n")
                    n[model.__name__] += 1
            f.write(enc(["end", n]) + "\n")  # bez tej linii import uzna plik za ucięty
        self.stdout.write(f"Zapisano: {n}")
