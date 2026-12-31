# Ceny ofertowe deweloperów (aplikacja `offers`)

Zbieranie cenników deweloperów dla Krakowa, żeby zbudować historię cen. **Na stronie nic z tego jeszcze nie pokazujemy.**

## Stan: pobiera serwer (od 31.12.2026)
Timer `sprzedanoza-offers` uruchamia codziennie ok. 18:00 `deploy/update_offers.sh` (`update_offers`, ok. 1 godziny). Po błędzie ponawia po 2 godzinach, najwyżej 3 uruchomienia.
Log: `journalctl -u sprzedanoza-offers`. **Baza na serwerze jest źródłem prawdy**, objęta codzienną kopią zapasową.

Do 31.12.2026 dane.gov.pl nie przyjmował połączeń z VPS (timeout), dlatego pobierało zadanie Windows „SprzedanoZa - ceny ofertowe”. Po zgłoszeniu do kontakt@dane.gov.pl połączenie działa, ale portal nie potwierdził, że na stałe.
Próba z 31.12.2026: 215 z 216 znanych zbiorów, 56 minut, 157 MB pamięci, wszystkie 13 553 ceny zgodne z komputerem.

### Powrót na komputer (gdyby blokada wróciła)
Zadanie Windows jest wyłączone, ale nie usunięte. `scripts/offers/daily.sh` **zastępuje oferty na serwerze lokalnymi**, więc kolejność jest ważna:
1. na serwerze `systemctl disable --now sprzedanoza-offers.timer` i usunąć go z `deploy/deploy.sh`,
2. na serwerze `export_offers`, plik wczytać lokalnie przez `import_offers`,
3. włączyć zadanie: `Enable-ScheduledTask -TaskName "SprzedanoZa - ceny ofertowe"`.

## Źródło
- [dane.gov.pl](https://dane.gov.pl): deweloperzy muszą codziennie publikować ceny oferowanych mieszkań. Licencja prawie zawsze CC0 1.0 (pole `Source.license`; część zbiorów ma CC BY 4.0 – przy publikacji podać autora).
- Od 11.11.2026 obowiązuje wspólny układ (48 kolumn), ale trafiają się jeszcze starsze pliki. Czytamy CSV, XLSX, XML i JSON; nie czytamy starego XLS.
- Portal chwilami nie wydaje świeżych plików (25.12.2026 12:00–12:30: HTTP 302 dla 94 zbiorów, później poprawnie). Pod koniec przebiegu zbiory z błędem przejściowym pobieramy drugi raz (`Druga próba` w logu); zaległe dni i tak uzupełnia następny przebieg.
- Listę plików zbioru bierzemy z `catalog/dataset/{id}.jsonld`. Zwykły adres `/datasets/{id}/resources` w grudniu 2026 zwracał błąd.
- Pliki bywają przekierowane na serwery deweloperów, dlatego pobieramy tylko z publicznych adresów, z limitem rozmiaru i czasu.

## Jak działa
`manage.py update_offers`:
1. raz w tygodniu odświeża listę deweloperów z całego kraju (`discover_offers`),
2. wczytuje cenniki każdego zbioru z ofertami w miastach z `OFFERS_CITIES`: wszystkie dni od ostatniego wczytania (do 60), a przy pierwszym razie od `OFFERS_HISTORY_FROM` (11.11.2026, początek wspólnego formatu),
3. sprawdza do 300 nieznanych zbiorów, najpierw firm z siedzibą w Krakowie. Tak znajdujemy inwestycje firm z innych miast.

Oryginały plików leżą na serwerze w `/srv/sprzedanoza/offers/RRRRMMDD/` (poza gitem i kopią bazy); do 31.12.2026 także na komputerze w `data/raw/offers/`. Stan zbiorów: panel admina → Sources.
Powiadomienia o błędach: opcjonalnie `HC_OFFERS_URL` w `.env` (healthchecks.io).

## Zasady odczytu
- **Data zmiany ceny** to dzień udostępnienia pliku, w którym ją zauważyliśmy. Daty wpisane w plikach bywają datą wygenerowania pliku.
- **`gone_on` znaczy „zniknęło z cennika”, a nie „sprzedane”.** Ustawiamy po 2 kolejnych plikach bez mieszkania. Gdy naraz znika ponad połowa oferty, czekamy na trzeci taki plik.
- **Zmiana adresu lub numeracji:** to samo mieszkanie poznajemy po numerze lokalu, a potem po niepowtarzalnej cenie. Czego nie da się dopasować przy zmianie całego cennika, dostaje `renumbered=True` i nie liczy się jako zniknięcie.
- **Zniknięcia z listopada 2026 są niepewne** (firmy przechodziły wtedy na nowy format). Do statystyk brać je dopiero od grudnia.
- **Po poprawce odczytu:** na serwerze, gdy pobieranie nie trwa, `rebuild_offers` z `OFFERS_RAW_DIR=/srv/sprzedanoza/offers` liczy całą historię od nowa z zapisanych plików (ok. 1 minuty).
- Pomijamy garaże, komórki, pozycje poniżej 15 m² (wyliczone z cen) lub 5 tys. zł/m² i lokale bez numeru (`Source.n_no_id`).
- Zamienione współrzędne poprawiamy, a położone poza miastem odrzucamy.
