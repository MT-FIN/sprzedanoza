# Środowisko deweloperskie

Lokalnie wszystko działa w WSL (Ubuntu) w środowisku **micromamba „seo”** z conda-forge: Python 3.13, Django 6.1, PostgreSQL 17, PostGIS 3.6, GDAL 3.11. Nie wymaga uprawnień administratora ani `sudo`. Pliki projektu zostają na dysku Windows (`/mnt/c/...`).

## Pierwsze uruchomienie (już zrobione 5.12.2026)
```bash
# w WSL
curl -Ls https://micro.mamba.pm/api/micromamba/linux-64/latest -o /tmp/mm.tar.bz2
python3 -c "import tarfile,os; tarfile.open('/tmp/mm.tar.bz2','r:bz2').extract('bin/micromamba', os.path.expanduser('~/.local'), filter='data')"
MAMBA_ROOT_PREFIX=~/micromamba ~/.local/bin/micromamba create -y -n seo -c conda-forge \
  python=3.13 postgresql=17 postgis gdal geos proj pyproj "django>=5.2" "psycopg>=3.2" psycopg-c shapely pip
```
Usunięcie całości: `rm -rf ~/micromamba ~/.local/bin/micromamba ~/pgdata ~/pgdata.log`.

## Codzienna praca
```bash
bash scripts/dev/wsl_db.sh start      # baza (klaster w ~/pgdata, rola/baza "seo", rozszerzenie postgis)
bash scripts/dev/manage.sh migrate
bash scripts/dev/manage.sh test rcn
bash scripts/dev/manage.sh createsuperuser
bash scripts/dev/manage.sh runserver 0.0.0.0:8000   # admin: http://localhost:8000/admin/
```
Z Windows (Git Bash): `MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- bash /mnt/c/Users/finitec/Documents/GitHub/SEO/scripts/dev/manage.sh <komenda>`.

## Import miasta (przykład: Kraków)
```bash
M=scripts/dev/manage.sh
bash $M load_areas data/boundaries/krakow_dzielnica_osm.geojson --city krakow --city-name Kraków --teryt 1261 \
     --kind dzielnica --dataset osm --dataset-name OpenStreetMap --licence ODbL-1.0 \
     --attribution "© OpenStreetMap contributors" --publication-allowed
bash $M load_areas data/boundaries/krakow_osiedle_osm_sim.geojson --city krakow --kind osiedle --dataset osm
bash $M load_prg_addresses --city krakow          # ulice + punkty adresowe PRG (OGC API, ~1,5 min pobieranie)
bash $M fetch_rcn --teryt 1261 --city krakow      # pierwszy raz: cała historia; potem ostatnie 12 mies.
bash $M normalize_rcn --teryt 1261
bash $M geocode_units --city krakow
bash $M assign_areas --city krakow
bash $M refresh_feed_months --teryt 1261
bash $M compute_stats --city krakow
bash $M refresh_pages --city krakow
```
Kolejność ma znaczenie: geokodowanie i przypisanie obszarów po normalizacji; statystyki po `refresh_feed_months` (potrzebne kompletne miesiące i `data_until`).

## Import Warszawy (14.12.2026, lokalnie)
```bash
bash $M load_areas data/boundaries/warszawa_dzielnica_prg.geojson --city warszawa --city-name Warszawa --teryt 1465 \
     --kind dzielnica --dataset prg-jednostki --dataset-name "PRG – jednostki ewidencyjne (GUGiK)" \
     --licence "otwarte dane GUGiK" --attribution "Granice dzielnic: PRG (GUGiK)" --publication-allowed
bash $M load_areas data/boundaries/warszawa_osiedle_osm10.geojson --city warszawa --kind osiedle --dataset osm
bash $M load_locatives --city warszawa
# dalej jak dla Krakowa: load_prg_addresses, split_streets --city warszawa, fetch_rcn --teryt 1465, normalize_rcn,
# geocode_units, assign_areas,
# refresh_feed_months, compute_stats, refresh_pages
```
Wynik: 191 696 lokali pobranych (źródło zlicza 514 662; 2017–2020 prawie puste w WFS), 144 280 czystych, dane do
31.05.2026 (opóźnienie zasilania ok. 6 mies.), geokodowanie 99,9% (mediana 15 m), 635 szkiców: miasto 1,
dzielnice 18, osiedla 107, ulice 509. Granice osiedli: OSM admin_level=10 (decyzja 14.12.2026 – bez zgłoszenia do UM).
`split_streets` (po każdym `load_prg_addresses`): ulice Wesołej i Ursusa mają w PRG ten sam kod co ulice w centrum – części oddalone o > 3,5 km dostają osobny rekord (`part`), adres z dzielnicą i frazę „przy ul. Wspólnej w Wesołej”.
PRG Warszawy podaje typ w nazwie ulicy („ulica Prosta”) – etykiety i adresy stron go pomijają (`strip_street_type`).

