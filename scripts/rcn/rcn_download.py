"""Download RCN 'lokale' from GUGiK WFS for given powiat TERYT and date range to CSV.
Usage: python rcn_download.py OUT_DIR TERYT DATE_FROM DATE_TO [TERYT ...]
"""
import csv, os, sys, time, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcn_filter import filt

BASE = "https://mapy.geoportal.gov.pl/wss/service/rcn"
MS = "{http://mapserver.gis.umn.edu/mapserver}"
GML = "{http://www.opengis.net/gml/3.2}"
FIELDS = ["gid", "TERYT", "TRAN_PRZESTRZEN_NAZW", "TRAN_LOKALNY_ID_IIP", "TRAN_WERSJA_ID", "TRAN_OZNACZENIE_TRANS", "TRAN_RODZAJ_TRANS",
          "TRAN_RODZAJ_RYNKU", "TRAN_SPRZEDAJACY", "TRAN_KUPUJACY", "TRAN_CENA_BRUTTO", "TRAN_VAT",
          "DOK_DATA", "NIER_RODZAJ", "NIER_PRAWO", "NIER_UDZIAL", "NIER_CENA_BRUTTO",
          "LOK_ID_LOKALU", "LOK_FUNKCJA", "LOK_LICZBA_IZB", "LOK_NR_KOND", "LOK_POW_UZYT",
          "LOK_POW_PRZYN", "LOK_CENA_BRUTTO", "LOK_VAT", "LOK_INFO", "LOK_ADRES"]
PAGE = 5000


def fetch(teryt, d_from, d_to, start):
    q = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": "ms:lokale",
         "COUNT": str(PAGE), "STARTINDEX": str(start), "SORTBY": "gid",
         "FILTER": filt(teryt, d_from, d_to)}
    url = BASE + "?" + urllib.parse.urlencode(q)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=300) as r:
                return r.read()
        except Exception as e:
            print(f"  retry {attempt + 1}: {e}", flush=True)
            time.sleep(10 * (attempt + 1))
    raise RuntimeError("fetch failed")


def count_hits(teryt, d_from, d_to):
    q = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": "ms:lokale",
         "RESULTTYPE": "hits", "FILTER": filt(teryt, d_from, d_to)}
    with urllib.request.urlopen(BASE + "?" + urllib.parse.urlencode(q), timeout=300) as r:
        return int(ET.fromstring(r.read()).get("numberMatched"))


def parse(data):
    root = ET.fromstring(data)
    exc = root.find(".//{http://www.opengis.net/ows/1.1}ExceptionText")
    if exc is not None:
        raise RuntimeError(exc.text)
    rows = []
    for f in root.iter(MS + "lokale"):
        row = {}
        for k in FIELDS:
            el = f.find(MS + k)
            if el is None:
                row[k] = ""
            else:
                tp = el.find(GML + "timePosition")
                row[k] = (tp.text if tp is not None else el.text) or ""
        pos = f.find(f"{MS}GEOMETRIA/{GML}Point/{GML}pos")
        n_, e_ = (pos.text.split() if pos is not None and pos.text else ("", ""))
        row["N_2180"], row["E_2180"] = n_, e_  # urn EPSG::2180 axis order: northing, easting
        rows.append(row)
    return rows


def main():
    out_dir, rest = sys.argv[1], sys.argv[2:]
    d_from, d_to = rest[1], rest[2]
    terytss = [rest[0]] + rest[3:]
    for teryt in terytss:
        path = os.path.join(out_dir, f"lokale_{teryt}_{d_from}_{d_to}.csv")
        hits = count_hits(teryt, d_from, d_to)
        n, start, t0, seen = 0, 0, time.time(), set()
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS + ["N_2180", "E_2180"])
            w.writeheader()
            while start < hits:
                rows = [r for r in parse(fetch(teryt, d_from, d_to, start)) if r["gid"] not in seen]
                seen.update(r["gid"] for r in rows)
                w.writerows(rows)
                n += len(rows)
                start += PAGE
                print(f"{teryt}: {n}/{hits} rows ({time.time() - t0:.0f}s)", flush=True)
                time.sleep(1)
        print(f"DONE {teryt}: {n}/{hits} -> {path}", flush=True)


if __name__ == "__main__":
    main()
