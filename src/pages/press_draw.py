"""Grafiki dla mediów (PNG 1600 × 900). Dane: pages/press.py, litery: pages/og_draw.py.

Który wykres ma jaki wygląd: press.files(). „Metki” czekają na grafiki do postów; w podglądzie: …/ceny-za-metr.png?styl=metki."""
import io
import json
import re
from pathlib import Path

from PIL import Image, ImageDraw

from pages.og_draw import K, STATIC, fit, put, shorten, width

W, H, PAD = 1600, 900, 72
NAVY, WHITE, RED, ACCENT = (11, 22, 38), (255, 255, 255), (255, 90, 95), (31, 79, 209)


def rect(d, x0, y0, x1, y1, fill, r=0, corners=(False, True, True, False)):
    d.rounded_rectangle((x0 * K, y0 * K, x1 * K, y1 * K), r * K, fill=fill, corners=corners)


def series(g):
    """Wiersze obu rodzajów wykresu w jednej postaci: nazwa, data i lista (wartość, podpis)."""
    return [(r["name"], r["note"], r["values"] if g["kind"] == "pairs" else [(r["value"], r["label"])]) for r in g["rows"]]


def split(label):
    """„14 983 zł/m²” → liczba i jednostka."""
    return label.rsplit(" ", 1)


def value(d, x, y, label, size, fill, unit_fill, anchor="l"):
    num, unit = split(label)
    small = round(size * .55)
    if anchor == "r":
        x -= width("display", num, size) + 8 + width("bold", unit, small)
    return put(d, put(d, x, y, num, "display", size, fill) + 8, y, unit, "bold", small, unit_fill)


def value_width(label, size):
    num, unit = split(label)
    return width("display", num, size) + 8 + width("bold", unit, round(size * .55))


def footer(im, d, g, ink, muted, line):
    d.line((PAD * K, 818 * K, (W - PAD) * K, 818 * K), fill=line, width=2 * K)
    put(d, PAD, 863, g["source"], "text", 21, muted)
    end = W - PAD - width("display", "SprzedanoZa.pl", 30)
    logo = Image.open(STATIC / "img" / "apple-touch-icon.png").convert("RGBA").resize((40 * K, 40 * K), Image.LANCZOS)
    mask = Image.new("L", logo.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *logo.size), 9 * K, fill=255)
    im.paste(logo, (int((end - 52) * K), 836 * K), mask)
    put(d, put(d, end, 866, "SprzedanoZa", "display", 30, ink), 866, ".pl", "display", 30, ink if ink == WHITE else (214, 50, 56))


def legend(d, g, x, y, colors, ink, size=24):
    for color, name in zip(colors, g.get("legend", ())):
        rect(d, x, y - 19, x + 22, y + 3, color, 5, (True,) * 4)
        x = put(d, x + 34, y, name, "text", size, ink) + 36


def sign_bar(d, x0, x1, y, h, value, lo, hi, colors, track):
    """Słupek od zera w prawo (wzrost) albo w lewo (spadek); ta sama skala we wszystkich wierszach."""
    zero = x0 + (x1 - x0) * -lo / (hi - lo)
    rect(d, x0, y, x1, y + h, track)
    x = zero + (x1 - x0) * value / (hi - lo)
    rect(d, min(x, zero), y, max(x, zero), y + h, colors[value < 0])
    rect(d, zero - 1, y - 5, zero + 1, y + h + 5, colors[2])


def changes(d, g, y0, c, h):
    """Zmiany w dwóch kolumnach. c: ink, muted, up, down, track, axis."""
    rows, step = g["rows"], (804 - y0) / len(g["rows"])
    known = [v for r in rows for v, _ in r["values"] if v is not None]
    lo, hi = min(0, *known), max(0, *known)
    cols = ((560, 1010), (1078, W - PAD))
    for (a, _), name in zip(cols, g["legend"]):
        put(d, a, y0 - 2, name, "bold", 24, c["ink"])
    for i, r in enumerate(rows):
        base = y0 + (i + 1) * step - 36
        put(d, PAD, base - 8, r["name"], "display", 44, c["ink"])
        put(d, PAD, base + 22, r["note"], "text", 20, c["muted"])
        for (a, b), (v, label) in zip(cols, r["values"]):
            if v is None:
                put(d, a, base, label, "text", 24, c["muted"])
                continue
            put(d, a, base, label, "display", 50, c["down"] if v < 0 else c["ink"])
            sign_bar(d, a, b, base + 16, h, v, lo, hi, (c["up"], c["down"], c["axis"]), c["track"])


