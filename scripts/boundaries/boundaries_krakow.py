"""Granice obszarów dla Krakowa (TERYT 1261): dzielnice + osiedla (obszary/jednostki SIM).
Usage: python -I -X utf8 boundaries_krakow.py [fetch_osm] [build]
Źródła:
  MSIP Kraków ArcGIS REST (msip.um.krakow.pl/arcgis/rest/services/Obserwatorium/...)
    Dzielnice/MapServer/0 (18), ZTP_SIM/MapServer/1 Obszary SIM (105), ZTP_SIM/MapServer/0 Jednostki SIM (123)
  OSM Overpass: boundary=administrative admin_level 9 (dzielnice), 11 (obszary SIM), place=suburb/quarter/neighbourhood
"""
import json, sys, time, urllib.request, urllib.parse
from pathlib import Path
import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString, Polygon, MultiPolygon, Point
from shapely.ops import polygonize, unary_union

S = Path("C:/Users/finitec/AppData/Local/Temp/claude/s/007127890740/scratchpad/boundaries")
RAW = S / "raw_krakow"
MSIP = "https://msip.um.krakow.pl/arcgis/rest/services/Obserwatorium"
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter"]
LIC_MSIP = ("Brak otwartej licencji: regulamin MSIP Obserwatorium (2016) dopuszcza użycie treści do celów niekomercyjnych; "
            "użycie komercyjne = ponowne wykorzystywanie ISP na wniosek/zgoda UMK. Granice wynikają z aktów prawa miejscowego "
            "(uchwała RMK XCIX/1495/14; zarządzenie PMK 2260/2022). Atrybucja: 'Źródło: MSIP UM Kraków / ZTP Kraków'")
LIC_OSM = "ODbL 1.0 (© OpenStreetMap contributors; atrybucja, share-alike dla bazy pochodnej)"

Q_ADMIN = """[out:json][timeout:300];
area["name"="Kraków"]["boundary"="administrative"]["admin_level"="8"]->.a;
relation(area.a)["boundary"="administrative"]["admin_level"~"^(9|10|11)$"];
out geom;"""
Q_PLACE = """[out:json][timeout:300];
area["name"="Kraków"]["boundary"="administrative"]["admin_level"="8"]->.a;
nwr(area.a)["place"~"^(suburb|quarter|neighbourhood)$"];
out geom;"""


def overpass(q, out):
    if out.exists() and out.stat().st_size > 1000:
        return json.loads(out.read_text(encoding="utf-8"))
    for attempt in range(6):
        for url in OVERPASS:
            try:
                req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": q}).encode(),
                                             headers={"User-Agent": "boundaries-research/1.0"})
                raw = urllib.request.urlopen(req, timeout=320).read()
                d = json.loads(raw)
                out.write_bytes(raw)
                return d
            except Exception as e:
                print("overpass fail", url, str(e)[:100])
        time.sleep(30 * (attempt + 1))
    raise SystemExit("Overpass niedostępny")


def rel_polygon(el):
    lines = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]])
             for m in el.get("members", []) if m["type"] == "way" and m.get("geometry") and m["role"] in ("outer", "")]
    inner = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]])
             for m in el.get("members", []) if m["type"] == "way" and m.get("geometry") and m["role"] == "inner"]
    polys = list(polygonize(unary_union(lines)))
    if not polys:
        return None
    g = unary_union(polys)
    if inner:
        holes = list(polygonize(unary_union(inner)))
        if holes:
            g = g.difference(unary_union(holes))
    return g


def way_polygon(el):
    pts = [(p["lon"], p["lat"]) for p in el.get("geometry", [])]
    if len(pts) >= 4 and pts[0] == pts[-1]:
        return Polygon(pts)
    return None


def osm_to_gdf(d):
    rows = []
    for el in d["elements"]:
        t = el.get("tags", {})
        g = None
        if el["type"] == "relation":
            g = rel_polygon(el)
        elif el["type"] == "way":
            g = way_polygon(el)
        elif el["type"] == "node":
            g = Point(el["lon"], el["lat"])
        rows.append({"osm_id": f"{el['type'][0]}{el['id']}", "name": t.get("name"), "admin_level": t.get("admin_level"),
                     "place": t.get("place"), "geometry": g})
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=4326)


def add_parent(gdf, dz):
    """parent = dzielnica o największym przecięciu powierzchni."""
    a = gdf.to_crs(2180)
    b = dz.to_crs(2180)[["name", "geometry"]].rename(columns={"name": "dz"})
    inter = gpd.overlay(a.reset_index()[["index", "geometry"]], b, how="intersection", keep_geom_type=True)
    inter["ar"] = inter.area
    best = inter.sort_values("ar").groupby("index").last()
    gdf = gdf.copy()
    gdf["parent"] = gdf.index.map(best["dz"])
    return gdf


def save(gdf, level, src, lic, fname, extra=()):
    out = gdf.copy()
    out["level"] = level
    out["source"] = src
    out["licence"] = lic
    if "parent" not in out:
        out["parent"] = None
    cols = ["name", "level", "parent", "source", "licence", *extra, "geometry"]
    out = out[cols].to_crs(4326)
    out["geometry"] = out.geometry.make_valid()
    p = S / fname
    p.write_text(out.to_json(ensure_ascii=False, drop_id=True), encoding="utf-8")
    print("zapisano", p, len(out))


