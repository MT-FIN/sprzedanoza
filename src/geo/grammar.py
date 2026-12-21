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
        if end == "ia" and low.endswith(("nia", "cia", "lia")):  # Wyzwolenia, Zjednoczenia (dopełniacz), Mangalia (nazwa własna)
            return None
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
    if len(words) == 1 and prefix in ("ul.", "al."):  # ulica i aleja – rodzaj żeński: al. Grunwaldzka → Grunwaldzkiej
        gen = adjective_genitive(name)
        if gen:
            return f"przy {short} {gen}"
    return f"przy {short} {name}"



STREET_TYPE_WORDS = ("ulica ", "Ulica ", "aleja ", "Aleja ", "aleje ", "Aleje ", "plac ", "Plac ",
                     "ul. ", "al. ", "pl. ")  # PRG Wrocławia: „ul. Trzmielowicka”, „al. gen. Józefa Hallera”


def strip_street_type(name: str) -> str:
    """„ulica Prosta” → „Prosta”, „Aleja Pokoju” → „Pokoju” (PRG w części miast podaje typ w nazwie; typ i tak
    pokazujemy skrótem „ul.”/„al.”/„pl.”). Osiedla, ronda, rynki – bez zmian (to część nazwy własnej)."""
    for w in STREET_TYPE_WORDS:
        if name.startswith(w) and len(name) > len(w):
            return name[len(w):]
    return name


# Dopełniacz nazw miast do tytułów („Najdroższe dzielnice Krakowa”). Bez wpisu – tytuł bez odmiany.
CITY_GENITIVE = {
    "Kraków": "Krakowa", "Warszawa": "Warszawy", "Wrocław": "Wrocławia", "Poznań": "Poznania",
    "Gdańsk": "Gdańska", "Łódź": "Łodzi", "Szczecin": "Szczecina", "Lublin": "Lublina", "Katowice": "Katowic",
    "Bydgoszcz": "Bydgoszczy", "Białystok": "Białegostoku", "Gdynia": "Gdyni", "Sopot": "Sopotu",
    "Rzeszów": "Rzeszowa", "Toruń": "Torunia", "Kielce": "Kielc", "Olsztyn": "Olsztyna", "Opole": "Opola",
}


def city_genitive(name: str) -> str | None:
    return CITY_GENITIVE.get(name)
