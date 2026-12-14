# Przegląd stron Wrocławia (15.12.2026)

Import na serwerze (15.12.2026, identyczny z lokalnym): 62 458 lokali, dane II 2023 – VII 2026 (krajowa usługa WFS nie wydaje starszych rekordów), 100% dopasowanych do adresów PRG (mediana 8,7 m), 293 szkice: miasto 1, dawne dzielnice 5, osiedla 44 z 48 (Świniary, Bieńkowice, Pawłowice – za mało transakcji), ulice 243. Mediana R12 miasta 12 787 zł/m² (n = 12 014; pierwotny 12 939, wtórny 12 623).

Granice: 48 osiedli z Geoportalu Wrocławia (uchwała XX/419/16, „brak ograniczeń”, podajemy źródło); 5 dawnych dzielnic (Fabryczna, Krzyki, Psie Pole, Stare Miasto, Śródmieście) jako suma osiedli – na stronie etykieta „Dawna dzielnica” i zdanie wyjaśnienia.

Kontrola automatyczna: wszystkie strony bez błędów; tekst bez pustych wartości i powtórzeń. Flagi (kryteria jak dla Warszawy): 112 z 293 stron.

## Poprawione przed przeglądem
- **Nazwy ulic z PRG Wrocławia** mają skrót w nazwie („ul. Trzmielowicka”, „al. gen. Józefa Hallera”) – były „przy ul. ul. …” i adresy `ul-…`. Teraz skrót jest rozpoznawany przy wczytywaniu adresów. Gdy ulica i plac mają tę samą nazwę (Kościuszki, Piłsudskiego, Powstańców Śląskich, Pereca), ulica dostaje zwykły adres, a plac – dopisek dzielnicy (`tadeusza-kosciuszki-stare-miasto`).
- Typy pisane w PRG małą literą („wybrzeże Wyspiańskiego”) – pokazywane jako nazwa własna („Wybrzeże Wyspiańskiego”), bez „ul.”.
- Podpis mapy: „granice Geoportal Wrocławia”; stopka i metodologia uzupełnione.

## A. Decyzja: ulice zdominowane przez jeden adres
48 z 243 stron ulic (≥ 90%: 14, 75–89%: 21, 60–74%: 13). Każda ma notkę w nagłówku. Rekomendacja jak w Krakowie i Warszawie: zatwierdzić z notką.

## B. Najważniejsze strony
- [ ] /wroclaw/ (12 014 transakcji)
- [ ] /wroclaw/dzielnica/krzyki/ (4899)
- [ ] /wroclaw/dzielnica/fabryczna/ (3155)
- [ ] /wroclaw/dzielnica/psie-pole/ (2039, najtańsza)
- [ ] /wroclaw/dzielnica/stare-miasto/ (najdroższa, 14 146 zł/m²)

## C. Nietypowe dane
- **Bardzo drogo:** /wroclaw/osiedle/zacisze-zalesie-szczytniki/ (23 165 zł/m², +73% wobec Śródmieścia – wille i apartamenty), /wroclaw/ulica/ludomira-rozyckiego/ (23 826), /ksiecia-witolda/ (21 172), /gwiazdzista/ (18 689).
- **Tanio przy dużym metrażu** (szeregowce): /wroclaw/ulica/kardamonowa/ (7 049, 117 m²), /wojciecha-kilara/ (152 m²), /bialkowska/ (120 m²), /rafala-maszkowskiego/ (146 m²); osiedla /widawa/ (104 m²), /kowale/ (86 m²).
- **Skok rok do roku:** /wroclaw/osiedle/jagodno/ (+25%), /pilczyce-kozanow-popowice-polnocne/ (+20%), /przedmiescie-swidnickie/ (−24%), /stare-miasto/ (−21%).
- **Mało transakcji:** /wroclaw/osiedle/osobowice-redzin/ (20, na progu), /kuzniki/ (22).
- **Stare Miasto** występuje jako dawna dzielnica (810 transakcji) i osiedle (158) – to różne zakresy, nie duplikat.
