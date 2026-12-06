# Walidacja danych RCN – wstępna (5 grudnia 2026)

Zakres: transakcje lokalowe (`ms:lokale`) z 6 miast, rok 2025 (pełny) + liczba rekordów w latach 2010–2026.
Skrypty: `scripts/rcn/` (pobieranie z WFS, raport jakości).

## Źródło danych
- Krajowa usługa WFS GUGiK: `https://mapy.geoportal.gov.pl/wss/service/rcn` (WFS 2.0, GML 3.2, bez klucza).
  Warstwy: `ms:lokale`, `ms:budynki`, `ms:dzialki`, `ms:powiaty`. Jeden punkt dostępu dla całego kraju, filtr po `TERYT` powiatu i `DOK_DATA`.
- Paginacja `COUNT`/`STARTINDEX` + `SORTBY=gid`, strona 5000 rekordów; Warszawa (40 tys. rekordów/rok) pobiera się w ok. 1 min.
- Pułapki:
  - Zakończenie paginacji liczyć z `RESULTTYPE=hits`, nie po pierwszej niepełnej stronie (we Wrocławiu strona miała 4999 rekordów; serwer i tak gubi 1 z 15 311).
  - Współrzędne w `urn:ogc:def:crs:EPSG::2180` mają kolejność **northing, easting**.
- Pola: cena transakcji i lokalu, data aktu, rodzaj transakcji i rynku, strony (osoba fizyczna/prawna), powierzchnia, liczba izb, kondygnacja, funkcja lokalu, udział, adres (tekst), punkt.

## Wyniki (rok 2025)

| Miasto | Rekordy | „Czyste” | Mediana zł/m² | pierwotny / wtórny | Ulice ≥20 transakcji | % transakcji na tych ulicach |
|---|---|---|---|---|---|---|
| Warszawa | 39 755 | 31 195 | 15 539 | 14 819 / 16 424 | 280 | 74,7% |
| Kraków | 15 868 | 11 498 | 14 546 | 14 546 / 14 548 | 117 | 67,2% |
| Wrocław | 15 310 | 10 856 | 12 447 | 12 502 / 12 389 | 105 | 64,3% |
| Gdańsk | 12 558 | 9 170 | 12 554 | 11 879 / 13 017 | 78 | 70,5% |
| Poznań | 11 839 | 7 412 | 11 263 | (51% bez rynku) | – brak adresów | – |
| Łódź | 2 514 | 2 038 | 8 969 | 9 616 / 7 879 | 15 | 45,1% |

„Czyste” = wolny rynek, lokal mieszkalny, udział 1/1, pojedynczy lokal w transakcji, 15–250 m², 2–80 tys. zł/m².

## Porównanie z NBP (BaRN, średnie ceny transakcyjne 2025)
Źródło: `https://static.nbp.pl/dane/rynek-nieruchomosci/ceny_mieszkan.xlsx` (dane do III kw. 2026, średnie z VAT, ankiety od pośredników i deweloperów). Skrypt: `scripts/rcn/compare_nbp.py`.

| Miasto | Wtórny RCN / NBP | Różnica | Pierwotny RCN / NBP | Różnica |
|---|---|---|---|---|
| Warszawa | 17 076 / 16 602 | +2,9% | 15 918 / 16 427 | −3,1% |
| Kraków | 15 086 / 14 999 | +0,6% | 14 780 / 15 645 | −5,5% |
| Wrocław | 12 639 / 12 600 | +0,3% | 12 925 / 14 467 | −10,7% |
| Poznań | 11 169 / 10 932 | +2,2% | 12 000 / 12 441 | −3,5% |
| Gdańsk | 13 928 / 13 370 | +4,2% | 13 383 / 14 142 | −5,4% |

- **Rynek wtórny:** zgodność ±0–4%, także w ujęciu kwartalnym, więc dane RCN są wiarygodne.
- **Rynek pierwotny:** RCN systematycznie 3–11% niżej. Najbardziej prawdopodobna przyczyna (hipoteza): akt przeniesienia własności jest podpisywany po oddaniu budynku, a cena pochodzi z umowy deweloperskiej sprzed 1–3 lat. NBP pyta deweloperów o bieżące umowy. Na portalu opisywać to jako „ceny z aktów notarialnych”, nie jako bieżące ceny deweloperów.
- Mediana jest o 3–8% niższa niż średnia (w Gdańsku na rynku pierwotnym o 11%, przez drogie inwestycje nadmorskie). Na stronach pokazywać medianę, a do porównań z NBP używać średniej.

