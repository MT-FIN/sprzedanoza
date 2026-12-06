from django.core.management.base import BaseCommand
from django.db import connection

from geo.models import Area

SQL = """
UPDATE rcn_unit u
SET address_point_id = a.id, street_id = a.street_id,
    geocode_distance_m = ST_Distance(u.geom, a.geom), geocode_method = 'prg_nearest'
FROM rcn_unit u2
CROSS JOIN LATERAL (
    SELECT ap.id, ap.street_id, ap.geom FROM geo_addresspoint ap
    WHERE ST_DWithin(ap.geom, u2.geom, %(radius)s)
    ORDER BY ap.geom <-> u2.geom
    LIMIT 1
) a
WHERE u.id = u2.id AND u2.city_id = %(city)s AND u2.geom IS NOT NULL
  AND (%(all)s OR u2.address_point_id IS NULL)
"""


class Command(BaseCommand):
    help = "Geokodowanie lokali do najbliższego punktu adresowego PRG (KNN, promień w metrach)."

    def add_arguments(self, p):
        p.add_argument("--city", required=True)
        p.add_argument("--radius", type=float, default=150)
        p.add_argument("--all", action="store_true")

    def handle(self, *args, **o):
        city = Area.objects.get(kind=Area.Kind.CITY, slug=o["city"])
        with connection.cursor() as c:
            c.execute(SQL, {"radius": o["radius"], "city": city.id, "all": o["all"]})
            n = c.rowcount
            c.execute("""SELECT count(*) FILTER (WHERE address_point_id IS NOT NULL), count(*),
                                percentile_cont(0.5) WITHIN GROUP (ORDER BY geocode_distance_m),
                                percentile_cont(0.9) WITHIN GROUP (ORDER BY geocode_distance_m)
                         FROM rcn_unit WHERE city_id = %s AND geom IS NOT NULL""", [city.id])
            ok, total, med, p90 = c.fetchone()
        self.stdout.write(self.style.SUCCESS(
            f"Zaktualizowano {n}; dopasowane {ok}/{total} ({100 * ok / max(total, 1):.1f}%), "
            f"mediana {med or 0:.1f} m, P90 {p90 or 0:.1f} m"))
