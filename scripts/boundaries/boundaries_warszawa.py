"""Convert downloaded Warsaw boundary sources to GeoJSON EPSG:4326 (lon, lat).
Usage: python -I -X utf8 boundaries_warszawa.py RAW_DIR OUT_DIR
Inputs in RAW_DIR (downloaded earlier with curl):
  prg_GranicaJednostkiEwidencyjnej.json  - GUGiK PRG OGC API Features (CRS84), jednostki ewidencyjne 1465xx_8 = dzielnice
  mv_R_GRANICE_DZIELNIC_4_8.json         - mapa.um.warszawa.pl MapViewer dataserver, dzielnice
  mv_G_OBSZARY_MSI.json                  - mapa.um.warszawa.pl MapViewer dataserver, obszary MSI
  osm_admin_9_10_11.json                 - Overpass out geom, boundary=administrative admin_level 9/10/11
"""
import json
import sys
from pathlib import Path

from shapely.geometry import Polygon, MultiPolygon, LineString, mapping, shape
from shapely.ops import polygonize, unary_union, linemerge
from pyproj import Transformer

RAW, OUT = Path(sys.argv[1]), Path(sys.argv[2])
to_pl = Transformer.from_crs(4326, 2180, always_xy=True)

LIC_PRG = "PRG (GUGiK) - otwarte dane, bezpłatne, także komercyjnie (art. 40a ust. 2 pkt 1 lit. a Pgik); źródło: GUGiK"
LIC_UM = ("Urząd m.st. Warszawy - ponowne wykorzystanie bezpłatne, niezależnie od celu; wymagane: wskazanie źródła "
          "(Urząd m.st. Warszawy), aktualności i daty pozyskania, info o modyfikacji, powiadomienie e-mail BG")
LIC_OSM = "ODbL 1.0 - © OpenStreetMap contributors (atrybucja; share-alike dla bazy pochodnej)"


def fix(g):
    if not g.is_valid:
        g = g.buffer(0)
    return g


def write(name, feats):
    fc = {"type": "FeatureCollection", "features": feats}
    p = OUT / name
    p.write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")
    print(f"{p.name}: {len(feats)} obiektów")


def feat(geom, **props):
    return {"type": "Feature", "geometry": mapping(geom), "properties": props}


def oracle_geom(g):
    """MapViewer dataserver geometry: rings as flat [x, y, x, y, ...] lists."""
    def ring(flat):
        return list(zip(flat[0::2], flat[1::2]))
    if g["type"] == "Polygon":
        rs = [ring(r) for r in g["coordinates"]]
        return fix(Polygon(rs[0], rs[1:]))
    if g["type"] == "MultiPolygon":
        ps = []
        for poly in g["coordinates"]:
            rs = [ring(r) for r in poly]
            ps.append(Polygon(rs[0], rs[1:]))
        return fix(MultiPolygon(ps))
    raise ValueError(g["type"])


def area_pl(g):
    from shapely import transform
    import numpy as np
    return transform(g, lambda c: np.column_stack(to_pl.transform(c[:, 0], c[:, 1]))).area


def parent_of(g, dz):
    best, ba = "", 0.0
    for name, dg in dz:
        if g.intersects(dg):
            a = g.intersection(dg).area
            if a > ba:
                best, ba = name, a
    share = ba / g.area if g.area else 0
    return best, share


# --- PRG dzielnice
prg = json.load(open(RAW / "prg_GranicaJednostkiEwidencyjnej.json", encoding="utf-8"))
dz_feats, dz_geoms = [], []
for f in prg["features"]:
    p = f["properties"]
    if not p["kod"].startswith("1465"):
        continue
    name = p["nazwaJednostki"].replace(" - dzielnica", "").strip()
    g = fix(shape(f["geometry"]))
    dz_geoms.append((name, g))
    dz_feats.append(feat(g, name=name, level="dzielnica", parent="Warszawa", teryt=p["kod"],
                         source="PRG GUGiK - GranicaJednostkiEwidencyjnej (ogcapi.geoportal.gov.pl)",
                         source_version=p.get("idWersja"), licence=LIC_PRG))