## ⚠ Korekta (5.12.2026, import Krakowa): usługa krajowa nie wydaje części rekordów
Liczby w tabeli niżej pochodzą z `RESULTTYPE=hits` (numberMatched). Przy faktycznym pobieraniu usługa WFS **nie zwraca części zliczonych rekordów** – nie pomaga zmiana rozmiaru strony, sortowania ani pobieranie bez geometrii. Zależy to od powiatu i okresu:

| Powiat / miesiąc (marzec) | zwrócone / zliczone |
|---|---|
| Warszawa 2015 / 2019 / 2021 | 2457/2471 · **0/2810** · 3647/3654 |
| Wrocław 2015 / 2019 | **2/1275** · **2/1812** |
| Poznań 2019, Gdańsk 2019 | 988/988 · 980/980 |
| Kraków 2021 / 2022 | 1797/2385 · 1913/1913 |

Kraków: źródło zlicza 369 tys. rekordów lokali, wydaje 113 tys. (30,6%); pełne dane dopiero od IV 2021. Dlatego kompletność liczymy z faktycznie pobranych rekordów względem `n_source` (`FeedMonth`), a „historia od 2010” jest nieaktualna dla Krakowa, Wrocławia i części lat Warszawy. Starsze dane – do sprawdzenia w plikach GML powiatów (dane.gov.pl).
Uwaga techniczna: miesięczne `numberMatched` są zawyżone o 3–5% (dzień graniczny liczony w dwóch miesiącach).

## Aktualność i ciągłość (liczba rekordów lokali – zliczenia, nie pobrania)

| Rok | WAW | KRK | WRO | POZ | GDA | ŁDZ |
|---|---|---|---|---|---|---|
| 2018 | 38 427 | 26 173 | 18 978 | 12 792 | 12 396 | 9 759 |
| 2019–2024 | 30–39 tys./rok | 18–23 tys. | 17–23 tys. | 11–16 tys. | 11–15 tys. | **≈0** |
| 2025 | 39 755 | 15 868 | 15 311 | 11 839 | 12 558 | 2 514 (od IX) |
| 2026 I kw. | 9 706 | 4 257 | 4 138 | 2 756 | 661 | 3 161 |
| 2026 II kw. | 5 886 | 5 127 | 4 708 | 2 865 | **0** | 3 162 |
| 2026 III kw. | 49 | 3 542 | 2 064 | 2 166 | 0 | 1 779 |

- Opóźnienie zasilania jest różne dla każdego powiatu: Kraków ok. 1 mies., Wrocław/Poznań/Łódź ok. 3 mies., Warszawa ok. 6 mies., Gdańsk ok. 9 mies. (dane kończą się na początku 2026).
- Łódź: dziura 2019 – VIII 2025, więc na razie brak podstaw do trendów.
- Pięć miast ma ciągłą historię od 2010, co wystarcza do trendów kwartalnych i rocznych.
- Do sprawdzenia: czy własne serwisy powiatów (dane.gov.pl, aktualizacja co tydzień) są świeższe niż usługa krajowa, zwłaszcza dla Warszawy i Gdańska.

## Problemy jakości i konsekwencje dla modelu danych
1. **Cena.** `TRAN_CENA_BRUTTO` często obejmuje miejsce postojowe lub komórkę (w Warszawie w 29% rekordów różni się od ceny lokalu). Do zł/m² używać `LOK_CENA_BRUTTO`; cenę transakcji brać tylko dla transakcji jednolokalowych. Kompletność `LOK_CENA_BRUTTO`: Kraków 57%, Wrocław 80%, pozostałe ≥87%.
2. **Transakcje wielolokalowe.** Ich udział jest różny w zależności od powiatu (Warszawa 0%, bo każdy lokal ma własny identyfikator transakcji; Poznań 14%). Wielolokalowe bez `LOK_CENA_BRUTTO` wykluczać.
3. **Adresy.** Format zależy od powiatu: „ulica Zawiszy” (Warszawa), „MYŚLIWSKA”, „OSIEDLE PIASTÓW” (Kraków), „gen. …” (Wrocław), „Generała Stanisława Maczka (1892 - 1994)” (Łódź). Poznań nie ma adresów wcale (0%). Wniosek: nie budować stron z tekstu adresu, tylko przypisywać punkty przestrzennie (PostGIS) do ulic i punktów adresowych z PRG/TERYT ULIC oraz do granic dzielnic i osiedli. Geometria jest w 100% rekordów.
4. **Rodzaj rynku.** W Poznaniu 51% rekordów bez rynku pierwotnego/wtórnego. Trzeba go wywnioskować (np. sprzedawca osoba prawna + nowy budynek) albo pokazywać łącznie.
5. **Funkcja lokalu.** 10–17% rekordów to garaże i miejsca postojowe, często jako udział w hali (np. 5/5284 z powierzchnią całej hali). Odfiltrowywać.
6. **Prywatność.** Nie publikować `LOK_ID_LOKALU`, `DOK_OZNACZENIE`, `DOK_TWORCA` ani punktów pojedynczych lokali. Na stronach tylko agregaty.

