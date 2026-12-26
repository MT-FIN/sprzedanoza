"""Mapka na stronie ulicy: pas wzdłuż adresów budynków na tle granic osiedli.

W bazie nie ma osi ulic (Street.geom jest puste), są za to punkty adresowe PRG. Łączymy najbliższe sobie adresy
i rysujemy wokół nich pas. To zasięg ulicy z rejestru adresów – nie miejsca transakcji.
"""
from django.contrib.gis.geos import LineString, MultiLineString, MultiPolygon, Point, Polygon

from geo.models import SRID, AddressPoint, Area
from pages import charts

WIDTH, HEIGHT = 330, 190
MIN_SPAN = 1500  # m – krótka ulica i tak ma być widoczna na tle okolicy
GRID = 25  # m – adresy po obu stronach ulicy i klatki jednego bloku skupiamy w jeden punkt
GAP = 400  # m – większej przerwy nie łączymy (ulica w kilku częściach)
BAND = 22  # m – połowa szerokości pasa
SMOOTH = 65  # m – przerwy między budynkami do ok. 130 m zalewamy


def nodes(points, grid=GRID):
    cells = {}
    for x, y in points:
        cells.setdefault((round(x / grid), round(y / grid)), []).append((x, y))
    return [(sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c)) for c in cells.values()]


def links(pts):
    """Najkrótsze połączenie wszystkich punktów (drzewo rozpinające, algorytm Prima), bez odcinków dłuższych niż GAP."""
    if not pts:
        return []
    best = {i: (float("inf"), 0) for i in range(1, len(pts))}
    out, cur = [], 0
    while best:
        cx, cy = pts[cur]
        for i, (d, _) in best.items():
            nd = (pts[i][0] - cx) ** 2 + (pts[i][1] - cy) ** 2
            if nd < d:
                best[i] = (nd, cur)
        nxt = min(best, key=lambda i: best[i][0])
        d, parent = best.pop(nxt)
        if d <= GAP ** 2:
            out.append((pts[parent], pts[nxt]))
        cur = nxt
    return out


def band(pts, radius, smooth):
    """Pas o połowie szerokości radius; smooth zalewa przerwy między budynkami, żeby osiedle pod jedną nazwą
    było obszarem, a nie plątaniną kresek udającą drogi."""
    segs = links(pts)
    joined = {p for s in segs for p in s}
    shape = MultiLineString([LineString(*s) for s in segs], srid=SRID).buffer(radius + smooth, 6) if segs else None
    for p in pts:
        if p not in joined:
            dot = Point(*p, srid=SRID).buffer(radius + smooth, 6)
            shape = shape.union(dot) if shape else dot
    shape = shape.buffer(-smooth, 6)
    return MultiPolygon([Polygon(g.exterior_ring, srid=SRID) for g in ([shape] if shape.geom_type == "Polygon" else shape)],
                        srid=SRID)  # bez dziur po dziedzińcach


def street_map(street):
    pts = [(p.x, p.y) for p in AddressPoint.objects.filter(street=street).values_list("geom", flat=True)]
    if not pts:
        return None
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    scale = min(WIDTH / max((x1 - x0) * 1.35, MIN_SPAN), HEIGHT / max((y1 - y0) * 1.35, MIN_SPAN * HEIGHT / WIDTH))
    # przy długiej ulicy 25 m to ułamek piksela – grubsza siatka daje ten sam obraz, a links() rośnie z kwadratem punktów
    pts = nodes(pts, max(GRID, 2 / scale))
    vw, vh = WIDTH / scale, HEIGHT / scale
    minx, maxy = (x0 + x1) / 2 - vw / 2, (y0 + y1) / 2 + vh / 2
    view = Polygon.from_bbox((minx, maxy - vh, minx + vw, maxy))
    view.srid = SRID

    def tr(x, y):
        return (x - minx) * scale, (maxy - y) * scale

    line = band(pts, max(BAND, 3.2 / scale), max(SMOOTH, 5 / scale))  # na małej skali pas nie cieńszy niż ok. 6 px
    main = street.main_neighbourhood or street.main_district
    kind = Area.Kind.NEIGHBOURHOOD if street.main_neighbourhood else Area.Kind.DISTRICT
    others, home, labels, source = [], None, [], None
    for a in Area.objects.filter(city=street.city, kind=kind, geom__intersects=view).select_related("dataset"):
        source = source or a.dataset.code
        clip = a.geom.intersection(view)
        if clip.empty:
            continue
        d = charts.polygon_paths(clip.simplify(vw / 500, preserve_topology=True), tr)
        own = main is not None and a.id == main.id
        if own:
            home = d
        else:
            others.append(d)
        if clip.area > vw * vh * 0.05:
            half = len(a.label) * 3.3
            # podpis w kilku miejscach obszaru: pierwsze, które nie leży na ulicy
            c = clip.point_on_surface
            ext = clip.extent
            spots = [(c.x, c.y)] + [(ext[0] + (ext[2] - ext[0]) * fx, ext[1] + (ext[3] - ext[1]) * fy)
                                    for fy in (.5, .75, .25, .88, .12) for fx in (.5, .3, .7)]
            for sx, sy in spots:
                if not clip.contains(Point(sx, sy, srid=SRID)):
                    continue
                x, y = tr(sx, sy)
                x, y = min(max(x, half + 6), WIDTH - half - 6), min(max(y, 16), HEIGHT - 10)
                box = Polygon.from_bbox((minx + (x - half) / scale, maxy - (y + 4) / scale,
                                         minx + (x + half) / scale, maxy - (y - 11) / scale))
                box.srid = SRID
                if not line.intersects(box):
                    labels.append((own, clip.area, a.label, x, y, half))
                    break
    kept = []
    for own, _, name, x, y, half in sorted(labels, reverse=True):
        if len(kept) < 5 and all(abs(x - k["px"]) > half + k["half"] + 4 or abs(y - k["py"]) > 16 for k in kept):
            kept.append({"name": name, "x": f"{x:.0f}", "y": f"{y:.0f}", "own": own, "px": x, "py": y, "half": half})
    return {"w": WIDTH, "h": HEIGHT, "others": others, "home": home, "labels": kept, "source": source,
            "line": charts.polygon_paths(line.simplify(0.4 / scale, preserve_topology=True), tr)}
