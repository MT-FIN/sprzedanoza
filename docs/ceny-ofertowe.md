# Ceny ofertowe deweloperów (aplikacja `offers`)

Zbieranie cenników deweloperów dla Krakowa, żeby zbudować historię cen. **Na stronie nic z tego jeszcze nie pokazujemy.**

## Stan (24.12.2026): zbieranie nie działa na serwerze
VPS (85.214.12.197) nie może połączyć się z dane.gov.pl ani www.gov.pl (timeout; geoportal.gov.pl działa), z komputera lokalnego portal działa.
Timer `sprzedanoza-offers` jest wyłączony. Do decyzji: pobieranie z komputera użytkownika i wysyłanie wyników na serwer albo prośba do portalu o dostęp.
Portal trzyma pliki z poprzednich dni, więc część historii da się uzupełnić wstecz.

## Źródło
- [dane.gov.pl](https://dane.gov.pl): deweloperzy muszą codziennie publikować ceny oferowanych mieszkań. Licencja prawie zawsze CC0 1.0 (pole `Source.license`; część zbiorów ma CC BY 4.0 – przy publikacji podać autora).
- Od 11.11.2026 obowiązuje wspólny układ (48 kolumn), ale trafiają się jeszcze starsze pliki. Czytamy CSV, XLSX, XML i JSON; nie czytamy starego XLS.
- Listę plików zbioru bierzemy z `catalog/dataset/{id}.jsonld`. Zwykły adres `/datasets/{id}/resources` w grudniu 2026 zwracał błąd.
- Pliki bywają przekierowane na serwery deweloperów, dlatego pobieramy tylko z publicznych adresów, z limitem rozmiaru i czasu.

## Jak działa
Timer `sprzedanoza-offers` (codziennie o 18:00) uruchamia `deploy/update_offers.sh` → `manage.py update_offers`:
1. w niedzielę odświeża listę deweloperów z całego kraju (`discover_offers`),
2. wczytuje najnowszy cennik każdego zbioru z ofertami w miastach z `OFFERS_CITIES`,
3. sprawdza do 300 nieznanych zbiorów, najpierw firm z siedzibą w Krakowie. Tak znajdujemy inwestycje firm z innych miast.

Oryginały plików leżą w `/srv/sprzedanoza/offers/RRRRMMDD/` (nie ma ich w kopii bazy). Stan zbiorów: panel admina → Sources.
Powiadomienia o błędach: opcjonalnie `HC_OFFERS_URL` w `.env` (healthchecks.io).

## Zasady odczytu
- **Data zmiany ceny** to dzień udostępnienia pliku, w którym ją zauważyliśmy. Daty wpisane w plikach bywają datą wygenerowania pliku.
- **`gone_on` znaczy „zniknęło z cennika”, a nie „sprzedane”.** Ustawiamy po 2 kolejnych plikach bez mieszkania. Gdy naraz znika ponad połowa oferty, czekamy na trzeci taki plik.
- **Zmiana numeracji lokali:** pary o tej samej, niepowtarzalnej cenie traktujemy jako to samo mieszkanie.
- Pomijamy garaże, komórki, pozycje poniżej 15 m² (wyliczone z cen) i lokale bez numeru (`Source.n_no_id`).
- Zamienione współrzędne poprawiamy, a położone poza miastem odrzucamy.
