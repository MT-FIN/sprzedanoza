from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from pages.models import Page, Report
from pages.rankings import build_payload, edition_label, edition_slug
from pages.templatetags.pl import fmt_int


class Command(BaseCommand):
    help = ("Buduje edycję raportu cen (liczby zamrożone w Report.payload) i szkic strony /raporty/<slug>/ "
            "do przeglądu. Bez --force nie nadpisuje istniejącej edycji – cytowane liczby mają się nie zmieniać.")

    def add_arguments(self, p):
        p.add_argument("--edition", required=True, help="miesiąc wydania, np. 2026-12")
        p.add_argument("--force", action="store_true",
                       help="przelicz istniejącą edycję (strona wraca do przeglądu)")
        p.add_argument("--preview", action="store_true",
                       help="wszystkie miasta z danymi, także niezatwierdzone (lokalny podgląd)")

    @transaction.atomic
    def handle(self, *args, **o):
        try:
            y, m = (int(x) for x in o["edition"].split("-"))
            edition = date(y, m, 1)
        except ValueError:
            raise CommandError("--edition w formacie RRRR-MM")
        slug = edition_slug(edition)
        report = Report.objects.filter(slug=slug).first()
        if report and not o["force"]:
            raise CommandError(f"Edycja {slug} już istnieje – użyj --force, żeby ją przeliczyć.")
        cities = None
        if o["preview"]:
            from pages.data import visible_cities
            cities = visible_cities(preview=True)
        payload = build_payload(edition, cities)
        if not payload["cities"]:
            raise CommandError("Brak publicznych miast z danymi – nie ma z czego zbudować raportu.")
        n = len(payload["cities"])
        title = f"Ceny mieszkań w {n} {'miastach' if n != 1 else 'mieście'} – raport, {edition_label(edition)}"
        if report is None:
            report = Report.objects.create(slug=slug, edition=edition, title=title, payload=payload)
        else:
            report.title, report.payload = title, payload
            report.save()
        page = Page.objects.filter(path=report.path).first()
        now = timezone.now()
        if page is None:
            Page.objects.create(kind=Page.Kind.REPORT, path=report.path, eligible=True, eligibility_n=n,
                                eligibility_checked_at=now)
        else:
            page.needs_review, page.content_updated_at = True, now  # zmienione liczby – ponowny przegląd
            page.save(update_fields=["needs_review", "content_updated_at"])
        self.stdout.write(self.style.SUCCESS(f"{report.path}: {title}"))
        for c in payload["cities"]:
            self.stdout.write(f"  {c['name']}: {fmt_int(c['all']['median'])} zł/m², n {c['all']['n']}, "
                              f"dane do {c['until']}, r/r {c['yoy']}, wtórny r/r {c['sec_yoy']}")
        for f in payload["findings"]:
            self.stdout.write(f"  • {f}")
