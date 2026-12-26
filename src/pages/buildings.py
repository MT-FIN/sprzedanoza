"""Ceny według budynków na stronie ulicy – PODGLĄD (settings.BUILDINGS_ENABLED, domyślnie tylko lokalnie).

Numer budynku bierzemy z rejestru (NR_PORZ), nie z najbliższego adresu PRG: punkt transakcji bywa bliżej sąsiada
(Wrocław: zgodność ok. 50%). Pokazujemy go tylko wtedy, gdy ta ulica ma taki numer w PRG. Rejestr Poznania nie podaje
adresów, więc tam tabeli nie ma. Tylko agregaty od MIN_N_STAT transakcji; bez numerów lokali i pojedynczych cen.
"""
import re
from collections import defaultdict
from statistics import median

from geo.models import AddressPoint
from rcn.models import Unit
from stats.models import MIN_N_STAT, PriceStat

_FIELD = {k: re.compile(rf"(?:^|;){k}:([^;]*)") for k in ("UL", "NR_PORZ")}


def norm(number):
    return re.sub(r"\s", "", number or "").upper()


def _field(raw, key):
    m = _FIELD[key].search(raw or "")
    return m.group(1).strip() if m else ""


def _last_word(name):
    return (name.lower().split() or [""])[-1]


def _order(number):
    m = re.match(r"\d+", number)
    return (int(m.group()) if m else 10 ** 6, number)


def street_buildings(street, until):
    """Wiersze tabeli (od najniższego numeru) albo None. Okno to samo co w statystyce ulicy (R24)."""
    ps = PriceStat.objects.filter(street=street, period="R24", period_end=until, market="all", segment="all").first()
    if ps is None:
        return None
    groups = defaultdict(list)
    for raw, ppm, m2, market in Unit.objects.filter(
            street=street, is_clean=True, doc_date__range=(ps.period_start, ps.period_end)
    ).exclude(address_raw="").values_list("address_raw", "ppm", "area_m2", "market"):
        number = norm(_field(raw, "NR_PORZ"))
        # lokal z budynku narożnego mógł trafić na tę ulicę po odległości, choć adres ma przy innej
        if number and _last_word(_field(raw, "UL")) == _last_word(street.name):
            groups[number].append((float(ppm), float(m2), market))
    groups = {k: v for k, v in groups.items() if len(v) >= MIN_N_STAT}
    if not groups:
        return None
    official = {norm(x) for x in AddressPoint.objects.filter(street=street).values_list("number", flat=True)}
    rows = []
    for number in sorted(groups.keys() & official, key=_order):
        g = groups[number]
        med = median(x[0] for x in g)
        rows.append({"number": number, "median": med, "n": len(g), "m2": round(median(x[1] for x in g)),
                     "diff": (med / float(ps.median_ppm) - 1) * 100,
                     "primary": sum(x[2] == "pierwotny" for x in g) * 2 > len(g)})
    if not rows:
        return None
    return {"rows": rows, "n": sum(r["n"] for r in rows), "total": ps.n, "min_n": MIN_N_STAT,
            "all_primary": all(r["primary"] for r in rows)}
