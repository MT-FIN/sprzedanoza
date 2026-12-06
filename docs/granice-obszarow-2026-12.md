# Granice dzielnic i osiedli – 5 miast (5 grudnia 2026)

Cel: poligony dla hierarchii stron miasto → dzielnica → osiedle → ulica. Transakcje RCN z 2025 r. przypisane skryptem `scripts/rcn/assign_areas.py` (punkt w poligonie, EPSG:2180).
Pliki: `data/boundaries/*.geojson` (EPSG:4326, pola `name`, `level`, `parent`, `source`, `licence`). Skrypty budujące: `scripts/boundaries/` (część ma na sztywno ścieżki do folderu tymczasowego – do poprawy przy przenoszeniu do pipeline'u).

## Rekomendowane źródła

| Miasto | Poziom | Źródło | Obszary | ≥20 czystych transakcji | Licencja / warunki |
|---|---|---|---|---|---|
| Warszawa | dzielnica | PRG GUGiK (OGC API, jednostki ewidencyjne 146502–146519) | 18 | 18 | otwarte, podać źródło GUGiK |
| Warszawa | osiedle | Obszary MSI, UM Warszawy (backend mapa.um.warszawa.pl) | 143 | 105 (99,1% transakcji) | bezpłatnie także komercyjnie; **wymagane zgłoszenie przetworzenia mailem do UM**, źródło, data pozyskania, informacja o modyfikacji |
| Kraków | dzielnica | OSM admin_level=9 (zgodne z MSIP ≥0,999) | 18 | 18 | ODbL – atrybucja |
| Kraków | osiedle | Obszary SIM, OSM admin_level=11 (wrysowane wg zarządzenia 2260/2022) | 105 | 66 (98,6%) | ODbL; oryginał MSIP tylko do użytku niekomercyjnego |
| Wrocław | dzielnica | 5 dawnych dzielnic = suma oficjalnych osiedli (przypisanie wg Wikipedii) | 5 | 5 | jak osiedla |
| Wrocław | osiedle | Geoportal Wrocławia, 48 osiedli (uchwała XX/419/16) | 48 | 40 (99,4%) | brak ograniczeń, warto podać źródło |
| Poznań | dzielnica | 5 dawnych dzielnic = suma osiedli wg większości powierzchni | 5 | 5 | jak osiedla |
| Poznań | osiedle | Featureserver poznan.pl, 42 osiedla | 42 | 34 (98,6%) | bezpłatnie także komercyjnie; źródło, data wytworzenia i pozyskania, informacja o przetworzeniu |
| Gdańsk | dzielnica | Otwarte Dane Gdańsk (CKAN), 35 dzielnic, stan 11.2024 | 35 | 31 (99,7%) | CC-BY |
| Gdańsk | osiedle | **brak źródła** (OSM ma tylko punkty) | – | – | – |

Wszystkie rekomendowane pliki: 0% transakcji poza obszarami, 0% nakładania (sprawdzone ponownie po pracy agentów). W Warszawie przypisanie do dzielnic zgadza się w 100% z kodem TERYT w `LOK_ID_LOKALU`.
Kopie zapasowe: `warszawa_osiedle_osm10.geojson` (prawie identyczne z MSI, ODbL); OSM admin_level=9 jest zgodne z oficjalnymi osiedlami we Wrocławiu i Poznaniu (IoU ≥0,96) – pliki w folderze tymczasowym.

## Mediany zł/m² 2025 (przykłady)
- Dzielnice – najdroższe: Żoliborz 22 564, Śródmieście (WAW) 21 079, Stare Miasto (KRK) 18 891, Stare Miasto (WRO) 15 265, Jeżyce 12 007; najtańsze: Rembertów 11 698, Wzgórza Krzesławickie 11 250, Fabryczna 11 616, Nowe Miasto (POZ) 11 053, Orunia–Św. Wojciech–Lipce 9 906.
- Rozpiętość w obrębie miasta na poziomie osiedli jest duża (Warszawa: Mirów 28 290 – Miedzeszyn 8 727), co potwierdza sens stron osiedli.

## Problemy i decyzje do podjęcia
1. **Warszawa – warunki UM:** przed publikacją wysłać zgłoszenie przetworzenia (BG-informacjapubliczna@um.warszawa.pl). Obszary MSI nie mają oficjalnej usługi pobierania (tylko wewnętrzny backend portalu), więc zarchiwizować dane i rozważyć formalny wniosek o udostępnienie; zapas: OSM admin_level=10.
2. **Kraków – licencja:** dane MSIP są niekomercyjne. Wersja OSM ma tę samą geometrię na ODbL. Ostrożniej: zapytać UMK o zgodę na ponowne wykorzystanie (usuwa wątpliwość, czy odrys w OSM był dopuszczalny).
3. **Dawne dzielnice Wrocławia i Poznania** są zniesione formalnie, ale wyszukiwane („Krzyki”, „Jeżyce”). Granice są rekonstrukcją z osiedli – opisywać jako „dawna dzielnica (suma osiedli)”.
4. **Gdańsk – osiedla:** brak poligonów; prototyp Voronoi z punktów OSM daje błędne etykiety (np. „Maćkowy” obejmuje Gdańsk Południe). Potrzebna kuratorowana lista ok. 40–50 osiedli rysowana po ulicach. Gdańsk nie jest w MVP, więc nie blokuje.
5. **Te same nazwy na dwóch poziomach** (Kraków: Bronowice, Czyżyny…; Gdańsk: Jasień, Oliwa…; Warszawa/Kraków/Wrocław: Stare Miasto) – schemat URL musi rozróżniać poziom, np. `/krakow/dzielnica/bronowice/` vs `/krakow/osiedle/bronowice/` lub osiedle pod dzielnicą.
6. **Nazwy urzędowe vs potoczne:** długie nazwy złożone (Wrocław „Gądów-Popowice Południowe”, Poznań „Ostrów Tumski-Śródka-Zawady-Komandoria”), nazwy MSI nieznane mieszkańcom (Warszawa „Czyste”, „Szamoty”), brak popularnych nazw (Morena, Salwator, Gocław, Kabaty). Potrzebna tabela aliasów do tytułów i treści.
7. **Małe obszary:** 8–39 obszarów na miasto ma <20 transakcji (peryferie, lasy, lotniska) – bez strony lub `noindex` + dane dzielnicy.
8. **Reguła czyszczenia – do zmiany:** mieszkanie sprzedane razem z garażem/miejscem postojowym w jednej transakcji jest dziś odrzucane. Reguła „transakcja wielolokalowa OK, jeśli zawiera dokładnie jeden lokal mieszkalny z własną `LOK_CENA_BRUTTO`” odzyskuje: Kraków +6,2%, Wrocław +3,9%, Poznań +15,4%, Gdańsk +8,7% czystych transakcji.

## Następne kroki
1. Decyzje 1–2 (Warszawa, Kraków) przed publikacją.
2. Tabela aliasów nazw dla MVP (Kraków, Wrocław, Warszawa).
3. Model danych Django/PostGIS: `Area` (miasto/dzielnica/osiedle, geometria, parent, źródło, licencja, aliasy), transakcje z przypisaniem przestrzennym, reguła czyszczenia z pkt 8.
