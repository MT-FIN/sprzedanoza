# Ceny ofertowe deweloperów (aplikacja `offers`)

Zbieranie cenników deweloperów dla Krakowa, żeby zbudować historię cen. **Na stronie nic z tego jeszcze nie pokazujemy.**

## Stan: pobiera komputer użytkownika, serwer dostaje wynik
VPS (85.214.12.197) nie może połączyć się z dane.gov.pl ani www.gov.pl (timeout; geoportal.gov.pl działa). Prośba o dostęp: kontakt@dane.gov.pl.
Do tego czasu zadanie Harmonogramu Windows „SprzedanoZa - ceny ofertowe” (codziennie o 12:00, a po przerwie przy najbliższej okazji) uruchamia `scripts/offers/daily.sh`:
1. w WSL `scripts/offers/fetch.sh`: lokalna baza, `update_offers`, `export_offers`,
2. przez SSH `import_offers` na serwerze: zastępuje tam całość w jednej transakcji i odrzuca plik ucięty albo z ponad połową ofert mniej.

**Baza lokalna jest źródłem prawdy, serwer ma jej kopię** (objętą codzienną kopią zapasową). Zadanie używa kodu z katalogu roboczego repozytorium.
Założenie zadania: `scripts/offers/install_task.ps1`. Log: `data/raw/offers/daily.log`.
Po odblokowaniu serwera: wyłączyć zadanie w Windows i włączyć na serwerze `sprzedanoza-offers.timer` (także w `deploy/deploy.sh`).

## Źródło
- [dane.gov.pl](https://dane.gov.pl): deweloperzy muszą codziennie publikować ceny oferowanych mieszkań. Licencja prawie zawsze CC0 1.0 (pole `Source.license`; część zbiorów ma CC BY 4.0 – przy publikacji podać autora).
- Od 11.11.2026 obowiązuje wspólny układ (48 kolumn), ale trafiają się jeszcze starsze pliki. Czytamy CSV, XLSX, XML i JSON; nie czytamy starego XLS.
- Portal chwilami nie wydaje świeżych plików (25.12.2026 12:00–12:30: HTTP 302 dla 94 zbiorów, później poprawnie). Pod koniec przebiegu zbiory z błędem przejściowym pobieramy drugi raz (`Druga próba` w logu); zaległe dni i tak uzupełnia następny przebieg.
- Uśpienie komputera wstrzymuje pobieranie, po wybudzeniu idzie ono dalej (25.12.2026: 10 h zamiast ok. 45 min). Blokady usypiania nie ma – decyzja użytkownika.
- Listę plików zbioru bierzemy z `catalog/dataset/{id}.jsonld`. Zwykły adres `/datasets/{id}/resources` w grudniu 2026 zwracał błąd.
- Pliki bywają przekierowane na serwery deweloperów, dlatego pobieramy tylko z publicznych adresów, z limitem rozmiaru i czasu.

## Jak działa
`manage.py update_offers`:
1. raz w tygodniu odświeża listę deweloperów z całego kraju (`discover_offers`),
2. wczytuje cenniki każdego zbioru z ofertami w miastach z `OFFERS_CITIES`: wszystkie dni od ostatniego wczytania (do 60), a przy pierwszym razie od `OFFERS_HISTORY_FROM` (11.11.2026, początek wspólnego formatu),
3. sprawdza do 300 nieznanych zbiorów, najpierw firm z siedzibą w Krakowie. Tak znajdujemy inwestycje firm z innych miast.

Oryginały plików leżą na komputerze w `data/raw/offers/RRRRMMDD/` (poza gitem i kopią bazy). Stan zbiorów: panel admina → Sources.
Powiadomienia o błędach: opcjonalnie `HC_OFFERS_URL` w `.env` (healthchecks.io).

## Zasady odczytu
- **Data zmiany ceny** to dzień udostępnienia pliku, w którym ją zauważyliśmy. Daty wpisane w plikach bywają datą wygenerowania pliku.
- **`gone_on` znaczy „zniknęło z cennika”, a nie „sprzedane”.** Ustawiamy po 2 kolejnych plikach bez mieszkania. Gdy naraz znika ponad połowa oferty, czekamy na trzeci taki plik.
- **Zmiana adresu lub numeracji:** to samo mieszkanie poznajemy po numerze lokalu, a potem po niepowtarzalnej cenie. Czego nie da się dopasować przy zmianie całego cennika, dostaje `renumbered=True` i nie liczy się jako zniknięcie.
- **Zniknięcia z listopada 2026 są niepewne** (firmy przechodziły wtedy na nowy format). Do statystyk brać je dopiero od grudnia.
- **Po poprawce odczytu:** `OFFERS_RAW_DIR=$PWD/data/raw/offers manage.py rebuild_offers` liczy całą historię od nowa z zapisanych plików (ok. 1 minuty), potem `daily.sh`.
- Pomijamy garaże, komórki, pozycje poniżej 15 m² (wyliczone z cen) lub 5 tys. zł/m² i lokale bez numeru (`Source.n_no_id`).
- Zamienione współrzędne poprawiamy, a położone poza miastem odrzucamy.