## Wynik importu Krakowa (5.12.2026)
| Etap | Wynik | Czas |
|---|---|---|
| obszary | 18 dzielnic (OSM), 105 obszarów SIM (OSM) | – |
| PRG | 2660 ulic, 70 386 punktów adresowych | 11 min (przed poprawką transformacji; teraz ~2 min) |
| fetch_rcn | 112 941 lokali (źródło zlicza 369 079 – WFS wydaje 30,6%) | ~15 min |
| normalize_rcn | 105 993 transakcji, 86 794 czystych lokali | – |
| refresh_feed_months | 66 kompletnych miesięcy: IV 2021 – IX 2026, bez luk | <1 min |
| geocode_units | 100% w promieniu 150 m, mediana 13 m, P99 51 m; ulica zgodna z adresem RCN w 97,6% | 18 s |
| assign_areas | 100% osiedle i dzielnica | 35 s |
| compute_stats | 2805 statystyk (R12 246, R24 419, Q 1178, Y 962) | 27 s |
| refresh_pages | 341 szkiców: miasto 1, dzielnice 18, osiedla 64/105, ulice 258 | 5 s |

Kontrola: mediana R12 (X 2025 – IX 2026) 14 983 zł/m² (pierwotny 15 098, wtórny 14 809), n = 13 732; od Starego Miasta 19 759 do Wzgórz Krzesławickich 11 404. W latach 2022–2023 rynek pierwotny tańszy od wtórnego – akty notarialne z odbioru odzwierciedlają ceny z umów deweloperskich sprzed 1–3 lat (uwzględnić w opisach na stronach).

## Uwagi
- **WSL zatrzymuje maszynę (i PostgreSQL – „smart shutdown”), gdy nie działa żaden proces z Windows.** Przy dłuższej pracy uruchomić w osobnym oknie `wsl -d Ubuntu -- sleep infinity` albo ustawić `vmIdleTimeout` w `%UserProfile%\.wslconfig`; po przerwie `bash scripts/dev/wsl_db.sh start`.
- Szybkie zapytania: `bash scripts/dev/sql.sh "SELECT count(*) FROM rcn_unit"`.
- `micromamba run pg_ctl start` zawiesza się (serwer dziedziczy stdout) – dlatego `wsl_db.sh` woła binaria środowiska bezpośrednio.
- Git Bash przerabia ścieżki `/mnt/c/...` przekazywane do `wsl` – używać `MSYS_NO_PATHCONV=1`.
- Produkcja: ten sam kod na VPS z PostgreSQL/PostGIS z pakietów systemowych albo w Dockerze.

## Import Wrocławia (15.12.2026)
```bash
bash $M load_areas data/boundaries/wroclaw_dzielnica_um-osiedla.geojson --city wroclaw --city-name Wrocław --teryt 0264 \
     --kind dzielnica --historical --dataset um-wroclaw-dzielnice --dataset-name "Dawne dzielnice Wrocławia – suma osiedli (Geoportal Wrocławia)" \
     --licence "Geoportal Wrocławia: brak ograniczeń" --attribution "Dawne dzielnice: suma osiedli z Geoportalu Wrocławia" \
     --url "https://geoportal.wroclaw.pl" --publication-allowed
bash $M load_areas data/boundaries/wroclaw_osiedle_um.geojson --city wroclaw --kind osiedle --dataset um-wroclaw \
     --dataset-name "Granice osiedli – Geoportal Wrocławia (uchwała XX/419/16)" --licence "Geoportal Wrocławia: brak ograniczeń" \
     --attribution "Granice osiedli: Geoportal Wrocławia" --url "https://geoportal.wroclaw.pl" --publication-allowed
bash $M load_locatives --city wroclaw
# dalej: load_prg_addresses, split_streets, fetch_rcn --teryt 0264 --city wroclaw, normalize_rcn --teryt 0264, geocode_units,
# assign_areas, refresh_feed_months --teryt 0264, compute_stats, refresh_pages
```
Wynik: 62 458 lokali (źródło zlicza 345 351; WFS wydaje dane od II 2023), dane do 31.07.2026, geokodowanie 100% (mediana 8,7 m),
293 szkice: miasto 1, dawne dzielnice 5, osiedla 44/48, ulice 243. PRG Wrocławia ma skrót w nazwie ulicy („ul. Gazowa”) –
`load_prg_addresses` go rozpoznaje (`street_name_prefix`).

## Import Poznania (16.12.2026)

Jak Wrocław; skrypt: granice z danych Miasta Poznań (`poznan_dzielnica_osiedla-dissolve.geojson` z `--historical`, dataset `um-poznan-dzielnice`; `poznan_osiedle_poznanpl.geojson`, dataset `um-poznan`), `load_locatives --city poznan`, `load_prg_addresses`, `split_streets`, `fetch_rcn --teryt 3064 --city poznan`, `normalize_rcn --teryt 3064`, `geocode_units`, `assign_areas`, `refresh_feed_months --teryt 3064`, `compute_stats`, `refresh_pages` (wszystkie z `--city poznan`, gdzie dotyczy). Licencja (pole `licence` ma 100 znaków): „Miasto Poznań – Zarządzenie PMP 15/2017/K (bezpłatnie, także komercyjnie)”; obowiązki (źródło, czas pozyskania, informacja o przetworzeniu) – podpis mapy (`boundary_source`), stopka, metodologia. Rekordy RCN Poznania nie mają adresów (geokodowanie po położeniu) i w latach 2024–2025 często nie mają rodzaju rynku. Wyniki: `docs/przeglad-stron-poznan.md`.
