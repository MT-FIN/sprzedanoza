"""Porównanie nowego cennika z zapisanym stanem: nowe mieszkania, zmiany cen, zniknięcia."""
from collections import Counter, defaultdict

from django.db import transaction

from .models import Offer, OfferPrice
from .parsing import base

GONE_AFTER = 2  # tyle kolejnych plików bez mieszkania, zanim uznamy, że zniknęło z cennika
FIELDS = ("street", "number", "unit", "kind", "lat", "lon")


def _pairs(old, new, old_key, new_key):
    a, b = defaultdict(list), defaultdict(list)
    for k, o in old.items():
        a[old_key(k, o)].append(k)
    for k, u in new.items():
        b[new_key(k, u)].append(k)
    return {a[x][0]: b[x][0] for x in a.keys() & b.keys() if x is not None and len(a[x]) == len(b[x]) == 1}


def _match_renamed(old, new):
    """Zmiana formatu pliku zmienia adresy i numery lokali. To samo mieszkanie poznajemy po numerze (gdy zmienił się
    adres), a potem po niepowtarzalnej parze cen (gdy zmienił się numer)."""
    old, new = dict(old), dict(new)
    out = {}
    for ok, nk in ((lambda k, o: k.rsplit("|", 1)[-1], lambda k, u: k.rsplit("|", 1)[-1]),
                   (lambda k, o: base(k), lambda k, u: base(k)),
                   (lambda k, o: (o.price_m2, o.price_total) if o.price_total else None,
                    lambda k, u: (u["price_m2"], u["price_total"]) if u["price_total"] else None)):
        found = _pairs(old, new, ok, nk)
        out |= found
        for a, b in found.items():
            del old[a], new[b]
    return out


@transaction.atomic
def apply(source, units, day, complete=True):
    """units z parsing.units; day – dzień udostępnienia pliku. complete=False: części plików nie udało się wczytać."""
    n = Counter()
    offers = {o.key: o for o in source.offers.select_for_update()}
    active = {k: o for k, o in offers.items() if o.gone_on is None}

    renamed = set()
    absent = {k: o for k, o in active.items() if k not in units}
    fresh = {k: u for k, u in units.items() if k not in offers}
    for old_key, new_key in _match_renamed(absent, fresh).items():
        o = active.pop(old_key)
        del offers[old_key], absent[old_key]
        o.key = new_key
        offers[new_key] = active[new_key] = o
        renamed.add(new_key)
        n["renamed"] += 1

    new, prices, changed, same = [], [], [], []
    for key, u in units.items():
        o = offers.get(key)
        if o is None:
            new.append(Offer(source=source, key=key, first_seen=day, last_seen=day, price_m2=u["price_m2"],
                             price_total=u["price_total"], city_id=u["city"].pk, **{f: u[f] for f in FIELDS}))
            continue
        if u["price_total"] is None and u["price_m2"] == o.price_m2:  # chwilowy brak ceny całkowitej to nie zmiana
            u["price_total"] = o.price_total
        dirty = key in renamed or o.missing or o.gone_on or o.city_id != u["city"].pk or any(getattr(o, f) != u[f] for f in FIELDS)
        if (o.price_m2, o.price_total) != (u["price_m2"], u["price_total"]):
            n["price_up" if u["price_m2"] > o.price_m2 else "price_down"] += 1
            dirty = True
            o.price_m2, o.price_total = u["price_m2"], u["price_total"]
            prices.append(OfferPrice(offer=o, date=day, price_m2=o.price_m2, price_total=o.price_total))
        if not dirty:
            same.append(o.pk)
            continue
        for f in FIELDS:
            setattr(o, f, u[f])
        o.city_id = u["city"].pk
        if o.gone_on:
            n["returned"] += 1
        o.last_seen, o.missing, o.gone_on, o.renumbered = day, 0, None, False
        changed.append(o)

    # Zmiana numeracji całego cennika, której nie dało się dopasować (np. wiele mieszkań w tej samej cenie).
    if len(absent) >= 5 and len(absent) > len(units) / 4 and len(new) >= len(absent) * 0.7:
        for o in absent.values():
            o.gone_on, o.renumbered = day, True
            changed.append(o)
        n["renumbered"] = len(absent)
        absent = {}

    # Nagły brak większości mieszkań to zwykle niepełny plik – dopiero trzeci taki plik z rzędu uznajemy za prawdę.
    suspicious = len(active) >= 10 and len(absent) > len(active) / 2
    source.suspect_days = source.suspect_days + 1 if suspicious else 0
    if complete and (not suspicious or source.suspect_days >= 3):
        for o in absent.values():
            o.missing += 1
            if o.missing >= GONE_AFTER:
                o.gone_on = day
                n["gone"] += 1
            changed.append(o)
    elif absent:
        n["suspicious"] = 1

    Offer.objects.filter(pk__in=same).update(last_seen=day)  # większość – jedno zapytanie zamiast setek wierszy CASE
    Offer.objects.bulk_update(changed, ["key", "city", *FIELDS, "price_m2", "price_total", "last_seen", "missing", "gone_on",
                                         "renumbered"],
                              batch_size=500)
    Offer.objects.bulk_create(new, batch_size=500)
    prices += [OfferPrice(offer=o, date=day, price_m2=o.price_m2, price_total=o.price_total) for o in new]
    OfferPrice.objects.bulk_create(prices, batch_size=500, update_conflicts=True, unique_fields=["offer", "date"],
                                   update_fields=["price_m2", "price_total"])
    n["new"] = len(new)
    source.n_units = len(units)
    source.file_date = day
    return n
