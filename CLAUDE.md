# Projekt: sieć serwisów contentowych (SEO + afiliacja)

Ten plik jest kontekstem dla Claude Code. Opisuje ustalenia z rozmów na claude.ai (projekt „Biznes plan”, grudzień 2026).
Szczegóły są w folderze `docs/`.

## Cel biznesowy
- Portfolio tematycznych serwisów zarabiających na reklamach (AdSense, później sieci premium) i afiliacji.
- Cel: 5–10 tys. zł zysku miesięcznie (realnie w 24–36 miesięcy, bez gwarancji).
- Budżet operacyjny: maks. 1000 zł/mies. (plan: ok. 800 zł).
- Model: AI + automatyzacja, człowiek zatwierdza publikacje na starcie.
- Podział zasobów 70/20/10: evergreen / trendy / eksperymenty.

## Decyzja: dwa projekty pilotażowe (5.12.2026)

### 1. Portal nieruchomości (PL, evergreen + programmatic SEO) – ok. 70%
- **Nazwa i domena: SprzedanoZa.pl** (sprzedanoza.pl, decyzja 6.12.2026). Brief dla Claude Design: `docs/brief-design.md`.
- Rdzeń: ceny transakcyjne z Rejestru Cen Nieruchomości (RCN, bezpłatny od 13.02.2026, pobieranie z geoportal.gov.pl: „Dane do pobrania” → „Dane powiatowe” → RCN/Transakcje).
- Strony: miasto → dzielnica → osiedle/ulica: mediana zł/m², trend kwartalny, liczba transakcji, porównania.
- Narzędzia: rata i zdolność kredytowa, koszty zakupu (PCC, notariusz, prowizja), opłacalność najmu.
- Monetyzacja: AdSense (finanse), afiliacja kredytów hipotecznych, później lead gen.
- Zasady:
  - Strona powstaje tylko przy wystarczającej liczbie transakcji (np. ≥20 w okresie) – ochrona przed „scaled content abuse”.
  - Dane agregowane do poziomu ulicy/osiedla, bez pojedynczych lokali.
- Stack: Django + PostgreSQL/PostGIS, renderowanie po stronie serwera z cache.
- Kolejne kroki:
  1. Walidacja danych RCN dla 5–10 dużych miast (kompletność, adresy, liczba transakcji). Wstępna zrobiona dla 6 miast: `docs/walidacja-rcn-2026-12.md`, skrypty w `scripts/rcn/` (krajowy WFS GUGiK).
  2. Model danych i szablony stron. Granice dzielnic/osiedli dla 5 miast gotowe: `docs/granice-obszarow-2026-12.md`, pliki w `data/boundaries/`. Model danych: `docs/model-danych.md`, kod modeli w `src/` (geo, rcn, stats, pages).
  3. MVP: 1–3 miasta + kalkulatory. Projekt Django postawiony lokalnie (WSL + micromamba, `docs/dev-setup.md`); **Kraków zaimportowany** (5.12.2026): 86,8 tys. czystych lokali, dane IV 2021 – IX 2026, 341 szkiców stron. Usługa krajowa WFS nie wydaje starszych rekordów (Kraków przed IV 2021) – starsze dane do sprawdzenia w plikach powiatowych.
     **Serwer produkcyjny** (6.12.2026): VPS 85.214.12.197 (Berlin, Ubuntu 24.04), kod https://github.com/MT-FIN/sprzedanoza, wdrożenie `deploy/deploy.sh`, plan i stan: `docs/wdrozenie.md`. Na razie strona „Wkrótce” z noindex; dane Krakowa przeniesione.
     Cloudflare i HTTPS działają (6.12.2026).
     **Szablony stron według Claude Design** (7.12.2026): projekt i dokument przekazania w `docs/design/` (HANDOFF.md), opis wdrożenia w `docs/strony.md`.
     Strony miasta, dzielnicy, osiedla i ulicy, kalkulator raty, metodologia, wyszukiwarka, sitemap. Kod: `src/pages/` (data.py, charts.py, views.py), szablony `templates/site/`, style i fonty `static/site/`.
     Mapa dzielnic w prawdziwych granicach i kalkulatory kosztów zakupu i opłacalności najmu (8.12.2026, `src/pages/costs.py`).
     Polityka prywatności i kontakt (8.12.2026) – czekają na dane administratora w `.env`.
     Narzędzie „Sprawdź cenę mieszkania” (`/sprawdz-cene/`, opis w `docs/strony.md`).
     **Start publiczny Krakowa: 14.12.2026** (SITE_PUBLIC=1, ADS_MODE=off do akceptacji AdSense, HSTS 1 rok; kopia `.env` sprzed startu na serwerze).
     Warszawa publiczna (15.12.2026), Wrocław publiczny (15.12.2026), Poznań publiczny (16.12.2026, `docs/przeglad-stron-poznan.md`). Gdańsk publiczny (16.12.2026, `docs/przeglad-stron-gdansk.md`; 35 dzielnic bez osiedli, krajowy WFS ma Gdańsk tylko do 28.02.2026, dlatego Gdańsk zasila co tydzień plik GML RCN z Otwartych Danych Gdańsk – `import_rcn_gml`, `Feed.gml_dataset`; lokalnie dane do 30.09.2026); AdSense zweryfikowany, czeka na sprawdzenie.
     Ceny ofertowe deweloperów dla Krakowa: aplikacja `offers`, `docs/ceny-ofertowe.md`, historia od 11.11.2026; na stronie jeszcze niepokazywane. gov.pl blokuje połączenia z serwera, więc pobiera codzienne zadanie Windows na komputerze użytkownika i wysyła wynik na serwer. Przejście na serwer jest przygotowane i czeka na odpowiedź dane.gov.pl (kroki w `docs/ceny-ofertowe.md`).
  4. Rozszerzanie o kolejne powiaty.
  5. Materiały dla mediów do raportu cen (zaplanowane 23.12.2026, wstrzymane do decyzji użytkownika; wysyłka najlepiej 4–8.01.2027, wysyła użytkownik):
     Strona `/dla-mediow/` opublikowana 1.01.2027 (`src/pages/press.py`, opis w `docs/strony.md`): grafiki, tabela CSV, cytowanie, kontakt.
     informacja prasowa (ok. 1 strony), 5 wersji lokalnych, krótki e-mail do redakcji, wykres i tabela jako grafiki ze źródłem, lista redakcji z 5 miast.
     Kolejność: najpierw informacja prasowa i wersja dla Krakowa, po uwagach reszta. Podawać daty danych (Warszawa do 31.05.2026, Kraków i Gdańsk do 30.09.2026). Do ustalenia: kontakt dla prasy.

