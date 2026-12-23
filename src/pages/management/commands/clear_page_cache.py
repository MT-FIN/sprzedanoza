from django.core.management.base import BaseCommand

from config.middleware import clear_page_cache
from pages import checker, news


class Command(BaseCommand):
    help = "Czyści pamięć podręczną gotowych stron (po wdrożeniu nowych szablonów) i od razu liczy dane do „Sprawdź cenę”."

    def handle(self, *args, **o):
        clear_page_cache()
        checker.warm()
        news.warm()
        self.stdout.write("Pamięć podręczna stron wyczyszczona, dane do „Sprawdź cenę” policzone.")
