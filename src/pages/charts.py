"""Geometria wykresów i map renderowanych na serwerze (SVG/HTML, bez bibliotek JS).

Wszystko zwraca proste słowniki dla szablonów; pozycje w procentach, żeby wykresy skalowały się z kontenerem.
"""
import math

from pages.templatetags.pl import fmt_dec, fmt_int

# Skala kartogramu (HANDOFF rozdz. 2): tło, tekst. Jasność rośnie razem z ceną.
RAMP = [("#E4EBFA", "#0F1B2D"), ("#BACBF2", "#0F1B2D"), ("#7F9EE5", "#0F1B2D"),
        ("#3D66D2", "#FFFFFF"), ("#1B3A93", "#FFFFFF")]
# zmiana r/r: dwa kolory i neutralny środek (spadek – brąz jak w tabelach, wzrost – niebieski)
YOY_RAMP = [("#B45309", "#FFFFFF"), ("#F0C08F", "#0F1B2D"), ("#E3E7ED", "#0F1B2D"), ("#A9C0F5", "#0F1B2D"),
            ("#1F4FD1", "#FFFFFF")]
YOY_BREAKS = [-5, -1, 1, 5]
YOY_LABELS = ["spadek > 5%", "1–5%", "bez zmian", "1–5%", "wzrost > 5%"]
KRAKOW_BREAKS = [12500, 14000, 15500, 17000]


def nice_step(span, target=4):
    for step in (50, 100, 200, 250, 500, 1000, 2000, 2500, 5000, 10000):
        if span / step <= target:
            return step
    return 10000


def y_domain(values, target=4):
    lo, hi = min(values), max(values)
    pad = max((hi - lo) * 0.12, 100)
    step = nice_step(hi - lo + 2 * pad, target)
    lo = math.floor((lo - pad) / step) * step
    hi = math.ceil((hi + pad) / step) * step
    return max(lo, 0), hi, step


def trend(points, bars=True):
    """points: lista (etykieta pełna, etykieta osi 1, etykieta osi 2, mediana, n). Ostatni punkt wybrany."""
    vals = [p[3] for p in points]
    lo, hi, step = y_domain(vals)
    count = len(points)
    max_n = max(p[4] for p in points) or 1

    def y(v):
        return 100 - (v - lo) / (hi - lo) * 100

    dots = []
    for i, (full, xl1, xl2, v, n) in enumerate(points):
        x = (i + 0.5) / count * 100
        dots.append({
            "i": i, "left": f"{x:.2f}", "top": f"{y(v):.2f}", "value": fmt_int(v), "full": full,
            "xl1": xl1, "xl2": xl2, "n": n, "bar_h": f"{n / max_n * 28:.1f}",
            "tx": "-15%" if i == 0 else ("-85%" if i == count - 1 else "-50%"),
            "selected": i == count - 1,
        })
    line = " ".join(f"{d['left']},{d['top']}" for d in dots)
    return {
        "dots": dots, "line": line, "area": f"{dots[0]['left']},100 {line} {dots[-1]['left']},100",
        "grid": [{"top": f"{y(g):.2f}", "label": fmt_int(g)} for g in range(int(lo), int(hi) + 1, int(step))],
        "bars": bars, "selected": dots[-1],
    }


def sparkline(values, w=100, h=40):
    if len(values) < 2:
        return ""
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    return " ".join(f"{i / (len(values) - 1) * w:.1f},{h - 2 - (v - lo) / span * (h - 4):.1f}"
                    for i, v in enumerate(values))


def range_scale(lo_v, hi_v, step=2500, margin=0.8):
    """Skala dla paska kwartylowego: wokół Q1–Q3 z marginesem, zaokrąglona do 2500."""
    iqr = hi_v - lo_v
    lo = math.floor((lo_v - iqr * margin) / step) * step
    hi = math.ceil((hi_v + iqr * margin) / step) * step
    return max(lo, 0), hi


def pct_pos(v, lo, hi):
    return f"{max(0, min(100, (v - lo) / (hi - lo) * 100)):.2f}"


