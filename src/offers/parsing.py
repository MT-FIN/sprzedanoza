"""Odczyt cenników deweloperów: CSV, XLSX, XML i JSON, w starym układzie (57–59 kolumn) i wspólnym z XI 2026 (48).

Pliki pochodzą od tysięcy firm i są niezaufane: limity rozmiaru, żadnych DTD, żadnego wykonywania zawartości.
"""
import csv
import io
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from decimal import Decimal, InvalidOperation

MAX_ROWS = 60_000
MAX_UNZIPPED = 200_000_000
EMPTY = {"", "x", "brak", "nie dotyczy", "n a", "nd"}
csv.field_size_limit(1_000_000)


class Unreadable(Exception):
    pass


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "").lower().replace("ł", "l").replace("²", "2"))
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip()


def number(x):
    s = re.sub(r"[^\d,.\-]", "", str(x if x is not None else ""))
    if "," in s and "." in s:
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def field(header):
    """Nazwa kolumny → nasze pole (albo None). Kolumny pomieszczeń przynależnych i świadczeń pomijamy."""
    h = norm(header)
    if not h or re.search(r"przynalezn|niezbedn|swiadcz|prospekt|siedzib|sprzedaz", h):
        return None
    if h.startswith("data") and "cena" in h:
        return "since"
    if re.match(r"(dane lokalu )?identyfikator lokalu", h) or re.match(r"(nr|numer) lokalu (mieszkalnego|lub|albo)", h):
        return "unit"
    if re.search(r"\bcena (za )?(1 )?m ?2?\b", h):
        return "m2"
    if h.startswith("cena") and "lokal" in h or h == "dane lokalu cena lokalu lub czesci":
        return "total"
    if "rodzaj nieruchomosci" in h:
        return "kind"
    if "dlugosc geo" in h:
        return "lon"
    if "szerokosc geo" in h:
        return "lat"
    if re.search(r"przedsiewziec|inwestyc", h):
        for name, pat in (("gmina", "gmin"), ("city", "miejscow"), ("street", "ulic"),
                          ("number", "(nr|numer) nieruch")):
            if re.search(pat, h):
                return name
    return None


def _from_table(rows):
    rows = [r for r in rows if any(str(c if c is not None else "").strip() for c in r)]
    for i, r in enumerate(rows[:12]):
        names = [field(c) for c in r]
        if "m2" in names:
            break
    else:
        raise Unreadable("brak kolumny z ceną za m²")
    ix = {}
    for col, name in enumerate(names):
        if name:
            ix.setdefault(name, col)
    return [{k: str(r[c]).strip() if c < len(r) and r[c] is not None else "" for k, c in ix.items()}
            for r in rows[i + 1:]]


def _xlsx(data):
    import openpyxl
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
            raise Unreadable("arkusz za duży po rozpakowaniu")
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    err = Unreadable("pusty arkusz")
    for ws in wb:
        ws.reset_dimensions()
        try:
            return _from_table([list(r) for r in ws.iter_rows(values_only=True, max_row=MAX_ROWS, max_col=100)])
        except Unreadable as e:
            err = e
    raise err


def _tag(e):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", e.tag.split("}")[-1])


def _xml(data):
    if re.search(rb"<!(DOCTYPE|ENTITY)", data[:20_000], re.I):
        raise Unreadable("XML z DTD")
    out = []

    def walk(e, inherited):
        own = dict(inherited)
        for c in e:
            if len(c) == 0 and (f := field(_tag(c))):
                own[f] = (c.text or "").strip()
        if any(len(c) == 0 and field(_tag(c)) == "m2" for c in e):
            out.append(own)
            return
        for c in e:
            if len(c):
                walk(c, own)
    walk(ET.fromstring(data), {})
    return out


def _json(data):
    out = []

    def walk(o, day):
        if isinstance(o, list):
            for v in o:
                walk(v, day)
        elif isinstance(o, dict):
            leaf = {}
            for k, v in o.items():
                if not isinstance(v, (dict, list)) and (f := field(k)):
                    leaf.setdefault(f, "" if v is None else str(v))
            if "m2" in leaf:
                out.append((day, leaf))
                return
            for k, v in o.items():
                walk(v, k if re.fullmatch(r"\d{4}[.-]\d\d[.-]\d\d", k) else day)
    walk(json.loads(data), "")
    last = max((d for d, _ in out), default="")  # część plików trzyma całą historię – bierzemy ostatni dzień
    return [r for d, r in out if d == last]


def rows(data):
    """Bajty pliku → lista słowników {unit, street, number, city, gmina, kind, lat, lon, m2, total, since}."""
    if data[:2] == b"PK":
        return _xlsx(data)
    if data[:4] == b"\xd0\xcf\x11\xe0":
        raise Unreadable("stary format XLS")
    body = data.lstrip(b"\xef\xbb\xbf \r\n\t")
    if not body:
        raise Unreadable("pusty plik")
    if body[:1] == b"<":
        if re.match(rb"<!doctype html|<html", body[:60], re.I):
            raise Unreadable("strona HTML zamiast danych")
        return _xml(body)
    if body[:1] in b"{[":
        return _json(body.decode("utf-8", "replace"))
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1250", "replace")
    delim = max(";,\t|", key=text[:3000].count)
    table = []
    for r in csv.reader(io.StringIO(text), delimiter=delim):
        table.append(r)
        if len(table) > MAX_ROWS:
            raise Unreadable("za dużo wierszy")
    return _from_table(table)


