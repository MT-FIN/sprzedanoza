# Model danych – Django + PostGIS (projekt, 5 grudnia 2026)

Kod modeli: `src/geo`, `src/rcn`, `src/stats`, `src/pages` (Django 6.1; przechodzi `manage.py check` i `makemigrations --dry-run` z backendem PostGIS – bez uruchomionej bazy). Wersja po niezależnym przeglądzie (sekcja na końcu).
Podstawa: `docs/walidacja-rcn-2026-12.md`, `docs/granice-obszarow-2026-12.md`.

## Przepływ danych

```
WFS RCN ──► RawRecord ──► Transaction ─┬─► Unit ──(KNN)──► AddressPoint/Street   (geokodowanie PRG)
(powiat)    (JSON)        (akt)        │     └──(ST_Covers)──► Unit.neighbourhood / Unit.district
   └──► FeedMonth (kompletność miesięcy, data_until)
                                       │
PRG adresy ─► AddressPoint, Street     └─► czyszczenie (is_clean, ppm) ─► PriceStat ─► Page (próg, zatwierdzenie)
Granice ────► Area (+ Dataset: licencja, atrybucja)                     NBP ─► Benchmark (kontrola)
```

## Aplikacje i modele

| App | Model | Rola |
|---|---|---|
| geo | `Dataset` | źródło danych: licencja, tekst atrybucji, obowiązki; `publication_allowed` blokuje zatwierdzanie stron, dopóki obowiązki (np. zgłoszenie do UM Warszawy) nie są spełnione |
| geo | `Area` | miasto / dzielnica / osiedle / zespół (agregat potoczny), hierarchia `parent` + `city`, `is_historical`; zmiana granic = nadpisanie geometrii i przeliczenie przypisań |
| geo | `AreaAlias` | nazwy potoczne i części: „Łazarz”, „Wesoła”, „Morena”, „Gądów” |
| geo | `Street`, `AddressPoint` | PRG / TERYT ULIC; klucz ulicy = SIMC + SYM_UL |
| rcn | `Feed` | zasilanie per powiat: `data_until` („dane do: …”), `history_from`, notatki o lukach |
| rcn | `FeedMonth` | kompletność per powiat × miesiąc: z niej `data_until`, maskowanie luk (Łódź), pomijanie niepełnych kwartałów |
| rcn | `ImportRun` | log importu: hits vs fetched (serwer gubi pojedyncze rekordy → status `partial`) |
| rcn | `RawRecord` | rekord WFS w JSONB (bez pustych pól, nazwiska notariusza i nr aktu), hash zmian, `missing_count`/`removed_at` dla rekordów usuniętych ze źródła |
| rcn | `Transaction` | akt: data, rodzaj, rynek + `market_source` (rcn/inferred/unknown), strony, cena całości |
| rcn | `Unit` | lokal: powierzchnia, cena lokalu, punkt; geokodowanie, `neighbourhood` i `district` (FK), czyszczenie (`is_clean`, `ppm`, `exclusion`, `rules_version`) |
| stats | `PriceStat` | agregaty per obszar **albo** ulica × okres × rynek × segment: n (≥ 10, wymuszone w bazie), mediana, P25/P75, średnia, `n_unknown_market` |
| stats | `Benchmark` | NBP BaRN – kontrola jakości i kontekst w treści |
| pages | `Page` | ścieżka URL, status redakcyjny (draft / approved / retired) oddzielony od indeksowania (`indexable = approved ∧ eligible ∧ ¬needs_review`), treść bez liczb, zatwierdzający |
| pages | `Parameter` | parametry kalkulatorów z historią (PCC, taksa notarialna, WIRON, marże) |

