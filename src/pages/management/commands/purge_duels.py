from django.core.management.base import BaseCommand

from pages import duels


class Command(BaseCommand):
    help = f"Usuwa pojedynki z quizu starsze niż {duels.KEEP_DAYS} dni (codziennie z deploy/backup.sh)."

    def handle(self, *args, **o):
        self.stdout.write(f"Usunięte pojedynki: {duels.purge()}")