def movers(d, g, y0, c, h):
    """Największe wzrosty po lewej, spadki po prawej."""
    step, top = (804 - y0) / max(map(len, g["sides"])), max(abs(r["value"]) for r in g["rows"])
    for a, b, rows, name, color in zip((PAD, 836), (764, W - PAD), g["sides"], g["legend"], (c["up"], c["down"])):
        put(d, a, y0 - 2, name, "bold", 24, c["ink"])
        for i, r in enumerate(rows):
            base = y0 + (i + 1) * step - 36
            put(d, b, base, r["label"], "display", 46, c["down"] if r["value"] < 0 else c["ink"], "r")
            room = b - a - width("display", r["label"], 46) - 24
            size = next((s for s in (34, 31, 28, 25) if width("display", r["name"], s) <= room), 22)
            put(d, a, base - 24, shorten("display", r["name"], size, room), "display", size, c["ink"])
            put(d, a, base + 3, shorten("text", r["note"], 20, room), "text", 20, c["muted"])
            rect(d, a, base + 16, b, base + 16 + h, c["track"])
            rect(d, a, base + 16, a + (b - a) * abs(r["value"]) / top, base + 16 + h, color)


EXTRA = {"changes": changes, "movers": movers}


def granat(im, d, g):
    """Ciemne tło z siatką jak nagłówki serwisu; najwyższa wartość świeci."""
    for x in range(0, W, 50):
        d.line((x * K, 0, x * K, H * K), fill=(18, 30, 47), width=K)
    for y in range(0, H, 50):
        d.line((0, y * K, W * K, y * K), fill=(18, 30, 47), width=K)
    soft, muted, on, off = (201, 214, 234), (169, 182, 200), (143, 176, 255), (66, 88, 128)
    put(d, PAD, 124, g["title"], "display", 64, WHITE)
    put(d, PAD, 176, g["sub"], "text", 26, soft)
    if g.get("sub2"):
        put(d, PAD, 208, g["sub2"], "text", 22, muted)
    if g["kind"] in EXTRA:
        EXTRA[g["kind"]](d, g, 264 if g.get("sub2") else 240, {"ink": WHITE, "muted": muted, "up": on, "down": (240, 163, 94), "track": (26, 40, 62),
                                     "axis": soft}, 12)
        return footer(im, d, g, WHITE, muted, (45, 58, 80))
    rows, two = series(g), g["kind"] == "pairs"
    top_y = 250 if two else 226
    if two:
        legend(d, g, PAD, 226, (on, off), soft)
    step, left = (796 - top_y) / len(rows), 330
    size = 32 if two else 46
    right = W - PAD - 24 - max(value_width(label, size) for _, _, vs in rows for _, label in vs)
    top = max(v for _, _, vs in rows for v, _ in vs)
    for i, (name, note, vs) in enumerate(rows):
        y = top_y + (i + .5) * step
        put(d, PAD, y + 4, name, "display", 36, WHITE)
        put(d, PAD, y + 34, note, "text", 20, muted)
        thick = 38 if two else 58
        for n, (v, label) in enumerate(vs):
            y0 = y - thick / 2 + (n * 2 - 1) * (thick / 2 + 2) * two
            x = left + (right - left) * v / top
            rect(d, left, y0, x, y0 + thick, on if (n == 0 if two else i == 0) else off, 8)
            value(d, x + 20, y0 + thick / 2 + size * .35, label, size, WHITE, muted)
    footer(im, d, g, WHITE, muted, (45, 58, 80))


