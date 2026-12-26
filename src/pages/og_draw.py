"""Rysowanie obrazków do udostępniania linków (1200 × 630 px). Bez Django: dostaje gotowe napisy i liczby (pages/og.py).

Fonty to te same pliki co na stronie. Są podzielone na „latin” i „latin-ext”, dlatego każdy znak rysujemy z tego pliku,
który go zawiera (jak przeglądarka przez unicode-range).
"""
import io
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

STATIC = Path(__file__).resolve().parents[2] / "static" / "site"
W, H, K = 1200, 630, 2  # K – rysujemy w podwójnej wielkości i zmniejszamy (gładkie linie)
PAD = 64
LEAD = 1.08  # odstęp wierszy tytułu
NAVY, GRID, PANEL = (11, 22, 38), (22, 33, 48), (22, 34, 53)
WHITE, SOFT, MUTED = (255, 255, 255), (201, 214, 234), (169, 182, 200)
BLUE, RED = (143, 176, 255), (255, 90, 95)
FACES = {
    "display": "schibsted-grotesk-{}-800-normal.woff2",
    "bold": "ibm-plex-sans-{}-700-normal.woff2",
    "text": "ibm-plex-sans-{}-500-normal.woff2",
    "mono": "ibm-plex-mono-{}-500-normal.woff2",
}


@lru_cache(maxsize=64)
def face(name, subset, size):
    return ImageFont.truetype(str(STATIC / "fonts" / FACES[name].format(subset)), size * K)


def font_for(name, ch, size):
    if name == "display" and ch in ",.:;":  # jak w fonts.css: interpunkcja z IBM Plex Sans
        return face("bold", "latin", size)
    code = ord(ch)
    ext = 0x100 <= code <= 0x2BA and code not in (0x131, 0x152, 0x153)
    return face(name, "latin-ext" if ext else "latin", size)


def runs(name, text, size):
    out = []
    for ch in text.replace("\u202f", "\u00a0"):
        f = font_for(name, ch, size)
        if out and out[-1][0] is f:
            out[-1][1] += ch
        else:
            out.append([f, ch])
    return out


def width(name, text, size):
    return sum(f.getlength(t) for f, t in runs(name, text, size)) / K


def put(d, x, y, text, name, size, fill, anchor="l"):
    """Tekst na linii pisma y; zwraca x końca."""
    if anchor != "l":
        x -= width(name, text, size) / (2 if anchor == "m" else 1)
    x *= K
    for f, t in runs(name, text, size):
        d.text((x, y * K), t, font=f, fill=fill, anchor="ls")
        x += f.getlength(t)
    return x / K


def wrap(name, text, size, limit):
    lines = [""]
    for word in text.split(" "):
        trial = f"{lines[-1]} {word}".strip()
        if lines[-1] and width(name, trial, size) > limit:
            lines.append(word)
        else:
            lines[-1] = trial
    return lines


def fit(name, text, limit, sizes, height):
    """Największy rozmiar, przy którym tekst mieści się w szerokości i wysokości. Krótkie słowa („w”, „przy ul.”)
    nie zostają na końcu wiersza."""
    text = re.sub(r"(?<=\b\w) |(?<=\bna) |(?<=\bul\.) |(?<=\bal\.) |(?<=\bpl\.) | (?=–)", "\u00a0", text)
    for size in sizes:
        lines = wrap(name, text, size, limit)
        if len(lines) * size * LEAD <= height and all(width(name, x, size) <= limit for x in lines):
            break
    return size, lines[:max(1, int(height / (size * LEAD)))]


def shorten(name, text, size, limit):
    if width(name, text, size) <= limit:
        return text
    while text and width(name, text + "…", size) > limit:
        text = text[:-1]
    return text.rstrip() + "…"


def box(d, x0, y0, x1, y1, r, fill):
    d.rounded_rectangle((x0 * K, y0 * K, x1 * K, y1 * K), r * K, fill=fill)


def trend(d, x0, y0, x1, y1, t):
    """Wykres kwartałów: linia, wartość na początku i na końcu (skala nie od zera, więc bez wypełnienia)."""
    box(d, x0, y0, x1, y1, 24, PANEL)
    put(d, x0 + 32, y0 + 48, t["title"], "text", 22, SOFT)
    vals = t["values"]
    lo, hi = min(vals), max(vals)
    left, right, top, bottom = x0 + 40, x1 - 40, y0 + 132, y1 - 108
    pts = [((left + i / (len(vals) - 1) * (right - left)) * K,
            (bottom - (v - lo) / ((hi - lo) or 1) * (bottom - top)) * K) for i, v in enumerate(vals)]
    d.line(pts, fill=BLUE, width=6 * K, joint="curve")
    for i, r in ((0, 6), (-1, 11)):
        x, y = pts[i]
        d.ellipse((x - r * K, y - r * K, x + r * K, y + r * K), fill=WHITE if i else BLUE)
    put(d, right + 8, pts[-1][1] / K - 26, t["last"], "bold", 26, WHITE, "r")
    y = pts[0][1] / K  # pod punktem, gdy linia idzie w górę – inaczej podpis leżałby na linii
    put(d, left - 8, y + 34 if vals[1] >= vals[0] else y - 20, t["first"], "text", 22, SOFT)
    put(d, left - 8, y1 - 28, t["from"], "text", 20, MUTED)
    put(d, right + 8, y1 - 28, t["to"], "text", 20, MUTED, "r")


