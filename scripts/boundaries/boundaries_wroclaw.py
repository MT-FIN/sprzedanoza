"""Build Wrocław (TERYT 0264) boundary GeoJSONs: osiedla (official + OSM) and 5 historic dzielnice.
Usage: python -I -X utf8 boundaries_wroclaw.py SCRATCH_BOUNDARIES_DIR
Inputs (already downloaded into DIR/raw_wroclaw):
  osiedla_um/x/GraniceOsiedli/GraniceOsiedli.shp  (geoportal.wroclaw.pl, uchwała XX/419/16, EPSG:2177-like CS2000/18)
  osm/osiedla_geom.json                             (Overpass, admin_level=9 relations in Wrocław, out geom)
"""
import json, sys, os
import geopandas as gpd
import shapely
from shapely.geometry import LineString

D = sys.argv[1]
RAW = os.path.join(D, "raw_wroclaw")

UM_SRC = "Geoportal Wrocławia (SIP) – Granice osiedli, uchwała RM XX/419/16 z 21.01.2016; https://geoportal.wroclaw.pl/www/pliki/osiedla/granice-osiedli.zip"
UM_LIC = "Geoportal Wrocławia: 'brak ograniczeń' (bez nazwanej licencji); zalecane podanie źródła"
OSM_LIC = "ODbL 1.0 – © OpenStreetMap contributors"

# Former dzielnice (1952–1990) -> osiedla, per pl.wikipedia 'Podział administracyjny Wrocławia' (kolumna 'Dawna dzielnica')
DZ = {
    "Stare Miasto": ["Przedmieście Świdnickie", "Stare Miasto", "Szczepin"],
    "Śródmieście": ["Biskupin-Sępolno-Dąbie-Bartoszowice", "Nadodrze", "Ołbin", "Plac Grunwaldzki",
                    "Zacisze-Zalesie-Szczytniki"],
    "Krzyki": ["Bieńkowice", "Borek", "Brochów", "Gaj", "Huby", "Jagodno", "Klecina", "Krzyki-Partynice", "Księże",
               "Ołtaszyn", "Powstańców Śląskich", "Przedmieście Oławskie", "Tarnogaj", "Wojszyce"],
    "Psie Pole": ["Karłowice-Różanka", "Kleczków", "Kowale", "Lipa Piotrowska", "Osobowice-Rędzin", "Pawłowice",
                  "Polanowice-Poświętne-Ligota", "Psie Pole-Zawidawie", "Sołtysowice", "Strachocin-Swojczyce-Wojnów",
                  "Świniary", "Widawa"],
    "Fabryczna": ["Gajowice", "Gądów-Popowice Południowe", "Grabiszyn-Grabiszynek",
                  "Jerzmanowo-Jarnołtów-Strachowice-Osiniec", "Kuźniki", "Leśnica", "Maślice", "Muchobór Mały",
                  "Muchobór Wielki", "Nowy Dwór", "Oporów", "Pilczyce-Kozanów-Popowice Północne", "Pracze Odrzańskie",
                  "Żerniki"],
}
PARENT = {o: dz for dz, lst in DZ.items() for o in lst}


def norm(n):
    n = " ".join(str(n).split()).replace(" - ", "-").replace("Płd.", "Południowe").replace("Płn.", "Północne")
    return n


def save(gdf, path):
    gdf = gdf.to_crs(4326)
    gdf["geometry"] = gdf.geometry.apply(lambda g: shapely.set_precision(g, 1e-7))
    gdf.to_file(path, driver="GeoJSON", engine="pyogrio", COORDINATE_PRECISION=7, RFC7946="YES")
    print("saved", path, len(gdf))


# ---- 1. official osiedla
o = gpd.read_file(os.path.join(RAW, "osiedla_um/x/GraniceOsiedli/GraniceOsiedli.shp"))
o = o.set_crs(2177, allow_override=True)  # CS2000/18 = PL-2000 zone 6 (EPSG:2177)
o["name"] = o["NAZWAOSIED"].map(norm)
missing = set(o["name"]) - set(PARENT)
assert not missing, missing
o["level"] = "osiedle"
o["parent"] = o["name"].map(PARENT)
o["nr"] = o["NROSIEDLA"].astype(int)
o["source"] = UM_SRC
o["licence"] = UM_LIC
o = o.sort_values("nr")[["name", "level", "parent", "nr", "source", "licence", "geometry"]]
o["geometry"] = o.geometry.make_valid()
save(o.copy(), os.path.join(D, "wroclaw_osiedle_um.geojson"))