MSIP_LAYERS = {"msip_dzielnice": "Dzielnice/MapServer/0", "msip_obszary_sim": "ZTP_SIM/MapServer/1",
               "msip_jednostki_sim": "ZTP_SIM/MapServer/0", "msip_jednostki_urb": "granice_ewid/MapServer/3",
               "msip_obreby": "granice_ewid/MapServer/1"}


def fetch_msip():
    for fn, lay in MSIP_LAYERS.items():
        p = RAW / f"{fn}.geojson"
        if p.exists():
            continue
        u = f"{MSIP}/{lay}/query?where=1%3D1&outFields=*&outSR=4326&returnGeometry=true&f=geojson"
        p.write_bytes(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read())


def build():
    RAW.mkdir(parents=True, exist_ok=True)
    fetch_msip()
    # MSIP
    dz = gpd.read_file(RAW / "msip_dzielnice.geojson")
    dz["name"] = dz["nazwa"]
    dz["nr"] = dz["nr_dzielni"]
    save(dz, "dzielnica", "MSIP Kraków – Dzielnice administracyjne (Obserwatorium/Dzielnice/MapServer/0)", LIC_MSIP,
         "krakow_dzielnica_msip.geojson", extra=("nr",))
    dz_named = dz[["name", "nr", "geometry"]]
    nr2name = dict(zip(dz["nr"], dz["name"]))
    for lay, fname, src in [("msip_obszary_sim", "krakow_osiedle_msip_sim.geojson", "MSIP/ZTP Kraków – Obszary SIM (Obserwatorium/ZTP_SIM/MapServer/1; zarządzenie PMK 2260/2022)"),
                            ("msip_jednostki_sim", "krakow_osiedle_msip_jednostki_sim.geojson", "MSIP/ZTP Kraków – Jednostki SIM (Obserwatorium/ZTP_SIM/MapServer/0)")]:
        g = gpd.read_file(RAW / f"{lay}.geojson")
        g["name"] = g["nazwa_sim"].str.strip()
        g["parent"] = g["nr_dziel"].map(nr2name)
        chk = add_parent(g[["name", "geometry"]], dz_named)
        mism = (chk["parent"] != g["parent"]).sum()
        print(lay, "parent z atrybutu vs przecięcie – niezgodnych:", mism)
        save(g, "osiedle", src, LIC_MSIP, fname)

    # OSM
    d = overpass(Q_ADMIN, RAW / "osm_admin_geom.json")
    print("OSM timestamp", d.get("osm3s", {}).get("timestamp_osm_base"))
    o = osm_to_gdf(d)
    o9 = o[o.admin_level == "9"].reset_index(drop=True)
    o11 = o[o.admin_level == "11"].reset_index(drop=True)
    print("OSM admin9", len(o9), "brak geometrii", o9.geometry.isna().sum(), "| admin11", len(o11), "brak geometrii", o11.geometry.isna().sum())
    o9 = o9[o9.geometry.notna()]
    o11 = o11[o11.geometry.notna()].reset_index(drop=True)
    # usuń relacje-agregaty zawierające inne obszary SIM (np. 'Wesoła' = Wesoła I + Wesoła II)
    pts = o11.to_crs(2180)
    agg = [i for i, g in pts.geometry.items()
           if any(j != i and g.buffer(5).contains(h) for j, h in pts.geometry.items())]
    print("OSM admin11 agregaty usunięte:", o11.loc[agg, "name"].tolist())
    o11 = o11.drop(index=agg)
    save(o9, "dzielnica", "OpenStreetMap (Overpass) boundary=administrative admin_level=9", LIC_OSM,
         "krakow_dzielnica_osm.geojson", extra=("osm_id",))
    o11 = add_parent(o11.reset_index(drop=True), o9.reset_index(drop=True))
    save(o11, "osiedle", "OpenStreetMap (Overpass) boundary=administrative admin_level=11 (obszary SIM)", LIC_OSM,
         "krakow_osiedle_osm_sim.geojson", extra=("osm_id",))

    # place=* – ocena pokrycia
    dp = overpass(Q_PLACE, RAW / "osm_place_geom.json")
    p = osm_to_gdf(dp)
    p["gtype"] = p.geometry.geom_type.fillna("none")
    print("OSM place: ", p.groupby(["place", "gtype"]).size().to_string())
    poly = p[p.gtype.isin(["Polygon", "MultiPolygon"])].reset_index(drop=True)
    if len(poly):
        poly = add_parent(poly, o9.reset_index(drop=True))
        save(poly, "osiedle", "OpenStreetMap (Overpass) place=suburb/quarter/neighbourhood (poligony)", LIC_OSM,
             "krakow_osiedle_osm_place.geojson", extra=("osm_id", "place"))
    # porównanie nazw MSIP SIM vs OSM admin11
    ms = set(gpd.read_file(RAW / "msip_obszary_sim.geojson")["nazwa_sim"].str.strip())
    os_ = set(o11["name"])
    print("SIM tylko w MSIP:", sorted(ms - os_))
    print("SIM tylko w OSM:", sorted(os_ - ms))


if __name__ == "__main__":
    build()
