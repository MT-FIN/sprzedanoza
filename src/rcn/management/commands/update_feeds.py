"""Cotygodniowa aktualizacja wszystkich aktywnych zasilań (timer systemd na serwerze).

Dla każdego Feed z is_active=True i przypisanym miastem: pobranie ostatnich 12 miesięcy z WFS (albo nowego pliku GML
powiatu, gdy Feed.gml_dataset jest ustawione) i pełny łańcuch
przeliczeń aż do stron. Błąd jednego powiatu nie zatrzymuje pozostałych; na końcu kod wyjścia ≠ 0,
żeby systemd i healthchecks.io zgłosiły problem.
"""
import time

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from rcn.models import Feed


class Command(BaseCommand):
    help = "Aktualizuje wszystkie aktywne zasilania RCN: fetch → normalize → geocode → areas → months → stats → pages."

    def add_arguments(self, p):
        p.add_argument("--teryt", action="append", help="tylko wskazane powiaty (można powtórzyć)")
        p.add_argument("--skip-fetch", action="store_true", help="bez pobierania – same przeliczenia")

    def handle(self, *args, **o):
        feeds = Feed.objects.filter(is_active=True, city__isnull=False).select_related("city").order_by("teryt_powiat")
        if o["teryt"]:
            feeds = feeds.filter(teryt_powiat__in=o["teryt"])
        if not feeds:
            raise CommandError("Brak aktywnych zasilań z przypisanym miastem.")

        failed = []
        for feed in feeds:
            teryt, city = feed.teryt_powiat, feed.city.slug
            fetch = ("import_rcn_gml", {"teryt": teryt}) if feed.gml_dataset else ("fetch_rcn", {"teryt": teryt, "city": city})
            steps = [] if o["skip_fetch"] else [fetch]
            steps += [
                ("normalize_rcn", {"teryt": teryt}),
                ("geocode_units", {"city": city}),
                ("assign_areas", {"city": city}),
                ("refresh_feed_months", {"teryt": teryt}),
                ("compute_stats", {"city": city}),
                ("refresh_pages", {"city": city}),
            ]
            self.stdout.write(self.style.MIGRATE_HEADING(f"== {feed.name} ({teryt})"))
            for name, kwargs in steps:
                t0 = time.time()
                try:
                    call_command(name, stdout=self.stdout, stderr=self.stderr, **kwargs)
                except Exception as e:  # noqa: BLE001 – logujemy i przechodzimy do następnego powiatu
                    self.stderr.write(self.style.ERROR(f"{feed.name}: {name} – błąd: {e}"))
                    failed.append(f"{feed.name}/{name}")
                    break
                self.stdout.write(f"   {name}: {time.time() - t0:.0f}s")

        from config.middleware import clear_page_cache
        clear_page_cache()  # nowe liczby – gotowe strony z pamięci podręcznej są nieaktualne (także po częściowym błędzie)
        try:
            from pages import checker, news
            news.warm()
            checker.warm()  # korekty „Sprawdź cenę” dla nowych danych – zanim przyjdzie pierwszy odwiedzający
        except Exception as e:  # noqa: BLE001 – policzą się przy pierwszym zapytaniu
            self.stderr.write(f"Sprawdź cenę – rozgrzewanie: {e}")
        if settings.SITE_PUBLIC and not settings.DEBUG:
            try:
                call_command("indexnow", stdout=self.stdout)  # strony zmienione w tej aktualizacji
            except Exception as e:  # noqa: BLE001 – powiadomienie nie może zepsuć aktualizacji
                self.stderr.write(str(e))
        if failed:
            raise CommandError(f"Nieudane: {', '.join(failed)}")
        self.stdout.write(self.style.SUCCESS(f"Zaktualizowano zasilań: {len(feeds)}"))
