# Przegląd stron Krakowa przed startem (9.12.2026)

Stan: 341 stron w statusie `draft` (1 miasto, 18 dzielnic, 64 osiedla, 258 ulic). Wszystkie mają ≥20 transakcji, a źródła (PRG, OSM) mają `publication_allowed`. Żadna nie ma jeszcze tekstu wprowadzenia (`intro`): strony składają się z danych i stałych szablonów.

Strony robocze widać po zalogowaniu do panelu (pasek „Podgląd”). Linki niżej działają tylko po zalogowaniu.

Automatyczne kryteria wyboru (skrypt na danych R12/R24 z produkcji):
- mediana odbiega od nadrzędnego obszaru o więcej niż 25% (dzielnice: 15%; ulice: porównanie z miastem);
- rozstęp kwartylowy powyżej 40% mediany;
- zmiana rok do roku powyżej 15%;
- typowy metraż poniżej 32 m² albo powyżej 75 m²;
- mniej niż 30 transakcji;
- osiedle obejmujące ponad 90% transakcji dzielnicy.

Flagi ma 130 z 341 stron. Większość to spodziewane różnice: centrum jest droższe, Nowa Huta tańsza, ulice mają tylko 20–29 transakcji. Do obejrzenia wybrano 29 stron, na których błąd byłby najbardziej widoczny albo dane mogą być mylące.

## A. Decyzja: osiedla-duplikaty dzielnic (2)

Strona osiedla pokazuje prawie te same transakcje co dzielnica o tej samej nazwie. To ryzyko „duplicate/thin content” w Google.

| Strona | Transakcje | Dzielnica |
|---|---|---|
| /krakow/osiedle/mistrzejowice/ | 649 | Mistrzejowice: 649 (100%) |
| /krakow/osiedle/bienczyce/ | 293 | Bieńczyce: 298 (98%) |

**Rekomendacja:** wycofać obie strony (`retired` + przekierowanie 301 na dzielnicę). Na granicy: Nowa Huta (84%), Bronowice (81%), Łęg/Czyżyny (77%). Te strony zostają, bo różnią się zakresem.

## B. Najważniejsze strony: wygląd i treść (6)

Te strony zbiorą najwięcej ruchu, więc warto przeczytać je w całości.

- [ ] /krakow/ (13 732 transakcje, mediana 14 983 zł/m²)
- [ ] /krakow/dzielnica/podgorze/ (największa, 2463)
- [ ] /krakow/dzielnica/pradnik-bialy/ (2228)
- [ ] /krakow/dzielnica/stare-miasto/ (najdroższa, 19 759 zł/m²)
- [ ] /krakow/dzielnica/nowa-huta/ (tańsza, 12 481 zł/m²)
- [ ] /krakow/dzielnica/debniki/ (1128)

## C. Nietypowe dane: czy liczby są wiarygodne (19)

Pytanie przy każdej stronie: czy wynik ma sensowne wyjaśnienie (nowa inwestycja, kamienice, szeregowce)? Czy raczej coś zaburza statystykę?

**Duży skok rok do roku.** Prawdopodobnie zmienił się skład transakcji, np. weszła nowa inwestycja.
- [ ] /krakow/dzielnica/lagiewniki-borek-falecki/: +33% r/r
- [ ] /krakow/osiedle/lagiewniki/: +45% r/r, 32 transakcje
- [ ] /krakow/osiedle/tonie/: +44% r/r
- [ ] /krakow/osiedle/cegielniana/: +30% r/r
- [ ] /krakow/osiedle/wesola-i/: −32% r/r, rozrzut 52%, 28 transakcji

**Bardzo tanio jak na Kraków.** Do sprawdzenia, czy nie są to segmenty, domy w zabudowie szeregowej albo lokale do remontu.
- [ ] /krakow/ulica/niebyla/: 7 099 zł/m² (−53% wobec miasta)
- [ ] /krakow/ulica/generala-franciszka-paszkowskiego/: 7 538 zł/m²
- [ ] /krakow/ulica/kantorowicka/: 8 956 zł/m²
- [ ] /krakow/ulica/tadeusza-wazewskiego/: 8 698 zł/m², typowy metraż 131 m²
- [ ] /krakow/osiedle/przewoz/: 10 887 zł/m² (−31% wobec dzielnicy)

**Bardzo drogo.** Prawdopodobnie prawdziwe (kamienice, apartamenty), warto potwierdzić.
- [ ] /krakow/ulica/sw-sebastiana/: 30 272 zł/m² (2× miasto)
- [ ] /krakow/osiedle/stradom/: 29 604 zł/m², rozrzut 41%
- [ ] /krakow/osiedle/male-blonia/: 22 489 zł/m²

**Nietypowy metraż albo rozrzut.**
- [ ] /krakow/ulica/aleja-ignacego-daszynskiego/: typowy metraż 29 m² (mikroapartamenty?)
- [ ] /krakow/osiedle/wola-justowska/: typowy metraż 92 m²
- [ ] /krakow/osiedle/nowy-swiat/: rozrzut 57% mediany
- [ ] /krakow/ulica/smolensk/: rozrzut 51%, 28 transakcji

**Na progu 20 transakcji.** Próbka, jak wygląda strona z minimalną liczbą danych.
- [ ] /krakow/osiedle/witkowice/: 20 transakcji, typowy metraż 84 m²
- [ ] /krakow/osiedle/stare-miasto/: 22 transakcje (dzielnica ma 635)

## D. Strony stałe (2)

- [ ] /polityka-prywatnosci/: przed startem warto, żeby przeczytał ją prawnik
- [ ] /kontakt/

Kalkulatory i metodologia zostały sprawdzone przy wdrożeniu.

## Po przeglądzie

1. Strony z sekcji A, które mają zniknąć: wycofuje Claude (status `retired`, przekierowanie 301 na dzielnicę).
2. Strony, które budzą wątpliwości: zostają w `draft`.
3. Pozostałe zatwierdza właściciel w panelu. Na liście stron filtr „status: draft”, „zaznacz wszystkie”, akcja „Zatwierdź zaznaczone strony”.
4. Strony nie pojawią się w Google przed startem (`SITE_PUBLIC=1`): do tego czasu cały serwis ma noindex i blokadę w robots.txt.
