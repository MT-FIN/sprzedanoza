"""Reverse-geocode RCN 'lokale' points to PRG address points (nearest neighbour).
Usage: python rcn_geocode.py RCN_CSV OUT_DIR [--validate]
Fetches PRG address points (GUGiK OGC API Features) only for ~1 km tiles that contain RCN points
(+ neighbours), caches them, matches every RCN record to the nearest address point in EPSG:2180.
--validate: compare matched street/number with LOK_ADRES from RCN (for powiats that have addresses).
Requires: pyproj.
"""
import csv, json, math, os, re, sys, time, unicodedata, urllib.parse, urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer

API = "https://ogcapi.geoportal.gov.pl/res/ims/maps/prg_ad/apiFeatures/collections/PunktAdresowy/items"
TILE = 0.01          # degrees
CELL = 100.0         # metres, grid index cell
MAX_DIST = 150.0     # metres
WORKERS = 8
to_ll = Transformer.from_crs(2180, 4326, always_xy=True)
to_pl = Transformer.from_crs(4326, 2180, always_xy=True)


def get_json(url):
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                return json.load(r)
        except Exception as e:
            time.sleep(3 * (attempt + 1))
            err = e
    raise RuntimeError(f"{url}: {err}")


def fetch_tile(t):
    tx, ty = t
    bbox = f"{tx * TILE:.4f},{ty * TILE:.4f},{(tx + 1) * TILE:.4f},{(ty + 1) * TILE:.4f}"
    out, offset = [], 0
    while True:
        d = get_json(f"{API}?f=json&limit=100&offset={offset}&bbox={bbox}")
        for f in d.get("features", []):
            p = f["properties"]
            lon, lat = f["geometry"]["coordinates"][:2]
            out.append({"id": f["id"], "lon": lon, "lat": lat, "ul": p.get("nazwaUlicy") or "",
                        "ulic": p.get("idULICNazwyUlicy") or "", "nr": p.get("numerPorzadkowy") or "",
                        "msc": p.get("nazwaMiejscowosci") or "", "kod": p.get("kodPocztowy") or ""})
        n = d.get("numberReturned", 0)
        offset += n
        if n == 0 or offset >= (d.get("numberMatched") or 0):
            return out


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c)).replace("ł", "l")
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"\b(ulica|ul|aleja|aleje|al|plac|pl|osiedle|os|gen|generala|ks|ksiedza|sw|swietego|swietej|im|prof|dr|marsz|kard)\b\.?", " ", s)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def street_match(a, b):
    a, b = norm(a), norm(b)
    if not a or not b:
        return False
    if a == b:
        return True
    # surname-only vs full name ("Banacha" vs "Stefana Banacha")
    return a.split()[-1] == b.split()[-1]


