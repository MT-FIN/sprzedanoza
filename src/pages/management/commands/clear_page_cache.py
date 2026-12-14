from django.core.management.base import BaseCommand

from config.middleware import clear_page_cache


class Command(BaseCommand):
    help = "Czyści pamięć podręczną gotowych stron (po wdrożeniu nowych szablonów)."

    def handle(self, *args, **o):
        clear_page_cache()
        self.stdout.write("Pamięć podręczna stron wyczyszczona.")
