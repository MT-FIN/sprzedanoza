"""„Ceny w mojej okolicy”: współrzędne z przeglądarki → najmniejszy obszar z widoczną stroną.

Współrzędne przychodzą w treści zapytania POST (nie w adresie, więc nie trafiają do dzienników), zaokrąglone
w przeglądarce do 3 miejsc po przecinku (ok. 100 m). Nigdzie ich nie zapisujemy.
"""
import math

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point

from geo.models import Area
from pages.data import area_path

POLAND = (14.0, 48.9, 24.3, 55.0)  # lon_min, lat_min, lon_max, lat_max – z niewielkim zapasem
COARSE_M = 2000  # przy słabszej dokładności (np. komputer bez GPS) pokazujemy miasto, nie osiedle


def parse(body):
    """(lon, lat, dokładność w metrach) albo None, gdy dane są niepoprawne."""
    try:
        lat, lon = float(body["lat"]), float(body["lon"])
        acc = float(body.get("acc") or 0)
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return None
    if not all(map(math.isfinite, (lat, lon, acc))) or abs(lat) > 90 or abs(lon) > 180:
        return None
    return round(lon, 3), round(lat, 3), acc


def find(lon, lat, acc, entries):
    """entries – indeks wyszukiwarki (tylko widoczne strony ze statystyką)."""
    if not (POLAND[0] <= lon <= POLAND[2] and POLAND[1] <= lat <= POLAND[3]):
        return {"result": None, "nearest": None}
    point = Point(lon, lat, srid=4326)
    by_url = {e["url"]: e for e in entries if e["type"] != "ulica"}
    areas = Area.objects.filter(geom__covers=point).select_related("city").defer("geom", "city__geom")
    if acc > COARSE_M:
        areas = areas.filter(kind=Area.Kind.CITY)
    rank = {Area.Kind.NEIGHBOURHOOD: 0, Area.Kind.CLUSTER: 1, Area.Kind.DISTRICT: 2, Area.Kind.CITY: 3}
    for a in sorted(areas, key=lambda a: rank.get(a.kind, 9)):
        hit = by_url.get(area_path(a))
        if hit:
            return {"result": hit, "coarse": acc > COARSE_M}
    cities = (Area.objects.filter(kind=Area.Kind.CITY).annotate(away=Distance("geom", point))
              .defer("geom").order_by("away"))
    for c in cities:
        hit = by_url.get(area_path(c))
        if hit:
            return {"result": None, "nearest": {"name": hit["name"], "url": hit["url"],
                                                "km": max(1, round(c.away.km))}}
    return {"result": None, "nearest": None}