# ---- 2. dzielnice = dissolve of official osiedla
dz = o.dissolve("parent").reset_index()[["parent", "geometry"]].rename(columns={"parent": "name"})
dz["geometry"] = dz.geometry.apply(lambda g: shapely.union_all([g]).buffer(0.01).buffer(-0.01))  # close slivers
dz["level"] = "dzielnica"
dz["parent"] = "Wrocław"
dz["n_osiedli"] = dz["name"].map(lambda n: len(DZ[n]))
dz["source"] = ("Suma osiedli z Geoportalu Wrocławia (uchwała XX/419/16) wg przypisania osiedle->dawna dzielnica "
                "(pl.wikipedia 'Podział administracyjny Wrocławia'); dzielnice zniesione 1990")
dz["licence"] = UM_LIC
dz = dz[["name", "level", "parent", "n_osiedli", "source", "licence", "geometry"]]
for _, r in dz.to_crs(2180).iterrows():
    print(f"  {r['name']}: {r.geometry.area/1e6:.1f} km2, parts={len(getattr(r.geometry,'geoms',[r.geometry]))}")
save(dz.copy(), os.path.join(D, "wroclaw_dzielnica_um-osiedla.geojson"))

# ---- 3. OSM osiedla (admin_level=9)
osm = json.load(open(os.path.join(RAW, "osm/osiedla_geom.json"), encoding="utf-8"))
rows = []
for e in osm["elements"]:
    if e["type"] != "relation":
        continue
    outer, inner = [], []
    for m in e.get("members", []):
        if m["type"] == "way" and "geometry" in m:
            ls = LineString([(p["lon"], p["lat"]) for p in m["geometry"]])
            (inner if m.get("role") == "inner" else outer).append(ls)
    po = shapely.union_all(list(shapely.get_parts(shapely.polygonize(outer))))
    if inner:
        po = po.difference(shapely.union_all(list(shapely.get_parts(shapely.polygonize(inner)))))
    t = e["tags"]
    rows.append({"name": t.get("name"), "osm_id": f"r{e['id']}", "ref": t.get("ref"), "geometry": po})
g = gpd.GeoDataFrame(rows, crs=4326)
g = g[~g.geometry.is_empty]
g["level"] = "osiedle"
# parent by largest overlap with dzielnice
g2 = g.to_crs(2180)
dz2 = dz.to_crs(2180)
g["parent"] = [dz2["name"].iloc[dz2.intersection(geom).area.values.argmax()] for geom in g2.geometry]
g["source"] = "OpenStreetMap (Overpass API), boundary=administrative admin_level=9 w relacji Wrocław r451516; stan " + osm["osm3s"]["timestamp_osm_base"]
g["licence"] = OSM_LIC
g = g[["name", "level", "parent", "osm_id", "ref", "source", "licence", "geometry"]].sort_values("name")
# consistency vs official
gm = g.to_crs(2180).set_index("name")
om = o.to_crs(2180).set_index("name")
common = gm.index.intersection(om.index)
print("OSM names not in official:", sorted(set(gm.index) - set(om.index)))
print("official names not in OSM:", sorted(set(om.index) - set(gm.index)))
sd = {n: gm.loc[n].geometry.symmetric_difference(om.loc[n].geometry).area for n in common}
print("OSM vs official symdiff: total %.3f km2, max %s %.0f m2" % (sum(sd.values()) / 1e6, max(sd, key=sd.get), max(sd.values())))
mism = [n for n in common if g.set_index("name").loc[n, "parent"] != PARENT.get(n)]
print("parent mismatches (OSM spatial vs mapping):", mism)
save(g.copy(), os.path.join(D, "wroclaw_osiedle_osm.geojson"))
