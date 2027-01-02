"""„Sprawdź cenę mieszkania”: cena z ogłoszenia na tle podobnych transakcji z RCN.

Pokazujemy tylko statystyki zbiorcze z co najmniej MIN_N transakcji – nigdy pojedynczych lokali.
Metoda (opisana też na stronie):
1. porównania: ten sam rynek, ostatnie WINDOW_MONTHS miesięcy, metraż od połowy do dwukrotności podanego;
   najpierw ulica, potem osiedle, dzielnica, miasto – pierwszy poziom z co najmniej MIN_N transakcjami;
2. każda transakcja przeliczona: na dziś (trend kwartalny miasta), na podany metraż i piętro (korekty z danych);
3. stan mieszkania – szacunek redakcyjny, bo rejestr go nie zna; pokazany wprost.
"""
import bisect
import statistics as st
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import timedelta

from django.core.cache import caches

from geo.models import Area, Street
from pages.templatetags.pl import fmt_date, fmt_int, plural_form, quarter_label
from rcn.dates import add_months, month_end
from rcn.models import Unit

def store():
    """Wspólna dla procesów serwera pamięć na dysku (ta sama co gotowe strony – czyszczona po imporcie i wdrożeniu)."""
    return caches["pages"]


MIN_N = 20
WINDOW_MONTHS = 24
FACTOR_MONTHS = 36  # okno do liczenia korekt za metraż i piętro
FACTOR_MIN_N = 200  # transakcji w przedziale, żeby korekta była liczona z danych
GROUP_MIN_N = 15  # grupa odniesienia: osiedle × rynek × rok
TREND_CAP = 0.15  # korekta o trend najwyżej ±15%
SIZE_EDGES = (30, 40, 55, 75, 100)  # m²
MARKETS = {"wtorny": "wtórny", "pierwotny": "pierwotny"}

# Rejestr nie zna stanu lokalu – to szacunki, pokazywane jako szacunki. Porównania z rynku wtórnego to mieszanka
# stanów, więc „dobry stan” = 0. Rynek pierwotny: transakcje w stanie deweloperskim.
CONDITIONS = {
    "wtorny": [("remont", "Do generalnego remontu", -12.0), ("odswiezenie", "Do odświeżenia", -5.0),
               ("dobry", "Dobry stan", 0.0), ("po-remoncie", "Po remoncie", 5.0),
               ("wysoki", "Wysoki standard", 10.0)],
    "pierwotny": [("deweloperski", "Stan deweloperski", 0.0), ("pod-klucz", "Wykończone pod klucz", 8.0)],
}
DEFAULT_CONDITION = {"wtorny": "dobry", "pierwotny": "deweloperski"}

VERDICTS = [  # (górny percentyl, klucz, tekst)
    (10, "much-lower", "Wyraźnie poniżej cen podobnych transakcji"),
    (25, "lower", "Poniżej typowych cen"),
    (75, "typical", "W typowym przedziale cen"),
    (90, "higher", "Powyżej typowych cen"),
    (101, "much-higher", "Wyraźnie powyżej cen podobnych transakcji"),
]


# --- korekty z danych ----------------------------------------------------------------------------

def floor_bucket(kond):
    """Numer kondygnacji z RCN (1 = parter) → przedział."""
    if kond is None:
        return None
    return "parter" if kond <= 1 else "1-3" if kond <= 4 else "4-7" if kond <= 8 else "8+"


FLOOR_LABELS = {"parter": "parter", "1-3": "piętra 1–3", "4-7": "piętra 4–7", "8+": "piętro 8 i wyżej"}


def size_bucket(m2):
    return bisect.bisect_right(SIZE_EDGES, m2)


def local_key(nb, ds):
    """Okolica odniesienia: osiedle, a w mieście bez osiedli (Gdańsk) – dzielnica."""
    return ("o", nb) if nb is not None else ("d", ds)


