"""Odmiana nazw do tytułów stron („Ceny mieszkań przy ul. Myśliwskiej”).

Zasada: odmieniamy tylko wtedy, gdy reguła jest pewna. Inaczej zostawiamy mianownik po skrócie
(„przy ul. Rydlówka”, „przy ul. Aleksandra Fredry”), co jest poprawną polszczyzną.
Wyjątki poprawia się ręcznie w panelu (Street.title_phrase, Area.name_locative).
"""

# Przymiotnikowe końcówki nazw jednowyrazowych w rodzaju żeńskim (ulica Myśliwska → Myśliwskiej).
# Celowo bez „-ka” ogólnie (Rydlówka, Lasówka to rzeczowniki) i bez „-na” ogólnie (Wiosna).
_ADJ_ENDINGS = (
    ("ska", "skiej"), ("cka", "ckiej"), ("dzka", "dzkiej"),
    ("owa", "owej"), ("ewa", "ewej"),
    ("ysta", "ystej"), ("ista", "istej"),
    ("nna", "nnej"), ("czna", "cznej"), ("lna", "lnej"), ("rna", "rnej"), ("wna", "wnej"),
    ("ia", "iej"),  # Pawia → Pawiej
)

_PREFIX_WORD = {"ul.": "ul.", "al.": "al.", "pl.": "pl."}


def adjective_genitive(word: str) -> str | None:
    low = word.lower()
    for end, repl in _ADJ_ENDINGS:
        if low.endswith(end) and len(word) > len(end) + 2:
            return word[: -len(end)] + repl
    return None


def street_phrase(prefix: str, name: str) -> str:
    """Fraza z przyimkiem: „przy ul. Myśliwskiej”, „na Osiedlu Piastów”, „przy al. Pokoju”."""
    if prefix == "os." or name.startswith("Osiedle "):
        rest = name.removeprefix("Osiedle ").strip()
        return f"na osiedlu {rest}"
    short = _PREFIX_WORD.get(prefix)
    if short is None:  # rynek, rondo itp. – nazwa własna w mianowniku
        return f"– {name}"
    words = name.split()
    if len(words) == 1 and prefix == "ul.":
        gen = adjective_genitive(name)
        if gen:
            return f"przy {short} {gen}"
    return f"przy {short} {name}"