def _since(s):
    """Data do porównywania kolejności cen tego samego lokalu; nieczytelna = najstarsza."""
    s = str(s or "").strip()
    if m := re.match(r"(\d{4})[-./](\d\d?)[-./](\d\d?)(.*)", s):
        return f"{m[1]}-{int(m[2]):02}-{int(m[3]):02}{m[4]}"
    if m := re.match(r"(\d\d?)[-./](\d\d?)[-./](\d{4})(.*)", s):
        return f"{m[3]}-{int(m[2]):02}-{int(m[1]):02}{m[4]}"
    return ""


def _clean(s):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return "" if norm(s) in EMPTY else s


def city_of(r, cities):
    """cities: {znormalizowana nazwa: Area}. Miejscowość, a gdy pusta – gmina."""
    for name in (norm(_clean(r.get("city"))), norm(_clean(r.get("gmina")))):
        name = re.sub(r"^(m|miasto|m st|gmina) ", "", name)
        for city, area in cities.items():
            if name == city or name.startswith(city + " "):
                return area
        if name:
            return None
    return None


def _coords(r, bbox):
    a, b = number(_clean(r.get("lat"))), number(_clean(r.get("lon")))
    if a is None or b is None or bbox is None:
        return None, None
    west, south, east, north = bbox
    for lat, lon in ((float(a), float(b)), (float(b), float(a))):  # część firm zamienia szerokość z długością
        if south <= lat <= north and west <= lon <= east:
            return lat, lon
    return None, None


UUID = re.compile(r" [0-9a-f]{8} [0-9a-f]{4} [0-9a-f]{4} [0-9a-f]{4} [0-9a-f]{12}$")


def base(key):
    """Numer lokalu z klucza, bez dopisanego identyfikatora UUID (część firm dodała go przy zmianie formatu)."""
    return UUID.sub("", key.rsplit("|", 1)[-1])


def drop_twins(units):
    """To samo mieszkanie zapisane w plikach z jednego dnia w dwóch formatach: ten sam numer i ceny, ale raz bez
    adresu albo bez UUID. Zostaje pełniejszy zapis."""
    best = {}
    for key, u in units.items():
        street, number_, _ = key.split("|", 2)
        best.setdefault((base(key), u["price_m2"], u["price_total"]), []).append((bool(street) + bool(number_), len(key), key))
    drop = set()
    for group in best.values():
        full, _, top = max(group)
        for filled, _, key in group:
            other_street, other_number, _ = key.split("|", 2)
            street, number_, _ = top.split("|", 2)
            same = other_street in ("", street) and other_number in ("", number_)
            if key != top and same and (filled < full or key.rsplit("|", 1)[-1] != top.rsplit("|", 1)[-1]):
                drop.add(key)
    units = {k: u for k, u in units.items() if k not in drop}
    # ten sam UUID pod dwoma adresami inwestycji to też jedno mieszkanie
    by_uuid = {}
    for key in units:
        if m := UUID.search(key):
            by_uuid[m[0]] = max(by_uuid.get(m[0], ""), key, key=lambda k: (len(k), k))
    return {k: u for k, u in units.items() if not (m := UUID.search(k)) or by_uuid[m[0]] == k}


NOT_HOME = re.compile(r"garaz|komork|postoj|uzytkow|uslug|piwnic|rower|magazyn|schowek")


def units(raw_rows, cities, bboxes):
    """Wiersze pliku → ({klucz: mieszkanie}, liczba pominiętych bez numeru). Przy powtórzeniach wygrywa najnowsza cena."""
    out, no_id = {}, 0
    for r in raw_rows:
        area = city_of(r, cities)
        m2, total = number(r.get("m2")), number(r.get("total"))
        if area is None or m2 is None or not 5000 <= m2 <= 200_000 or NOT_HOME.search(norm(r.get("kind"))):
            continue
        if total is not None and not 50_000 <= total <= 100_000_000:
            total = None
        if total is not None and total / m2 < 15:  # komórki i garaże opisane jako lokale
            continue
        unit = _clean(r.get("unit"))[:120]
        if not unit:
            no_id += 1
            continue
        street, number_ = _clean(r.get("street"))[:200], _clean(r.get("number"))[:60]
        lat, lon = _coords(r, bboxes.get(area.pk))
        key = "|".join((re.sub(r"^(ul|ulica) ", "", norm(street)), norm(number_), norm(unit)))[:300]
        since = _since(r.get("since"))
        if key in out and out[key]["since"] > since:
            continue
        out[key] = {"city": area, "street": street, "number": number_, "unit": unit, "kind": _clean(r.get("kind"))[:80],
                    "lat": lat, "lon": lon, "since": since,
                    "price_m2": round(m2, 2), "price_total": round(total, 2) if total is not None else None}
    return out, no_id
