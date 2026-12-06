"""Build Poznań area boundaries (dzielnica / osiedle) as GeoJSON EPSG:4326.
Usage: python -I -X utf8 boundaries_poznan.py [build|osm]
Inputs in boundaries/raw_poznan (downloaded separately with curl):
  samorzady_pomocnicze_wgs.json  - poznan.pl featureserver, layer samorzady_pomocnicze_wgs (42 osiedla)
  prg_obreby.gml                 - GUGiK PRG WFS A06_Granice_obrebow_ewidencyjnych (bbox Poznań)
  osm_poznan.json                - Overpass 'out geom' (optional)
"""
import json, sys, re
from pathlib import Path
import geopandas as gpd
import pandas as pd
from shapely.geometry import shape, Polygon, MultiPolygon, LineString
from shapely.ops import unary_union, polygonize, linemerge

SP = Path("C:/Users/finitec/AppData/Local/Temp/claude/s/007127890740/scratchpad/boundaries")
RAW = SP / "raw_poznan"

LIC_POZ = "Miasto Poznań – Zarządzenie PMP 15/2017/K: ponowne wykorzystanie bez wniosku i bezpłatnie (także komercyjne) pod warunkiem podania źródła, czasu wytworzenia/pozyskania i informacji o przetworzeniu"
LIC_PRG = "PRG GUGiK – dane otwarte, nieodpłatne, dozwolone użycie komercyjne (art. 40a ust. 2 pkt 1 Pgik); atrybucja 'Źródło: GUGiK/PRG'"
LIC_OSM = "ODbL 1.0 – atrybucja '© OpenStreetMap contributors', share-alike dla bazy pochodnej"

# Cadastral obręby are numbered per historical dzielnica (0001-0016 Nowe Miasto, 002x Jeżyce,
# 003x-004x Grunwald, 005x Stare Miasto, 006x Wilda) - legacy of the 5 former jednostki ewidencyjne.
def obreb_to_dzielnica(num):
    n = int(num)
    if n < 20: return "Nowe Miasto"
    if n < 30: return "Jeżyce"
    if n < 50: return "Grunwald"
    if n < 60: return "Stare Miasto"
    return "Wilda"


def save(gdf, path):
    gdf = gdf.to_crs(4326)
    gdf.to_file(path, driver="GeoJSON", engine="pyogrio", COORDINATE_PRECISION=7)
    print("saved", path, len(gdf))


def dzielnice_prg():
    g = gpd.read_file(RAW / "prg_obreby.gml")
    g = g[g["JPT_KOD_JE"].str.startswith("306401_1.")].copy()
    g["obreb"] = g["JPT_KOD_JE"].str.split(".").str[1]
    g["name"] = g["obreb"].map(obreb_to_dzielnica)
    print("obręby:", len(g), "wersja:", g["WERSJA_OD"].max(), "wazny_od:", g["WAZNY_OD"].max())
    for nm, sub in g.groupby("name"):
        print(f"  {nm}: {', '.join(sub.sort_values('obreb')['JPT_NAZWA_'].str.title())}")
    d = g.dissolve(by="name", as_index=False)[["name", "geometry"]]
    d["geometry"] = d.geometry.buffer(0)
    d["level"] = "dzielnica"
    d["parent"] = "Poznań"
    d["source"] = "PRG GUGiK, obręby ewidencyjne 306401_1.* zgrupowane wg numeracji (WFS AdministrativeBoundaries)"
    d["licence"] = LIC_PRG
    return d[["name", "level", "parent", "source", "licence", "geometry"]]


def osiedla_poznan():
    d = json.load(open(RAW / "samorzady_pomocnicze_wgs.json", encoding="utf-8"))
    rows = [{"name": f["properties"]["nazwa"].strip(), "geometry": shape(f["geometry"]).buffer(0)} for f in d["features"]]
    g = gpd.GeoDataFrame(rows, crs=4326)
    g["level"] = "osiedle"
    g["source"] = "Miasto Poznań, featureserver samorzady_pomocnicze_wgs (www.poznan.pl/featureserver)"
    g["licence"] = LIC_POZ
    return g


