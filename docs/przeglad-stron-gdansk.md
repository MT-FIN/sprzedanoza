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
- Import z pliku miejskiego (18.12.2026): polecenie `import_rcn_gml` (`src/rcn/gml.py`), źródło ustawione w `Feed.gml_dataset`; cotygodniowe `update_feeds` dla Gdańska pobiera najnowszy plik zamiast WFS (gdy plik się nie zmienił – pomija).
  - Plik 15.12.2026: 178 050 transakcji, 181 350 lokali w transakcjach; kody słowników 1:1 z tekstami WFS (sprawdzone na 169 185 wspólnych rekordach), współrzędne EPSG:2177 → 2180 zgodne z WFS co do milimetra.
  - Lokalnie po imporcie: 181 590 lokali, geokodowanie 100%, **dane do 30.09.2026** (październik niepełny), R12: 10 730 transakcji, mediana 13 177 zł/m² (pierwotny 12 905, wtórny 13 430).
  - Strony: +25 ulic; 8 ulic spadło poniżej 20 transakcji w oknie 24 mies. (Fundamentowa, Życzliwa, Potokowa, Aleksandra Dulina, Warneńska, Karola Szymanowskiego, Antoniego Madalińskiego, Kadmowa) – zatwierdzone znikają publicznie same, wrócą po przekroczeniu progu.
  - Podpis przy dacie na stronach Gdańska: „RCN (Otwarte Dane Gdańsk)”; zdanie w metodologii.
- Adresy dzielnic z półpauzą w nazwie miały sklejone słowa (`pieckimigowo`). Migracja `geo.0004_dash_slugs` poprawia slugi (także dopisek dzielnicy w slugu ulicy Pokładowa), `refresh_pages` przenosi strony pod nowy adres z zachowanym statusem, a stary adres przekierowuje 301.

## Nowe ulice po imporcie z pliku GML (zatwierdzone 21.12.2026)

25 nowych stron ulic (próg 20 transakcji w R24 po dołożeniu danych III–IX 2026). Skan tekstów bez uwag,
mediany wiarygodne (8,8–24,1 tys. zł/m²). Ulice zdominowane przez jeden adres mają automatyczny dopisek
o koncentracji: Janusza Kusocińskiego 96%, Szczęśliwa 86%, Stępkarska 84%, Subisława 73%, Niska 65%.
Szczęśliwa, Niska, Głęboka i Bzowa mają ręczną odmianę w nagłówku („przy ul. Szczęśliwej”, 21.12.2026,
`Street.title_phrase`); tytuł strony bez zmian („ul. Szczęśliwa”). 8 ulic spadło poniżej progu i zniknęło z widoku
publicznego (Fundamentowa, Życzliwa, Potokowa, Aleksandra Dulina, Warneńska, Karola Szymanowskiego,
Antoniego Madalińskiego, Kadmowa). Sitemap: 1699 adresów.
