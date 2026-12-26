"""Mapa Polski na stronie głównej: miasta z danymi są linkami, pozostałe miasta wojewódzkie – „w przygotowaniu”.

Kształty i położenie miast: poland_map.json (scripts/boundaries/mapa_polski.py, granice PRG GUGiK).
Miasto włącza się na mapie samo, gdy jego strona zostanie zatwierdzona (data.city_cards)."""
import json
from pathlib import Path

MAP = json.loads(Path(__file__).with_name("poland_map.json").read_text(encoding="utf-8"))
# po której stronie kropki stoi podpis (domyślnie po prawej), żeby podpisy na siebie nie wchodziły
SIDE = {"bydgoszcz": "l", "katowice": "b", "opole": "l", "lublin": "b", "bialystok": "b", "rzeszow": "b",
        "warszawa": "t", "krakow": "b"}


def home_map(cards):
    by = {c["city"].slug: c for c in cards if c["url"]}
    cities = [{**c, "side": SIDE.get(c["slug"], "r"), "card": by.get(c["slug"])} for c in MAP["cities"]]
    active = {c["region"] for c in cities if c["card"]}
    return {"w": MAP["w"], "h": MAP["h"], "cities": sorted(cities, key=lambda c: (c["card"] is None, c["name"])),
            "regions": [{"d": d, "on": i in active} for i, d in enumerate(MAP["regions"])]}
