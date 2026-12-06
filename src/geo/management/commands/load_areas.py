import json

from django.contrib.gis.geos import GeometryCollection, GEOSGeometry, MultiPolygon, Polygon
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from geo.models import Area, Dataset
from geo.utils import slug_pl


def to_multipolygon(geom):
    if isinstance(geom, Polygon):
        return MultiPolygon(geom, srid=geom.srid)
    if isinstance(geom, MultiPolygon):
        return geom
    raise CommandError(f"Nieobsługiwany typ geometrii: {geom.geom_type}")


class Command(BaseCommand):
    help = "Wczytuje obszary (dzielnice/osiedla) z GeoJSON w EPSG:4326 do geo.Area. Idempotentne (upsert po slug)."

    def add_arguments(self, p):
        p.add_argument("geojson")
        p.add_argument("--city", required=True, help="slug miasta, np. krakow")
        p.add_argument("--city-name", help="nazwa miasta – wymagana, jeśli miasto jeszcze nie istnieje")
        p.add_argument("--teryt", help="TERYT powiatu miasta, np. 1261")
        p.add_argument("--kind", required=True, choices=["dzielnica", "osiedle", "zespol"])
        p.add_argument("--historical", action="store_true", help="dawne dzielnice (np. Krzyki, Jeżyce)")
        p.add_argument("--name-prop", default="name")
        p.add_argument("--dataset", required=True, help="kod źródła, np. osm, prg-jednostki, um-wroclaw")
        p.add_argument("--dataset-name")
        p.add_argument("--licence")
        p.add_argument("--attribution")
        p.add_argument("--url")
        p.add_argument("--obligations")
        p.add_argument("--publication-allowed", action="store_true")

    def handle(self, *args, **o):
        defaults = {k: v for k, v in {
            "name": o["dataset_name"], "licence": o["licence"], "attribution": o["attribution"],
            "url": o["url"], "obligations": o["obligations"],
        }.items() if v}
        if o["publication_allowed"]:
            defaults["publication_allowed"] = True
        ds, created = Dataset.objects.get_or_create(code=o["dataset"], defaults={
            "name": o["dataset"], "licence": "?", "attribution": o["dataset"], **defaults})
        if not created and defaults:
            Dataset.objects.filter(pk=ds.pk).update(**defaults)

        features = json.load(open(o["geojson"], encoding="utf-8"))["features"]
        items = []
        for f in features:
            g = GEOSGeometry(json.dumps(f["geometry"]), srid=4326)
            g.transform(2180)
            if not g.valid:
                g = g.buffer(0)
            items.append((f["properties"], to_multipolygon(g)))

        with transaction.atomic():
            city = Area.objects.filter(kind=Area.Kind.CITY, slug=o["city"]).first()
            if city is None:
                if not o["city_name"]:
                    raise CommandError("Miasto nie istnieje – podaj --city-name i --teryt.")
                union = to_multipolygon(GeometryCollection([g for _, g in items], srid=2180).unary_union)
                city = Area.objects.create(kind=Area.Kind.CITY, name=o["city_name"], slug=o["city"],
                                           teryt=o["teryt"] or "", geom=union, area_km2=union.area / 1e6, dataset=ds)
                self.stdout.write(f"Utworzono miasto {city.name}")

            n = 0
            for props, g in items:
                name = str(props[o["name_prop"]]).strip()
                parent = city
                if o["kind"] in ("osiedle", "zespol"):
                    # rodzic przestrzennie: dzielnica zawierająca punkt wewnątrz osiedla (niezależnie od pisowni nazw)
                    parent = (Area.objects.filter(city=city, kind=Area.Kind.DISTRICT, geom__contains=g.point_on_surface)
                              .first() or city)
                code = str(props.get("nr") or props.get("teryt") or props.get("id_jednostki") or props.get("osm_id") or "")
                Area.objects.update_or_create(
                    city=city, kind=o["kind"], slug=slug_pl(name),
                    defaults={"name": name, "parent": parent, "geom": g, "area_km2": g.area / 1e6, "dataset": ds,
                              "is_historical": o["historical"], "official_code": code[:50]})
                n += 1
        self.stdout.write(self.style.SUCCESS(f"{o['kind']}: {n} obszarów wczytanych dla {city.name}"))