def parse_addr(a):
    d = {}
    for part in (a or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            d[k.strip()] = v.strip()
    return d


def main():
    src, out_dir = sys.argv[1], sys.argv[2]
    validate = "--validate" in sys.argv
    rows = list(csv.DictReader(open(src, encoding="utf-8")))
    ncol, ecol = ("N_2180", "E_2180") if "N_2180" in rows[0] else ("X_2180", "Y_2180")  # old files: X=N, Y=E
    pts = {}
    for r in rows:
        if r[ncol]:
            pts[(float(r[ecol]), float(r[ncol]))] = None
    tiles = set()
    for e, n in pts:
        lon, lat = to_ll.transform(e, n)
        tx, ty = math.floor(lon / TILE), math.floor(lat / TILE)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                tiles.add((tx + dx, ty + dy))
    base = os.path.splitext(os.path.basename(src))[0]
    cache = os.path.join(out_dir, f"prg_{base}.jsonl")
    t0 = time.time()
    if os.path.exists(cache):
        prg = [json.loads(l) for l in open(cache, encoding="utf-8")]
    else:
        prg = []
        with ThreadPoolExecutor(WORKERS) as ex:
            for i, res in enumerate(ex.map(fetch_tile, sorted(tiles)), 1):
                prg.extend(res)
                if i % 20 == 0:
                    print(f"  kafelki {i}/{len(tiles)}, punkty {len(prg)} ({time.time() - t0:.0f}s)", flush=True)
        uniq = {p["id"]: p for p in prg}
        prg = list(uniq.values())
        with open(cache, "w", encoding="utf-8") as fh:
            for p in prg:
                fh.write(json.dumps(p, ensure_ascii=False) + "\n")
    print(f"Rekordy RCN: {len(rows)}, unikalne punkty: {len(pts)}, kafelki: {len(tiles)}, "
          f"punkty adresowe PRG: {len(prg)} ({time.time() - t0:.0f}s)")

    grid = defaultdict(list)
    for p in prg:
        p["e"], p["n"] = to_pl.transform(p["lon"], p["lat"])
        grid[(int(p["e"] // CELL), int(p["n"] // CELL))].append(p)

    def nearest(e, n):
        cx, cy = int(e // CELL), int(n // CELL)
        best, bd = None, MAX_DIST
        r = int(MAX_DIST // CELL) + 1
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                for p in grid.get((cx + dx, cy + dy), ()):
                    d = math.hypot(p["e"] - e, p["n"] - n)
                    if d < bd:
                        best, bd = p, d
        return best, bd

    for k in pts:
        pts[k] = nearest(*k)

    out_path = os.path.join(out_dir, f"geo_{base}.csv")
    dists, st_ok, nr_ok, comp, no_match = [], 0, 0, 0, 0
    bucket = Counter()
    misses = Counter()
    with open(out_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["gid", "PRG_ULICA", "PRG_ID_ULIC", "PRG_NR", "PRG_KOD", "DIST_M", "RCN_UL", "RCN_NR"])
        for r in rows:
            if not r[ncol]:
                continue
            p, d = pts[(float(r[ecol]), float(r[ncol]))]
            a = parse_addr(r["LOK_ADRES"])
            if p is None:
                no_match += 1
                w.writerow([r["gid"], "", "", "", "", "", a.get("UL", ""), a.get("NR_PORZ", "")])
                continue
            dists.append(d)
            bucket["<5 m" if d < 5 else "5–20 m" if d < 20 else "20–50 m" if d < 50 else "50–150 m"] += 1
            w.writerow([r["gid"], p["ul"], p["ulic"], p["nr"], p["kod"], f"{d:.1f}", a.get("UL", ""), a.get("NR_PORZ", "")])
            if validate and a.get("UL"):
                comp += 1
                sm = street_match(a["UL"], p["ul"])
                st_ok += sm
                nr_ok += sm and a.get("NR_PORZ", "").upper().replace(" ", "") == p["nr"].upper().replace(" ", "")
                if not sm:
                    misses[(a["UL"], p["ul"])] += 1
    n_ok = len(dists)
    tot = n_ok + no_match
    dists.sort()
    print(f"Dopasowane w promieniu {MAX_DIST:.0f} m: {n_ok}/{tot} ({100 * n_ok / tot:.1f}%); "
          f"mediana odległości {dists[len(dists) // 2]:.1f} m; P90 {dists[int(.9 * len(dists))]:.1f} m")
    print("Rozkład odległości: " + "; ".join(f"{k} {100 * v / n_ok:.1f}%" for k, v in
                                          sorted(bucket.items(), key=lambda kv: ["<5 m", "5–20 m", "20–50 m", "50–150 m"].index(kv[0]))))
    streets = Counter()
    for r in rows:
        if r[ncol]:
            p, _ = pts[(float(r[ecol]), float(r[ncol]))]
            if p:
                streets[p["ul"] or "(bez ulicy)"] += 1
    print(f"Ulice po geokodowaniu: {len(streets)}; z ≥20 rekordami (wszystkie typy lokali): "
          f"{sum(1 for v in streets.values() if v >= 20)}; top: " + "; ".join(f"{k} ({v})" for k, v in streets.most_common(5)))
    if validate and comp:
        print(f"WALIDACJA vs LOK_ADRES: ulica zgodna {st_ok}/{comp} ({100 * st_ok / comp:.1f}%), "
              f"ulica+numer zgodne {nr_ok}/{comp} ({100 * nr_ok / comp:.1f}%)")
        print("Najczęstsze niezgodności (RCN → PRG): " + "; ".join(f"{a} → {b} ({v})" for (a, b), v in misses.most_common(8)))
    print(f"Wynik: {out_path}")


if __name__ == "__main__":
    main()