def quantile_breaks(values):
    """Progi 5 klas kartogramu z kwintyli median, zaokrąglone do 500 zł. Dla Krakowa – progi z projektu."""
    vs = sorted(values)
    if len(vs) < 5:
        return KRAKOW_BREAKS
    out = []
    for q in (0.2, 0.4, 0.6, 0.8):
        k = (len(vs) - 1) * q
        f = math.floor(k)
        v = vs[f] + (vs[min(f + 1, len(vs) - 1)] - vs[f]) * (k - f)
        b = round(v / 500) * 500
        if out and b <= out[-1]:
            b = out[-1] + 500
        out.append(b)
    return out


def ramp_class(v, breaks):
    return sum(v >= b for b in breaks)


def legend(breaks):
    labels = [f"<{fmt_dec(breaks[0] / 1000)}"]
    labels += [f"{fmt_dec(a / 1000)}–{fmt_dec(b / 1000)}" for a, b in zip(breaks, breaks[1:])]
    labels.append(f"{fmt_dec(breaks[-1] / 1000)}+")
    labels = [x.replace(",0", "") for x in labels]
    return [{"bg": RAMP[i][0], "label": labels[i]} for i in range(5)]


def count_breaks(values):
    """Progi 5 klas liczby transakcji z kwintyli, zaokrąglone do dwóch cyfr znaczących; None, gdy się zlewają."""
    vs = sorted(values)
    if len(vs) < 5:
        return None
    out = []
    for q in (0.2, 0.4, 0.6, 0.8):
        v = vs[round((len(vs) - 1) * q)]
        p = 10 ** max(len(str(int(v))) - 2, 0)
        out.append(round(v / p) * p)
    return out if len(set(out)) == 4 else None


def short_code(name, taken):
    """Skrót na kafelek: „Stare Miasto” → SM, „Podgórze Duchackie” → PDU, „Dębniki” → DĘB."""
    words = [w for w in name.replace("-", " ").split() if w[0].isalpha()]
    if len(words) == 1:
        cands = [words[0][:3], words[0][:4]]
    else:
        first, rest = words[0], words[1:]
        cands = ["".join(w[0] for w in words)[:3], first[0] + rest[0][:2], first[:2] + rest[0][:2]]
    cands = [c.upper() for c in cands] + [name[:5].upper()]
    for c in cands:
        if c not in taken:
            taken.add(c)
            return c
    return cands[-1]


def tile_grid(items, max_cols=6):
    """Kafelki ułożone jak obszary na mapie. items: [(klucz, x, y)] (x na wschód, y na północ).
    Zwraca {klucz: (wiersz, kolumna)} oraz wymiary siatki. Przydział zachłanny do najbliższej wolnej komórki."""
    n = len(items)
    if n == 0:
        return {}, 0, 0
    xs, ys = [i[1] for i in items], [i[2] for i in items]
    w, h = (max(xs) - min(xs)) or 1, (max(ys) - min(ys)) or 1
    cells = max(n * 1.6, 4)
    cap = min(max_cols, max(3, round(math.sqrt(cells) * 1.3)))  # przy kilku obszarach bez rozstrzelonej siatki
    cols = max(2, min(cap, round(math.sqrt(cells * w / h))))
    rows = max(2, math.ceil(cells / cols))
    pos = {k: ((x - min(xs)) / w * (cols - 1), (max(ys) - y) / h * (rows - 1)) for k, x, y in items}
    free = {(r, c) for r in range(rows) for c in range(cols)}
    out = {}
    pending = set(pos)
    while pending:
        best = None
        for k in pending:
            gx, gy = pos[k]
            cell = min(free, key=lambda rc: (rc[1] - gx) ** 2 + (rc[0] - gy) ** 2)
            d = (cell[1] - gx) ** 2 + (cell[0] - gy) ** 2
            if best is None or d < best[0]:
                best = (d, k, cell)
        _, k, cell = best
        out[k] = cell
        free.discard(cell)
        pending.discard(k)
    # usuń puste wiersze i kolumny na brzegach
    used_r = sorted({rc[0] for rc in out.values()})
    used_c = sorted({rc[1] for rc in out.values()})
    r0, c0 = used_r[0], used_c[0]
    out = {k: (r - r0, c - c0) for k, (r, c) in out.items()}
    return out, used_r[-1] - r0 + 1, used_c[-1] - c0 + 1


