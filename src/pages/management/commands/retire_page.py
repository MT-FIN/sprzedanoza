from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from pages.models import Page


class Command(BaseCommand):
    help = "Wycofuje stronę (status retired) i ustawia przekierowanie 301 na inną stronę."

    def add_arguments(self, p):
        p.add_argument("path", help="np. /krakow/osiedle/mistrzejowice/")
        p.add_argument("--to", required=True, help="ścieżka strony docelowej, np. /krakow/dzielnica/mistrzejowice/")

    @transaction.atomic
    def handle(self, *args, **o):
        page = Page.objects.filter(path=o["path"]).first()
        target = Page.objects.filter(path=o["to"]).exclude(status=Page.Status.RETIRED).first()
        if page is None:
            raise CommandError(f"Brak strony {o['path']}")
        if target is None or target == page:
            raise CommandError(f"Brak aktywnej strony docelowej {o['to']}")
        # łańcuchów przekierowań nie robimy: strony, które wskazywały na wycofaną, kierujemy od razu na cel
        chained = Page.objects.filter(redirect_to=page).update(redirect_to=target)
        page.status, page.redirect_to = Page.Status.RETIRED, target
        page.save(update_fields=["status", "redirect_to"])
        self.stdout.write(self.style.SUCCESS(
            f"{page.path} → 301 → {target.path}" + (f" (przepięte przekierowania: {chained})" if chained else "")))
