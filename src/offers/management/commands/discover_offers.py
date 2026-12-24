"""Lista zbiorów z cenami deweloperów w dane.gov.pl (cały kraj; ok. 8 tys. firm, kilka minut)."""
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from offers import portal
from offers.models import Source


class Command(BaseCommand):
    help = "Odświeża listę zbiorów deweloperów (offers.Source) na podstawie dane.gov.pl."

    def add_arguments(self, p):
        p.add_argument("--hq", help="tylko firmy z siedzibą w tym mieście, np. Kraków")

    def handle(self, *args, **o):
        params = {"institution_type[term]": "developer", "sort": "id"}
        if o["hq"]:
            params["city[term]"] = o["hq"]
        firms = {}
        for x in portal.pages("institutions", params):
            a = x["attributes"]
            firms[str(x["id"])] = ((a.get("title") or "")[:300], (a.get("city") or "").strip()[:100])
        ids, found = list(firms), {}
        for i in range(0, len(ids), 50):
            for x in portal.pages("datasets", {"institution[id][terms]": ",".join(ids[i:i + 50]), "sort": "id"}):
                a = x["attributes"]
                inst = str(((x["relationships"].get("institution") or {}).get("data") or {}).get("id"))
                title = (a.get("title") or "")
                if "prospekt" in title.lower() and "cen" not in title.lower():
                    continue
                name, city = firms.get(inst, ("", ""))
                found[int(x["id"])] = Source(
                    dataset_id=int(x["id"]), title=title[:300], institution=name, hq_city=city,
                    license=(a.get("license_name") or "")[:60],
                    modified=parse_datetime(a.get("resource_modified") or a.get("modified") or ""))
        fields = ["title", "institution", "hq_city", "license", "modified"]
        if not o["hq"]:
            now = timezone.now()
            fields.append("listed_at")
            for s in found.values():
                s.listed_at = now
        before = Source.objects.count()
        Source.objects.bulk_create(found.values(), batch_size=1000, update_conflicts=True, unique_fields=["dataset_id"],
                                   update_fields=fields)
        self.stdout.write(f"Deweloperów: {len(firms)}, zbiorów: {len(found)}, nowych: {Source.objects.count() - before}")
