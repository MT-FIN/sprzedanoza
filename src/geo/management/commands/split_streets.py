"""Rozdziela ulice, które w PRG mają jeden kod (SIMC + SYM_UL), a leżą w odległych miejscach miasta.

Warszawa: po przyłączeniu Wesołej (2002) i Ursusa (1977) zostały tam ulice o nazwach z centrum (Wspólna,
Fabryczna, Warszawska…). PRG daje im ten sam SIMC i SYM_UL co ulicom w centrum, więc bez podziału strona
„ul. Wspólna” mieszałaby ceny ze Śródmieścia i z Wesołej.

Punkty adresowe ulicy grupujemy (DBSCAN) z przerwą --gap metrów. Część najbliższa środka miasta zostaje
główną ulicą (part=0, ten sam rekord i adres strony), dalsze dostają osobne rekordy Street z dopiskiem
dzielnicy w adresie („wspolna-wesola”) i we frazie tytułu („przy ul. Wspólnej w Wesołej”).
Polecenie jest idempotentne – uruchamiać po każdym load_prg_addresses (które przypisuje punkty do części 0).
"""
from collections import Counter, defaultdict

from django.core.management.base import BaseCommand
from django.db import connection, transaction

from geo.models import AddressPoint, Area, Street

SQL = """
SELECT ap.id, s.simc, s.ulic,
       ST_ClusterDBSCAN(ap.geom, eps := %(gap)s, minpoints := 1) OVER (PARTITION BY s.simc, s.ulic) AS cl,
       ST_Distance(ap.geom, ST_Centroid(c.geom)) AS dist,
       (SELECT d.id FROM geo_area d WHERE d.city_id = %(city)s AND d.kind = 'dzielnica'
          AND ST_Intersects(d.geom, ap.geom) LIMIT 1) AS district
FROM geo_addresspoint ap
JOIN geo_street s ON s.id = ap.street_id
JOIN geo_area c ON c.id = %(city)s
WHERE s.city_id = %(city)s
  AND (s.simc, s.ulic) IN (
      SELECT s2.simc, s2.ulic FROM geo_addresspoint a2 JOIN geo_street s2 ON s2.id = a2.street_id
      WHERE s2.city_id = %(city)s
      GROUP BY 1, 2
      HAVING ST_MaxDistance(ST_Collect(a2.geom), ST_Collect(a2.geom)) > %(gap)s)
"""


class Command(BaseCommand):
    help = "Rozdziela odległe części ulic o tym samym kodzie TERYT (np. Wesoła i centrum Warszawy)."

    def add_arguments(self, p):
        p.add_argument("--city", required=True)
        p.add_argument("--gap", type=float, default=3500, help="przerwa w metrach, od której części są osobne")

    @transaction.atomic
    def handle(self, *args, **o):
        city = Area.objects.get(kind=Area.Kind.CITY, slug=o["city"])
        with connection.cursor() as c:
            c.execute(SQL, {"gap": o["gap"], "city": city.id})
            rows = c.fetchall()
        groups = defaultdict(lambda: defaultdict(list))  # (simc, ulic) -> klaster -> [(punkt, odległość, dzielnica)]
        for ap_id, simc, ulic, cl, dist, district in rows:
            groups[(simc, ulic)][cl].append((ap_id, dist, district))
        districts = {a.id: a for a in Area.objects.filter(city=city, kind=Area.Kind.DISTRICT)}
        taken = set(Street.objects.filter(city=city).values_list("slug", flat=True))
        split, moved = 0, 0
        for (simc, ulic), clusters in groups.items():
            parts = {s.part: s for s in Street.objects.filter(city=city, simc=simc, ulic=ulic)}
            main = parts[0] if 0 in parts else next(iter(parts.values()))
            # część główna = najbliższa środka miasta (mediana odległości punktów)
            order = sorted(clusters, key=lambda k: sorted(d for _, d, _ in clusters[k])[len(clusters[k]) // 2])
            for part, cl in enumerate(order):
                pts = clusters[cl]
                st = parts.get(part)
                if st is None:
                    d_id = Counter(d for _, _, d in pts if d).most_common(1)
                    district = districts.get(d_id[0][0]) if d_id else None
                    base = main.slug
                    slug = f"{base}-{district.slug}" if district else f"{base}-{part}"
                    while slug in taken:
                        slug += "-2"
                    taken.add(slug)
                    phrase = main.phrase + (f" {district.name_locative}" if district and district.name_locative else "")
                    st = Street.objects.create(city=city, simc=simc, ulic=ulic, part=part, name=main.name,
                                               short_name=main.short_name, prefix=main.prefix, slug=slug,
                                               dataset=main.dataset, title_phrase=phrase)
                    parts[part] = st
                    split += 1
                moved += AddressPoint.objects.filter(id__in=[i for i, _, _ in pts]).exclude(street=st).update(street=st)
        # transakcje dziedziczą ulicę po punkcie adresowym (tak jak w geocode_units)
        with connection.cursor() as c:
            c.execute("""UPDATE rcn_unit u SET street_id = a.street_id FROM geo_addresspoint a
                         WHERE u.address_point_id = a.id AND u.city_id = %s AND u.street_id IS DISTINCT FROM a.street_id""",
                      [city.id])
            units = c.rowcount
        self.stdout.write(self.style.SUCCESS(
            f"{city.name}: ulic z odległymi częściami {len(groups)}, nowe części {split}, "
            f"przeniesione punkty {moved}, transakcje z nową ulicą {units}"))