def add_parent(child, parents):
    c = child.to_crs(2180)
    p = parents.to_crs(2180)
    out, share = [], []
    for geom in c.geometry:
        inter = [(geom.intersection(pg).area, nm) for pg, nm in zip(p.geometry, p["name"])]
        inter.sort(reverse=True)
        out.append(inter[0][1] if inter[0][0] > 0 else None)
        share.append(round(inter[0][0] / geom.area, 3))
    child = child.copy()
    child["parent"] = out
    child["parent_share"] = share
    return child


def osm_polys(path):
    els = json.load(open(path, encoding="utf-8"))["elements"]
    rows = []
    for e in els:
        if e["type"] != "relation":
            continue
        t = e.get("tags", {})
        outer = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in e.get("members", [])
                 if m.get("type") == "way" and m.get("role") in ("outer", "") and m.get("geometry")]
        inner = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in e.get("members", [])
                 if m.get("type") == "way" and m.get("role") == "inner" and m.get("geometry")]
        if not outer:
            continue
        po = unary_union(list(polygonize(linemerge(outer))))
        if inner:
            po = po.difference(unary_union(list(polygonize(linemerge(inner)))))
        if po.is_empty:
            continue
        rows.append({"osm_id": e["id"], "name": t.get("name"), "boundary": t.get("boundary"),
                     "admin_level": t.get("admin_level"), "place": t.get("place"), "geometry": po})
    return gpd.GeoDataFrame(rows, crs=4326)


def build():
    dz = dzielnice_prg()
    save(dz, SP / "poznan_dzielnica_prg.geojson")
    os_ = add_parent(osiedla_poznan(), dz)
    print(os_[["name", "parent", "parent_share"]].sort_values("parent").to_string())
    save(os_, SP / "poznan_osiedle_poznanpl.geojson")
    # overlap / gaps check vs city
    city = unary_union(dz.to_crs(2180).geometry)
    u = unary_union(os_.to_crs(2180).geometry)
    print(f"city area {city.area/1e6:.2f} km2, osiedla union {u.area/1e6:.2f}, sum {os_.to_crs(2180).area.sum()/1e6:.2f}, "
          f"city-minus-osiedla {city.difference(u).area/1e6:.3f}, osiedla-minus-city {u.difference(city).area/1e6:.3f}")


def osm():
    g = osm_polys(RAW / "osm_poznan.json")
    print(g.groupby(["boundary", "admin_level", "place"], dropna=False).size())
    dz = gpd.read_file(SP / "poznan_dzielnica_prg.geojson")
    city = unary_union(dz.to_crs(2180).geometry)
    g2 = g.to_crs(2180)
    g = g[[city.intersection(x).area / x.area > 0.5 for x in g2.geometry]]
    os_ = gpd.read_file(SP / "poznan_osiedle_poznanpl.geojson")
    src = "OpenStreetMap (Overpass API), relacje boundary=administrative w Poznaniu, stan " +         json.load(open(RAW / "osm_poznan.json", encoding="utf-8"))["osm3s"]["timestamp_osm_base"][:10]
    for al, fn in (("9", "poznan_osiedle_osm.geojson"), ("10", "poznan_osiedle_osm_al10.geojson"),
                   ("11", "poznan_osiedle_osm_al11.geojson")):
        s = g[(g["boundary"] == "administrative") & (g["admin_level"] == al)].copy()
        s["geometry"] = s.geometry.buffer(0)
        s["level"] = "osiedle"
        s["source"] = src + f", admin_level={al}"
        s["licence"] = LIC_OSM
        s = add_parent(s, dz)
        if al != "9":
            o = add_parent(s[["name", "geometry"]], os_)
            s["osiedle_samorzadowe"] = o["parent"].values
        dup = s["name"][s["name"].duplicated()].tolist()
        print(f"admin_level {al}: {len(s)} obiektów, duplikaty nazw: {dup}")
        u = unary_union(s.to_crs(2180).geometry)
        print(f"  pokrycie miasta {u.intersection(city).area / city.area:.1%}, suma pól / pole sumy {s.to_crs(2180).area.sum() / u.area:.3f}")
        cols = ["name", "level", "parent", "source", "licence", "osm_id"] + (["osiedle_samorzadowe"] if al != "9" else [])
        save(s[cols + ["geometry"]], SP / fn)
    return g, dz


if __name__ == "__main__":
    {"build": build, "osm": osm}[sys.argv[1] if len(sys.argv) > 1 else "build"]()
