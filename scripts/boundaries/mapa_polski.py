"""Uproszczona mapa województw na stronę główną → src/pages/poland_map.json (wynik jest w repozytorium).

Dane: PRG (GUGiK), warstwa A01_Granice_wojewodztw:
  https://mapy.geoportal.gov.pl/wss/service/PZGIK/PRG/WFS/AdministrativeBoundaries?service=WFS&version=2.0.0
  &request=GetFeature&typeNames=ms:A01_Granice_wojewodztw&srsName=EPSG:2180
Użycie (WSL): MAPA_GML=<plik> bash scripts/dev/manage.sh shell < scripts/boundaries/mapa_polski.py
"""
import json
import os
import xml.etree.ElementTree as ET

from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.db import connection

W, PAD, TOL = 600, 8, 3000  # szerokość w px, margines, tolerancja uproszczenia w metrach
G = "{http://www.opengis.net/gml/3.2}"
# miasta wojewódzkie: slug, nazwa, długość i szerokość geograficzna centrum
CITIES = [
    ("warszawa", "Warszawa", 21.012, 52.230), ("krakow", "Kraków", 19.938, 50.062), ("wroclaw", "Wrocław", 17.032, 51.110),
    ("poznan", "Poznań", 16.934, 52.408), ("gdansk", "Gdańsk", 18.654, 54.349), ("lodz", "Łódź", 19.456, 51.769),
    ("szczecin", "Szczecin", 14.553, 53.428), ("bydgoszcz", "Bydgoszcz", 18.000, 53.123), ("torun", "Toruń", 18.605, 53.010),
    ("lublin", "Lublin", 22.568, 51.247), ("bialystok", "Białystok", 23.159, 53.132), ("katowice", "Katowice", 19.022, 50.259),
    ("kielce", "Kielce", 20.629, 50.870), ("olsztyn", "Olsztyn", 20.480, 53.778), ("opole", "Opole", 17.923, 50.668),
    ("rzeszow", "Rzeszów", 22.004, 50.037), ("zielona-gora", "Zielona Góra", 15.506, 51.935),
    ("gorzow-wielkopolski", "Gorzów Wlkp.", 15.229, 52.733),
]


def ring(el):
    v = [float(x) for x in " ".join(p.text for p in el.iter(G + "posList")).split()]
    return list(zip(v[1::2], v[0::2]))  # w usłudze najpierw północ, potem wschód


geoms = []
for member in ET.parse(os.environ["MAPA_GML"]).getroot().iter("{http://mapserver.gis.umn.edu/mapserver}A01_Granice_wojewodztw"):
    polys = [Polygon(ring(p.find(G + "exterior")), *[ring(i) for i in p.findall(G + "interior")])
             for tag in ("Polygon", "PolygonPatch") for p in member.iter(G + tag)]
    geoms.append(MultiPolygon(polys, srid=2180))
assert len(geoms) == 16, len(geoms)

with connection.cursor() as cur:
    # uproszczenie całego podziału naraz – wspólne granice zostają wspólne
    cur.execute("SELECT ST_AsGeoJSON(ST_CoverageSimplify(g, %s) OVER (), 0) FROM (SELECT ST_GeomFromEWKB(x) g FROM unnest(%s) x) t",
                [TOL, [bytes(g.ewkb) for g in geoms]])
    simple = [json.loads(r[0]) for r in cur.fetchall()]

polys = [p for g in simple for p in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]])]
xs, ys = [x for p in polys for x, _ in p[0]], [y for p in polys for _, y in p[0]]
scale = (W - 2 * PAD) / (max(xs) - min(xs))
H = round((max(ys) - min(ys)) * scale + 2 * PAD)


def tr(x, y):
    return round((x - min(xs)) * scale + PAD, 1), round((max(ys) - y) * scale + PAD, 1)


def path(g):
    out = []
    for p in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
        for r in p:
            pts = [tr(*c) for c in r[:-1]]
            if len(pts) >= 3:
                out.append("M" + "L".join(f"{x:g} {y:g}" for x, y in pts) + "Z")
    return "".join(out)


cities = []
for slug, name, lon, lat in CITIES:
    pt = Point(lon, lat, srid=4326)
    pt.transform(2180)
    region = next(i for i, g in enumerate(geoms) if g.contains(pt))
    x, y = tr(pt.x, pt.y)
    cities.append({"slug": slug, "name": name, "x": round(x / W * 100, 2), "y": round(y / H * 100, 2), "region": region})
with open("src/pages/poland_map.json" if os.path.isdir("src/pages") else "pages/poland_map.json", "w", encoding="utf-8", newline="\n") as f:
    json.dump({"w": W, "h": H, "regions": [path(g) for g in simple], "cities": cities}, f, ensure_ascii=False, indent=0)
print(W, H, sum(len(path(g)) for g in simple), len(cities))
