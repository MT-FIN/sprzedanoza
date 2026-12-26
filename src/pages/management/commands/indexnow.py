from django.core.management.base import BaseCommand, CommandError

from pages import indexnow


class Command(BaseCommand):
    help = "Zgłasza adresy z mapy strony przez IndexNow. Domyślnie tylko zmienione w ostatniej dobie."

    def add_arguments(self, p):
        p.add_argument("--days", type=int, default=1)
        p.add_argument("--all", action="store_true", help="wszystkie adresy z mapy strony")
        p.add_argument("--dry-run", action="store_true", help="tylko policz")

    def handle(self, *args, **o):
        found = indexnow.urls(None if o["all"] else o["days"])
        if o["dry_run"] or not found:
            self.stdout.write(f"IndexNow: adresów do zgłoszenia {len(found)}")
            return
        try:
            codes = indexnow.submit(found)
        except Exception as e:  # noqa: BLE001
            raise CommandError(f"IndexNow: {e}") from e
        self.stdout.write(self.style.SUCCESS(f"IndexNow: zgłoszono {len(found)}, odpowiedź {codes}"))
