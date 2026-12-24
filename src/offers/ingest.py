"""Porównanie nowego cennika z zapisanym stanem: nowe mieszkania, zmiany cen, zniknięcia."""
from collections import Counter, defaultdict

from django.db import transaction

from .models import Offer, OfferPrice

GONE_AFTER = 2  # tyle kolejnych plików bez mieszkania, zanim uznamy, że zniknęło z cennika
FIELDS = ("city", "street", "number", "unit", "kind", "lat", "lon")


def _match_renamed(old, new):
    """Zmiana formatu pliku zmienia numery lokali. Pary o tej samej, niepowtarzalnej cenie to te same mieszkania."""
    by_price = lambda items: {p: ks[0] for p, ks in items.items() if len(ks) == 1 and None not in p}  # noqa: E731
    a, b = defaultdict(list), defaultdict(list)
    for k, o in old.items():
        a[o.price_m2, o.price_total].append(k)
    for k, u in new.items():
        b[u["price_m2"], u["price_total"]].append(k)
    a, b = by_price(a), by_price(b)
    return {a[p]: b[p] for p in a.keys() & b.keys()}


@transaction.atomic
def apply(source, units, day, complete=True):
    """units z parsing.units; day – dzień udostępnienia pliku. complete=False: części plików nie udało się wczytać."""
    n = Counter()
    offers = {o.key: o for o in source.offers.select_for_update()}
    active = {k: o for k, o in offers.items() if o.gone_on is None}

    absent = {k: o for k, o in active.items() if k not in units}
    fresh = {k: u for k, u in units.items() if k not in offers}
    for old_key, new_key in _match_renamed(absent, fresh).items():
        o = active.pop(old_key)
        del offers[old_key], absent[old_key]
        o.key = new_key
        offers[new_key] = active[new_key] = o
        n["renamed"] += 1

    new, prices, changed = [], [], []
    for key, u in units.items():
        o = offers.get(key)
        if o is None:
            new.append(Offer(source=source, key=key, first_seen=day, last_seen=day, price_m2=u["price_m2"],
                             price_total=u["price_total"], **{f: u[f] for f in FIELDS}))
            continue
        if (o.price_m2, o.price_total) != (u["price_m2"], u["price_total"]):
            n["price_up" if u["price_m2"] > o.price_m2 else "price_down"] += 1
            o.price_m2, o.price_total = u["price_m2"], u["price_total"]
            prices.append(OfferPrice(offer=o, date=day, price_m2=o.price_m2, price_total=o.price_total))
        for f in FIELDS:
            setattr(o, f, u[f])
        if o.gone_on:
            n["returned"] += 1
        o.last_seen, o.missing, o.gone_on = day, 0, None
        changed.append(o)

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

    Offer.objects.bulk_update(changed, ["key", *FIELDS, "price_m2", "price_total", "last_seen", "missing", "gone_on"],
                              batch_size=500)
    Offer.objects.bulk_create(new, batch_size=500)
    prices += [OfferPrice(offer=o, date=day, price_m2=o.price_m2, price_total=o.price_total) for o in new]
    OfferPrice.objects.bulk_create(prices, batch_size=500, update_conflicts=True, unique_fields=["offer", "date"],
                                   update_fields=["price_m2", "price_total"])
    n["new"] = len(new)
    source.n_units = len(units)
    return n
