"""Kontekst stron miasta, dzielnicy, osiedla i ulicy.

Twarde zasady (brief, HANDOFF rozdz. 7): tylko agregaty z PriceStat (n ≥ 10), nigdy pojedyncze lokale;
okno 12 mies. dla obszarów, 24 mies. dla ulic; rynek pierwotny i wtórny osobno z adnotacją.
"""
import json
from dataclasses import dataclass

from django.contrib.gis.db.models.functions import PointOnSurface
from django.contrib.gis.geos import Polygon
from django.core.cache import cache
from django.db.models import Max

from geo.grammar import city_genitive
from geo.models import Area, Street
from pages import charts, factors
from pages.models import Page
from pages.templatetags.pl import fmt_date, fmt_int, fmt_pct, plural_form, quarter_label
from rcn.dates import add_months, month_end
from rcn.models import Feed
from stats.models import SIZE_BUCKETS, Composition, PriceStat

MARKETS = (("all", "Wszystkie", "wszystkie transakcje"),
           ("pierwotny", "Pierwotny", "rynek pierwotny"),
           ("wtorny", "Wtórny", "rynek wtórny"))
ROMAN = ("I", "II", "III", "IV")
DEFAULT_M2 = 50
MARKET_KNOWN_YOY = 0.9  # udział transakcji ze znanym rynkiem w obu latach, od którego liczymy zmianę r/r rynku


@dataclass
class Stat:
    median: float
    q1: float
    q3: float
    n: int
    p10: float | None = None
    p90: float | None = None

    @classmethod
    def of(cls, ps):
        f = lambda v: float(v) if v is not None else None  # noqa: E731
        return cls(f(ps.median_ppm), f(ps.p25_ppm), f(ps.p75_ppm), ps.n, f(ps.p10_ppm), f(ps.p90_ppm))


def diff_pct(a, b):
    return (a / b - 1) * 100 if a and b else None


def area_path(area):
    city = area if area.kind == Area.Kind.CITY else area.city
    return f"/{city.slug}/" if area.kind == Area.Kind.CITY else f"/{city.slug}/{area.kind}/{area.slug}/"


def street_path(street):
    return f"/{street.city.slug}/ulica/{street.slug}/"


def data_until(city):
    return Feed.objects.filter(city=city).aggregate(m=Max("data_until"))["m"]


class SectionNumbers:
    """Numery sekcji („01 / Trend”) nadawane w kolejności renderowania – tylko sekcjom, które się pokazały,
    więc w numeracji nie ma dziur, gdy obszar nie ma np. ulic. W szablonie: {% firstof sec.next num %}."""

    def __init__(self):
        self.n = 0

    def next(self):
        self.n += 1
        return f"{self.n:02d}"


class Site:
    """Wspólne dla żądania: miasto, daty okien i lista stron, do których wolno linkować."""

    def __init__(self, city, preview):
        self.city, self.preview = city, preview
        self.until = data_until(city)
        # podpis źródła przy dacie: plik powiatu (np. Otwarte Dane Gdańsk) albo krajowa usługa GUGiK
        gml = Feed.objects.filter(city=city).exclude(gml_dataset="").exists()
        self.source = "RCN (Otwarte Dane Gdańsk)" if gml and city.slug == "gdansk" else "RCN (powiat)" if gml else "RCN (GUGiK)"
        self.prev_until = month_end(add_months(self.until.replace(day=1), -12)) if self.until else None
        pages = (Page.objects.filter(path__startswith=f"/{city.slug}/").exclude(status=Page.Status.RETIRED)
                 .values_list("path", "status", "eligible"))
        self.links = {p for p, status, eligible in pages
                      if eligible and (preview or status == Page.Status.APPROVED)}
        self._breaks = None

    def link(self, path):
        return path if path in self.links else None

    def r12(self, areas, market="all", end=None):
        qs = PriceStat.objects.filter(area__in=areas, period="R12", period_end=end or self.until,
                                      segment="all", market=market)
        return {ps.area_id: Stat.of(ps) for ps in qs}

    def r12_prev(self, areas, market="all"):
        """Okno sprzed roku. Dla rynku pierwotnego i wtórnego pomija obszary, w których w którymś z okien
        zbyt wiele transakcji nie ma w rejestrze rodzaju rynku (Poznań do połowy 2025: ok. 80%) – mediana
        z oznaczonej reszty nie jest reprezentatywna, więc zmiany r/r nie da się policzyć."""
        if not self.prev_until:
            return {}
        out = self.r12(areas, market=market, end=self.prev_until)
        if market == "all" or not out:
            return out
        known = {end: {c.area_id for c in Composition.objects.filter(area__in=list(out), period="R12", period_end=end)
                       if c.n and (c.n_primary + c.n_secondary) / c.n >= MARKET_KNOWN_YOY}
                 for end in (self.until, self.prev_until)}
        return {i: s for i, s in out.items() if all(i in ids for ids in known.values())}

    @property
    def breaks(self):
        """Progi kolorów kartogramu – jedne dla całego miasta (z median dzielnic)."""
        if self._breaks is None:
            districts = Area.objects.filter(city=self.city, kind=Area.Kind.DISTRICT)
            meds = [s.median for s in self.r12(districts).values()]
            self._breaks = charts.KRAKOW_BREAKS if self.city.slug == "krakow" else charts.quantile_breaks(meds)
        return self._breaks

    def badge(self, n, window=12):
        txt = f"Dane do {fmt_date(self.until)} · {fmt_int(n)} {plural_form(n, 'transakcja')}"
        return f"Okno {window} mies. · {txt}" if window != 12 else txt