## Kluczowe decyzje
1. **Wszystko w EPSG:2180.** Źródła (RCN, PRG) są w 2180, odległości i bufory w metrach bez transformacji. Do map: `ST_Transform(geom, 4326)` przy wyjściu, kafelki generowane offline (PMTiles).
2. **Warstwa surowa (`RawRecord`).** Reguły czyszczenia i geokodowania będą się zmieniać, więc trzymamy oryginał i przeliczamy bez ponownego pobierania. Klucz naturalny: `(layer, namespace, tran_local_id, object_id)`, a nie `gid` z WFS (niestabilny) – sprawdzone na 6 miastach (2025): pola zawsze wypełnione, zero duplikatów. Rekord, którego nie ma w 2 kolejnych pełnych przebiegach (`fetched == hits`) obejmujących jego datę, dostaje `removed_at` i wypada ze statystyk.
3. **Transakcja vs lokal.** Cena za m² liczona z `Unit.price_gross` (LOK_CENA); cena transakcji tylko dla transakcji jednolokalowych. Liczniki `units_count` i `residential_units_count` w `Transaction` obsługują regułę wielolokalową.
4. **Denormalizacja w `Unit`** (`city`, `doc_date`, `market`) i częściowe indeksy `WHERE is_clean` – statystyki liczą się bez joinów do `Transaction`.
5. **Jeden obszar na poziom: `Unit.neighbourhood`, `Unit.district` (FK).** Granice w obrębie poziomu się nie nakładają, więc FK wyklucza podwójne liczenie. Dzielnica = `osiedle.parent` (spójna hierarchia), agregaty (`zespol`) liczone z dzieci. Po zmianie granic przeliczamy przypisania danego miasta.
6. **Strony publikują wyłącznie `PriceStat`, a każda statystyka ma n ≥ 10** (`CheckConstraint` w bazie) – także segmenty i kwartały, żeby mediana nie zdradzała ceny konkretnego lokalu. Pojedyncze lokale, `lok_id`, `address_raw` i punkty lokali nigdy nie trafiają do HTML ani API.
7. **Unikalność slugów per (miasto, poziom)** – Bronowice-dzielnica i Bronowice-osiedle mogą współistnieć; URL zawiera poziom.

## Reguła czyszczenia (`RULES_VERSION = 1`)
Lokal jest „czysty”, jeśli kolejno:
1. `Transaction.type = wolnyRynek`,
2. `Unit.function = mieszkalna`,
3. udział `1/1` (lub pusty),
4. transakcja jednolokalowa **albo** wielolokalowa z dokładnie jednym lokalem mieszkalnym i własną `LOK_CENA_BRUTTO` (nowa reguła: +4–15% danych),
5. powierzchnia 15–250 m², cena > 0, cena/m² 2–80 tys. zł.

Normalizacja zawsze obejmuje całą transakcję naraz (liczniki lokali wyliczane od nowa, nie inkrementowane). Pierwszy niespełniony warunek trafia do `Unit.exclusion` – to daje raport jakości per powiat za darmo. Zmiana reguły = podbicie `RULES_VERSION` i przeliczenie `Unit` z `rules_version < RULES_VERSION`.

## Pipeline (management commands)

| Komenda | Co robi |
|---|---|
| `load_prg_addresses --city krakow` | MVP: OGC API Features PRG (kafelki 0,01°) → `Street`, `AddressPoint` (upsert po `prg_id`); docelowo `load_prg --woj 14` z paczki SHP/GML |
| `load_areas data/boundaries/*.geojson` | GeoJSON → `Area` (transform 4326→2180, `Dataset`, parent) |
| `fetch_rcn --teryt 1261` | WFS → `RawRecord` (paginacja do `numberMatched`, upsert po kluczu naturalnym, hash) → `ImportRun`; zawsze ponownie ostatnie 12 mies. (wpisy dochodzą z opóźnieniem); po pełnym przebiegu aktualizacja `missing_count`/`removed_at` i `FeedMonth` |
| `refresh_feed_months --teryt 1261` | `FeedMonth` (hits per miesiąc vs pobrane), `Feed.history_from`, `Feed.data_until` – patrz „Kompletność” |
| `normalize_rcn` | `RawRecord` (pending) → `Transaction` + `Unit`, reguła czyszczenia |
| `geocode_units` | KNN do `AddressPoint` w promieniu 150 m |
| `assign_areas --city krakow` | `ST_Covers` → `Unit.neighbourhood`, `Unit.district` |
| `compute_stats` | `PriceStat` dla obszarów i ulic (bez niepełnych miesięcy i z n ≥ 10) |
| `refresh_pages` | kwalifikacja (próg); nowe strony jako `draft` do przeglądu w adminie; strona poniżej progu automatycznie `noindex` |
| `check_consistency` (nocny) | zapytania kontrolne denormalizacji: `Unit.doc_date/market` vs `Transaction`, liczniki lokali, `district` vs `neighbourhood.parent` |

