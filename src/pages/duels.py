"""Pojedynek 1 na 1 w quizie „Zgadnij cenę”: dwie osoby zgadują te same okolice, każda w swoim czasie.

Pierwszy gracz kończy zwykłą grę i tworzy pojedynek, drugi otwiera link. Nazwy okolic i mediany zapisujemy przy
tworzeniu, więc oboje są oceniani tak samo także po cotygodniowej aktualizacji cen. Bez kont: kto jest kim, pamięta
przeglądarka (localStorage). Ceny są publiczne, więc oszukać można – to zabawa bez nagród.
"""
import math
import re
import secrets
import unicodedata
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from pages import quiz
from pages.models import Duel

KEEP_DAYS = 30
DAILY_LIMIT = 3000  # wszystkich nowych pojedynków na dobę – zabezpieczenie bazy przed zalaniem
NAME_MAX = 16
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # bez znaków, które łatwo pomylić
CODE = re.compile(rf"^[{ALPHABET}]{{8}}$")
BAD_STEMS = ("kurw", "chuj", "pierdol", "pierdal", "jeban", "jebac", "zajeb", "wyjeb", "pizd", "kutas", "dziwk", "cwel", "pedal",
             "gowno", "gowni", "spierd", "skurw", "ruchan", "fuck", "nigger", "nigga", "bitch", "cunt", "whore", "hitler",
             "holocau", "porno", "zydek", "ciapat")
BAD_WORDS = {"huj", "cipa", "cipka", "dupa", "suka", "szmata", "jeb", "shit", "nazi", "sex", "seks", "penis", "pedo", "debil"}
LEET = str.maketrans("013457", "oieast")


class DuelError(ValueError):
    """Komunikat dla gracza."""


def clean_name(raw):
    name = re.sub(r"\s+", " ", unicodedata.normalize("NFC", raw if isinstance(raw, str) else "")).strip()
    if not 2 <= len(name) <= NAME_MAX:
        raise DuelError(f"Pseudonim musi mieć od 2 do {NAME_MAX} znaków.")
    if not all(ch.isalnum() or ch in " -" for ch in name) or not any(ch.isalpha() for ch in name):
        raise DuelError("W pseudonimie mogą być tylko litery, cyfry, spacja i myślnik.")
    plain = "".join(c for c in unicodedata.normalize("NFKD", name.lower().replace("ł", "l")) if not unicodedata.combining(c))
    for version in (plain, plain.translate(LEET)):
        words = re.split(r"[ -]+", version)
        joined = re.sub(r"(.)\1+", r"\1", "".join(words))
        if any(s in joined or s in "".join(words) for s in BAD_STEMS) or BAD_WORDS & {*words, "".join(words)}:
            raise DuelError("Wybierz inny pseudonim.")
    return name


def clean_guesses(raw):
    if not isinstance(raw, list) or len(raw) != quiz.ROUNDS or not all(
            type(g) is int and 1000 <= g <= 100000 for g in raw):
        raise DuelError("Nie udało się odczytać odpowiedzi.")
    return raw


def points(guess, actual):
    """To samo co points() w quiz.js."""
    return max(0, math.floor(100 * (1 - abs(guess / actual - 1) * 100 / 25) + .5))


def pick_rounds(mode, ids, cities, preview):
    """Okolice podane przez przeglądarkę sprawdzamy w tej samej puli, z której losuje quiz."""
    sets = [quiz.city_data(c, preview) for c in cities if mode in (quiz.MIX, c.slug)]
    found = {p["id"]: (s, p) for s in sets if s for p in s["places"]}
    if not isinstance(ids, list) or len(ids) != quiz.ROUNDS or not all(type(i) is int for i in ids) \
            or len(set(ids)) != quiz.ROUNDS or not all(i in found for i in ids):
        raise DuelError("Te okolice nie są już dostępne. Zagraj jeszcze raz.")
    if mode == quiz.MIX and len({found[i][0]["slug"] for i in ids}) != quiz.ROUNDS:
        raise DuelError("Te okolice nie są już dostępne. Zagraj jeszcze raz.")
    out = []
    for i in ids:
        s, p = found[i]
        d = p["d"] or next(x["d"] for x in s["shapes"] if x["id"] == i)
        out.append({**{k: p[k] for k in ("id", "name", "type", "loc", "median", "n", "url", "bg")}, "d": d,
                    "own": bool(p["d"]), "city": s["slug"], "city_name": s["name"]})
    return out