def polygon_paths(geom, transform):
    """MultiPolygon → atrybut d ścieżki SVG."""
    parts = []
    polys = [geom] if geom.geom_type == "Polygon" else list(geom)
    for poly in polys:
        if poly.geom_type != "Polygon":
            continue
        for ring in poly:
            pts = [transform(x, y) for x, y in ring.coords]
            parts.append("M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + " Z")
    return " ".join(parts)


# Kolory serii kategorialnych w stałej kolejności (paleta referencyjna, przechodzi kontrolę sąsiednich par
# dla linii): miasto zawsze ma ten sam kolor, niezależnie od tego, ile miast jest na wykresie.
SERIES = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")


def multi_line(series, keys, labels, min_gap=7.0):
    """Wykres wielu linii na wspólnej osi (mediany zł/m²).
    series: [{"name", "color", "values": {key: (mediana, n)}}]; keys: posortowane klucze osi X;
    labels: {key: (pełna etykieta, oś 1, oś 2)}. Podpisy na końcach linii rozsuwamy o min_gap (% wysokości)."""
    vals = [v for s in series for v, _ in s["values"].values()]
    lo, hi, step = y_domain(vals)
    count = len(keys)

    def x(i):
        return (i + 0.5) / count * 100

    def y(v):
        return 100 - (v - lo) / (hi - lo) * 100

    out, ends = [], []
    for s in series:
        pts = [(i, s["values"][k][0], s["values"][k][1]) for i, k in enumerate(keys) if k in s["values"]]
        dots = [{"i": i, "left": f"{x(i):.2f}", "top": f"{y(v):.2f}", "value": fmt_int(v), "n": n} for i, v, n in pts]
        out.append({"name": s["name"], "color": s["color"], "dots": dots,
                    "line": " ".join(f"{d['left']},{d['top']}" for d in dots)})
        if dots:
            ends.append([y(pts[-1][1]), s["name"], dots[-1], s["color"]])
    # podpisy końców linii: od góry do dołu, każdy co najmniej min_gap niżej od poprzedniego
    ends.sort(key=lambda e: e[0])
    for j in range(1, len(ends)):
        ends[j][0] = max(ends[j][0], ends[j - 1][0] + min_gap)
    labels_out = [{"top": f"{t:.2f}", "name": nm, "left": d["left"], "value": d["value"], "color": c}
                  for t, nm, d, c in ends]
    cols = []
    for i, k in enumerate(keys):
        full, xl1, xl2 = labels[k]
        rows = [{"name": s["name"], "color": s["color"], "value": fmt_int(s["values"][k][0]),
                 "sort": s["values"][k][0]} for s in series if k in s["values"]]
        rows.sort(key=lambda r: -r["sort"])
        cols.append({"i": i, "left": f"{x(i):.2f}", "full": full, "xl1": xl1, "xl2": xl2, "rows": rows,
                     "tx": "-15%" if i == 0 else ("-85%" if i == count - 1 else "-50%")})
    # dane dla interact.js, który przerysowuje wykres po wyborze miast lub jednostki
    data = {"labels": [labels[k][0] for k in keys],
            "series": [{"name": s["name"], "slug": s.get("slug", ""), "color": s["color"],
                        "v": [round(float(s["values"][k][0])) if k in s["values"] else None for k in keys]}
                       for s in series]}
    return {"series": out, "ends": labels_out, "cols": cols, "data": data,
            "grid": [{"top": f"{y(g):.2f}", "label": fmt_int(g)} for g in range(int(lo), int(hi) + 1, int(step))]}
