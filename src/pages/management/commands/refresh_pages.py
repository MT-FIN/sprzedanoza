import re

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from geo.models import Area, Street
from pages.models import Page
from pages.rankings import RANKING_MIN_AREAS
from stats.models import PriceStat


SIMC_SUFFIX = re.compile(r"^(.+)-\d{7}$")


class Command(BaseCommand):
    help = "Przelicza kwalifikację stron (próg transakcji) i tworzy nowe strony jako szkice do przeglądu."

    @staticmethod
    def readable_street_slugs(city):
        """Ta sama nazwa ulicy w dwóch miejscowościach miasta dostaje przy imporcie dopisek SIMC
        („narutowicza-0918123”). Przed założeniem strony zamieniamy go na dzielnicę („narutowicza-wesola”).
        Ulic z istniejącą stroną nie ruszamy – ich adres już mógł trafić do Google."""
        with_page = set(Page.objects.filter(street__city=city).values_list("street_id", flat=True))
        taken = set(Street.objects.filter(city=city).values_list("slug", flat=True))
        for st in Street.objects.filter(city=city, main_district__isnull=False).select_related("main_district"):
            m = SIMC_SUFFIX.match(st.slug)
            if not m or st.id in with_page:
                continue
            new = f"{m.group(1)}-{st.main_district.slug}"
            if new not in taken:
                taken.discard(st.slug)
                taken.add(new)
                st.slug = new
                st.save(update_fields=["slug"])

    @staticmethod
    def ranking_page(city, area_n, now):
        """Ranking dzielnic i osiedli (/krakow/ranking/): kwalifikuje się od RANKING_MIN_AREAS obszarów
        ze statystyką (n ≥ 10). Zwraca 1, gdy strona powstała."""
        n = sum(1 for aid in area_n if aid != city.id)
        eligible = n >= RANKING_MIN_AREAS
        path = f"/{city.slug}/ranking/"
        page = Page.objects.filter(path=path).first()
        if page is None:
            if not eligible:
                return 0
            Page.objects.create(kind=Page.Kind.RANKING, path=path, eligible=True, eligibility_n=n,
                                eligibility_checked_at=now)
            return 1
        if page.status != Page.Status.RETIRED and (page.eligible != eligible or page.eligibility_n != n):
            page.eligible, page.eligibility_n, page.eligibility_checked_at = eligible, n, now
            page.save(update_fields=["eligible", "eligibility_n", "eligibility_checked_at"])
        return 0

    def add_arguments(self, p):
        p.add_argument("--city", required=True)

    @transaction.atomic
    def handle(self, *args, **o):
        city = Area.objects.get(kind=Area.Kind.CITY, slug=o["city"])
        threshold, now = settings.MIN_TRANSACTIONS_PER_PAGE, timezone.now()
        until = PriceStat.objects.filter(area=city, period="R12").order_by("-period_end").values_list(
            "period_end", flat=True).first()
        area_n = dict(PriceStat.objects.filter(period="R12", period_end=until, market="all", segment="all",
                                               area__isnull=False)
                      .filter(area__in=list(Area.objects.filter(city=city).values_list("id", flat=True)) + [city.id])
                      .values_list("area_id", "n"))
        street_n = dict(PriceStat.objects.filter(period="R24", market="all", segment="all", street__city=city)
                        .values_list("street_id", "n"))
        self.readable_street_slugs(city)
        subjects = [(city, None, "miasto", f"/{city.slug}/")]
        subjects += [(a, None, a.kind, f"/{city.slug}/{a.kind}/{a.slug}/") for a in Area.objects.filter(city=city)]
        subjects += [(None, s, "ulica", f"/{city.slug}/ulica/{s.slug}/") for s in Street.objects.filter(city=city)]

        live = {(p.area_id, p.street_id): p for p in Page.objects.exclude(status=Page.Status.RETIRED)
                .filter(path__startswith=f"/{city.slug}/", kind__in=[Page.Kind.CITY, Page.Kind.DISTRICT,
                                                                       Page.Kind.NEIGHBOURHOOD, Page.Kind.STREET])}
        # wycofanie to decyzja człowieka (np. duplikat dzielnicy) – strony pod tą ścieżką nie zakładamy ponownie
        retired = set(Page.objects.filter(status=Page.Status.RETIRED, path__startswith=f"/{city.slug}/")
                      .values_list("path", flat=True))
        created = updated = moved = 0
        taken = set(Page.objects.filter(path__startswith=f"/{city.slug}/").values_list("path", flat=True))
        for area, street, kind, path in subjects:
            n = area_n.get(area.id, 0) if area else street_n.get(street.id, 0)
            eligible = n >= threshold
            page = live.get((area.id if area else None, street.id if street else None))
            if page is not None and page.path != path and path not in taken:
                # zmiana slugu (np. poprawka „Piecki–Migowo” → piecki-migowo): strona przechodzi pod nowy adres
                # z zachowanym statusem, a stary adres zostaje jako wycofana strona z przekierowaniem 301
                old_path = page.path
                page.path = path
                page.save(update_fields=["path"])
                Page.objects.create(kind=kind, area=area, street=street, path=old_path, status=Page.Status.RETIRED,
                                    redirect_to=page, eligible=False)
                taken.add(path)
                moved += 1
            if page is None:
                if not eligible or path in retired:
                    continue  # strony bez danych nie tworzymy
                Page.objects.create(kind=kind, area=area, street=street, path=path, eligible=True,
                                    eligibility_n=n, eligibility_checked_at=now)
                created += 1
            elif page.eligible != eligible or page.eligibility_n != n:
                page.eligible, page.eligibility_n, page.eligibility_checked_at = eligible, n, now
                page.save(update_fields=["eligible", "eligibility_n", "eligibility_checked_at"])
                updated += 1
        created += self.ranking_page(city, area_n, now)
        totals = Page.objects.filter(path__startswith=f"/{city.slug}/").values_list("kind", "eligible")
        summary = {}
        for kind, el in totals:
            summary.setdefault(kind, [0, 0])
            summary[kind][0] += 1
            summary[kind][1] += el
        self.stdout.write(self.style.SUCCESS(
            f"{city.name}: nowe {created}, zaktualizowane {updated}, przeniesione pod nowy adres {moved}; "
            + ", ".join(f"{k}: {v[1]}/{v[0]} kwalifikuje się" for k, v in sorted(summary.items()))))