## Geokodowanie przestrzenne (punkty adresowe PRG)
- Źródło: OGC API Features GUGiK `https://ogcapi.geoportal.gov.pl/res/ims/maps/prg_ad/apiFeatures` (kolekcje `PunktAdresowy`, `Ulica`; GeoJSON w CRS84; ulica + kod TERYT ULIC + numer + kod pocztowy). Limit 100 obiektów na stronę, brak filtra po gminie, tylko `bbox`. Skrypt `scripts/rcn/rcn_geocode.py` pobiera kafelki ok. 1 km wokół transakcji w 8 wątkach (ok. 1–1,5 min na miasto) i szuka najbliższego punktu adresowego w EPSG:2180 (promień 150 m).
- **Walidacja na Gdańsku** (RCN ma tam adresy): ulica zgodna w **98,3%**, ulica i numer w 89,1%. Mediana odległości 10 m, P90 30 m. Niezgodności to głównie budynki narożne i duże osiedla z adresem przy sąsiedniej ulicy (np. Leśmiana → Hemara).
- **Poznań:** dopasowano 100% rekordów, mediana odległości 10,8 m, P90 31 m, więc profil jest jak w Gdańsku i należy oczekiwać podobnej trafności. Po geokodowaniu: 621 ulic, 71 spełnia próg ≥20 transakcji „czystych” i obejmują 68,9% transakcji, czyli tyle, ile w miastach z adresami.
- Wniosek dla modelu danych: geokodować **wszystkie** powiaty, nie tylko te bez adresów. Kluczem strony ulicy powinien być kod TERYT ULIC z PRG, a nie tekst `LOK_ADRES`; to przy okazji rozwiązuje problem różnych formatów adresu. Produkcyjnie: paczki PRG (adresy) załadowane do PostGIS i zapytanie KNN zamiast API.

## Próg stron (≥20 transakcji)
- Przy oknie 12 miesięcy próg spełnia 78–280 ulic na miasto, a ulice te obejmują 64–75% transakcji. Przy oknie 24 miesięcy będzie ich więcej.
- Najczęstsze ulice to duże inwestycje deweloperskie (Lazurowa, Żupnicza, Myśliwska, Starowiejska), co podsuwa pomysł na strony osiedli i inwestycji.
- Wolumen jest mały dla PostGIS: Warszawa ma ok. 500 tys. rekordów lokali w całej historii.

## Rekomendacja na MVP
- **Kraków** (najświeższe dane), **Wrocław**, **Warszawa** (największy rynek, ale ok. 6 mies. opóźnienia, więc pokazywać „dane do: miesiąc”).
- Gdańsk: dobra jakość, ale nieaktualny strumień danych, więc sprawdzić źródło powiatowe.
- Poznań: geokodowanie działa (patrz wyżej), więc miasto nadaje się do kolejnej fali; rynek pierwotny/wtórny trzeba uzupełnić (51% pustych).
- Łódź: odłożyć do uzupełnienia historii.

## Następne kroki
1. ~~Porównać ceny z NBP.~~ Zrobione: rynek wtórny zgodny, pierwotny niższy (patrz wyżej).
2. ~~Przetestować geokodowanie Poznania.~~ Zrobione: 98% trafności ulicy na Gdańsku.
3. Granice dzielnic i osiedli (PRG ma dzielnice tylko dla Warszawy; dla pozostałych miast dane miejskie lub OSM).
4. Sprawdzić świeżość źródeł powiatowych dla Warszawy i Gdańska.
5. Zaprojektować model danych w Django/PostGIS (transakcja → punkt → adres PRG/ULIC → ulica/osiedle/dzielnica).