def papier(im, d, g):
    """Gazetowa tabela na ciepłym papierze: gruba linia, duże liczby, cienkie słupki pod wierszami."""
    ink, muted, hair, red, pale = (28, 26, 23), (107, 99, 88), (217, 207, 190), (200, 40, 46), (226, 216, 199)
    rect(d, PAD, 52, W - PAD, 60, ink)
    put(d, PAD, 138, g["title"], "display", 66, ink)
    put(d, PAD, 186, g["sub"], "text", 26, muted)
    if g.get("sub2"):
        put(d, PAD, 218, g["sub2"], "text", 22, muted)
    if g["kind"] in EXTRA:
        EXTRA[g["kind"]](d, g, 264 if g.get("sub2") else 240, {"ink": ink, "muted": muted, "up": ink, "down": red, "track": pale, "axis": ink}, 8)
        return footer(im, d, g, ink, muted, hair)
    rows, two = series(g), g["kind"] == "pairs"
    y0, step = 212, (806 - 212) / len(rows)
    top = max(v for _, _, vs in rows for v, _ in vs)
    if two:
        y0, step = 238, (806 - 238) / len(rows)
        for x, color, name in ((1020, red, g["legend"][0]), (W - PAD, ink, g["legend"][1])):
            put(d, x, 226, name, "bold", 24, color, "r")
    for i, (name, note, vs) in enumerate(rows):
        y = y0 + i * step
        base = y + step - 32
        put(d, PAD, base, name, "display", 46, ink)
        put(d, PAD + width("display", name, 46) + 18, base, note, "text", 21, muted)
        if two:
            value(d, 1020, base, vs[0][1], 48, red, muted, "r")
            value(d, W - PAD, base, vs[1][1], 48, ink, muted, "r")
            spans = ((560, 1020, red, vs[0][0]), (1080, W - PAD, ink, vs[1][0]))
        else:
            value(d, W - PAD, base, vs[0][1], 60, red if i == 0 else ink, muted, "r")
            spans = ((PAD, W - PAD, red if i == 0 else ink, vs[0][0]),)
        for a, b, color, v in spans:
            rect(d, a, y + step - 14, b, y + step - 6, pale)
            rect(d, a, y + step - 14, a + (b - a) * v / top, y + step - 6, color)
    footer(im, d, g, ink, muted, hair)


def tag(d, x0, y0, x1, y1, fill, hole):
    """Metka z logo: prosty początek, ścięty koniec z dziurką. Długość od x0 do czubka to wartość."""
    h = y1 - y0
    d.polygon([(x * K, y * K) for x, y in ((x0, y0), (x1 - h * .42, y0), (x1, y0 + h / 2), (x1 - h * .42, y1), (x0, y1))], fill=fill)
    r, cx, cy = h * .1, x1 - h * .42, y0 + h / 2
    d.ellipse(((cx - r) * K, (cy - r) * K, (cx + r) * K, (cy + r) * K), fill=hole)


def metki(im, d, g):
    """Kolor marki, a słupkami są metki cenowe z logo."""
    bg, soft = ACCENT, (205, 219, 255)
    put(d, PAD, 130, g["title"], "display", 68, WHITE)
    put(d, PAD, 182, g["sub"], "text", 26, soft)
    rows, two = series(g), g["kind"] == "pairs"
    y0 = 246 if two else 216
    if two:
        legend(d, g, PAD, 232, (WHITE, NAVY), WHITE)
    step, left = (802 - y0) / len(rows), 330
    top = max(v for _, _, vs in rows for v, _ in vs)
    for i, (name, note, vs) in enumerate(rows):
        y = y0 + (i + .5) * step
        put(d, PAD, y + 4, name, "display", 36, WHITE)
        put(d, PAD, y + 34, note, "text", 20, soft)
        h = 48 if two else 88
        for n, (v, label) in enumerate(vs):
            a = y - h / 2 + (n * 2 - 1) * (h / 2 + 2) * two
            x = left + (W - PAD - left) * v / top
            dark = two and n == 1
            tag(d, left, a, x, a + h, NAVY if dark else WHITE, bg)
            size = 30 if two else 50
            value(d, left + 24, a + h / 2 + size * .35, label, size, WHITE if dark else NAVY, soft if dark else (90, 100, 116))
    footer(im, d, g, WHITE, soft, (74, 113, 224))


