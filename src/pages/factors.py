"""Blok „Co wpływa na cenę”: skład transakcji (Composition) zestawiony z obszarem odniesienia.

Zasady:
- wyłącznie agregaty (udziały, mediany), nigdy pojedyncze lokale ani adresy;
- każde zdanie musi wynikać z liczb, które pokazujemy obok (tabela „tu / odniesienie”);
- kierunek wpływu („podnosi” / „obniża”) bierzemy z danych, a nie z założeń:
  porównujemy mediany segmentów w mieście i rynków w obszarze.
"""
from pages.templatetags.pl import fmt_int, fmt_pct
from stats.models import Composition, PriceStat

# progi – poniżej nie komentujemy różnicy (szum)
MARKET_GAP = 0.15  # różnica udziału rynku pierwotnego (pkt proc. / 100)
MARKET_PRICE_GAP = 8.0  # % różnicy median pierwotny–wtórny, od której skład rynku ma znaczenie
SMALL_GAP, SMALL_MIN = 0.08, 0.12
LARGE_GAP, LARGE_MIN = 0.15, 0.30
SEGMENT_PRICE_GAP = 5.0  # % różnicy mediany segmentu od mediany miasta
TOP_ADDRESS = 0.30  # udział transakcji pod jednym adresem
YOY_MIN = 8.0  # % – od tej zmiany r/r rozkładamy ją na rynki
YOY_MIX_GAP = 4.0  # pkt proc. różnicy między zmianą faktyczną a „przy stałym składzie”
SHARE_CHANGE_MIN = 0.05
MARKET_KNOWN_MIN = 0.8  # udział transakcji ze znanym rynkiem, od którego wnioskujemy o składzie rynku (Poznań: ok. 50%)  # zmiana udziału rynku pierwotnego r/r, od której ją podajemy
TERRACE_SHARE, TERRACE_M2 = 0.45, 63  # od tego udziału dużych lokali i metrażu wspominamy o szeregowcach
M2_GAP = 0.30  # względna różnica typowego metrażu wobec obszaru odniesienia


def pct(x):
    return f"{round(x * 100)}%"


def share_of(x, what, all_text, none_text=None):
    """„Rynek pierwotny to 74% transakcji”; dla 100% i 0% osobne zdanie zamiast „100%” / „0%”."""
    if round(x * 100) >= 100:
        return all_text
    if round(x * 100) <= 0 and none_text:
        return none_text
    return f"{what[:1].upper() + what[1:]} to {pct(x)} transakcji"


def _shares(c):
    known = c.n_primary + c.n_secondary
    # udział rynku pierwotnego liczymy wśród transakcji ze znanym rynkiem (w Poznaniu połowa rekordów RCN go nie ma)
    return {"primary": c.n_primary / known if known else 0.0, "mkt": known / c.n, "small": c.n_small / c.n, "large": c.n_large / c.n,
            "top": c.n_top_address / c.n, "m2": float(c.median_area_m2)}


def composition(period, end, area=None, street=None):
    if end is None:
        return None
    qs = Composition.objects.filter(period=period, period_end=end)
    return (qs.filter(area=area) if area is not None else qs.filter(street=street)).first()


def city_segments(city, until):
    """Mediany segmentów miasta (R12) względem mediany całego miasta."""
    rows = {ps.segment: ps for ps in PriceStat.objects.filter(area=city, period="R12", period_end=until,
                                                              market="all")}
    base = rows.get("all")
    out = {}
    for seg in ("m2_lt30", "rooms_4plus"):
        if base and seg in rows:
            med = float(rows[seg].median_ppm)
            out[seg] = {"median": med, "diff": (med / float(base.median_ppm) - 1) * 100, "n": rows[seg].n}
    return out


def market_effect(markets):
    """Różnica median pierwotny vs wtórny w %, jeśli oba rynki mają statystykę."""
    p, w = markets.get("pierwotny"), markets.get("wtorny")
    if p and w and w.median:
        return (p.median / w.median - 1) * 100
    return None


