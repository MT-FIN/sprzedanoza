from django.core.management.base import BaseCommand
from django.db import connection, transaction

from geo.models import Area

# Osiedle przestrzennie; dzielnica = rodzic osiedla (spójna hierarchia). Punkt na granicy -> deterministycznie jeden obszar.
SQL_NEIGHBOURHOOD = """
UPDATE rcn_unit u SET neighbourhood_id = a.id,
       district_id = CASE WHEN p.kind = 'dzielnica' THEN p.id END
FROM rcn_unit u2
CROSS JOIN LATERAL (
    SELECT id, parent_id FROM geo_area
    WHERE city_id = %(city)s AND kind = 'osiedle' AND ST_Covers(geom, u2.geom)
    ORDER BY id LIMIT 1
) a
LEFT JOIN geo_area p ON p.id = a.parent_id
WHERE u.id = u2.id AND u2.city_id = %(city)s AND u2.geom IS NOT NULL
"""
# Lokale bez dzielnicy (miasto bez osiedli albo osiedle bez rodzica) – przypisanie wprost do dzielnicy.
SQL_DISTRICT = """
UPDATE rcn_unit u SET district_id = a.id
FROM rcn_unit u2
CROSS JOIN LATERAL (
    SELECT id FROM geo_area
    WHERE city_id = %(city)s AND kind = 'dzielnica' AND ST_Covers(geom, u2.geom)
    ORDER BY id LIMIT 1
) a
WHERE u.id = u2.id AND u2.city_id = %(city)s AND u2.geom IS NOT NULL AND u2.district_id IS NULL
"""


class Command(BaseCommand):
    help = "Przypisuje lokale do osiedli i dzielnic (przeliczenie całego miasta)."

    def add_arguments(self, p):
        p.add_argument("--city", required=True)

    @transaction.atomic
    def handle(self, *args, **o):
        city = Area.objects.get(kind=Area.Kind.CITY, slug=o["city"])
        with connection.cursor() as c:
            c.execute("UPDATE rcn_unit SET neighbourhood_id = NULL, district_id = NULL WHERE city_id = %s", [city.id])
            c.execute(SQL_NEIGHBOURHOOD, {"city": city.id})
            n1 = c.rowcount
            c.execute(SQL_DISTRICT, {"city": city.id})
            n2 = c.rowcount
            c.execute("""SELECT count(*), count(neighbourhood_id), count(district_id)
                         FROM rcn_unit WHERE city_id = %s AND geom IS NOT NULL""", [city.id])
            total, with_n, with_d = c.fetchone()
        self.stdout.write(self.style.SUCCESS(
            f"Osiedle: {with_n}/{total}, dzielnica: {with_d}/{total} (aktualizacje {n1} + {n2})"))