def city_factors(city, until):
    """Korekty za metraż i piętro dla miasta i rynku: cena za m² względem mediany osiedla w tym samym roku.

    Wynik: {rynek: {"size": [(mediana m² przedziału, współczynnik), ...], "floor": {przedział: współczynnik}}}.
    """
    key = f"checker-factors:{city.id}:{until}"
    out = store().get(key)
    if out is not None:
        return out
    since = month_end(add_months(until.replace(day=1), -FACTOR_MONTHS))
    rows = list(Unit.objects.filter(is_clean=True, city=city, doc_date__gt=since, doc_date__lte=until)
                .values_list("ppm", "floor", "area_m2", "market", "neighbourhood_id", "district_id", "doc_date"))
    groups = defaultdict(list)
    rows = [(ppm, kond, m2, mk, local_key(nb, ds), d) for ppm, kond, m2, mk, nb, ds, d in rows]
    for ppm, _, _, market, nb, d in rows:
        groups[(nb, market, d.year)].append(float(ppm))
    ref = {k: st.median(v) for k, v in groups.items() if len(v) >= GROUP_MIN_N}
    out = {}
    for market in MARKETS:
        sizes, floors = defaultdict(list), defaultdict(list)
        for ppm, kond, m2, mk, nb, d in rows:
            r = ref.get((nb, mk, d.year))
            if mk != market or r is None:
                continue
            sizes[size_bucket(float(m2))].append((float(m2), float(ppm) / r))
            if (fb := floor_bucket(kond)) is not None:
                floors[fb].append(float(ppm) / r)
        size_pts = [(st.median(m for m, _ in v), st.median(x for _, x in v))
                    for _, v in sorted(sizes.items()) if len(v) >= FACTOR_MIN_N]
        out[market] = {"size": size_pts or [(50.0, 1.0)],
                       "floor": {b: st.median(v) for b, v in floors.items() if len(v) >= FACTOR_MIN_N}}
    store().set(key, out, 7 * 24 * 3600)  # klucz zawiera datę danych
    return out


