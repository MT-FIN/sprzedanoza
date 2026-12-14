# Przegląd stron Warszawy (14.12.2026)

Stan po imporcie na serwerze: 635 szkiców (miasto 1, dzielnice 18, osiedla 107, ulice 509), dane do 31.05.2026, mediana R12 miasta 15 996 zł/m² (n = 33 029). Po rozdzieleniu ulic o tej samej nazwie (niżej) zmienia się kilka stron ulic.

Kontrola automatyczna: wszystkie strony otwierają się bez błędów; tekst bez pustych wartości i powtórzeń (poza podpisem „Ulice Ulice”, który jest etykietą sekcji). Kryteria flag jak w Krakowie (`docs/przeglad-stron-krakow.md`), dla ulic porównanie z miastem z progiem 35%. Flagi ma 265 z 635 stron – głównie spodziewane różnice centrum/peryferie.

## Poprawione przed przeglądem
- **Ulice o tej samej nazwie w odległych częściach miasta.** Po przyłączeniu Wesołej (2002) i Ursusa (1977) zostały tam ulice o nazwach z centrum (Wspólna, Fabryczna, Szlachecka, Mickiewicza, Żeromskiego…). PRG daje im ten sam kod TERYT, więc strona „ul. Wspólna” mieszała Śródmieście z Wesołą (11 km). Nowe polecenie `split_streets` rozdziela części oddalone o ponad 3,5 km: część bliższa centrum zostaje pod dotychczasowym adresem, dalsza dostaje adres z dzielnicą (`/warszawa/ulica/wspolna-wesola/`) i tytuł „przy ul. Wspólnej w Wesołej”. W Warszawie 208 nowych części, 927 transakcji z poprawioną ulicą; w Krakowie bez zmian.
  - nowe strony: `/warszawa/ulica/wspolna-wesola/` (28 transakcji), `/warszawa/ulica/krokusow-wesola/` (70);
  - poniżej progu 20 po podziale (zostają szkicami, niewidoczne): `warszawska`, `szlachecka`, `fabryczna`, `krokusow`.
- **Podpis mapy dzielnic Warszawy:** „granice PRG (GUGiK)” zamiast „© OpenStreetMap” (stopka i metodologia uzupełnione).
- **Kalkulator zdolności:** tabela dzielnic z wyborem miasta; linki ze stron Warszawy otwierają ją dla Warszawy.

## A. Decyzja: ulice zdominowane przez jeden adres
108 z 509 stron ulic ma ≥ 60% transakcji spod jednego adresu (w Krakowie kilka). Każda ma w nagłówku notkę z wyjaśnieniem (reguła z 14.12). Rozkład: ≥ 90% – 36 stron, 75–89% – 37, 60–74% – 35. Przykłady: ul. Brzezek, Iławska, Hilarego Koprowskiego, Fabryki „Tewa” (100%), ul. Chmielna (84% – nowa inwestycja na Woli, nie odcinek w Śródmieściu).

**Rekomendacja:** jak w Krakowie (Niebyła, Kantorowicka) – zatwierdzić z notką. Ostrożniejsza wersja: strony z ≥ 90% zostawić w szkicach, bo to w praktyce strony jednego budynku.

## B. Najważniejsze strony: przeczytać w całości
- [ ] /warszawa/ (33 029 transakcji)
- [ ] /warszawa/dzielnica/mokotow/ (4341)
- [ ] /warszawa/dzielnica/bialoleka/ (4069, −17% wobec miasta)
- [ ] /warszawa/dzielnica/wola/ (3458, +25%, duży rozrzut)
- [ ] /warszawa/dzielnica/srodmiescie/ (21 174 zł/m²)
- [ ] /warszawa/dzielnica/zoliborz/ (najdroższa, 22 619 zł/m²)

## C. Nietypowe dane
**Skok rok do roku** (zmiana składu transakcji): /warszawa/osiedle/szamocin/ (+52%), /aleksandrow/ (+30%, 21 transakcji), /piaski/ (+27%), /czyste/ i /mirow/ (+21%).

**Bardzo drogo i duży rozrzut** (apartamentowce): /warszawa/ulica/zlota/ (32 768 zł/m², rozrzut 110%), /twarda/ (rozrzut 117%), /leona-kruczkowskiego/ (29 500, metraż 105 m²), /krochmalna/ i /chmielna/ (jedna inwestycja).

**Tanio przy dużym metrażu** (zabudowa szeregowa): /warszawa/ulica/piasta-kolodzieja/ (8 845, 112 m²), /stuletnia/ (9 129, 131 m²), /strzyglowska/ (118 m²), /szeroka/ (127 m²); osiedla /las/ (−26% wobec Wawra, 133 m²), /miedzeszyn/ (−31%), /dabrowka-szlachecka/ (−28%, 107 m²).

**Ta sama nazwa na dwóch poziomach:** osiedle Wawer (241 transakcji) w dzielnicy Wawer (5271) – nie duplikat (5%), nazwy rozróżnia nagłówek „Osiedle | Dzielnica”.

## Zatwierdzanie
W panelu: lista stron, filtr „status: draft”, ścieżka zaczyna się od `/warszawa/`, akcja „Zatwierdź zaznaczone strony” (pomija wycofane i niekwalifikujące się). Po zatwierdzeniu strony miasta Warszawa pojawi się na stronie głównej, w podpowiedziach „Sprawdź cenę” i w mapie strony.