Geokodowanie (PostGIS KNN, indeks GiST na `addresspoint.geom`):
```sql
UPDATE rcn_unit u SET address_point_id = a.id, street_id = a.street_id,
       geocode_distance_m = ST_Distance(u.geom, a.geom), geocode_method = 'prg_nearest'
FROM LATERAL (
  SELECT id, street_id, geom FROM geo_addresspoint ap
  WHERE ST_DWithin(ap.geom, u.geom, 150)
  ORDER BY ap.geom <-> u.geom LIMIT 1
) a
WHERE u.address_point_id IS NULL AND u.geom IS NOT NULL;
```

Przypisanie do obszarów (osiedle, potem dzielnica z rodzica; dla miast bez osiedli – bezpośrednio do dzielnic):
```sql
UPDATE rcn_unit u SET neighbourhood_id = a.id, district_id = a.parent_id
FROM LATERAL (
  SELECT id, parent_id FROM geo_area a
  WHERE a.city_id = u.city_id AND a.kind = 'osiedle' AND ST_Covers(a.geom, u.geom)
  ORDER BY a.id LIMIT 1          -- punkt na granicy: deterministycznie jeden obszar
) a
WHERE u.city_id = %(city)s;
```

Statystyki (przykład: osiedla, okno 12 mies. do `Feed.data_until`):
```sql
SELECT u.neighbourhood_id, count(*) n,
       percentile_cont(0.5)  WITHIN GROUP (ORDER BY u.ppm) median_ppm,
       percentile_cont(0.25) WITHIN GROUP (ORDER BY u.ppm) p25_ppm,
       percentile_cont(0.75) WITHIN GROUP (ORDER BY u.ppm) p75_ppm,
       avg(u.ppm) mean_ppm
FROM rcn_unit u
WHERE u.is_clean AND u.city_id = %(city)s AND u.doc_date > %(until)s - interval '12 months' AND u.doc_date <= %(until)s
GROUP BY u.neighbourhood_id;   -- indeks częściowy unit_clean_city_date z INCLUDE: index-only scan
```

## Strony i URL
- `/krakow/` → miasto; `/krakow/dzielnica/bronowice/`; `/krakow/osiedle/ruczaj/`; `/krakow/ulica/myśliwska/` (slug ASCII: `mysliwska`).
- Kwalifikacja: `PriceStat(R12, all).n ≥ MIN_TRANSACTIONS_PER_PAGE` (20) dla obszarów, `R24` dla ulic. Poniżej progu: strona `noindex` z danymi poziomu wyżej albo brak strony.
- Zatwierdzanie: `refresh_pages` tworzy `draft`; człowiek w adminie zatwierdza (`approved`). Zatwierdzenie jest niemożliwe, jeśli `Dataset` obszaru ma `publication_allowed = False`. Zmiana `intro` ustawia `needs_review`. Liczby na stronie pochodzą wyłącznie z szablonu i `PriceStat`, nigdy z tekstu. Zmiana nazwy/slug → nowa strona + `retired` ze `redirect_to` (301).
- Stopka strony: atrybucje z `Dataset` użytych źródeł (RCN/GUGiK, PRG, granice – UM/OSM).

