"""Polskie formatowanie liczb i odmiana (HANDOFF rozdz. 6).

- tysiące oddzielone spacją nierozdzielającą, ale liczby czterocyfrowe bez separatora („1057”, „9000”),
- procenty z przecinkiem i znakiem, minus typograficzny U+2212: „+2,4%”, „−13,3%”,
- odmiana: 1 transakcja · 2–4 transakcje · 5+ transakcji (12–14: transakcji).
"""
from datetime import date

from django import template

register = template.Library()

NBSP = " "
MINUS = "−"
STALE_DAYS = 120  # po tylu dniach od „dane do” kropka przy dacie jest szara, a nie zielona
ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV"}

WORDS = {
    "akt": ("akt", "akty", "aktów"),
    "wpis": ("wpis", "wpisy", "wpisów"),
    "transakcja": ("transakcja", "transakcje", "transakcji"),
    "dzielnica": ("dzielnica", "dzielnice", "dzielnic"),
    "osiedle": ("osiedle", "osiedla", "osiedli"),
    "ulica": ("ulica", "ulice", "ulic"),
    "miesiąc": ("miesiąc", "miesiące", "miesięcy"),
    "miasto": ("miasto", "miasta", "miast"),
    "rok": ("rok", "lata", "lat"),
}


def fmt_int(value) -> str:
    if value is None or value == "":
        return "–"
    n = int(round(float(value)))
    sign = MINUS if n < 0 else ""
    s = str(abs(n))
    if len(s) <= 4:
        return sign + s
    groups = []
    while s:
        groups.insert(0, s[-3:])
        s = s[:-3]
    return sign + NBSP.join(groups)


def fmt_pct(value, digits=1) -> str:
    if value is None:
        return "–"
    v = round(float(value), digits)
    if v == 0:
        return "0," + "0" * digits + "%" if digits else "0%"
    txt = f"{abs(v):.{digits}f}".replace(".", ",")
    return ("+" if v > 0 else MINUS) + txt + "%"


def fmt_dec(value, digits=1) -> str:
    """12,5 – liczby z przecinkiem dziesiętnym (tys. zł/m² w kafelkach)."""
    if value is None:
        return "–"
    return f"{float(value):.{digits}f}".replace(".", ",").replace("-", MINUS)


def plural_form(n, word: str) -> str:
    one, few, many = WORDS[word]
    n = abs(int(n))
    if n == 1:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def fmt_date(d: date) -> str:
    return d.strftime("%d.%m.%Y") if d else ""


def quarter_label(d: date) -> str:
    return f"{ROMAN[(d.month - 1) // 3 + 1]} kw. {d.year}"


@register.filter
def pl_int(value):
    return fmt_int(value)


@register.filter
def pl_pct(value):
    return fmt_pct(value)


@register.filter
def pl_dec(value):
    return fmt_dec(value)


@register.filter
def pl_amount(value):
    """Kwota do nagłówka: („749”, „tys. zł”) albo („1,2”, „mln zł”) od miliona. Użycie: amount.0 / amount.1."""
    if value is None:
        return ("–", "zł")
    v = float(value)
    if v >= 999_500:
        return (fmt_dec(v / 1_000_000, 1), "mln zł")
    return (fmt_int(v / 1000), "tys. zł")


@register.filter
def pl_tys(value):
    """Kwota w tysiącach zł, zaokrąglona: 749 („749 tys. zł”)."""
    if value is None:
        return "–"
    return fmt_int(float(value) / 1000)


@register.filter
def plural(n, word):
    """{{ n|plural:"transakcja" }} → „transakcje”."""
    return plural_form(n, word)


@register.filter
def pl_date(d):
    return fmt_date(d)


@register.filter
def is_stale(d):
    """Czy dane kończą się dawniej niż STALE_DAYS dni temu."""
    return bool(d) and (date.today() - d).days > STALE_DAYS


@register.filter
def quarter(d):
    return quarter_label(d)


@register.filter
def pl_amount_txt(value):
    """Kwota w jednym napisie: „749 tys. zł”, „1,2 mln zł”."""
    num, unit = pl_amount(value)
    return f"{num} {unit}"


@register.filter
def pl_pct0(value):
    """Procent ze znakiem, bez miejsc po przecinku: „+5%”, „−12%”."""
    return fmt_pct(value, 0)


@register.filter
def has_layer(layers, key):
    return any(x["key"] == key for x in layers or [])


@register.filter
def cut_slash(path):
    """„/krakow/dzielnica/debniki/” → klucz porównywarki „krakow/dzielnica/debniki”."""
    return str(path).strip("/")


@register.filter
def pl_share_txt(value):
    """„12%” – wielkość różnicy bez znaku (wartość już w procentach)."""
    return fmt_pct(abs(value), 0).lstrip("+")


@register.filter
def pl_share(value):
    """Udział 0–1 jako procent bez miejsc po przecinku: 0.77 → „77%”."""
    return f"{round(float(value) * 100)}%"
