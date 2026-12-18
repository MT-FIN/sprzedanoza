"""Slugi obszarów z półpauzą w nazwie: „Piecki–Migowo” dawało „pieckimigowo”, teraz „piecki-migowo”.

Także dopiski dzielnicy w slugach ulic. Strony przenosi refresh_pages (stary adres zostaje jako wycofana strona z 301).
"""
from django.db import migrations
from django.utils.text import slugify

_PL = str.maketrans({"ł": "l", "Ł": "L", "–": "-", "—": "-"})


def forwards(apps, schema_editor):
    Area = apps.get_model("geo", "Area")
    Street = apps.get_model("geo", "Street")
    for a in Area.objects.filter(name__regex="[–—]"):
        slug = slugify(a.name.translate(_PL))
        if slug == a.slug or Area.objects.filter(city_id=a.city_id, kind=a.kind, slug=slug).exists():
            continue
        old, a.slug = a.slug, slug
        a.save(update_fields=["slug"])
        # ulice rozdzielone na części mają dopisek dzielnicy („pokladowa-ujesciskolostowice”)
        for st in Street.objects.filter(city_id=a.city_id, slug__endswith="-" + old):
            new = st.slug[: -len(old)] + slug
            if not Street.objects.filter(city_id=a.city_id, slug=new).exists():
                st.slug = new
                st.save(update_fields=["slug"])


class Migration(migrations.Migration):
    dependencies = [("geo", "0003_street_part")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
