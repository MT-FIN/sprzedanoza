"""„Gdzie mnie stać?” – dla budżetu i metrażu pokazuje, w których dzielnicach i osiedlach miasta mieszkanie mieści się
w budżecie. Tylko agregaty z PriceStat (n ≥ 10), żadnych pojedynczych lokali.

Status obszaru (cena m² budżetu = budżet / metraż):
- yes  – co najmniej tyle, ile mediana: przynajmniej połowa transakcji była tańsza,
- edge – między dolnym kwartylem a medianą: na taką cenę zamknęła się ok. 1/4–1/2 transakcji,
- no   – poniżej dolnego kwartyla.
Dla wszystkich transakcji bierzemy koszyk metrażu obszaru (małe mieszkania mają droższy metr), a gdy go nie ma –
medianę całego obszaru. Koszyków dla samego rynku pierwotnego albo wtórnego nie liczymy, tam zostaje mediana rynku.
"""
from geo.grammar import city_genitive
from geo.models import Area
from pages import costs, data, rankings
from stats.models import SIZE_BUCKETS, Composition, PriceStat

BUDGET = (100_000, 600_000, 5_000_000)  # min, domyślnie, maks.
M2 = (15, 50, 200)
MARKETS = (("all", "Wszystkie"), ("wtorny", "Wtórny"), ("pierwotny", "Pierwotny"))
LEVELS = (("dzielnica", "Dzielnice"), ("osiedle", "Osiedla"))
STATUS = {"yes": {"t": "W budżecie", "bg": "#1F4FD1", "fg": "#FFFFFF"},
          "edge": {"t": "Na styk", "bg": "#A9C0F5", "fg": "#0F1B2D"},
          "no": {"t": "Za drogo", "bg": "#DDE3EC", "fg": "#3B4659"},
          None: {"t": "Za mało danych", "bg": "#FFFFFF", "fg": "#5A6474"}}


def segment_for(m2):
    return next(key for key, lo, hi, _ in SIZE_BUCKETS if m2 >= (lo or 0) and (hi is None or m2 < hi))


def prices(ids_until, market, m2):
    """{area_id: (mediana, Q1, n)} dla metrażu. ids_until: lista par (id obszarów, koniec okna)."""
    seg, out, base = segment_for(m2), {}, {}
    for ids, until in ids_until:
        qs = PriceStat.objects.filter(area__in=ids, period="R12", period_end=until, market=market,
                                      segment__in=("all", seg) if market == "all" else ("all",))
        for aid, segment, med, q1, n in qs.values_list("area_id", "segment", "median_ppm", "p25_ppm", "n"):
            (base if segment == "all" else out)[aid] = (float(med), float(q1), n)
    # n zawsze z całego obszaru – do oceny, czy wolno go wskazać w zdaniu „najtaniej”/„najdroższa okolica”
    return {aid: (*out.get(aid, b)[:2], b[2]) for aid, b in base.items()}


def status(budget, m2, median, q1):
    ppm = budget / m2
    return "yes" if ppm >= median else "edge" if ppm >= q1 else "no"


def area_rows(site, kind, budget, m2, market, retired):
    areas = [a for a in Area.objects.filter(city=site.city, kind=kind).select_related("parent")
             .defer("geom", "parent__geom") if data.area_path(a) not in retired]
    pr = prices([([a.id for a in areas], site.until)], market, m2)
    conc = {c.area_id: c.n_top_address / c.n for c in Composition.objects.filter(
        area__in=areas, period="R12", period_end=site.until) if c.n}
    rows = []
    for a in areas:
        p = pr.get(a.id)
        if p is None:
            continue
        med, q1, n = p
        top = conc.get(a.id, 0)
        rows.append({"id": a.id, "name": a.label, "url": site.link(data.area_path(a)), "n": n, "ppm": med,
                     "parent": a.parent.label if a.parent and a.parent.kind == Area.Kind.DISTRICT else "",
                     "price": med * m2, "low": q1 * m2, "m2": budget / med, "st": status(budget, m2, med, q1),
                     "conc": top if top >= rankings.CONCENTRATION else None})
    rows.sort(key=lambda r: r["price"])
    top = max([r["price"] for r in rows] + [budget], default=1)
    for r in rows:
        r["k"] = data.fmt_int(r["price"] / 1000)
        r["w"] = f"{r['price'] / top * 100:.1f}"
        r["status"] = STATUS[r["st"]]["t"]
    return areas, rows, f"{budget / top * 100:.1f}"