def size_factor(points, m2):
    """Współczynnik za metraż: interpolacja liniowa między medianami przedziałów, poza skrajnymi – stały."""
    if m2 <= points[0][0]:
        return points[0][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if m2 <= x1:
            return y0 + (y1 - y0) * (m2 - x0) / (x1 - x0)
    return points[-1][1]


def trend_index(city, market, until):
    """Kwartał → współczynnik przeliczenia ceny na ostatni kwartał danych.

    Indeks o stałym składzie: cena za m² (po korekcie za metraż) względem mediany swojego osiedla w całym oknie,
    potem mediana kwartalna tych ilorazów, wygładzona ±1 kwartał. Sama mediana miasta myli zmianę cen ze zmianą
    tego, gdzie i co sprzedawano (na rynku pierwotnym wyraźnie).
    """
    key = f"checker-trend:{city.id}:{market}:{until}"
    out = store().get(key)
    if out is not None:
        return out
    size_pts = city_factors(city, until)[market]["size"]
    since = month_end(add_months(until.replace(day=1), -FACTOR_MONTHS))
    rows = [(float(ppm) / size_factor(size_pts, float(m2)), local_key(nb, ds), quarter_start(d)) for ppm, m2, nb, ds, d in
            Unit.objects.filter(is_clean=True, city=city, market=market, doc_date__gt=since, doc_date__lte=until)
            .values_list("ppm", "area_m2", "neighbourhood_id", "district_id", "doc_date")]
    by_nb = defaultdict(list)
    for v, nb, _ in rows:
        by_nb[nb].append(v)
    ref = {nb: st.median(v) for nb, v in by_nb.items() if len(v) >= GROUP_MIN_N}
    by_q = defaultdict(list)
    for v, nb, q in rows:
        if nb in ref:
            by_q[q].append(v / ref[nb])
    qs = sorted((q, st.median(v), len(v)) for q, v in by_q.items() if len(v) >= GROUP_MIN_N)
    smooth = {}
    for i, (start, _, _) in enumerate(qs):
        win = qs[max(0, i - 1):i + 2]
        smooth[start] = sum(m * n for _, m, n in win) / sum(n for _, _, n in win)
    out = {}
    if smooth:
        target = smooth[qs[-1][0]]
        out = {q: min(1 + TREND_CAP, max(1 - TREND_CAP, target / v)) for q, v in smooth.items()}
        out["_last"] = qs[-1][0]
    store().set(key, out, 7 * 24 * 3600)  # klucz zawiera datę danych
    return out


def quarter_start(d):
    return d.replace(month=(d.month - 1) // 3 * 3 + 1, day=1)


# --- miejsce -------------------------------------------------------------------------------------

@dataclass
class Place:
    """Poziom porównań: filtr transakcji i opis do zdań."""
    kind: str  # ulica | osiedle | dzielnica | miasto
    label: str
    phrase: str  # „przy ul. Dietla”, „na Zabłociu”
    filter: dict = field(default_factory=dict)


def place_chain(target):
    """Ulica → jej osiedle → dzielnica → miasto; obszar → obszary nadrzędne."""
    chain = []
    if isinstance(target, Street):
        chain.append(Place("ulica", target.label, target.phrase, {"street": target}))
        nb, ds = target.main_neighbourhood, target.main_district
        city = target.city
    else:
        nb = target if target.kind == Area.Kind.NEIGHBOURHOOD else None
        ds = target if target.kind == Area.Kind.DISTRICT else (nb.parent if nb else None)
        city = target if target.kind == Area.Kind.CITY else target.city
    if nb:
        chain.append(Place("osiedle", nb.label, nb.locative, {"neighbourhood": nb}))
    if ds and ds.kind == Area.Kind.DISTRICT:
        chain.append(Place("dzielnica", ds.label, ds.locative, {"district": ds}))
    chain.append(Place("miasto", city.label, city.locative, {}))
    return city, chain


def resolve(path):
    """Ścieżka w stylu stron serwisu (/krakow/ulica/dietla/) → ulica albo obszar; także bez własnej strony."""
    parts = [p for p in (path or "").strip("/").split("/") if p]
    if not parts:
        return None
    city = Area.objects.filter(kind=Area.Kind.CITY, slug=parts[0]).defer("geom").first()
    if city is None:
        return None
    if len(parts) == 1:
        return city
    if len(parts) != 3:
        return None
    kind, slug = parts[1], parts[2]
    if kind == "ulica":
        return (Street.objects.filter(city=city, slug=slug)
                .select_related("city", "main_neighbourhood", "main_district").first())
    if kind in (Area.Kind.DISTRICT, Area.Kind.NEIGHBOURHOOD):
        return (Area.objects.filter(city=city, kind=kind, slug=slug).select_related("parent", "city")
                .defer("geom", "parent__geom", "city__geom").first())
    return None


def place_index(city, until):
    """Podpowiedzi miejsc: dzielnice, osiedla i ulice z transakcjami w oknie porównań (także bez własnej strony)."""
    from pages.data import area_path, street_path  # data importuje dużo – tu leniwie
    key = f"checker-places:{city.id}:{until}"
    out = store().get(key)
    if out is not None:
        return out
    since = month_end(add_months(until.replace(day=1), -WINDOW_MONTHS))
    clean = Unit.objects.filter(is_clean=True, city=city, doc_date__gt=since, doc_date__lte=until)
    n_street = defaultdict(int)
    for sid in clean.values_list("street_id", flat=True):
        n_street[sid] += 1
    out = [{"name": city.label, "type": "miasto", "parent": "", "path": area_path(city), "n": sum(n_street.values())}]
    for a in (Area.objects.filter(city=city, kind__in=[Area.Kind.DISTRICT, Area.Kind.NEIGHBOURHOOD])
              .select_related("parent").defer("geom", "parent__geom")):
        parent = a.parent.label if a.parent and a.parent.kind == Area.Kind.DISTRICT else ""
        out.append({"name": a.label, "type": a.kind, "parent": ", ".join(x for x in (parent, city.label) if x),
                    "path": area_path(a), "n": 0})
    for s in Street.objects.filter(id__in=[k for k in n_street if k]).select_related("city", "main_neighbourhood"):
        nb = s.main_neighbourhood
        out.append({"name": s.label, "type": "ulica", "n": n_street[s.id], "path": street_path(s),
                    "parent": ", ".join(x for x in ((nb.label if nb else ""), city.label) if x)})
    store().set(key, out, 7 * 24 * 3600)
    return out


# --- obliczenie ----------------------------------------------------------------------------------

def quantile(sorted_vals, p):
    """Percentyl z interpolacją (jak numpy „linear”)."""
    k = (len(sorted_vals) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def check(*, target, until, market, price, m2, floor=None, condition=None, extras=0):
    """Wynik porównania albo {"error": ...}. floor: piętro z ogłoszenia (0 = parter)."""
    city, chain = place_chain(target)
    since = month_end(add_months(until.replace(day=1), -WINDOW_MONTHS))
    base = Unit.objects.filter(is_clean=True, city=city, market=market, doc_date__gt=since, doc_date__lte=until,
                               area_m2__gte=m2 / 2, area_m2__lte=m2 * 2)
    used, rows, skipped = None, [], []
    for place in chain:
        rows = list(base.filter(**place.filter).values_list("ppm", "area_m2", "floor", "doc_date"))
        if len(rows) >= MIN_N:
            used = place
            break
        skipped.append(place)
    if used is None:
        return {"error": f"Za mało podobnych transakcji {chain[-1].phrase} – potrzebujemy co najmniej {MIN_N}."}

    fac = city_factors(city, until)[market]
    trend = trend_index(city, market, until)
    my_floor = floor_bucket(floor + 1) if floor is not None else None  # piętro → kondygnacja (parter = 1)
    my_size = size_factor(fac["size"], m2)
    adj, t_fx, s_fx, f_fx = [], [], [], []
    for ppm, a, kond, d in rows:
        t = trend.get(quarter_start(d), 1.0)
        s = my_size / size_factor(fac["size"], float(a))
        f = 1.0
        if my_floor and (cb := floor_bucket(kond)) and my_floor in fac["floor"] and cb in fac["floor"]:
            f = fac["floor"][my_floor] / fac["floor"][cb]
        adj.append(float(ppm) * t * s * f)
        t_fx.append(t), s_fx.append(s), f_fx.append(f)

    cond_key = condition if condition in dict((k, v) for k, _, v in CONDITIONS[market]) else DEFAULT_CONDITION[market]
    cond_label, cond_pct = next((lbl, pct) for k, lbl, pct in CONDITIONS[market] if k == cond_key)
    adj = sorted(v * (1 + cond_pct / 100) for v in adj)
    q = {p: quantile(adj, p / 100) for p in (10, 25, 50, 75, 90)}
    offer_ppm = (price - extras) / m2
    pct_below = 100 * bisect.bisect_left(adj, offer_ppm) / len(adj)
    verdict = next((key, txt) for top, key, txt in VERDICTS if pct_below < top)
    diff = (offer_ppm / q[50] - 1) * 100

    def eff(xs):
        return (st.median(xs) - 1) * 100

    last_q = trend.get("_last")
    modifiers = [
        {"k": "Trend cen", "v": eff(t_fx), "src": "dane",
         "d": f"transakcje przeliczone na ceny z {quarter_label(last_q) if last_q else 'ostatniego kwartału'} "
              f"(zmiana cen {'na tych samych osiedlach' if city.city_areas.filter(kind=Area.Kind.NEIGHBOURHOOD).exists() else 'w tych samych dzielnicach'} {city.locative}, rynek {MARKETS[market]})"},
        {"k": f"Metraż {fmt_int(m2)} m²", "v": eff(s_fx), "src": "dane",
         "d": "mniejsze mieszkania są droższe za m², większe tańsze – korekta względem metrażu porównań"},
    ]
    if my_floor:
        modifiers.append({"k": f"Piętro: {'parter' if floor == 0 else floor}", "v": eff(f_fx), "src": "dane",
                          "d": f"{FLOOR_LABELS[my_floor]} na tle pięter w porównaniach"})
    modifiers.append({"k": f"Stan: {cond_label.lower()}", "v": cond_pct, "src": "szacunek",
                      "d": "rejestr nie zawiera informacji o stanie – to nasze założenie"})

    n = len(adj)
    return {
        "place": used, "skipped": skipped, "city": city, "n": n,
        "n_txt": f"{fmt_int(n)} {plural_form(n, 'transakcja')}",
        "period": f"{fmt_date(since + timedelta(days=1))} – {fmt_date(until)}",
        "since": since, "until": until, "market": market, "market_label": MARKETS[market],
        "m2_lo": round(m2 / 2), "m2_hi": round(m2 * 2),
        "q": q, "offer_ppm": offer_ppm, "pct_below": pct_below, "diff": diff,
        "verdict": verdict[0], "verdict_txt": verdict[1],
        "side": "lo" if diff <= -1 else "hi" if diff >= 1 else "eq",  # znacznik względem mediany (±1% = równo)
        "range_lo": round(q[25] * m2 + extras, -3), "range_hi": round(q[75] * m2 + extras, -3),
        "median_price": round(q[50] * m2 + extras, -3),
        "modifiers": modifiers, "condition": cond_key, "extras": extras,
    }


def warm():
    """Korekty i podpowiedzi miejsc dla wszystkich miast – po imporcie i wdrożeniu, żeby nikt nie czekał."""
    from pages.data import data_until
    for city in Area.objects.filter(kind=Area.Kind.CITY).defer("geom"):
        until = data_until(city)
        if not until:
            continue
        city_factors(city, until)
        for market in MARKETS:
            trend_index(city, market, until)
        place_index(city, until)