def bars(d, x0, y0, x1, y1, b):
    """Miejsce na tle okolicy: słupki poziome od zera."""
    box(d, x0, y0, x1, y1, 24, PANEL)
    put(d, x0 + 32, y0 + 48, b["title"], "text", 22, SOFT)
    top = max(r["value"] for r in b["rows"])
    step = (y1 - y0 - 80) / len(b["rows"])
    for i, r in enumerate(b["rows"]):
        y = y0 + 80 + i * step + step / 2
        color = BLUE if i == 0 else (84, 104, 140)
        num = put(d, x1 - 32, y - 6, r["label"], "bold", 24, WHITE, "r")
        room = x1 - x0 - 80 - width("bold", r["label"], 24)
        put(d, x0 + 32, y - 6, shorten("text", r["name"], 22, room), "text", 22, WHITE if i == 0 else SOFT)
        box(d, x0 + 32, y + 8, x0 + 32 + (num - x0 - 32) * r["value"] / top, y + 22, 7, color)


def table(d, x0, y0, x1, y1, t):
    box(d, x0, y0, x1, y1, 24, PANEL)
    put(d, x0 + 32, y0 + 48, t["title"], "text", 22, SOFT)
    step = (y1 - y0 - 84) / len(t["rows"])
    for i, (name, value) in enumerate(t["rows"]):
        y = y0 + 72 + i * step + step / 2 + 10
        put(d, x0 + 32, y, name, "text", 28, WHITE)
        put(d, x1 - 32, y, value, "bold", 28, WHITE, "r")


def render(c):
    """c: kicker, title, value?, unit?, note?, change?, trend? / bars? / table?, footer. Zwraca bajty PNG."""
    im = Image.new("RGB", (W * K, H * K), NAVY)
    d = ImageDraw.Draw(im)
    for x in range(0, W, 40):
        d.line((x * K, 0, x * K, H * K), fill=GRID, width=K)
    for y in range(0, H, 40):
        d.line((0, y * K, W * K, y * K), fill=GRID, width=K)
    logo = Image.open(STATIC / "img" / "apple-touch-icon.png").convert("RGBA").resize((56 * K, 56 * K), Image.LANCZOS)
    mask = Image.new("L", logo.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *logo.size), 13 * K, fill=255)
    im.paste(logo, (PAD * K, 44 * K), mask)
    x = put(d, PAD + 70, 83, "SprzedanoZa", "display", 32, WHITE)
    put(d, x, 83, ".pl", "display", 32, RED)

    side = next((k for k in ("trend", "bars", "table") if c.get(k)), None)
    limit = 600 if side else W - 2 * PAD
    put(d, PAD, 168, shorten("mono", c["kicker"].upper(), 20, limit), "mono", 20, BLUE)
    has_value = bool(c.get("value"))
    size, lines = fit("display", c["title"], limit, (62, 56, 50, 44, 38, 34), 172 if has_value else 330)
    y = 168 + 22 + size
    for line in lines:
        put(d, PAD, y, line, "display", size, WHITE)
        y += size * LEAD
    if has_value:
        x = put(d, PAD - 4, 462, c["value"], "display", 116, WHITE)
        put(d, x + 14, 462, c["unit"], "display", 40, BLUE)
        put(d, PAD, 508, shorten("text", c["note"], 24, limit), "text", 24, SOFT)
    if side:
        {"trend": trend, "bars": bars, "table": table}[side](d, 716, 136, W - PAD, 512, c[side])
    d.line((PAD * K, 544 * K, (W - PAD) * K, 544 * K), fill=(45, 58, 80), width=K)
    put(d, PAD, 586, "Ceny z aktów notarialnych, nie z ogłoszeń", "bold", 22, WHITE)
    put(d, W - PAD, 586, c["footer"], "text", 20, MUTED, "r")
    out = io.BytesIO()
    im.resize((W, H), Image.LANCZOS).save(out, "PNG", optimize=True)
    return out.getvalue()