TAG_SIDE = {"Gdańsk": "r", "Warszawa": "r", "Wrocław": "b", "Kraków": "r"}  # żeby metki na siebie nie wchodziły
MAP = json.loads(Path(__file__).with_name("poland_map.json").read_text(encoding="utf-8"))


def mapa(im, d, g):
    """Mapa Polski z metką przy każdym mieście: najczytelniej mówi „gdzie”, słabiej porównuje długości."""
    ink, soft, muted = (15, 27, 45), (59, 70, 89), (90, 100, 116)
    s = 730 / MAP["h"]
    ox, oy = W - 60 - MAP["w"] * s, 46
    for path in MAP["regions"]:
        for ring in re.findall(r"M([^MZz]+)", path):
            n = [float(v) for v in re.findall(r"-?\d+\.?\d*", ring)]
            pts = [((ox + n[i] * s) * K, (oy + n[i + 1] * s) * K) for i in range(0, len(n) - 1, 2)]
            d.polygon(pts, fill=(247, 249, 253))
            d.line(pts + pts[:1], fill=(196, 208, 229), width=2 * K)
    size, lines = fit("display", g["title"], 620, (76, 70, 64), 330)
    y = 90 + size
    for line in lines:
        put(d, PAD, y, line, "display", size, ink)
        y += size * 1.05
    _, sub = fit("text", g["sub"], 560, (27,), 200)
    y += 4
    for line in sub:
        put(d, PAD, y, line, "text", 27, soft)
        y += 37
    rows, two = series(g), g["kind"] == "pairs"
    if two:
        legend(d, g, PAD, y + 26, (ACCENT, (157, 179, 232)), ink)
    places = {c["name"]: (ox + c["x"] / 100 * MAP["w"] * s, oy + c["y"] / 100 * MAP["h"] * s) for c in MAP["cities"]}
    for i, (name, note, vs) in enumerate(rows):
        x, y = places[name]
        size = 32 if two else 40
        w = max([value_width(label, size) + 24 * two for _, label in vs] + [width("bold", name, 22), width("text", note, 17)]) + 40
        h = 92 + 42 * len(vs)
        side = TAG_SIDE.get(name, "t")
        x0 = x + 24 if side == "r" else min(x - w / 2, W - 40 - w)
        y0 = {"r": y - h / 2, "t": y - h - 22, "b": y + 22}[side]
        fill = ACCENT if i == 0 and not two else NAVY
        tip = {"r": ((x0 + 1, y - 13), (x0 + 1, y + 13), (x + 7, y)), "t": ((x - 13, y0 + h - 1), (x + 13, y0 + h - 1), (x, y - 7)),
               "b": ((x - 13, y0 + 1), (x + 13, y0 + 1), (x, y + 7))}[side]
        d.polygon([(a * K, b * K) for a, b in tip], fill=fill)
        rect(d, x0, y0, x0 + w, y0 + h, fill, 14, (True,) * 4)
        d.ellipse(((x - 7) * K, (y - 7) * K, (x + 7) * K, (y + 7) * K), fill=(214, 50, 56))
        put(d, x0 + 20, y0 + 34, name, "bold", 22, WHITE)
        put(d, x0 + 20, y0 + h - 18, note, "text", 17, (201, 214, 234))
        for n, (_, label) in enumerate(vs):
            b = y0 + 76 + n * 42
            if two:
                rect(d, x0 + 20, b - 20, x0 + 34, b - 4, (ACCENT, (157, 179, 232))[n], 4, (True,) * 4)
            value(d, x0 + 20 + 24 * two, b, label, size, WHITE, (169, 182, 200))
    footer(im, d, g, ink, muted, (196, 208, 229))


STYLES = {"granat": ("Granat", NAVY, granat), "papier": ("Papier", (247, 241, 230), papier),
          "metki": ("Metki", ACCENT, metki), "mapa": ("Mapa", (226, 233, 246), mapa)}


def render(g, style):
    _, bg, draw = STYLES[style]
    im = Image.new("RGB", (W * K, H * K), bg)
    draw(im, ImageDraw.Draw(im), g)
    out = io.BytesIO()
    im.resize((W, H), Image.LANCZOS).save(out, "PNG", optimize=True)
    return out.getvalue()