# --- elementy wspólne ---------------------------------------------------------------------------

def hero_markets(cur, prev):
    """Przełącznik rynku: dla każdego rynku mediana, kwartyle, n, zmiana r/r i pasek zakresu."""
    base = cur.get("all")
    lo, hi = charts.range_scale(base.q1, base.q3) if base else (0, 1)
    out = []
    for key, label, desc in MARKETS:
        s = cur.get(key)
        p = prev.get(key)
        out.append({
            "key": key, "label": label, "desc": desc, "stat": s,
            "yoy": diff_pct(s.median, p.median) if s and p else None,
            "range": {"lo": fmt_int(lo), "hi": fmt_int(hi), "q1": charts.pct_pos(s.q1, lo, hi),
                      "q3": charts.pct_pos(s.q3, lo, hi), "med": charts.pct_pos(s.median, lo, hi),
                      "w": f"{float(charts.pct_pos(s.q3, lo, hi)) - float(charts.pct_pos(s.q1, lo, hi)):.2f}"}
            if s else None,
        })
    return out


def size_buckets(area, site, overall):
    """Mediany w koszykach metrażu (R12) – tylko koszyki z ≥ MIN_N_STAT transakcji; sekcja od 2 koszyków."""
    rows = {ps.segment: ps for ps in PriceStat.objects.filter(
        area=area, period="R12", period_end=site.until, market="all",
        segment__in=[b[0] for b in SIZE_BUCKETS])}
    out = []
    for key, lo, hi, label in SIZE_BUCKETS:
        ps = rows.get(key)
        if ps is None:
            continue
        st = Stat.of(ps)
        out.append({"key": key, "lo": lo or 0, "hi": hi or 0, "label": label, "stat": st,
                    "diff": diff_pct(st.median, overall.median) if overall else None,
                    "price": float(ps.median_price), "m2": float(ps.median_area_m2)})
    return out if len(out) >= 2 else []


def bucket_for(buckets, m2):
    return next((b for b in buckets if m2 >= b["lo"] and (not b["hi"] or m2 < b["hi"])), None)


def estimate(stat, m2=DEFAULT_M2, buckets=None):
    """Szacunek ceny mieszkania o danym metrażu: mediana koszyka metrażu, a bez niego – całego obszaru."""
    if not stat:
        return None
    b = bucket_for(buckets or [], m2)
    s = b["stat"] if b else stat
    est = s.median * m2
    js = [{"lo": x["lo"], "hi": x["hi"], "label": x["label"], "median": round(x["stat"].median),
           "q1": round(x["stat"].q1), "q3": round(x["stat"].q3)} for x in buckets or []]
    return {"m2": m2, "median": round(stat.median), "q1": round(stat.q1), "q3": round(stat.q3),
            "est": est, "lo": s.q1 * m2, "hi": s.q3 * m2, "price": int(round(est, -3)),
            "bucket": b["label"] if b else None, "buckets_json": json.dumps(js, ensure_ascii=False)}


