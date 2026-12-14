"""Punkty adresowe i ulice PRG dla miasta przez OGC API Features GUGiK (MVP).
Produkcyjnie: paczki PRG per województwo + ogr2ogr; API wystarcza dla kilku miast."""
import json
import math
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.contrib.gis.gdal import CoordTransform, SpatialReference
from django.contrib.gis.geos import Point, Polygon
from django.core.management.base import BaseCommand
from django.db import transaction

from geo.models import AddressPoint, Area, Dataset, Street
from geo.grammar import strip_street_type
from geo.utils import slug_pl

TILE = 0.01  # stopnie
PREFIXES = {"aleja": "al.", "aleje": "al.", "plac": "pl.", "osiedle": "os.", "rondo": "rondo", "skwer": "skwer",
            "bulwar": "bulw.", "rynek": "rynek", "ul.": "ul.", "al.": "al.", "pl.": "pl.",
            "wybrzeże": "", "wyspa": "", "zaułek": "", "przejście": "", "pasaż": "", "most": "", "grobla": ""}
# PRG Wrocławia zapisuje te typy małą literą („wybrzeże Wyspiańskiego”) – to nazwa własna, pokazujemy wielką.
CAPITALIZE = {"wybrzeże", "wyspa", "zaułek", "przejście", "pasaż", "most", "grobla", "skwer", "bulwar", "rondo"}


def street_name_prefix(name):
    """Nazwa do zapisania i skrót typu: „ul. Trzmielowicka” → („ul. Trzmielowicka”, „ul.”) – skrót z nazwy
    zdejmuje Street.bare_name; „wybrzeże Wyspiańskiego” → („Wybrzeże Wyspiańskiego”, „”)."""
    first = name.split()[0].lower()
    if first in CAPITALIZE:
        name = name[0].upper() + name[1:]
    return name, PREFIXES.get(first, "ul.")


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": settings.HTTP_USER_AGENT})
    last = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except Exception as e:
            last = e
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"{url}: {last}")


def fetch_tile(bbox):
    out, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"f": "json", "limit": 100, "offset": offset, "bbox": ",".join(f"{v:.4f}" for v in bbox)})
        d = get_json(f"{settings.PRG_ADDRESS_API}?{q}")
        out.extend(d.get("features", []))
        n = d.get("numberReturned", 0)
        offset += n
        if n == 0 or offset >= (d.get("numberMatched") or 0):
            return out


class Command(BaseCommand):
    help = "Wczytuje ulice i punkty adresowe PRG w granicach miasta (geo.Street, geo.AddressPoint)."

    def add_arguments(self, p):
        p.add_argument("--city", required=True)
        p.add_argument("--workers", type=int, default=8)

    def handle(self, *args, **o):
        city = Area.objects.get(kind=Area.Kind.CITY, slug=o["city"])
        ds, _ = Dataset.objects.get_or_create(code="prg-ad", defaults={
            "name": "PRG – punkty adresowe i ulice (GUGiK)", "url": settings.PRG_ADDRESS_API,
            "licence": "PRG – dane otwarte", "attribution": "Punkty adresowe: PRG, GUGiK", "publication_allowed": True})

        geom_ll = city.geom.transform(4326, clone=True)
        xmin, ymin, xmax, ymax = geom_ll.extent
        tiles = []
        for i in range(math.floor(xmin / TILE), math.ceil(xmax / TILE)):
            for j in range(math.floor(ymin / TILE), math.ceil(ymax / TILE)):
                bbox = (i * TILE, j * TILE, (i + 1) * TILE, (j + 1) * TILE)
                if Polygon.from_bbox(bbox).intersects(geom_ll):
                    tiles.append(bbox)
        self.stdout.write(f"{city.name}: {len(tiles)} kafelków")

        t0, feats = time.time(), {}
        with ThreadPoolExecutor(o["workers"]) as ex:
            for k, res in enumerate(ex.map(fetch_tile, tiles), 1):
                for f in res:
                    feats[f["id"]] = f
                if k % 50 == 0:
                    self.stdout.write(f"  {k}/{len(tiles)} kafelków, {len(feats)} punktów ({time.time() - t0:.0f}s)")

        prepared = city.geom.prepared
        ct = CoordTransform(SpatialReference(4326), SpatialReference(2180))  # jeden obiekt: transform(2180) per punkt = ~8 ms
        points, streets = [], {}
        for f in feats.values():
            lon, lat = f["geometry"]["coordinates"][:2]
            pt = Point(lon, lat, srid=4326)
            pt.transform(ct)
            if not prepared.contains(pt):
                continue
            p = f["properties"]
            simc, ulic = p.get("idSIMCNazwyMiejscowosci") or "", p.get("idULICNazwyUlicy") or ""
            if ulic and p.get("nazwaUlicy"):
                streets[(simc, ulic)] = p["nazwaUlicy"]
            points.append((p, pt, simc, ulic))

        with transaction.atomic():
            existing = {(s.simc, s.ulic): s for s in Street.objects.filter(city=city, part=0)}
            used_slugs = set(Street.objects.filter(city=city).values_list("slug", flat=True))
            new = []
            with_page = set(Street.objects.filter(city=city, pages__isnull=False).values_list("id", flat=True))
            for (simc, ulic), raw_name in streets.items():
                name, prefix = street_name_prefix(raw_name)
                if (simc, ulic) in existing:
                    st = existing[(simc, ulic)]
                    fields = []
                    if (st.name, st.prefix) != (name, prefix):  # poprawka reguł nazw
                        st.name, st.prefix = name, prefix
                        fields += ["name", "prefix"]
                    # adres ze skrótem w nazwie („ul-gazowa”) poprawiamy tylko, gdy ulica nie ma jeszcze strony
                    new_slug = slug_pl(strip_street_type(name) if prefix in ("ul.", "al.", "pl.") else name)
                    if (st.slug == slug_pl(raw_name) != new_slug and st.id not in with_page
                            and new_slug not in used_slugs):
                        used_slugs.discard(st.slug)
                        used_slugs.add(new_slug)
                        st.slug = new_slug
                        fields.append("slug")
                    if fields:
                        st.save(update_fields=fields)
                    continue
                slug = slug_pl(strip_street_type(name) if prefix in ("ul.", "al.", "pl.") else name)
                if slug in used_slugs:  # ta sama nazwa w innej miejscowości w granicach miasta
                    slug = f"{slug}-{simc}"
                used_slugs.add(slug)
                new.append(Street(city=city, simc=simc, ulic=ulic, name=name, slug=slug, prefix=prefix, dataset=ds))
            Street.objects.bulk_create(new, batch_size=2000)
            by_key = {(s.simc, s.ulic): s.id for s in Street.objects.filter(city=city, part=0)}

            objs = [AddressPoint(prg_id=p["idLokalny"], street_id=by_key.get((simc, ulic)), simc=simc,
                                 number=p.get("numerPorzadkowy") or "", postcode=p.get("kodPocztowy") or "",
                                 geom=pt, version=p.get("idWersja") or "", dataset=ds)
                    for p, pt, simc, ulic in points]
            AddressPoint.objects.bulk_create(objs, batch_size=5000, update_conflicts=True, unique_fields=["prg_id"],
                                             update_fields=["street", "simc", "number", "postcode", "geom", "version"])
        self.stdout.write(self.style.SUCCESS(
            f"Ulice: {len(by_key)} (nowe {len(new)}), punkty adresowe: {len(objs)} ({time.time() - t0:.0f}s)"))