### 2. Serwis o GTA VI na PC (EN, trend) – ok. 20%
- Konsolowa premiera GTA VI: 19.11.2026. Wersja PC: data niepotwierdzona (prawdopodobnie 2027).
- Domena neutralna, bez znaków towarowych „GTA”/„Rockstar”: serwis o ustawieniach i wydajności portów PC (potem kolejne porty).
- Przed ogłoszeniem daty: minimalny nakład – „wszystko, co wiemy”, wymagania, narzędzie „czy mój komputer uciągnie” (baza GPU/CPU → programmatic SEO po ogłoszeniu wymagań).
- Okno premiery: najlepsze ustawienia, naprawa problemów, mody, porównania wydajności, PC vs konsole.
- Monetyzacja: reklamy, afiliacja sprzętu (Amazon US).
- Wyzwalacz: ogłoszenie daty PC → tryb intensywny (start najpóźniej 6 tygodni przed premierą).

## Kluczowe wnioski
- „Okno zerowej konkurencji”: w dniu premiery gry powstają nowe zapytania bez istniejących stron – liczy się szybkość, nie wiek domeny (case znajomego: ok. 2k dziennie przy GTA VI, ruch z USA, późny start, ciekawostki i pierwsze doniesienia).
- Gry dają więcej nowych zapytań niż filmy.
- AI Overviews obniżają CTR (Senuto: −19,4% w PL) – stawiamy na narzędzia i dane, nie proste artykuły.
- Google karze scaled content (aktualizacja spam w sierpniu 2026) – każda generowana strona musi mieć realną wartość.

## Arkusz z analizami
Claude Sheet: https://claude.ai/artifact/6p6nYp5wbj111V4B5v7hVP
- Karta „Nisze”: ranking 26 nisz (top: nieruchomości 81,7).
- Karta „Kalendarz premier”: 27 wydarzeń XII 2026 – 2028.
- Karta „Założenia”: wagi i metoda.
Kopię można pobrać ze strony arkusza jako .xlsx i wrzucić do `docs/`.

## Otwarte kwestie
- Waluta i źródło ruchu (Search/Discover/social) w case'ie GTA VI znajomego.
- Weryfikacja słów kluczowych (Senuto/Ahrefs) dla nieruchomości.
- Kody PKD 2025 – aktualizacja do 31.12.2026 (do ustalenia z księgową).