def build(*, here, ref, ref_label, ref_loc, city_loc, segments, markets_here, markets_ref,
          prev=None, markets_prev=None, yoy=None, window=12, level=None):
    """level: różnica mediany wobec obszaru odniesienia w %. here/ref/prev: Composition (ref i prev mogą być None). markets_*: {"pierwotny": Stat, "wtorny": Stat}.
    Zwraca kontekst szablonu inc/factors.html albo None."""
    if here is None or here.n < 20:
        return None
    city_label = city_loc[:1].upper() + city_loc[1:]  # „W Krakowie”
    h = _shares(here)
    r = _shares(ref) if ref else None
    notes = []

    # 1. rynek pierwotny / wtórny (różnicę cen bierzemy z obszaru, a gdy brak – z obszaru odniesienia)
    gap, where = market_effect(markets_here), "tu"
    if gap is None and r:
        gap, where = market_effect(markets_ref or {}), ref_loc
    mkt_ok = h["mkt"] >= MARKET_KNOWN_MIN and (r is None or r["mkt"] >= MARKET_KNOWN_MIN)
    if r and mkt_ok and gap is not None and abs(h["primary"] - r["primary"]) >= MARKET_GAP and abs(gap) >= MARKET_PRICE_GAP:
        more = h["primary"] > r["primary"]
        raises = (gap > 0) == more
        place = ("Mieszkania od dewelopera są tu" if where == "tu"
                 else f"{where[:1].upper() + where[1:]} mieszkania od dewelopera są")
        if round(h["primary"] * 100) <= 0:
            first = f"Wszystkie transakcje dotyczą rynku wtórnego, a {ref_loc} rynek pierwotny to {pct(r['primary'])}. "
        else:
            first = (f"{share_of(h['primary'], 'rynek pierwotny', 'Wszystkie transakcje dotyczą rynku pierwotnego')}, "
                     f"wobec {pct(r['primary'])} {ref_loc}. ")
        notes.append({"key": "primary", "text": first +
            f"{place} o {fmt_int(abs(gap))}% {'droższe' if gap > 0 else 'tańsze'} od używanych, " + (
                # mediana odchyla się w drugą stronę, niż wynikałoby z udziału rynku pierwotnego
                f"a mimo to mediana jest tu {'wyższa' if level > 0 else 'niższa'} niż {ref_loc} – sam udział rynku "
                f"pierwotnego tego nie tłumaczy." if level and abs(level) >= 1 and (level > 0) != raises else
                f"więc {'większy' if more else 'mniejszy'} udział rynku pierwotnego "
                f"{'podnosi' if raises else 'obniża'} medianę.")})

    # 2. małe mieszkania
    seg = segments.get("m2_lt30")
    if seg and abs(seg["diff"]) >= SEGMENT_PRICE_GAP and h["small"] >= SMALL_MIN and (
            r is None or h["small"] - r["small"] >= SMALL_GAP):
        cmp = f" (wobec {pct(r['small'])} {ref_loc})" if r else ""
        notes.append({"key": "small", "text":
            f"{share_of(h['small'], f'mieszkania poniżej {Composition.SMALL_M2} m²', f'Wszystkie transakcje dotyczą mieszkań poniżej {Composition.SMALL_M2} m²')}{cmp}. "
            f"{city_label} takie lokale kosztowały w medianie {fmt_int(seg['median'])} zł/m², "
            f"o {fmt_int(abs(seg['diff']))}% {'więcej' if seg['diff'] > 0 else 'mniej'} niż przeciętne mieszkanie, "
            f"więc ich duży udział {'podnosi' if seg['diff'] > 0 else 'obniża'} medianę."})

    # 3. duże mieszkania (4+ izby, w tym lokale w segmentach i bliźniakach)
    seg = segments.get("rooms_4plus")
    if seg and abs(seg["diff"]) >= SEGMENT_PRICE_GAP and h["large"] >= LARGE_MIN and (
            r is None or h["large"] - r["large"] >= LARGE_GAP):
        cmp = f" (wobec {pct(r['large'])} {ref_loc})" if r else ""
        notes.append({"key": "large", "text":
            f"{share_of(h['large'], f'lokale z co najmniej {Composition.LARGE_ROOMS} izbami', f'Wszystkie transakcje dotyczą lokali z co najmniej {Composition.LARGE_ROOMS} izbami')}{cmp}; "
            f"typowy metraż wynosi {fmt_int(h['m2'])} m². "
            # w centrum duże lokale to raczej kamienice – szeregowce tylko przy dużym udziale i metrażu
            + ("Często są to mieszkania w zabudowie szeregowej i bliźniaczej. "
               if h["large"] >= TERRACE_SHARE and h["m2"] >= TERRACE_M2 else "")
            + f"{city_label} duże lokale kosztowały w medianie {fmt_int(seg['median'])} zł/m², "
            f"o {fmt_int(abs(seg['diff']))}% {'mniej' if seg['diff'] < 0 else 'więcej'} niż przeciętnie."})

    # 3a. typowy metraż wyraźnie inny niż w okolicy, a żadna z notatek o wielkości lokali go nie tłumaczy
    if r and r["m2"] and abs(h["m2"] / r["m2"] - 1) >= M2_GAP and not {"small", "large"} & {n["key"] for n in notes}:
        bigger = h["m2"] > r["m2"]
        seg = segments.get("rooms_4plus" if bigger else "m2_lt30")
        text = (f"Typowy metraż wynosi {fmt_int(h['m2'])} m², wobec {fmt_int(r['m2'])} m² {ref_loc} – mieszkania "
                f"są tu wyraźnie {'większe' if bigger else 'mniejsze'}.")
        if seg and abs(seg["diff"]) >= SEGMENT_PRICE_GAP:
            what = (f"lokale z co najmniej {Composition.LARGE_ROOMS} izbami" if bigger
                    else f"lokale poniżej {Composition.SMALL_M2} m²")
            text += (f" {city_label} {what} kosztowały w medianie {fmt_int(seg['median'])} zł/m² "
                     f"({fmt_pct(seg['diff'], 0)} wobec przeciętnej), więc sama wielkość mieszkań "
                     f"{'podnosi' if seg['diff'] > 0 else 'obniża'} medianę.")
        notes.append({"key": "m2", "text": text})

    # 4. jedna inwestycja kształtuje medianę
    if h["top"] >= TOP_ADDRESS:
        notes.append({"key": "top", "text":
            f"{pct(h['top'])} transakcji dotyczyło lokali pod jednym adresem – "
            # bez sprzedaży od dewelopera to nie jest nowa inwestycja
            f"{'zwykle to jeden większy budynek' if h['mkt'] >= MARKET_KNOWN_MIN and round(h['primary'] * 100) <= 0 else 'najczęściej to jedna nowa inwestycja albo jeden duży budynek'}. Jego ceny mocno wpływają na medianę, więc wynik opisuje "
            f"{'przede wszystkim' if h['top'] >= .6 else 'w dużej mierze'} ten budynek."})

    # 5. zmiana rok do roku: skład czy ceny?
    yoy_note = None
    mp, mprev = markets_here or {}, markets_prev or {}
    if prev is not None and yoy is not None and abs(yoy) >= YOY_MIN:
        p_prev = _shares(prev)
        parts = []
        changes = {}
        for key, label in (("wtorny", "wtórnym"), ("pierwotny", "pierwotnym")):
            if mp.get(key) and mprev.get(key):
                changes[key] = (mp[key].median / mprev[key].median - 1) * 100
                parts.append(f"na rynku {label} {fmt_pct(changes[key], 0)}")
        text = f"Mediana zmieniła się o {fmt_pct(yoy, 0)} rok do roku."
        mkt_prev_ok = mkt_ok and p_prev["mkt"] >= MARKET_KNOWN_MIN
        if mkt_prev_ok and abs(h["primary"] - p_prev["primary"]) >= SHARE_CHANGE_MIN:
            text += f" Udział rynku pierwotnego: {pct(p_prev['primary'])} → {pct(h['primary'])}."
        if parts:
            text += " Ceny " + " i ".join(parts) + "."
        if mkt_prev_ok and list(changes) == ["wtorny"] and abs(yoy - changes["wtorny"]) >= 10 \
                and abs(h["primary"] - p_prev["primary"]) >= MARKET_GAP:
            part = "większą część" if abs(changes["wtorny"]) < abs(yoy) / 2 else "część"
            text += f" {part[:1].upper() + part[1:]} zmiany mediany wyjaśnia więc inny skład transakcji."
        if mkt_ok and len(changes) == 2:
            fixed = h["primary"] * changes["pierwotny"] + (1 - h["primary"]) * changes["wtorny"]
            if abs(fixed - yoy) >= YOY_MIX_GAP:
                text += (f" Przy niezmienionym składzie transakcji zmiana wyniosłaby ok. {fmt_pct(fixed, 0)} – "
                         f"resztę wyjaśnia inny udział nowych i używanych mieszkań.")
        if p_prev["top"] >= TOP_ADDRESS and p_prev["top"] - h["top"] >= .15:
            text += (f" Rok wcześniej {pct(p_prev['top'])} transakcji dotyczyło lokali pod jednym adresem "
                     f"(jednej inwestycji).")
        yoy_note = {"key": "yoy", "text": text}

    if yoy_note:
        notes.insert(0, yoy_note)
    # strona miasta: bez obszaru odniesienia – ogólna zależność ceny od wielkości mieszkania i rynku
    if r is None:
        sm, lg = segments.get("m2_lt30"), segments.get("rooms_4plus")
        if sm and lg:
            notes.append({"key": "size", "text":
                f"Cena za metr zależy od wielkości mieszkania. Lokale poniżej {Composition.SMALL_M2} m² kosztowały "
                f"w medianie {fmt_int(sm['median'])} zł/m² ({fmt_pct(sm['diff'], 0)} wobec całego miasta), a lokale "
                f"z co najmniej {Composition.LARGE_ROOMS} izbami {fmt_int(lg['median'])} zł/m² "
                f"({fmt_pct(lg['diff'], 0)}). Porównując okolice, warto więc patrzeć też na typowy metraż."})
        gap = market_effect(markets_here)
        if gap is not None:
            share = (f"Rynek pierwotny to {pct(h['primary'])} transakcji. " if mkt_ok else
                     f"Rejestr podaje rodzaj rynku dla {pct(h['mkt'])} transakcji; wśród nich rynek pierwotny to "
                     f"{pct(h['primary'])}. ")
            notes.append({"key": "market", "text":
                share + "Mieszkania od dewelopera kosztowały w medianie "
                + (f"o {fmt_int(abs(gap))}% {'więcej' if gap > 0 else 'mniej'} niż używane."
                   if abs(gap) >= 3 else "prawie tyle samo co używane.")})
    plain = None
    if r and not [n for n in notes if n["key"] != "yoy"]:
        plain = (f"Skład transakcji – udział rynku pierwotnego, metraż i wielkość mieszkań – jest zbliżony "
                 f"do średniej {ref_loc}. Różnica w cenie wynika więc głównie z położenia i cech budynków, "
                 f"których rejestr nie opisuje, np. wieku i standardu.")

    flagged = {n["key"] for n in notes}
    rows = [
        {"label": "Rynek pierwotny" if mkt_ok else "Rynek pierwotny¹", "here": pct(h["primary"]),
         "ref": pct(r["primary"]) if r else None,
         "on": "primary" in flagged},
        {"label": "Typowy metraż", "here": f"{fmt_int(h['m2'])} m²", "ref": f"{fmt_int(r['m2'])} m²" if r else None,
         "on": "m2" in flagged},
        {"label": f"Mieszkania poniżej {Composition.SMALL_M2}\u00a0m²", "here": pct(h["small"]),
         "ref": pct(r["small"]) if r else None, "on": "small" in flagged},
        {"label": f"{Composition.LARGE_ROOMS} i więcej izb", "here": pct(h["large"]),
         "ref": pct(r["large"]) if r else None, "on": "large" in flagged},
    ]
    return {"rows": rows, "notes": notes[:4], "plain": plain, "ref_label": ref_label, "n": here.n,
            "window": window, "mkt_known": None if mkt_ok else h["mkt"]}
