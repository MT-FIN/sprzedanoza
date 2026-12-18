"""Plik GML RCN (schemat https://geoportal.gov.pl/schemas/rcn/1.5) -> rekordy w układzie pól krajowego WFS.

Powiat może publikować cały rejestr jako GML (np. Gdańsk co tydzień w Otwartych Danych Gdańsk), świeższy niż
usługa krajowa. Plik ma obiekty połączone odnośnikami xlink: transakcja → nieruchomość → lokal (+ dokument, adres).
Rozpłaszczamy je do jednego słownika na lokal w transakcji – tak jak warstwa ms:lokale w WFS – żeby dalsze kroki
(normalize_rcn, geocode_units…) działały bez zmian. Klucze transakcji i lokali są te same co w WFS, więc import
z pliku aktualizuje rekordy pobrane wcześniej z usługi krajowej, zamiast je dublować.

Słowniki kodów ustalone na Gdańsku: 169 tys. lokali obecnych w obu źródłach, kody 1:1 z tekstami WFS.
Nie przechowujemy twórcy ani oznaczenia dokumentu (notariusz, nr aktu) – tak jak przy WFS.
"""
import json
import urllib.request
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation

from django.conf import settings

R = "{https://geoportal.gov.pl/schemas/rcn/1.5}"
G = "{http://www.opengis.net/gml/3.2}"
HREF = "{http://www.w3.org/1999/xlink}href"

TRANS_KIND = {"1": "wolnyRynek", "2": "sprzedazBezprzetargowa", "3": "sprzedazPrzetargowa",
              "4": "sprzedazWPostepowaniuEgzekucyjnym", "5": "sprzedazNaCelPubliczny", "6": "sprzedazZBonifikata"}
MARKET = {"1": "rynekPierwotny", "2": "rynekWtorny"}
PARTY = {"1": "skarbPanstwa", "2": "jednostkaSamorzaduTerytorialnego", "3": "osobaFizyczna", "4": "osobaPrawna"}
PROPERTY = {"1": "nieruchomoscGruntowaNiezabudowana", "2": "nieruchomoscGruntowaZabudowana",
            "3": "nieruchomoscBudynkowa", "4": "nieruchomoscLokalowa"}
RIGHT = {"1": "wlasnoscNieruchomosciGruntowej", "2": "uzytkowanieWieczyste",
         "3": "wlasnoscLokaluWrazZPrawemZwiazanym", "4": "wlasnoscBudynkuWrazZPrawemZwiazanym"}
UNIT_FUNCTION = {"1": "mieszkalna", "2": "handlowoUslugowa", "3": "biurowa", "4": "produkcyjna", "5": "garaz",
                 "6": "inna"}


def _text(el, name):
    c = el.find(R + name)
    return c.text.strip() if c is not None and c.text else ""


def _hrefs(el, name):
    return [c.get(HREF) for c in el.findall(R + name)]


def _num(v: str) -> str:
    """'508000.00' -> '508000', '41.210' -> '41.21' (jak w WFS; mniej fałszywych „zmian” przy przełączeniu źródła)."""
    try:
        d = Decimal(v)
    except InvalidOperation:
        return v
    s = f"{d:f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def _transformers():
    from pyproj import Transformer
    cache = {}

    def to_2180(srs: str, pos: str):
        epsg = int(srs.rsplit(":", 1)[-1]) if srs else 2180
        if epsg not in cache:
            cache[epsg] = Transformer.from_crs(epsg, 2180, always_xy=True)
        n, e = (float(x) for x in pos.split()[:2])  # urn:ogc:def:crs:EPSG::2177 – kolejność osi: northing, easting
        x, y = cache[epsg].transform(e, n)
        return f"{y:.6f}", f"{x:.6f}"  # N_2180, E_2180

    return to_2180


