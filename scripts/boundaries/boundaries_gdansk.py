"""Build Gdansk boundary GeoJSONs (EPSG:4326) for dzielnica / osiedle levels.

Inputs (already downloaded to raw_gdansk/):
  ckan_dz/Dzielnice.shp            - Gdansk open data, 'Granice dzielnic w Gdansku' (stan 2024-11-06), CC-BY
  osm_pbf/osm_mp.gpkg, osm_pt.gpkg - extracted from Geofabrik pomorskie-latest.osm.pbf (ODbL)
Outputs (boundaries/):
  gdansk_dzielnica_ckan.geojson
  gdansk_dzielnica_osm.geojson
  gdansk_osiedle_osmvoronoi.geojson       (OSM place=quarter seeds, Voronoi inside official dzielnice)
  gdansk_osiedle_osmvoronoi_fine.geojson  (quarter + neighbourhood seeds)
Usage: python boundaries_gdansk.py <boundaries_dir>
"""
import json, sys
import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry import mapping, MultiPoint

B = sys.argv[1]
R = f"{B}/raw_gdansk"

SRC_CKAN = ("Gdańsk Otwarte Dane – 'Granice dzielnic w Gdańsku' (stan 2024-11-06), "
            "https://ckan.multimediagdansk.pl/dataset/granice-dzielnic-w-gdansku")
LIC_CKAN = "CC-BY (Creative Commons Attribution) – wymagana atrybucja: Gmina Miasta Gdańska / Otwarte Dane Gdańsk"
SRC_OSM = "OpenStreetMap (Geofabrik pomorskie-latest.osm.pbf, 2026-12-05)"
LIC_OSM = "ODbL 1.0 – © OpenStreetMap contributors (atrybucja; share-alike dla bazy pochodnej)"
SRC_VOR = ("Voronoi z punktów OSM place=quarter (+ punkt dzielnicy) przycięte do granic dzielnic "
           "Gdańsk Otwarte Dane 2024")
LIC_VOR = "ODbL 1.0 (pochodna OSM: © OpenStreetMap contributors) + CC-BY (granice dzielnic, Gdańsk Otwarte Dane)"


def write(gdf, path):
    gdf = gdf.to_crs(4326)
    feats = []
    for _, r in gdf.iterrows():
        g = shapely.set_precision(r.geometry, 1e-7)
        if not g.is_valid:
            g = g.buffer(0)
        props = {k: (None if (not isinstance(v, (list, dict)) and pd.isna(v)) else v)
                 for k, v in r.drop("geometry").items()}
        feats.append({"type": "Feature", "properties": props, "geometry": mapping(g)})
    json.dump({"type": "FeatureCollection", "features": feats}, open(path, "w", encoding="utf-8"),
              ensure_ascii=False)
    print(path, len(feats))


# --- dzielnice: official (CKAN) ---
dz = gpd.read_file(f"{R}/ckan_dz/Dzielnice.shp")
dz = dz[dz.NAZWA != "Zatoka Gdańska"].to_crs(2180)
dz["geometry"] = dz.geometry.make_valid()
dz_out = gpd.GeoDataFrame({"name": dz.NAZWA.str.strip(), "level": "dzielnica", "parent": "Gdańsk",
                           "id_jednostki": dz.ID_JEDNOST.astype(int), "source": SRC_CKAN,
                           "licence": LIC_CKAN}, geometry=dz.geometry, crs=2180)
write(dz_out.sort_values("name"), f"{B}/gdansk_dzielnica_ckan.geojson")
city = dz.union_all()

# --- dzielnice: OSM admin_level=9 ---
mp = gpd.read_file(f"{R}/osm_pbf/osm_mp.gpkg").to_crs(2180)
mp = mp[(mp["boundary"] == "administrative") & (mp.admin_level.astype(str) == "9")]
mp = mp[mp.geometry.intersection(city).area / mp.geometry.area > 0.5]
osm_dz = gpd.GeoDataFrame({"name": mp.name, "level": "dzielnica", "parent": "Gdańsk",
                           "osm_id": "r" + mp.osm_id.astype(str), "source": SRC_OSM,
                           "licence": LIC_OSM}, geometry=mp.geometry.make_valid(), crs=2180)
write(osm_dz.sort_values("name"), f"{B}/gdansk_dzielnica_osm.geojson")

# --- osiedla: Voronoi of OSM place points inside official dzielnice ---
pt = gpd.read_file(f"{R}/osm_pbf/osm_pt.gpkg").to_crs(2180)
pt = pt[pt.geometry.within(city) & pt.name.notna()]
pt = gpd.sjoin(pt, dz[["NAZWA", "geometry"]], predicate="within").drop(columns="index_right")
# promote these neighbourhood points to the coarse layer (components of compound dzielnica names)
PROMOTE = {"Osiedle Wejhera", "Osiedle Tysiąclecia"}
# dzielnice whose quarters fully cover them (no own seed)
NO_SEED = {"Śródmieście", "Wyspa Sobieszewska"}


def build(fine):
    rows = []
    for dname, poly in zip(dz.NAZWA, dz.geometry):
        p = pt[pt.NAZWA == dname]
        q = p[(p.place == "quarter") | p.name.isin(PROMOTE)]
        if fine:
            q = p[p.place.isin(["quarter", "neighbourhood"])]
        seeds = list(zip(q.name, q.geometry))
        compound = "–" in dname
        sub = p[p.place == "suburb"]
        if seeds and not compound and dname not in NO_SEED and len(sub):
            if dname not in set(q.name):
                seeds.append((dname, sub.geometry.iloc[0]))
        if not seeds:
            rows.append((dname, dname, poly, True))
            continue
        if len(seeds) == 1:
            rows.append((seeds[0][0], dname, poly, False))
            continue
        mpnt = MultiPoint([g for _, g in seeds])
        cells = shapely.voronoi_polygons(mpnt, extend_to=poly.envelope.buffer(5000))
        for c in cells.geoms:
            for n, g in seeds:
                if c.contains(g):
                    rows.append((n, dname, c.intersection(poly), False))
                    break
    g = gpd.GeoDataFrame(rows, columns=["name", "parent", "geometry", "same_as_dzielnica"], crs=2180)
    g = g.dissolve(by=["name", "parent"], as_index=False, aggfunc="first")
    g["level"] = "osiedle"
    g["source"] = SRC_VOR + (" + place=neighbourhood" if fine else "")
    g["licence"] = LIC_VOR
    g["method"] = "voronoi_osm_place_points_clipped_to_dzielnica"
    return g[["name", "level", "parent", "same_as_dzielnica", "source", "licence", "method", "geometry"]]


write(build(False).sort_values(["parent", "name"]), f"{B}/gdansk_osiedle_osmvoronoi.geojson")
write(build(True).sort_values(["parent", "name"]), f"{B}/gdansk_osiedle_osmvoronoi_fine.geojson")
