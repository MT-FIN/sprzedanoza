# Ceny ofertowe deweloperów (aplikacja `offers`)

Zbieranie cenników deweloperów dla Krakowa, żeby zbudować historię cen. **Na stronie nic z tego jeszcze nie pokazujemy.**

## Stan: pobiera komputer użytkownika, serwer dostaje wynik
dane.gov.pl i www.gov.pl blokują VPS 85.214.12.197 (timeout; geoportal.gov.pl działa). Dlatego zadanie Harmonogramu Windows „SprzedanoZa - ceny ofertowe” (codziennie o 12:00, a po przerwie przy najbliższej okazji) uruchamia `scripts/offers/daily.sh`:
1. w WSL `scripts/offers/fetch.sh`: lokalna baza, `update_offers`, `export_offers`,
2. przez SSH `import_offers` na serwerze: zastępuje tam całość w jednej transakcji i odrzuca plik ucięty albo z ponad połową ofert mniej.

**Baza lokalna jest źródłem prawdy, serwer ma jej kopię** (objętą codzienną kopią zapasową). Zadanie używa kodu z katalogu roboczego repozytorium.
Założenie zadania: `scripts/offers/install_task.ps1`. Log: `data/raw/offers/daily.log`.

### Próba na serwerze 31.12.2026
Po zgłoszeniu do kontakt@dane.gov.pl połączenie chwilowo działało. Pełne pobieranie 15:18–16:15 się udało: 215 z 216 znanych zbiorów, ok. 650 plików, 157 MB pamięci, wszystkie 13 553 ceny zgodne z komputerem. O 16:40 serwer znów nie mógł się połączyć. Możliwa przyczyna (niepotwierdzona): automatyczna blokada po dużej liczbie pobrań. Portal analizuje zgłoszenie.

### Przejście na serwer (gdy portal odpowie, że blokada jest zdjęta)
Wszystko jest gotowe: `deploy/update_offers.sh`, usługa i timer `sprzedanoza-offers` (18:00), oryginały plików do 31.12.2026 w `/srv/sprzedanoza/offers`.
1. Dostosować pobieranie do limitu podanego przez portal (`--workers`, `--probe`) i sprawdzić, że połączenie utrzymuje się po pełnym pobraniu, najlepiej przez kilka dni.
2. Upewnić się, że ostatni `daily.sh` skończył się kodem 0, i wyłączyć zadanie: `Disable-ScheduledTask -TaskName "SprzedanoZa - ceny ofertowe"`. Inaczej nadpisywałoby dane z serwera.
3. Dokopiować nowe katalogi `data/raw/offers/RRRRMMDD/` do `/srv/sprzedanoza/offers`.
4. Dodać `sprzedanoza-offers.timer` do obu linii systemctl w `deploy/deploy.sh` i wdrożyć dwa razy (za pierwszym działa jeszcze stary skrypt). Timer z `Persistent=true` może ruszyć od razu.

### Powrót na komputer
1. Usunąć timer z `deploy/deploy.sh`, wdrożyć i dopiero potem na serwerze `systemctl disable --now sprzedanoza-offers.timer` (podczas pierwszego wdrożenia działa jeszcze stary skrypt i włącza timer z powrotem).
2. Jeśli serwer zebrał coś nowego: `export_offers` na serwerze i `import_offers` lokalnie.
3. `Enable-ScheduledTask -TaskName "SprzedanoZa - ceny ofertowe"`.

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