def ranking(site, areas, reference, current_id=None):
    """Tabela rankingowa / lista okolicy z paskami. reference – mediana dla kreski i różnic."""
    stats = site.r12(areas)
    rows = [(a, stats[a.id]) for a in areas if a.id in stats]
    if not rows:
        return None
    meds = [s.median for _, s in rows]
    lo = (int(min(meds)) // 1000) * 1000 - 1000
    hi = -(-int(max(meds)) // 1000) * 1000
    by_median = sorted(rows, key=lambda r: -r[1].median)
    out = []
    for rank, (a, s) in enumerate(by_median, 1):
        d = diff_pct(s.median, reference)
        out.append({
            "id": a.id, "rank": f"{rank:02d}", "name": a.label, "url": site.link(area_path(a)),
            "median": s.median, "median_fmt": fmt_int(s.median), "n": s.n, "diff": d, "diff_fmt": fmt_pct(d),
            "up": (d or 0) >= 0, "w": charts.pct_pos(s.median, lo, hi), "current": a.id == current_id,
        })
    return {"rows": out, "ref_pos": charts.pct_pos(reference, lo, hi), "ref": reference,
            "lo": lo, "hi": hi}


def tiles(site, areas, stats, selected_id=None, reference=None):
    """Kartogram kafelkowy. Kafelek bez statystyki (n < 10) jest szary i nieaktywny."""
    items = []
    for a in areas:
        items.append((a.id, a.pos.x, a.pos.y))
    grid, rows, cols = charts.tile_grid(items)
    taken = set()
    by_id = {a.id: a for a in areas}
    cells = {}
    for aid, (r, c) in grid.items():
        a, s = by_id[aid], stats.get(aid)
        cls = charts.ramp_class(s.median, site.breaks) if s else None
        cells[(r, c)] = {
            "id": aid, "name": a.label, "code": charts.short_code(a.label, taken), "stat": s,
            "val": f"{s.median / 1000:.1f}".replace(".", ",") if s else "–",
            "bg": charts.RAMP[cls][0] if s else "#F0F3F7", "fg": charts.RAMP[cls][1] if s else "#5A6474",
            "url": site.link(area_path(a)), "median_fmt": fmt_int(s.median) if s else "",
            "n": s.n if s else 0, "selected": aid == selected_id,
            "diff": diff_pct(s.median, reference) if s and reference else None,
        }
    flat = [cells.get((r, c)) for r in range(rows) for c in range(cols)]
    return {"cells": flat, "cols": cols, "legend": charts.legend(site.breaks)}


YOY_MIN_N = 100  # jak rankings.YOY_MIN_N: transakcji na rynku wtórnym w obu latach
LAYER_MIN = 3  # warstwa zmiany r/r od tylu obszarów z danymi


def map_layers(site, areas, stats, cells, rank):
    """Warstwy mapy i kafelków (cena, zmiana r/r, liczba transakcji) dla site.js; dopisuje zmianę r/r do wierszy tabeli.
    Zmiana r/r jak w rankingu: rynek wtórny, co najmniej YOY_MIN_N transakcji w obu oknach."""
    sec = site.r12(areas, market="wtorny")
    old = site.r12_prev(areas, market="wtorny")
    yoy = {i: round(diff_pct(sec[i].median, old[i].median), 1) + 0.0 for i in sec  # + 0.0: bez „−0,0”
           if i in old and min(sec[i].n, old[i].n) >= YOY_MIN_N}
    for r in rank["rows"]:
        r["yoy"] = yoy.get(r["id"])

    def layer(key, label, cap, legend, values):
        return {"key": key, "label": label, "cap": cap, "legend": legend,
                "values": {str(i): dict(zip(("bg", "fg", "val", "text"), v)) for i, v in values.items()}}

    out = [layer("median", "Cena", "tys. zł/m²", charts.legend(site.breaks), {
        c["id"]: (c["bg"], c["fg"], c["val"], f"{c['median_fmt']} zł/m²") for c in cells if c and c["stat"]})]
    if len(yoy) >= LAYER_MIN:
        out.append(layer(
            "yoy", "Zmiana r/r", f"zmiana mediany w % rok do roku, rynek wtórny, co najmniej {YOY_MIN_N} transakcji w obu latach; bez liczby – za mało danych albo braki w oznaczeniu rynku",
            [{"bg": bg, "label": t} for (bg, _), t in zip(charts.YOY_RAMP, charts.YOY_LABELS)],
            {i: (*charts.YOY_RAMP[charts.ramp_class(v, charts.YOY_BREAKS)], fmt_pct(v).rstrip("%"),
                 f"{fmt_pct(v)} r/r na rynku wtórnym") for i, v in yoy.items()}))
    br = charts.count_breaks([s.n for s in stats.values()])
    if br:
        labels = [f"<{fmt_int(br[0])}"] + [f"{fmt_int(a)}–{fmt_int(b)}" for a, b in zip(br, br[1:])] + [f"{fmt_int(br[3])}+"]
        out.append(layer(
            "n", "Transakcje", "liczba transakcji w 12 miesięcy",
            [{"bg": bg, "label": t} for (bg, _), t in zip(charts.RAMP, labels)],
            {i: (*charts.RAMP[charts.ramp_class(s.n, br)], fmt_int(s.n),
                 f"{fmt_int(s.n)} {plural_form(s.n, 'transakcja')}") for i, s in stats.items()}))
    return out


def boundary_source(code):
    """Krótki podpis źródła granic pod mapą."""
    code = code or ""
    if code.startswith("prg"):
        return "PRG (GUGiK)"
    if code.startswith("um-wroclaw"):
        return "Geoportal Wrocławia"
    if code.startswith("um-gdansk"):
        return "Gmina Miasta Gdańska / Otwarte Dane Gdańsk (CC BY)"
    if code.startswith("um-poznan"):
        return "Miasto Poznań (pozyskane XII 2026, przetworzone)"
    return "© OpenStreetMap"


def area_map(area, children, cells, width=600, pad=6):
    """Mapa obszarów podrzędnych w prawdziwych granicach (OSM albo PRG), kolory i dane jak w kafelkach.
    Geometria (uproszczona, w pikselach) jest w pamięci podręcznej – granice zmieniają się rzadko."""
    ids = sorted(a.id for a in children)
    key = f"areamap:{area.id}:{width}:{hash(tuple(ids))}"
    geo = cache.get(key)
    if geo is None:
        outline = Area.objects.only("geom").get(id=area.id).geom
        geoms = dict(Area.objects.filter(id__in=ids).values_list("id", "geom"))
        exts = [outline.extent] + [g.extent for g in geoms.values()]
        minx, miny = min(e[0] for e in exts), min(e[1] for e in exts)
        maxx, maxy = max(e[2] for e in exts), max(e[3] for e in exts)
        scale = (width - 2 * pad) / ((maxx - minx) or 1)
        height = round((maxy - miny) * scale + 2 * pad)
        tol = 1.2 / scale  # ok. 1 px po przeskalowaniu

        def tr(x, y):
            return (x - minx) * scale + pad, (maxy - y) * scale + pad

        shapes = {}
        for aid, g in geoms.items():
            p = g.point_on_surface
            lx, ly = tr(p.x, p.y)
            e = g.extent
            bw, bh = (e[2] - e[0]) * scale, (e[3] - e[1]) * scale
            big = bw >= 40 and bh >= 22
            shapes[aid] = {"d": charts.polygon_paths(g.simplify(tol, preserve_topology=True), tr),
                           "lx": f"{lx:.0f}" if big else "", "ly": f"{ly + 5:.0f}",
                           "small": bw < 70 or bh < 45}  # na telefonie etykieta ukryta
        geo = {"w": width, "h": height, "outline": charts.polygon_paths(outline.simplify(tol, preserve_topology=True), tr),
               "shapes": shapes}
        cache.set(key, geo, 24 * 3600)
    out = []
    for c in cells:
        if c and c["id"] in geo["shapes"]:
            out.append({**c, **geo["shapes"][c["id"]]})
    codes = set(Area.objects.filter(id__in=ids).values_list("dataset__code", flat=True))
    source = " i ".join(sorted({boundary_source(c) for c in codes}))
    return {"w": geo["w"], "h": geo["h"], "outline": geo["outline"], "shapes": out, "source": source,
            "selected": next((sh for sh in out if sh["selected"]), None)}


def street_cards(site, qs, limit=6):
    out = []
    for ps in qs.select_related("street", "street__city")[: limit * 3]:
        url = site.link(street_path(ps.street))
        if url:
            out.append({"name": ps.street.label, "url": url, "median": fmt_int(ps.median_ppm), "n": ps.n})
        if len(out) == limit:
            break
    return out


def streets_path(city):
    return f"/{city.slug}/ulice/"


PL_ORDER = {c: i for i, c in enumerate("0123456789aąbcćdeęfghijklłmnńoópqrsśtuvwxyzźż")}


def az_key(name):
    """Polska kolejność alfabetyczna bez zależności od locale serwera."""
    return [PL_ORDER.get(c, -1) for c in name.lower()]


def street_list(site, qs):
    """Wszystkie widoczne ulice z qs, alfabetycznie po nazwie bez „ul.”/„al.”."""
    out = []
    for ps in qs.select_related("street", "street__main_district").defer("street__geom", "street__main_district__geom"):
        st = ps.street
        st.city = site.city  # bez zapytania o miasto dla każdej ulicy
        url = site.link(street_path(st))
        if url:
            where = f" ({st.main_district.label})" if st.part and st.main_district else ""
            bare = st.label[len(st.prefix):].strip() if st.prefix and st.label.startswith(st.prefix) else st.label
            out.append({"name": st.label + where, "url": url, "median": fmt_int(ps.median_ppm), "n": ps.n, "bare": bare.lstrip("„”\"' ")})
    return sorted(out, key=lambda s: az_key(s["bare"]))


def rest_of_streets(site, qs, shown):
    urls = {s["url"] for s in shown}
    return [s for s in street_list(site, qs) if s["url"] not in urls]


def street_index(site):
    """Spis ulic miasta w grupach według pierwszej litery."""
    groups = []
    for s in street_list(site, streets_qs(site)):
        letter = s["bare"][:1].upper()
        letter = "0–9" if letter.isdigit() else letter
        if not groups or groups[-1]["letter"] != letter:
            groups.append({"letter": letter, "id": len(groups) + 1, "streets": []})
        groups[-1]["streets"].append(s)
    return groups


def linked_crumbs(crumbs, site):
    """Bez obszarów, które nie mają swojej strony (link prowadziłby do 404); bieżąca strona zostaje."""
    return [c for c in crumbs[:-1] if site.link(c[1])] + crumbs[-1:]


def streets_qs(site):
    return PriceStat.objects.filter(period="R24", period_end=site.until, market="all", segment="all",
                                    street__city=site.city).order_by("-n")


def faq_for(area, cur, yoy):
    s = cur["all"]
    loc = area.locative
    items = [{
        "q": f"Ile kosztuje metr kwadratowy mieszkania {loc}?",
        "a": f"Mediana ceny z {fmt_int(s.n)} transakcji z ostatnich 12 miesięcy wynosi "  # „z” + dopełniacz
             f"{fmt_int(s.median)} zł/m². Połowa mieszkań sprzedała się w przedziale "
             f"{fmt_int(s.q1)}–{fmt_int(s.q3)} zł/m².",
    }]
    if yoy is not None:
        trend = "wzrosła" if yoy > 0 else "spadła"
        items.append({
            "q": f"Czy mieszkania {loc} drożeją?",
            "a": f"Mediana z ostatnich 12 miesięcy {trend} o {fmt_pct(abs(yoy)).lstrip('+')} względem "
                 f"poprzednich 12 miesięcy. Pojedyncze kwartały wahają się bardziej – trend widać na wykresie.",
        })
    items += [
        {"q": "Skąd pochodzą te ceny?",
         "a": "Z Rejestru Cen Nieruchomości prowadzonego przez GUGiK. To ceny zapisane w aktach notarialnych, "
              "a nie ceny ofertowe z ogłoszeń. Dane agregujemy i aktualizujemy co miesiąc."},
        {"q": "Czym jest mediana i dlaczego nie średnia?",
         "a": "Mediana to cena środkowa: połowa mieszkań sprzedała się drożej, połowa taniej. Pojedyncze bardzo "
              "drogie lub bardzo tanie transakcje nie zawyżają jej tak jak średniej."},
        {"q": "Dlaczego ceny z rynku pierwotnego mogą być nieaktualne?",
         "a": "Akt notarialny przy zakupie od dewelopera podpisuje się często 1–3 lata po zawarciu umowy "
              "deweloperskiej, więc cena odzwierciedla rynek z momentu tej umowy."},
        {"q": "Dlaczego nie pokazujecie pojedynczych transakcji?",
         "a": "Pokazujemy wyłącznie agregaty: mediany, kwartyle i liczby transakcji. Statystykę publikujemy "
              "dopiero przy co najmniej 10 transakcjach, a stronę obszaru przy co najmniej 20."},
    ]
    return items


def breadcrumbs(area=None, street=None):
    """[(nazwa, ścieżka)] od miasta w dół; ostatni element to bieżąca strona."""
    chain = []
    a = area
    if street is not None:
        a = street.main_neighbourhood or street.main_district
        chain.append((street.label, street_path(street)))
    while a is not None:
        chain.append((a.label, area_path(a)))
        a = a.parent
    return list(reversed(chain))


# --- strony -------------------------------------------------------------------------------------

def area_context(area, site):
    """Miasto i dzielnica (wspólny szablon) oraz osiedle."""
    city = site.city
    stats = list(PriceStat.objects.filter(area=area, segment="all", period__in=["R12", "Q", "Y"]))
    cur = {ps.market: Stat.of(ps) for ps in stats if ps.period == "R12" and ps.period_end == site.until}
    prev = {m: site.r12_prev([area], market=m).get(area.id) for m, _, _ in MARKETS}
    prev = {m: p for m, p in prev.items() if p}
    if "all" not in cur:
        return None
    s = cur["all"]
    markets = hero_markets(cur, prev)
    yoy = markets[0]["yoy"]

    quarters = sorted((ps for ps in stats if ps.period == "Q" and ps.market == "all"),
                      key=lambda ps: ps.period_start)[-8:]
    years = sorted((ps for ps in stats if ps.period == "Y" and ps.market == "all"), key=lambda ps: ps.period_start)
    ctx = {
        "area": area, "city": city, "kind": area.kind, "site": site, "stat": s, "markets": markets, "yoy": yoy,
        "until": site.until, "badge": site.badge(s.n), "breadcrumbs": linked_crumbs(breadcrumbs(area), site),
    }
    ctx["sizes"] = size_buckets(area, site, s)
    ctx["estimate"] = estimate(s, buckets=ctx["sizes"])
    small = next((b for b in ctx["sizes"] if b["key"] == "size_lt35"), None)
    large = next((b for b in ctx["sizes"] if b["key"] == "size_70plus"), None)
    if small and large and small["stat"].median and large["stat"].median:
        d = diff_pct(small["stat"].median, large["stat"].median)
        if abs(d) >= 3:
            ctx["sizes_note"] = (
                f"Metr kwadratowy małego mieszkania (do 35\u00a0m²) kosztował {area.locative} "
                f"{'o ' + fmt_pct(abs(d), 0).lstrip('+') + (' więcej' if d > 0 else ' mniej')} niż w mieszkaniu "
                f"od 70\u00a0m². Szacując cenę, porównuj więc mieszkania podobnej wielkości.")
    if len(quarters) >= 3:
        q_last, q_prev = quarters[-1], next((q for q in quarters if q.period_start.year ==
                                             quarters[-1].period_start.year - 1 and
                                             q.period_start.month == quarters[-1].period_start.month), None)
        ctx["trend_q"] = charts.trend([
            (quarter_label(q.period_start), ROMAN[(q.period_start.month - 1) // 3], str(q.period_start.year),
             float(q.median_ppm), q.n) for q in quarters])
        ctx["trend_q"]["summary"] = (
            f"{quarter_label(q_last.period_start)}: {fmt_int(q_last.median_ppm)} zł/m²"
            + (f", {fmt_pct(diff_pct(float(q_last.median_ppm), float(q_prev.median_ppm)))} rok do roku."
               if q_prev else "."))
        ctx["spark"] = charts.sparkline([float(q.median_ppm) for q in quarters])
    elif len(years) >= 2:
        ctx["spark"] = charts.sparkline([float(y.median_ppm) for y in years])
    if len(years) >= 2:
        ctx["trend_y"] = charts.trend([(str(y.period_start.year), str(y.period_start.year), "",
                                        float(y.median_ppm), y.n) for y in years], bars=True)
        y_last, y_first = years[-1], years[0]
        ctx["trend_y"]["summary"] = (
            f"{y_last.period_start.year}: {fmt_int(y_last.median_ppm)} zł/m², "
            f"{fmt_pct(diff_pct(float(y_last.median_ppm), float(years[-2].median_ppm)))} wobec "
            f"{years[-2].period_start.year}" + (
                f" i {fmt_pct(diff_pct(float(y_last.median_ppm), float(y_first.median_ppm)))} wobec "
                f"{y_first.period_start.year}." if len(years) > 2 else "."))
    ctx["trends"] = [(k, ctx[f"trend_{k}"]) for k in ("q", "y") if f"trend_{k}" in ctx]
    if years:
        top = max(float(y.median_ppm) for y in years)
        ctx["year_bars"] = [{"label": y.period_start.year, "median": fmt_int(y.median_ppm), "n": y.n,
                             "h": f"{float(y.median_ppm) / top * 82:.1f}"} for y in years]

    # porównania z obszarami nadrzędnymi
    parents = []
    p = area.parent
    while p is not None:
        parents.append(p)
        p = p.parent
    pstats = site.r12(parents) if parents else {}
    ctx["vs"] = [{"area": p, "stat": pstats[p.id], "diff": diff_pct(s.median, pstats[p.id].median),
                  "url": site.link(area_path(p))} for p in parents if p.id in pstats]
    name_vs(ctx["vs"], own=area.label)
    # osiedle porównujemy z dzielnicą, dzielnicę z miastem
    ref = next((p for p in parents if p.id in pstats), None)
    ctx["factors"] = price_factors(site, ref, here_label=area.label,
                                   here=factors.composition("R12", site.until, area=area),
                                   prev=factors.composition("R12", site.prev_until, area=area),
                                   markets_here=cur, markets_prev=prev, yoy=yoy, median=s.median)

    if area.kind in (Area.Kind.CITY, Area.Kind.DISTRICT):
        child_kind = Area.Kind.DISTRICT if area.kind == Area.Kind.CITY else Area.Kind.NEIGHBOURHOOD
        children = list(Area.objects.filter(city=city, kind=child_kind, **(
            {} if area.kind == Area.Kind.CITY else {"parent": area})).annotate(pos=PointOnSurface("geom"))
            .defer("geom").order_by("name"))
        child_stats = site.r12(children)
        if children:
            default = max(child_stats.items(), key=lambda kv: kv[1].n)[0] if child_stats else None
            ctx["children_kind"] = child_kind
            ctx["area_gen"] = (city_genitive(area.label) or f"miasta {area.label}"
                               if area.kind == Area.Kind.CITY else f"dzielnicy {area.label}")
            ctx["tiles"] = tiles(site, children, child_stats, default, s.median)
            ctx["amap"] = area_map(area, children, ctx["tiles"]["cells"])
            ctx["ranking"] = ranking(site, children, s.median)
            if ctx["ranking"]:
                ctx["layers"] = map_layers(site, children, child_stats, ctx["tiles"]["cells"], ctx["ranking"])
            ctx["selected"] = next((c for c in ctx["tiles"]["cells"] if c and c["selected"]), None)
            if area.kind == Area.Kind.CITY:
                ctx["ranking_url"] = site.link(f"/{city.slug}/ranking/")
            if ctx["ranking"]:
                rows = ctx["ranking"]["rows"]
                ctx["extremes"] = (rows[0], rows[-1]) if len(rows) > 1 else None
        qs = streets_qs(site)
        if area.kind == Area.Kind.DISTRICT:
            qs = qs.filter(street__main_district=area)
            neigh = (Area.objects.filter(city=city, kind=Area.Kind.DISTRICT, geom__dwithin=(area.geom, 50))
                     .exclude(id=area.id).defer("geom").order_by("name"))
            ns = site.r12(neigh)
            ctx["neighbours"] = [{"name": a.label, "url": site.link(area_path(a)), "stat": ns.get(a.id),
                                  "diff": diff_pct(ns[a.id].median, s.median) if a.id in ns else None}
                                 for a in neigh]
        ctx["streets"] = street_cards(site, qs)
        if area.kind == Area.Kind.DISTRICT:
            ctx["more_streets"] = rest_of_streets(site, qs, ctx["streets"])
        ctx["streets_url"] = streets_path(city)
        ctx["faq"] = faq_for(area, cur, yoy)
    else:  # osiedle
        district = area.parent if area.parent and area.parent.kind == Area.Kind.DISTRICT else None
        if district:
            siblings = list(Area.objects.filter(city=city, kind=Area.Kind.NEIGHBOURHOOD, parent=district).defer("geom"))
            dstat = pstats.get(district.id)
            if dstat:
                ctx["siblings"] = ranking(site, siblings, dstat.median, current_id=area.id)
                ctx["district"] = district
                ctx["district_stat"] = dstat
        qs = streets_qs(site).filter(street__main_neighbourhood=area)
        ctx["streets"] = street_cards(site, qs, limit=8)
        ctx["more_streets"] = rest_of_streets(site, qs, ctx["streets"])
        ctx["streets_url"] = streets_path(city)
        ctx["compare"] = compare_bars([(area.label, area.kind, s.median, "#1F4FD1", True)] + [
            (v["area"].label, v["area"].kind, v["stat"].median,
             "#9DB3E8" if i == 0 else "#C9D3E2", False) for i, v in enumerate(ctx["vs"])])
        ctx["minimap"] = minimap(area)
    return ctx


def price_factors(site, ref, here, prev=None, markets_here=None, markets_prev=None, yoy=None, window=12,
                  here_label=None, median=None):
    """Blok „Co wpływa na cenę” (pages.factors) – ref: obszar odniesienia albo None (strona miasta)."""
    ref_loc = ref.locative if ref is not None else None
    if ref is not None and here_label == ref.label:  # osiedle o nazwie dzielnicy: „na Starym Mieście” byłoby dwuznaczne
        ref_loc = "w całej dzielnicy" if ref.kind == Area.Kind.DISTRICT else "w całym obszarze"
    period = "R12" if window == 12 else "R24"
    markets_ref = {}
    if ref is not None:
        markets_ref = {m: site.r12([ref], market=m).get(ref.id) for m in ("pierwotny", "wtorny")}
    ref_stat = site.r12([ref]).get(ref.id) if ref is not None else None
    return factors.build(
        level=diff_pct(median, ref_stat.median) if median and ref_stat else None,
        here=here, ref=factors.composition(period, site.until, area=ref) if ref is not None else None,
        ref_label=ref.label if ref is not None else None, ref_loc=ref_loc,
        city_loc=site.city.locative, segments=factors.city_segments(site.city, site.until),
        markets_here={k: v for k, v in (markets_here or {}).items() if k != "all"}, markets_ref=markets_ref,
        prev=prev, markets_prev=markets_prev, yoy=yoy, window=window)


def compare_bars(items):
    top = max(v for _, _, v, _, _ in items)
    return [{"label": label, "sub": sub, "value": fmt_int(v), "h": f"{v / top * 78:.1f}",
             "w": f"{v / top * 100:.1f}", "color": color, "strong": strong}
            for label, sub, v, color, strong in items]


def minimap(area, width=330, height=165):
    """Obrys osiedla na tle sąsiednich osiedli (prawdziwe granice, uproszczone)."""
    ext = area.geom.extent
    w, h = (ext[2] - ext[0]) or 1, (ext[3] - ext[1]) or 1
    scale = min(width * 0.55 / w, height * 0.55 / h)
    vw, vh = width / scale, height / scale
    cx, cy = (ext[0] + ext[2]) / 2, (ext[1] + ext[3]) / 2
    minx, maxy = cx - vw / 2, cy + vh / 2
    view = Polygon.from_bbox((minx, cy - vh / 2, cx + vw / 2, maxy))
    view.srid = area.geom.srid
    tol = vw / 500

    def tr(x, y):
        return (x - minx) * scale, (maxy - y) * scale

    shapes, labels = [], []
    others = (Area.objects.filter(city=area.city, kind=Area.Kind.NEIGHBOURHOOD, geom__intersects=view)
              .exclude(id=area.id))
    for o in others:
        clip = o.geom.intersection(view)
        if clip.empty:
            continue
        shapes.append(charts.polygon_paths(clip.simplify(tol, preserve_topology=True), tr))
        if clip.area > vw * vh * 0.06:
            p = clip.point_on_surface
            x, y = tr(p.x, p.y)
            half = len(o.label) * 3.2  # przybliżona połowa szerokości napisu (11 px)
            labels.append((clip.area, o.label, min(max(x, half + 6), width - half - 6), min(max(y, 16), height - 10)))
    p = area.geom.point_on_surface
    lx, ly = tr(p.x, p.y)
    def on_target(x, y, half):  # czy podpis (11 px) nachodzi na obrys osiedla
        box = Polygon.from_bbox((minx + (x - half) / scale, maxy - (y + 3) / scale,
                                 minx + (x + half) / scale, maxy - (y - 10) / scale))
        box.srid = area.geom.srid
        return area.geom.intersects(box)

    # podpisy od największego sąsiada; pomijamy te, które nachodziłyby na osiedle albo na już postawione
    placed, kept = [(lx, ly, len(area.label) * 4.8)], []
    for _, n, x, y in sorted(labels, reverse=True):
        half = len(n) * 3.2
        if len(kept) < 4 and not on_target(x, y, half) and all(abs(x - px) > half + ph + 4 or abs(y - py) > 16 for px, py, ph in placed):
            placed.append((x, y, half))
            kept.append({"name": n, "x": f"{x:.0f}", "y": f"{y:.0f}"})
    return {"w": width, "h": height, "others": shapes, "labels": kept,
            "target": charts.polygon_paths(area.geom.simplify(tol, preserve_topology=True), tr),
            "name": area.label, "lx": f"{lx:.0f}", "ly": f"{ly:.0f}"}


def name_vs(vs, own=None):
    """Podpis „vs …”; osiedle i dzielnica o tej samej nazwie (Stare Miasto w Poznaniu) dostają rodzaj."""
    labels = [v["area"].label for v in vs] + ([own] if own else [])
    for v in vs:
        a = v["area"]
        v["name"] = f"{a.kind} {a.label}" if labels.count(a.label) > 1 else a.label


UNIFORM_SPREAD = 0.05  # P90/P10 − 1, do którego ceny ulicy uznajemy za jeden cennik (program mieszkaniowy, jedna inwestycja)
CONCENTRATION = 0.60  # udział transakcji spod jednego adresu, od którego ostrzegamy już w nagłówku strony ulicy


def street_context(street, site):
    ps = PriceStat.objects.filter(street=street, period="R24", period_end=site.until, market="all",
                                  segment="all").first()
    s = Stat.of(ps) if ps else None
    nb, ds = street.main_neighbourhood, street.main_district
    refs = [a for a in (nb, ds, site.city) if a is not None]
    rs = site.r12(refs)
    ctx = {"street": street, "city": site.city, "site": site, "stat": s, "until": site.until,
           "neighbourhood": nb, "district": ds, "breadcrumbs": linked_crumbs(breadcrumbs(street=street), site),
           "streets_url": streets_path(site.city),
           "fallbacks": [{"area": a, "kind": a.kind, "stat": rs.get(a.id),
                          "url": site.link(area_path(a))} for a in refs if a.id in rs]}
    if s:
        ctx["badge"] = site.badge(s.n, window=24)
        ctx["vs"] = [{"area": a, "diff": diff_pct(s.median, rs[a.id].median)} for a in (nb, ds)
                     if a is not None and a.id in rs]
        name_vs(ctx["vs"])
        ctx["compare"] = compare_bars(
            [(street.label, "ulica", s.median, "#1F4FD1", True)]
            + [(f"{a.label} ({a.kind})", "", rs[a.id].median, c, False)
               for a, c in ((nb, "#9DB3E8"), (ds, "#C9D3E2")) if a is not None and a.id in rs])
        if s.p10 is not None and s.p90 is not None and s.p90 > s.p10:
            def pos(v):
                return f"{8 + (v - s.p10) / (s.p90 - s.p10) * 84:.1f}"
            ctx["box"] = {"p10": pos(s.p10), "q1": pos(s.q1), "med": pos(s.median), "q3": pos(s.q3),
                          "p90": pos(s.p90), "w": f"{float(pos(s.q3)) - float(pos(s.q1)):.1f}", "ww": "84",
                          "v": {k: fmt_int(getattr(s, k)) for k in ("p10", "q1", "median", "q3", "p90")}}
            # podpisy P10/P90 schodzą rząd niżej, gdy nachodziłyby na Q1/Q3 (pozycje w % szerokości)
            ctx["box"]["lo10"] = float(pos(s.q1)) - float(pos(s.p10)) < 14
            ctx["box"]["lo90"] = float(pos(s.p90)) - float(pos(s.q3)) < 14
        if s.p10 is not None and s.p90 is not None and s.p10 > 0 and s.p90 / s.p10 - 1 <= UNIFORM_SPREAD:
            ctx["uniform"] = {"p10": fmt_int(s.p10), "p90": fmt_int(s.p90),
                              "spread": max(1, round((s.p90 / s.p10 - 1) * 100))}
        ctx["estimate"] = estimate(s)
        ref = next((a for a in (nb, ds, site.city) if a is not None and a.id in rs), None)
        here = factors.composition("R24", site.until, street=street)
        ctx["factors"] = price_factors(site, ref, here=here, window=24, median=s.median if s else None)
        if here and here.n and here.n_top_address / here.n >= CONCENTRATION:
            known = here.n_primary + here.n_secondary
            ctx["concentration"] = {"top": here.n_top_address / here.n,
                                    "primary": here.n_primary / known if known else 0.0,
                                    "partial": known < 0.9 * here.n}
    qs = streets_qs(site).exclude(street=street)
    if nb:
        qs = qs.filter(street__main_neighbourhood=nb)
    elif ds:
        qs = qs.filter(street__main_district=ds)
    ctx["others"] = street_cards(site, qs)
    return ctx


def district_prices(site):
    """Dzielnice miasta z medianą R12 (od najtańszej) – tabela „ile m² kupisz” w kalkulatorze zdolności."""
    if not site.until:
        return []
    areas = list(Area.objects.filter(city=site.city, kind=Area.Kind.DISTRICT).defer("geom"))
    stats = site.r12(areas)
    rows = [{"name": a.label, "url": site.link(area_path(a)), "median": stats[a.id].median}
            for a in areas if a.id in stats]
    return sorted(rows, key=lambda r: r["median"])


def visible_cities(preview):
    """Miasta widoczne dla odwiedzającego: z zatwierdzoną stroną miasta (podgląd: wszystkie)."""
    cities = Area.objects.filter(kind=Area.Kind.CITY).defer("geom").order_by("name")
    if preview:
        return list(cities)
    ok = set(Page.objects.filter(kind=Page.Kind.CITY, status=Page.Status.APPROVED, eligible=True)
             .values_list("path", flat=True))
    return [c for c in cities if area_path(c) in ok]


def city_cards(preview):
    """Kafelki miast na stronie głównej."""
    out = []
    for city in visible_cities(preview):
        site = Site(city, preview)
        if not site.until:
            continue
        cur = site.r12([city])
        prev = site.r12([city], end=site.prev_until)
        if city.id not in cur:
            continue
        s = cur[city.id]
        out.append({"city": city, "url": site.link(area_path(city)), "stat": s,
                    "yoy": diff_pct(s.median, prev[city.id].median) if city.id in prev else None,
                    "until": site.until})
    return out


def search_index(preview):
    """Lista do podpowiedzi: tylko strony, które się kwalifikują (≥ 20 transakcji) i są widoczne."""
    entries = []
    for city in Area.objects.filter(kind=Area.Kind.CITY).defer("geom"):
        site = Site(city, preview)
        if not site.until:
            continue
        areas = list(Area.objects.filter(city=city).select_related("parent").defer("geom", "parent__geom")) + [city]
        stats = site.r12(areas)
        for a in areas:
            if a is not city:
                a.city = city  # bez osobnego zapytania o miasto (z granicami) dla każdego obszaru
            url = site.link(area_path(a))
            if url and a.id in stats:
                parent = a.parent.label if a.parent and a.parent.kind != Area.Kind.CITY else ""
                entries.append({"name": a.label, "type": a.kind, "parent": ", ".join(
                    x for x in (parent, city.label) if x and x != a.label), "url": url,
                    "median": fmt_int(stats[a.id].median), "n": stats[a.id].n})
        for ps in streets_qs(site).select_related("street", "street__main_neighbourhood").defer(
                "street__geom", "street__main_neighbourhood__geom"):
            ps.street.city = city  # jw. – ulic jest ponad 2 tys.
            url = site.link(street_path(ps.street))
            if url:
                nb = ps.street.main_neighbourhood
                entries.append({"name": ps.street.label, "type": "ulica",
                                "parent": ", ".join(x for x in ((nb.label if nb else ""), city.label) if x),
                                "url": url, "median": fmt_int(ps.median_ppm), "n": ps.n})
    return entries
