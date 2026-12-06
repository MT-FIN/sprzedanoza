# Decyzja: dwa projekty pilotażowe (5 grudnia 2026)

## 1. Portal nieruchomości (Evergreen + programmatic SEO, PL) – ok. 70% zasobów
- Rdzeń: ceny transakcyjne z Rejestru Cen Nieruchomości (bezpłatny od II 2026) – strony miasto → dzielnica → osiedle/ulica, mediana zł/m², trendy kwartalne, liczba transakcji.
- Narzędzia: kalkulator raty i zdolności kredytowej, koszty zakupu (PCC, notariusz, prowizje), opłacalność najmu.
- Monetyzacja: AdSense (finanse), afiliacja kredytów hipotecznych, później lead gen.
- Zasady: strona powstaje tylko tam, gdzie jest dość transakcji (próg do ustalenia, np. ≥20 w okresie); dane agregowane do poziomu ulicy/osiedla, bez wskazywania pojedynczych lokali.
- Stack: Django + PostgreSQL/PostGIS (zgodnie z kompetencjami), renderowanie po stronie serwera z cache.
- Kroki: (1) walidacja danych RCN dla 5–10 dużych miast, (2) model danych i szablony, (3) MVP: 1–3 miasta + narzędzia, (4) rozszerzanie o kolejne powiaty.

## 2. Serwis o GTA VI na PC (Trend, EN) – ok. 20% zasobów
- Data wersji PC niepotwierdzona (prawdopodobnie 2027). Do ogłoszenia daty – minimalny nakład.
- Domena neutralna (bez znaków towarowych „GTA”/„Rockstar”), np. serwis o ustawieniach i wydajności portów PC – działa też po GTA (kolejne porty, np. God of War Laufey).
- Przed premierą: „wszystko, co wiemy”, wymagania, narzędzie „czy mój komputer uciągnie” (baza GPU/CPU → programmatic SEO po ogłoszeniu wymagań).
- Okno premiery: najlepsze ustawienia, naprawa problemów, mody, porównania wydajności, PC vs konsole.
- Monetyzacja: reklamy (później sieć premium), afiliacja sprzętu (Amazon US).
- Wyzwalacz: ogłoszenie daty PC → przejście w tryb intensywny (start najpóźniej 6 tygodni przed premierą).

## Otwarte kwestie
- Waluta i źródło ruchu w case'ie GTA VI znajomego.
- Weryfikacja słów kluczowych (Senuto/Ahrefs) dla nieruchomości.
