"""Wczytuje odmianę nazw obszarów (data/locatives/<miasto>.tsv) do Area.name_locative.
Nie nadpisuje wartości poprawionych ręcznie w panelu, chyba że podano --force."""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from geo.models import Area


class Command(BaseCommand):
    help = "Wczytuje frazy „w Krakowie”, „na Zabłociu” do Area.name_locative."

    def add_arguments(self, p):
        p.add_argument("--city", required=True)
        p.add_argument("--force", action="store_true", help="nadpisz istniejące wartości")

    def handle(self, *args, **o):
        city = Area.objects.get(kind=Area.Kind.CITY, slug=o["city"])
        path = Path(settings.BASE_DIR) / "data" / "locatives" / f"{city.slug}.tsv"
        if not path.exists():
            raise CommandError(f"Brak pliku {path}")
        areas = {(a.kind, a.name): a for a in Area.objects.filter(city=city)}
        areas[(city.kind, city.name)] = city
        updated, missing = 0, []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            kind, name, phrase = line.split("\t")
            area = areas.pop((kind, name), None)
            if area is None:
                missing.append(f"{kind} {name}")
                continue
            if area.name_locative and not o["force"]:
                continue
            if area.name_locative != phrase:
                area.name_locative = phrase
                area.save(update_fields=["name_locative"])
                updated += 1
        self.stdout.write(self.style.SUCCESS(f"{city.name}: zaktualizowano {updated}"))
        if missing:
            self.stdout.write(self.style.WARNING("W pliku, ale nie w bazie: " + ", ".join(missing)))
        if areas:
            self.stdout.write(self.style.WARNING("Bez odmiany: " + ", ".join(a.name for a in areas.values())))
