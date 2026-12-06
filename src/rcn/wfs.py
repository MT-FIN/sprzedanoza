"""Klient usługi WFS RCN (GUGiK). Bez zależności od bazy – testowalny osobno."""
import hashlib
import json
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from django.conf import settings

MS = "{http://mapserver.gis.umn.edu/mapserver}"
GML = "{http://www.opengis.net/gml/3.2}"
OWS = "{http://www.opengis.net/ows/1.1}"
PAGE_SIZE = 5000
# Pola, których nie przechowujemy (zbędne, a wrażliwe): nazwisko notariusza, numer aktu.
DROP_FIELDS = {"DOK_TWORCA", "DOK_OZNACZENIE", "SERWIS_RCN"}


def build_filter(teryt: str, date_from: str | None = None, date_to: str | None = None) -> str:
    conds = [f"<fes:PropertyIsEqualTo><fes:ValueReference>TERYT</fes:ValueReference>"
             f"<fes:Literal>{teryt}</fes:Literal></fes:PropertyIsEqualTo>"]
    if date_from:
        conds.append(f"<fes:PropertyIsGreaterThanOrEqualTo><fes:ValueReference>DOK_DATA</fes:ValueReference>"
                     f"<fes:Literal>{date_from}</fes:Literal></fes:PropertyIsGreaterThanOrEqualTo>")
    if date_to:
        conds.append(f"<fes:PropertyIsLessThan><fes:ValueReference>DOK_DATA</fes:ValueReference>"
                     f"<fes:Literal>{date_to}</fes:Literal></fes:PropertyIsLessThan>")
    body = conds[0] if len(conds) == 1 else "<fes:And>" + "".join(conds) + "</fes:And>"
    return '<fes:Filter xmlns:fes="http://www.opengis.net/fes/2.0">' + body + "</fes:Filter>"


def _get(params: dict, timeout=300, retries=5) -> bytes:
    url = settings.RCN_WFS_URL + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": settings.HTTP_USER_AGENT})
    last = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # sieć / 5xx – ponów z rosnącym odstępem
            last = e
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"WFS niedostępny: {last}")


def _base(layer, teryt, date_from, date_to):
    return {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": f"ms:{layer}",
            "FILTER": build_filter(teryt, date_from, date_to)}


def count_hits(layer, teryt, date_from=None, date_to=None) -> int:
    root = ET.fromstring(_get({**_base(layer, teryt, date_from, date_to), "RESULTTYPE": "hits"}))
    return int(root.get("numberMatched"))


def fetch_page(layer, teryt, date_from, date_to, start) -> list[dict]:
    data = _get({**_base(layer, teryt, date_from, date_to), "COUNT": str(PAGE_SIZE),
                 "STARTINDEX": str(start), "SORTBY": "gid"})
    return parse_features(data, layer)


def parse_features(data: bytes, layer: str = "lokale") -> list[dict]:
    """GML -> lista słowników {pole: tekst} + 'N_2180','E_2180' (kolejność osi urn EPSG::2180: northing, easting)."""
    root = ET.fromstring(data)
    exc = root.find(f".//{OWS}ExceptionText")
    if exc is not None:
        raise RuntimeError(exc.text)
    out = []
    for f in root.iter(MS + layer):
        rec = {}
        for el in f:
            tag = el.tag.replace(MS, "")
            if tag in ("GEOMETRIA", "msGeometry") or tag.startswith("{"):
                continue
            tp = el.find(GML + "timePosition")
            val = (tp.text if tp is not None else el.text) or ""
            rec[tag] = val.strip()
        pos = f.find(f"{MS}GEOMETRIA/{GML}Point/{GML}pos")
        if pos is not None and pos.text:
            n, e = pos.text.split()[:2]
            rec["N_2180"], rec["E_2180"] = n, e
        out.append(rec)
    return out


def object_id(rec: dict, layer: str) -> str:
    if layer == "lokale":
        return rec.get("LOK_ID_LOKALU", "")
    if layer == "budynki":
        return rec.get("BUD_ID_BUDYNKU", "")
    return rec.get("DZ_ID_DZIALKI", "")


def strip_payload(rec: dict) -> dict:
    """Payload do przechowania: bez pustych pól i pól wrażliwych/zbędnych."""
    return {k: v for k, v in rec.items() if v != "" and k not in DROP_FIELDS and k != "gid"}


def payload_hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
