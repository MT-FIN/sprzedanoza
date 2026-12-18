from django.utils.text import slugify

# NFKD nie rozkłada „ł”, więc slugify by je zgubił; półpauza i pauza („Piecki–Migowo”) to separator, nie znak do usunięcia
_PL = str.maketrans({"ł": "l", "Ł": "L", "–": "-", "—": "-"})


def slug_pl(text: str) -> str:
    """Slug ASCII z polskiej nazwy: 'Łagiewniki-Borek Fałęcki' -> 'lagiewniki-borek-falecki', 'Piecki–Migowo' -> 'piecki-migowo'."""
    return slugify(text.translate(_PL))