write("warszawa_dzielnica_prg.geojson", sorted(dz_feats, key=lambda x: x["properties"]["name"]))

# --- UM dzielnice
um = json.load(open(RAW / "mv_R_GRANICE_DZIELNIC_4_8.json", encoding="utf-8"))
feats = []
for f in um["features"]:
    name = f["properties"]["NAZWA_SERWIS"].strip()
    feats.append(feat(oracle_geom(f["geometry"]), name=name, level="dzielnica", parent="Warszawa",
                      source="Urząd m.st. Warszawy - mapa.um.warszawa.pl (MapViewer DANE_WAWA, R_GRANICE_DZIELNIC_4_8)",
                      licence=LIC_UM))
write("warszawa_dzielnica_um.geojson", feats)

# --- UM obszary MSI
msi = json.load(open(RAW / "mv_G_OBSZARY_MSI.json", encoding="utf-8"))
feats, low = [], []
for f in msi["features"]:
    name = f["properties"]["NAZWA_SERWIS"].strip()
    g = oracle_geom(f["geometry"])
    par, share = parent_of(g, dz_geoms)
    if share < 0.95:
        low.append((name, par, round(share, 3)))
    feats.append(feat(g, name=name, level="osiedle", parent=par, parent_share=round(share, 3),
                      area_km2=round(area_pl(g) / 1e6, 3),
                      source="Urząd m.st. Warszawy - obszary Miejskiego Systemu Informacji (mapa.um.warszawa.pl, G_OBSZARY_MSI)",
                      licence=LIC_UM))
write("warszawa_osiedle_msi.geojson", sorted(feats, key=lambda x: (x["properties"]["parent"], x["properties"]["name"])))
print("MSI z udziałem w dzielnicy <95%:", low)

# --- OSM admin_level 9 / 10 / 11
osm_path = RAW / "osm_admin_9_10_11.json"
if osm_path.exists() and osm_path.read_text(encoding="utf-8")[:1] == "{":
    osm = json.load(open(osm_path, encoding="utf-8"))

    def rel_geom(e):
        outer, inner = [], []
        for m in e.get("members", []):
            if m["type"] != "way" or "geometry" not in m:
                continue
            line = LineString([(c["lon"], c["lat"]) for c in m["geometry"]])
            (inner if m.get("role") == "inner" else outer).append(line)
        polys = list(polygonize(linemerge(unary_union(outer)) if outer else []))
        g = unary_union(polys) if polys else None
        if g is not None and inner:
            holes = list(polygonize(linemerge(unary_union(inner))))
            if holes:
                g = g.difference(unary_union(holes))
        return fix(g) if g is not None else None

    by_level = {"9": [], "10": [], "11": []}
    for e in osm["elements"]:
        if e["type"] != "relation":
            continue
        t = e["tags"]
        lvl = t.get("admin_level")
        if lvl not in by_level:
            continue
        g = rel_geom(e)
        if g is None or g.is_empty:
            print("OSM: brak geometrii", t.get("name"))
            continue
        by_level[lvl].append((t.get("name", "?"), g, e["id"], t))
    osm_dz = [(n, g) for n, g, _, _ in by_level["9"]]
    feats = [feat(g, name=n, level="dzielnica", parent="Warszawa", osm_id=f"r{i}",
                  source="OpenStreetMap (Overpass) boundary=administrative admin_level=9", licence=LIC_OSM)
             for n, g, i, _ in by_level["9"]]
    write("warszawa_dzielnica_osm.geojson", feats)
    for lvl, tag in (("10", "osiedle"), ("11", "osiedle")):
        feats = []
        for n, g, i, t in by_level[lvl]:
            par, share = parent_of(g, dz_geoms)
            feats.append(feat(g, name=n, level="osiedle", parent=par, parent_share=round(share, 3), osm_id=f"r{i}",
                              source=f"OpenStreetMap (Overpass) boundary=administrative admin_level={lvl}",
                              licence=LIC_OSM))
        write(f"warszawa_osiedle_osm{lvl}.geojson", sorted(feats, key=lambda x: (x["properties"]["parent"], x["properties"]["name"])))
else:
    print("OSM: brak pliku / błąd Overpass")