def create(body, cities, preview):
    mode = body.get("miasto")
    if mode != quiz.MIX and mode not in {c.slug for c in cities}:
        raise DuelError("Nie ma takiego miasta.")
    name, guesses = clean_name(body.get("imie")), clean_guesses(body.get("odpowiedzi"))
    rounds = pick_rounds(mode, body.get("gra"), cities, preview)
    purge()
    if Duel.objects.filter(created_at__gte=timezone.now() - timedelta(days=1)).count() >= DAILY_LIMIT:
        raise DuelError("Dziś powstało już bardzo dużo pojedynków. Spróbuj jutro.")
    with transaction.atomic():
        parent = None
        if body.get("strona") in ("a", "b"):  # rewanż: tylko jeden na pojedynek
            parent = find(body.get("rewanz"), lock=True)
            if parent and (parent.b_guesses is None or Duel.objects.filter(parent=parent).exists()):
                parent = None
        return Duel.objects.create(
            code="".join(secrets.choice(ALPHABET) for _ in range(8)), mode=mode, rounds=rounds, a_name=name,
            a_guesses=guesses, parent=parent, a_was=body["strona"] if parent else "")


def find(code, lock=False):
    if not isinstance(code, str) or not CODE.match(code):
        return None
    qs = Duel.objects.select_for_update() if lock else Duel.objects
    return qs.filter(code=code, created_at__gte=timezone.now() - timedelta(days=KEEP_DAYS)).first()


def finish(duel, body):
    """Zapisuje drugiego gracza. False – ktoś był szybszy."""
    name, guesses = clean_name(body.get("imie")), clean_guesses(body.get("odpowiedzi"))
    if name.lower() == duel.a_name.lower():
        name = name[:NAME_MAX - 2].rstrip() + " 2"  # dwa takie same pseudonimy byłyby nie do odróżnienia
    return bool(Duel.objects.filter(pk=duel.pk, b_guesses__isnull=True).update(
        b_name=name, b_guesses=guesses, finished_at=timezone.now()))


def purge():
    return Duel.objects.filter(created_at__lt=timezone.now() - timedelta(days=KEEP_DAYS)).delete()[0]


def square(pts):
    return "🟩" if pts >= 75 else "🟨" if pts >= 50 else "🟧" if pts > 0 else "⬜"


def side(duel, key):
    guesses = getattr(duel, f"{key}_guesses")
    pts = [points(g, r["median"]) for g, r in zip(guesses, duel.rounds)] if guesses else []
    return {"key": key, "name": getattr(duel, f"{key}_name"), "guesses": guesses or [], "pts": pts, "sum": sum(pts),
            "squares": "".join(map(square, pts))}


def winner(duel):
    a, b = side(duel, "a")["sum"], side(duel, "b")["sum"]
    return "a" if a > b else "b" if b > a else ""


def series(duel):
    """Stan serii rewanżów z punktu widzenia graczy a i b tego pojedynku; None, gdy to pierwszy."""
    wins, flip, d, n = {"a": 0, "b": 0}, False, duel, 0
    while d is not None and n < 50:
        w = winner(d) if d.b_guesses else ""
        if w:
            wins[("b" if w == "a" else "a") if flip else w] += 1
        n += 1
        flip ^= d.a_was == "b"  # a z tego pojedynku grał wcześniej jako b
        d = d.parent
    return {**wins, "n": n} if n > 1 else None


def for_game(duel):
    """Dane dla drugiego gracza (quiz.js)."""
    a = side(duel, "a")
    return {"code": duel.code, "mode": duel.mode, "name": a["name"],
            "rounds": [{**r, "guess": g, "pts": p} for r, g, p in zip(duel.rounds, a["guesses"], a["pts"])]}


def result(duel):
    a, b = side(duel, "a"), side(duel, "b")
    w = winner(duel)
    rows = [{"r": r, "a": ga, "b": gb, "pa": pa, "pb": pb, "w": "a" if pa > pb else "b" if pb > pa else ""}
            for r, ga, gb, pa, pb in zip(duel.rounds, a["guesses"], b["guesses"], a["pts"], b["pts"])]
    child = Duel.objects.filter(parent=duel).first()
    return {"code": duel.code, "mode": duel.mode, "a": a, "b": b, "w": w, "rows": rows, "series": series(duel),
            "winner": {"a": a, "b": b}[w]["name"] if w else "", "gap": abs(a["sum"] - b["sum"]),
            "won_a": sum(r["w"] == "a" for r in rows), "won_b": sum(r["w"] == "b" for r in rows), "next": child}


def brief(duel):
    """Do listy „Twoje pojedynki” i do odpytywania, czy rywal już zagrał."""
    out = {"kod": duel.code, "a": duel.a_name, "b": duel.b_name, "koniec": duel.b_guesses is not None}
    if out["koniec"]:
        out.update(pa=side(duel, "a")["sum"], pb=side(duel, "b")["sum"], w=winner(duel))
        child = Duel.objects.filter(parent=duel).first()
        out["dalej"] = child.code if child else ""
    return out