def thin_labels(shapes):
    """Na mapie zostają tylko podpisy, które na siebie nie nachodzą (gęste osiedla w centrum)."""
    placed = []
    for s in shapes:
        if not (s["lx"] and s["row"]):
            continue
        x, y = float(s["lx"]), float(s["ly"])
        if any(abs(x - px) < 30 and abs(y - py) < 15 for px, py in placed):
            s["lx"] = ""
        else:
            placed.append((x, y))


def afford(city, cities, preview, budget, m2, market="all", level=None):
    """Kontekst wyniku dla jednego miasta albo None, gdy miasto nie ma statystyk."""
    site = data.Site(city, preview)
    if not site.until:
        return None
    retired = rankings.retired_paths(city)
    found = {k: area_rows(site, k, budget, m2, market, retired) for k, _ in LEVELS}
    have = [k for k, _ in LEVELS if found[k][1]]
    if not have:
        return None
    if level not in have:
        # jak w rankingu: dzielnice, a gdy jest ich mało (Wrocław, Poznań – 5 dawnych dzielnic) – osiedla
        level = have[0] if len(found[have[0]][1]) >= rankings.MAIN_LEVEL_MIN else have[-1]
    areas, rows, budget_pos = found[level]
    by_id = {r["id"]: r for r in rows}
    cells = []
    for a in areas:
        r = by_id.get(a.id)
        s = STATUS[r["st"] if r else None]
        cells.append({"id": a.id, "name": a.label, "row": r, "bg": s["bg"], "fg": s["fg"], "selected": False})
    amap = data.area_map(city, areas, cells)
    thin_labels(amap["shapes"])
    named = rankings.headline(rows)  # ≥ 20 transakcji i bez dominującej jednej inwestycji
    count = {k: sum(r["st"] == k for r in rows) for k in ("yes", "edge", "no")}
    until = {c.id: site.until if c == city else data.data_until(c) for c in cities}
    city_pr = prices([([cid], u) for cid, u in until.items() if u], market, m2)
    others = [{"city": c, "m2": budget / city_pr[c.id][0], "price": city_pr[c.id][0] * m2,
               "st": status(budget, m2, *city_pr[c.id][:2]), "current": c == city}
              for c in cities if c.id in city_pr]
    others.sort(key=lambda o: -o["m2"])
    for o in others:
        o["status"] = STATUS[o["st"]]["t"]
    buy_market = "pierwotny" if market == "pierwotny" else "wtorny"
    return {"city": city, "gen": city_genitive(city.label) or f"miasta {city.label}", "until": site.until,
            "budget": budget, "m2": m2, "market": market, "level": level, "rows": rows, "count": count,
            "total": len(rows), "word": "dzielnic" if level == "dzielnica" else "osiedli",
            "levels": [(k, t) for k, t in LEVELS if k in have], "budget_pos": budget_pos,
            "cheapest": named[0],
            "best": next((r for g in (named, rows) for r in reversed(g) if r["st"] == "yes"), None),
            "amap": amap, "legend": [STATUS[k] for k in ("yes", "edge", "no")],
            "no_data": len(areas) > len(rows), "others": others if len(others) > 1 else [],
            "costs": costs.purchase_costs(budget, buy_market)["total"], "costs_market": buy_market,
            "city_url": site.link(data.area_path(city)), "ranking_url": site.link(rankings.ranking_path(city))}