## Kompletność zasilania (`FeedMonth`, ustalone przy imporcie Krakowa)
Usługa krajowa WFS **zlicza** rekordy (`numberMatched`), ale części **nie wydaje** – zależnie od powiatu i okresu (Kraków przed IV 2021 ~0–75%, Warszawa 2019 = 0, Wrocław przed 2021 ≈ 0). Dlatego:
- `FeedMonth.n_source` = hits per miesiąc, `n_raw` = faktycznie pobrane lokale, `n_clean` = czyste;
- miesiąc kompletny, gdy `n_raw ≥ 0,9 · n_source` (miesięczne hits są zawyżone o 3–5% – dzień graniczny liczony w dwóch miesiącach) **i** – tylko w ostatnich 6 miesiącach – wolumen ≥ 70% mediany 12 poprzednich kompletnych (opóźnienie zasilania przez powiat); bieżący miesiąc nigdy nie jest kompletny;
- `history_from`/`data_until` = pierwszy/ostatni kompletny miesiąc; statystyki liczą tylko lokale z kompletnych miesięcy (JOIN z `FeedMonth`), lata `Y` tylko z 12 kompletnymi miesiącami;
- `RawRecord.doc_date` (indeks) pozwala liczyć pobrane per miesiąc bez parsowania JSON.

## Skala
- Lokale w całej historii: Warszawa ~500 tys., 6 dużych miast ~1,3 mln; cała Polska szacunkowo kilka mln rekordów `Unit` + `RawRecord` (JSON ~1,5 kB → kilka GB). Mieści się na VPS (Postgres na dysku NVMe, 4–8 GB RAM); partycjonowanie niepotrzebne na MVP.
- `PriceStat` – zakres ograniczony, żeby liczba wierszy nie eksplodowała w skali kraju: kwartały i segmenty tylko dla miast i dzielnic, osiedla R12/Y, ulice tylko R24 i rynek `all`; brak wierszy z n < 10.
- Punkty adresowe PRG ładujemy tylko dla powiatów z aktywnym `Feed` (cała Polska to ok. 8 mln punktów).

## Poza zakresem MVP (przewidziane w modelu)
- Warstwy `budynki` i `dzialki` z RCN (domy, grunty) – `RawRecord.layer` i `Transaction.property_kind` już to obsługują; potrzebne będą osobne modele obok `Unit`.
- Segmenty w `PriceStat.segment` (liczba pokoi, metraż) – pole jest, liczenie później.
- Wnioskowanie rynku dla Poznania (`market_source = inferred`) – reguła do opracowania.

## Zmiany po niezależnym przeglądzie
Przegląd zrobił osobny agent na podstawie wymagań z dokumentów i kodu (bez uzasadnień projektu). Przyjęte:
- rekordy usunięte/zmienione w źródle (`RawRecord.missing_count`, `removed_at`, wykluczenie `removed_at_source`),
- minimalne n = 10 dla każdej statystyki (ochrona prywatności), ograniczony zakres `PriceStat`,
- `FeedMonth` zamiast notatek tekstowych o lukach i opóźnieniach,
- `Area` bez wersjonowania (nadpisanie geometrii; FK nie zrywają się),
- FK `neighbourhood`/`district` zamiast tabeli M2M (brak podwójnego liczenia),
- `Page`: status redakcyjny oddzielony od indeksowania, `needs_review`, liczby tylko z szablonu,
- `Dataset.publication_allowed` blokuje publikację przed spełnieniem warunków licencji,
- `Unit.market_source`, `PriceStat.n_unknown_market`, pola nullable dla niepełnych danych, `RawRecord` bez geometrii i z odchudzonym JSON, spójne `on_delete`.

Odrzucone po sprawdzeniu danych: wątpliwość co do klucza naturalnego (pola zawsze wypełnione, unikalne) i tekstowej kondygnacji (`LOK_NR_KOND` jest liczbą całkowitą w schemacie WFS i w danych). Zostawione mimo sugestii uproszczenia: kwartały i lata w `PriceStat` (frazy typu „ceny mieszkań Kraków 2025”), typ obszaru `zespol` (koszt zerowy).
