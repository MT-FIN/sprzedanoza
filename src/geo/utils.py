from django.utils.text import slugify

_PL = str.maketrans({"ł": "l", "Ł": "L"})  # NFKD nie rozkłada „ł”, więc slugify by je zgubił


def slug_pl(text: str) -> str:
    """Slug ASCII z polskiej nazwy: 'Łagiewniki-Borek Fałęcki' -> 'lagiewniki-borek-falecki'."""
    return slugify(text.translate(_PL))
