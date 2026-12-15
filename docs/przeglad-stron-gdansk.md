# Przegląd stron Gdańska (16.12.2026)

Import lokalny (16.12.2026): 169 431 lokali z RCN (usługa krajowa podaje 173 593, pobrano 97,6%), 100% dopasowanych do adresów PRG (mediana odległości 10,7 m, P90 31 m). Odrzucone: lokale niemieszkalne 31 093, sprzedaż poza wolnym rynkiem 7031, transakcje wielolokalowe 3798, udziały 2239, brak metrażu 702, cena lub metraż poza zakresem 620, brak ceny 19.

**Dane kończą się 28.02.2026** – usługa krajowa wydaje Gdańsk z opóźnieniem ok. 9,5 miesiąca (Kraków ok. 1 mies., Warszawa ok. 6). Strony uczciwie podają „Dane do 28.02.2026”, ale są najstarsze w serwisie. Do sprawdzenia: plik powiatowy RCN Gdańska z geoportal.gov.pl („Dane do pobrania” → „Dane powiatowe”), czy jest świeższy niż WFS.

Mediana R12 (III 2025 – II 2026) miasta 12 660 zł/m² (n = 8666, +5,5% r/r); pierwotny 12 061 (n 4442), wtórny 13 102 (n 4224). Rynek pierwotny tańszy od wtórnego, bo nowe inwestycje powstają głównie na południu i zachodzie (Jasień, Łostowice, Gdańsk Południe), a wtórny obejmuje drogi pas nadmorski i centrum.

Strony: 206 szkiców – miasto 1, dzielnice 32 z 35 (Krakowiec–Górki Zachodnie, Rudniki i Wzgórze Mickiewicza – za mało transakcji), ulice 173.

Granice: 35 dzielnic (jednostek pomocniczych) z Otwartych Danych Gdańsk, CC BY, stan 6.11.2024. Atrybucja w podpisie mapy, stopce i metodologii. **Gdańsk nie ma osiedli** (brak źródła granic), więc hierarchia to miasto → dzielnica → ulica. Dzielnice są małe – wielkością jak osiedla w innych miastach.

## Zmiany w kodzie przy imporcie
- „Sprawdź cenę”: korekty za metraż, piętro i trend liczone względem dzielnicy, gdy miasto nie ma osiedli (wcześniej całe miasto było jedną grupą odniesienia). Opis trendu: „w tych samych dzielnicach”.
- Strona ulicy: podpis porównania „ulica 24 mies., dzielnica 12 mies.” bez osiedla, gdy go nie ma.
- Odmiana alej: „przy al. Grunwaldzkiej” (wcześniej „przy al. Grunwaldzka”); dotyczy też al. Krakowskiej, Wilanowskiej i Wyścigowej w Warszawie, al. Kijowskiej w Krakowie, al. Śliwowej we Wrocławiu. Rzeczowniki w dopełniaczu (al. Wyzwolenia, Zjednoczenia) i nazwy własne (ul. Mangalia) bez zmian.

## A. Ulice zdominowane przez jeden adres
25 z 173 (≥ 90%: 5 – Jaglana, Gałczyńskiego, Łamana, Hemara, św. Barbary). Każda ma notkę w nagłówku. Rekomendacja jak w pozostałych miastach: zatwierdzić z notką.

## B. Najważniejsze strony
- [ ] /gdansk/ (8666 transakcji)
- [ ] /gdansk/dzielnica/srodmiescie/ (673)
- [ ] /gdansk/dzielnica/wrzeszcz-gorny/ (419)
- [ ] /gdansk/dzielnica/jasien/ (1153, najwięcej transakcji)
- [ ] /gdansk/dzielnica/oliwa/ (199)

## C. Nietypowe dane (wyjaśnione)
- **Pas nadmorski, apartamenty:** /gdansk/ulica/bursztynowa/ (35 555 zł/m²), /wypoczynkowa/ (31 622), /nadmorski-dwor/ (25 085) – Jelitkowo i Brzeźno.
- **Wyspa Spichrzów i Stocznia:** /lakowa/ (22 549), /stara-stocznia/ (22 447), /kamienna-grobla/ (22 347), /szafarnia/ (20 282).
- **Drogie dzielnice:** Aniołki 18 662 (86 transakcji, nowe inwestycje przy centrum), Siedlce, Brzeźno, Oliwa – +34–47% wobec miasta.
- **Al. Grunwaldzka** (12 763 zł/m², −18% wobec Wrzeszcza Górnego): 2% rynku pierwotnego wobec 54% w dzielnicy – blok „Co wpływa na cenę” to wyjaśnia.

## Zatwierdzenie (16.12.2026)

- Kontrola tekstów wszystkich 206 stron na serwerze: bez trafień.
- Przegląd w przeglądarce: miasto, Wrzeszcz Górny, al. Grunwaldzka, ul. Jaglana (notka 96% spod jednego adresu), ul. Bursztynowa, ul. Starowiejska, ul. Mariana Hemara.
- Nazwy jednowyrazowe z końcówką -ana (ul. Jaglana) zostają w mianowniku po skrócie – zgodnie z zasadą „odmieniamy tylko pewne końcówki”.
- Zatwierdzono 206 stron (bez zablokowanych). Gdańsk publiczny: strona główna, „Sprawdź cenę”, mapa strony (1682 adresy).

## Świeższe źródło danych

- Krajowy WFS GUGiK: 0 rekordów lokali dla TERYT 2261 po 28.02.2026 (sprawdzone 16.12.2026). Pliki GeoPackage z geoportal.gov.pl pochodzą według GUGiK z tego samego zbioru.
- Miasto Gdańsk publikuje **co tydzień** cały RCN w GML w Otwartych Danych Gdańsk (CKAN `ckan.multimediagdansk.pl`, zbiór `rejestr-cen-nieruchomosci`). Ostatni plik: `RCN_MGdansk_15122026.zip`, 263 MB, z 15.12.2026.
- Import wymaga osobnego czytnika GML (schemat RCN z rozporządzenia) zamiast WFS; do decyzji.