def parse(fileobj, teryt: str) -> list[dict]:
    """Strumieniowo (plik Gdańska ma 1,7 GB): w pamięci tylko potrzebne pola, bez geometrii działek i budynków."""
    trans, props, units, docs, addrs = {}, {}, {}, {}, {}
    depth = 0
    for ev, el in ET.iterparse(fileobj, events=("start", "end")):
        if ev == "start":
            depth += 1
            continue
        depth -= 1
        if depth != 2:  # interesują nas tylko obiekty pod gml:featureMember
            if depth == 1:
                el.clear()
            continue
        tag, gid = el.tag.replace(R, ""), el.get(G + "id")
        if tag == "RCN_Transakcja":
            idn = el.find(f"{R}IdRCN/{R}RCN_IdentyfikatorIIP")
            trans[gid] = (_text(idn, "przestrzenNazw"), _text(idn, "lokalnyId"), _text(idn, "wersjaId"),
                          _text(el, "oznaczenieTransakcji"), _text(el, "rodzajTransakcji"), _text(el, "rodzajRynku"),
                          _text(el, "stronaSprzedajaca"), _text(el, "stronaKupujaca"),
                          _text(el, "cenaTransakcjiBrutto"), _text(el, "kwotaPodatkuVAT"),
                          (_hrefs(el, "podstawaPrawna") or [""])[0], _hrefs(el, "nieruchomosc"))
        elif tag == "RCN_Nieruchomosc":
            props[gid] = (_text(el, "rodzajNieruchomosci"), _text(el, "rodzajPrawaDoNieruchomosci"),
                          _text(el, "udzialWPrawieDoNieruchomosci"), _text(el, "cenaNieruchomosciBrutto"),
                          _text(el, "kwotaPodatkuVAT"), _text(el, "opis"), _hrefs(el, "lokal"))
        elif tag == "RCN_Lokal":
            pt = el.find(f"{R}georeferencja/{G}Point")
            pos = pt.find(G + "pos") if pt is not None else None
            units[gid] = (_text(el, "idLokalu"), _text(el, "funkcjaLokalu"), _text(el, "liczbaIzb"),
                          _text(el, "nrKondygnacji"), _text(el, "powUzytkowaLokalu"),
                          _text(el, "powUzytkowaPomieszczenPrzynal"), _text(el, "cenaLokaluBrutto"),
                          _text(el, "kwotaPodatkuVAT"), _text(el, "dodatkoweInformacje"),
                          pt.get("srsName", "") if pt is not None else "",
                          pos.text.strip() if pos is not None and pos.text else "",
                          (_hrefs(el, "adresBudynkuZLokalem") or [""])[0])
        elif tag == "RCN_Dokument":
            docs[gid] = _text(el, "dataSporzadzeniaDokumentu")
        elif tag == "RCN_Adres":
            addrs[gid] = (_text(el, "miejscowosc"), _text(el, "ulica"), _text(el, "numerPorzadkowy"))
        el.clear()

    to_2180 = _transformers()
    out = []
    for ns, lid, ver, ozn, kind, market, seller, buyer, price, vat, doc, prop_refs in trans.values():
        if not docs.get(doc):  # bez aktu notarialnego (data transakcji nieznana) – WFS takich rekordów nie wydaje
            continue
        base = {"TERYT": teryt, "TRAN_PRZESTRZEN_NAZW": ns, "TRAN_LOKALNY_ID_IIP": lid,
                "TRAN_WERSJA_ID": ver + ("Z" if ver and not ver.endswith("Z") else ""),
                "TRAN_OZNACZENIE_TRANS": ozn, "TRAN_RODZAJ_TRANS": TRANS_KIND.get(kind, ""),
                "TRAN_RODZAJ_RYNKU": MARKET.get(market, ""), "TRAN_SPRZEDAJACY": PARTY.get(seller, ""),
                "TRAN_KUPUJACY": PARTY.get(buyer, ""), "TRAN_CENA_BRUTTO": _num(price), "TRAN_VAT": _num(vat),
                "DOK_DATA": docs.get(doc, "")}
        for pref in prop_refs:
            p = props.get(pref)
            if not p:
                continue
            p_kind, right, share, p_price, p_vat, desc, unit_refs = p
            prop = {"NIER_RODZAJ": PROPERTY.get(p_kind, ""), "NIER_PRAWO": RIGHT.get(right, ""), "NIER_UDZIAL": share,
                    "NIER_CENA_BRUTTO": _num(p_price), "NIER_VAT": _num(p_vat), "NIER_OPIS": desc}
            for uref in unit_refs:
                u = units.get(uref)
                if not u:
                    continue
                uid, fun, rooms, floor, area, extra, u_price, u_vat, info, srs, pos, aref = u
                rec = {**base, **prop, "LOK_ID_LOKALU": uid, "LOK_FUNKCJA": UNIT_FUNCTION.get(fun, ""),
                       "LOK_LICZBA_IZB": rooms, "LOK_NR_KOND": floor, "LOK_POW_UZYT": _num(area),
                       "LOK_POW_PRZYN": _num(extra), "LOK_CENA_BRUTTO": _num(u_price), "LOK_VAT": _num(u_vat),
                       "LOK_INFO": info}
                a = addrs.get(aref)
                if a:
                    rec["LOK_ADRES"] = f"MSC:{a[0]};UL:{a[1]};NR_PORZ:{a[2]}"
                if pos:
                    rec["N_2180"], rec["E_2180"] = to_2180(srs, pos)
                out.append(rec)
    return out


def latest_resource(dataset_api_url: str) -> dict:
    """Najnowszy plik ZIP/GML zbioru CKAN (package_show): {'url', 'last_modified', 'size', 'name'}."""
    req = urllib.request.Request(dataset_api_url, headers={"User-Agent": settings.HTTP_USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.load(r)["result"]["resources"]
    files = [x for x in res if (x.get("format") or "").upper() in ("ZIP", "GML")
             or x.get("url", "").lower().endswith((".zip", ".gml"))]
    if not files:
        raise RuntimeError("Zbiór nie ma pliku ZIP/GML.")
    best = max(files, key=lambda x: x.get("last_modified") or x.get("created") or "")
    return {"url": best["url"], "last_modified": best.get("last_modified") or best.get("created") or "",
            "size": best.get("size"), "name": best.get("name", "")}
