"""Assign RCN 'lokale' records to area polygons (dzielnice / osiedla) and report coverage.
Usage: python assign_areas.py RCN_CSV AREAS_GEOJSON [--name-prop name] [--min 20] [--out assigned.csv]
AREAS_GEOJSON: FeatureCollection in EPSG:4326 (lon, lat), property with area name (default 'name').
Reports: number of areas, records outside any area, records in >1 area (overlaps),
per-area counts of 'clean' apartment transactions and median price per m2, areas meeting the threshold.
Requires: shapely, pyproj.
"""
import argparse, csv, json, statistics as st
from collections import defaultdict
from pyproj import Transformer
from shapely.geometry import shape, Point
from shapely.strtree import STRtree


def num(s):
    try:
        return float(str(s).replace(",", "."))
    except (TypeError, ValueError):
        return None


def clean_ppm(r, multi):
    """Price per m2 for a 'clean' record (same rules as rcn_analyze.py), else None."""
    if multi or r["TRAN_RODZAJ_TRANS"] != "wolnyRynek" or r["LOK_FUNKCJA"] != "mieszkalna":
        return None
    if r["NIER_UDZIAL"] not in ("1/1", ""):
        return None
    area = num(r["LOK_POW_UZYT"]) or 0
    price = num(r["LOK_CENA_BRUTTO"]) or num(r["TRAN_CENA_BRUTTO"]) or 0
    if not (15 <= area <= 250) or price <= 0:
        return None
    ppm = price / area
    return ppm if 2000 <= ppm <= 80000 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("geojson")
    ap.add_argument("--name-prop", default="name")
    ap.add_argument("--min", type=int, default=20)
    ap.add_argument("--out")
    a = ap.parse_args()

    feats = json.load(open(a.geojson, encoding="utf-8"))["features"]
    to_pl = Transformer.from_crs(4326, 2180, always_xy=True)
    import numpy as np
    import shapely
    geoms, names = [], []
    for f in feats:
        g = shapely.transform(shape(f["geometry"]), lambda c: np.column_stack(to_pl.transform(c[:, 0], c[:, 1])))
        if not g.is_valid:
            g = g.buffer(0)
        geoms.append(g)
        names.append(str(f["properties"].get(a.name_prop, "?")))
    tree = STRtree(geoms)

    rows = list(csv.DictReader(open(a.csv, encoding="utf-8")))
    ncol, ecol = ("N_2180", "E_2180") if "N_2180" in rows[0] else ("X_2180", "Y_2180")  # old files: X=N, Y=E
    per_tr = defaultdict(int)
    for r in rows:
        per_tr[r["TRAN_LOKALNY_ID_IIP"]] += 1

    cache, outside, overlap = {}, 0, 0
    stats = defaultdict(lambda: {"all": 0, "ppm": []})
    out_rows = []
    for r in rows:
        if not r[ncol]:
            continue
        key = (float(r[ecol]), float(r[ncol]))
        if key not in cache:
            p = Point(key)
            cache[key] = [names[i] for i in tree.query(p, predicate="within")]
        hit = cache[key]
        if not hit:
            outside += 1
        if len(hit) > 1:
            overlap += 1
        nm = hit[0] if hit else ""
        out_rows.append((r["gid"], nm))
        if nm:
            stats[nm]["all"] += 1
            ppm = clean_ppm(r, per_tr[r["TRAN_LOKALNY_ID_IIP"]] > 1)
            if ppm:
                stats[nm]["ppm"].append(ppm)

    n = len(out_rows)
    clean_total = sum(len(s["ppm"]) for s in stats.values())
    ok = {k: s for k, s in stats.items() if len(s["ppm"]) >= a.min}
    empty = [nm for nm in set(names) if nm not in stats]
    print(f"Obszary: {len(geoms)} (unikalne nazwy {len(set(names))}); rekordy: {n}")
    print(f"Poza obszarami: {outside} ({100 * outside / n:.1f}%); w >1 obszarze (nakładanie): {overlap} ({100 * overlap / n:.1f}%)")
    print(f"Obszary z ≥{a.min} czystymi transakcjami: {len(ok)}/{len(set(names))}, "
          f"pokrywają {100 * sum(len(s['ppm']) for s in ok.values()) / max(clean_total, 1):.1f}% czystych; "
          f"obszary bez żadnego rekordu: {len(empty)}")
    print("| Obszar | rekordy | czyste | mediana zł/m² |\n|---|---|---|---|")
    for k, s in sorted(stats.items(), key=lambda kv: -len(kv[1]["ppm"])):
        med = f"{st.median(s['ppm']):,.0f}".replace(",", " ") if s["ppm"] else "–"
        print(f"| {k} | {s['all']} | {len(s['ppm'])} | {med} |")
    if a.out:
        with open(a.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["gid", "AREA"])
            w.writerows(out_rows)


if __name__ == "__main__":
    main()
