# Brief projektowy: SprzedanoZa.pl – portal cen mieszkań (do wklejenia w Claude Design)

## Czym jest serwis
Polski serwis z **rzeczywistymi cenami transakcyjnymi mieszkań** (nie ofertowymi) dla miast, dzielnic, osiedli i ulic, plus kalkulatory dla kupujących. Dane pochodzą z państwowego Rejestru Cen Nieruchomości (akty notarialne), są agregowane i aktualizowane co miesiąc. Nazwa serwisu: **SprzedanoZa.pl** (domena sprzedanoza.pl). Zaprojektuj logotyp tekstowy, a do tego sygnet działający jako favicon. Nazwa nawiązuje do zdania „Sprzedano za 14 983 zł/m²”, czyli do prawdziwych transakcji. Wykorzystaj ten motyw w nagłówkach („Na Zabłociu sprzedano za…”), ale nie stylizuj serwisu na aukcje ani ogłoszenia.

Główna obietnica: **„Ile naprawdę płaci się za m² na Twoim osiedlu – z aktów notarialnych, nie z ogłoszeń.”**

## Dla kogo
- Osoby kupujące mieszkanie (25–45 lat), które sprawdzają, czy cena oferty jest uczciwa, i porównują dzielnice.
- Sprzedający, którzy chcą wycenić mieszkanie.
- Inwestorzy na wynajem, którzy liczą opłacalność.
Większość ruchu przychodzi z Google, głównie z telefonów. Użytkownik wchodzi od razu na stronę konkretnego osiedla lub ulicy, a nie na stronę główną.

## Charakter i styl
- Wiarygodny, rzeczowy, „statystyczny”, ale przystępny: bliżej serwisu danych publicznych lub dobrego portalu finansowego niż portalu z ogłoszeniami.
- Najważniejsza liczba widoczna od razu, bez przewijania: mediana zł/m² z zakresem i liczbą transakcji.
- Przy każdej liczbie stoi jej źródło i data: „Dane do 30.09.2026 · 13 732 transakcje”.
- Spokojna paleta, jeden kolor akcentu, czytelna typografia z cyframi tabelarycznymi. Bez zdjęć stockowych z kluczami i uśmiechniętymi parami.
- Mobile first, lekkie strony renderowane po stronie serwera, minimum JavaScriptu. Wykresy mają być proste i czytelne na telefonie.
- Dostępność: kontrast WCAG AA. Kolor nie może być jedynym nośnikiem informacji (na mapach i wykresach dodaj etykiety).

## Twarde zasady treści
- Pokazujemy **tylko agregaty**: mediany, kwartyle, liczby transakcji. **Nigdy pojedynczych mieszkań, adresów lokali ani punktów transakcji na mapie.** Mapy pokazują wyłącznie obszary pokolorowane według mediany.
- Statystyka pojawia się dopiero przy co najmniej 10 transakcjach, a strona przy co najmniej 20. Zaprojektuj stan „za mało danych”, który odsyła do dzielnicy lub miasta.
- Rynek pierwotny i wtórny pokazujemy osobno. Dodaj krótką informację: ceny pierwotne z aktów notarialnych dotyczą często umów sprzed 1–3 lat.
- Stopka z atrybucją źródeł: „Ceny: Rejestr Cen Nieruchomości (GUGiK) · Adresy: PRG (GUGiK) · Granice: © OpenStreetMap contributors”.

## Monetyzacja (musi być w projekcie, ale nie może dominować)
- Miejsca na reklamy display (AdSense): jedno po pierwszym bloku danych, jedno w środku treści, jedno w pasku bocznym na desktopie. Każde oznaczone etykietą „Reklama”. Nie mogą przesuwać treści (stała wysokość).
- Moduł partnerski kredytów hipotecznych: kontekstowy, np. „Mieszkanie za 750 tys. zł – sprawdź ratę i porównaj oferty kredytu”, z etykietą „Partner”. Najlepiej połączony z kalkulatorem raty.

## Struktura serwisu i szablony stron
Adresy URL: `/krakow/` → `/krakow/dzielnica/podgorze/` → `/krakow/osiedle/zablocie/` → `/krakow/ulica/mysliwska/`. Wszędzie okruszki nawigacyjne: Kraków › Podgórze › Zabłocie.

### 1. Strona główna
Wyszukiwarka „Wpisz miasto, dzielnicę, osiedle lub ulicę” (z podpowiedziami) jako główny element. Pod nią kafelki miast z medianą i trendem, skróty do kalkulatorów i krótko „Skąd mamy dane”.

### 2. Strona miasta (np. Kraków)
- Nagłówek: „Ceny mieszkań w Krakowie – transakcje, nie oferty”.
- Karta kluczowych liczb: mediana **14 983 zł/m²**, połowa transakcji między 13 200 a 17 165 zł/m², 13 732 transakcje w ostatnich 12 miesiącach, rynek pierwotny 15 098 zł/m², wtórny 14 809 zł/m², zmiana rok do roku.
- Wykres trendu kwartalnego (mediana zł/m² i liczba transakcji):
  IV kw. 2024: 13 876 · I kw. 2025: 14 050 · II kw. 2025: 14 632 · III kw. 2025: 14 858 · IV kw. 2025: 14 701 · I kw. 2026: 15 066 · II kw. 2026: 14 999 · III kw. 2026: 15 222.
- Ceny roczne: 2022: 10 035 · 2023: 11 134 · 2024: 13 250 · 2025: 14 580.
- Mapa dzielnic pokolorowana według mediany (choropleth z legendą) oraz sortowalna tabela dzielnic z medianą, liczbą transakcji i paskiem względem średniej miasta:
  Stare Miasto 19 759 (635) · Grzegórzki 18 281 (472) · Zwierzyniec 17 744 (224) · Krowodrza 17 199 (574) · Łagiewniki-Borek Fałęcki 16 416 (235) · Bronowice 16 050 (773) · Podgórze 15 892 (2463) · Prądnik Czerwony 15 525 (685) · Dębniki 14 976 (1128) · Podgórze Duchackie 14 816 (789) · Prądnik Biały 14 700 (2228) · Mistrzejowice 14 299 (649) · Czyżyny 14 099 (928) · Bieżanów-Prokocim 13 507 (623) · Bieńczyce 13 246 (298) · Swoszowice 12 995 (221) · Nowa Huta 12 481 (501) · Wzgórza Krzesławickie 11 404 (306).
- Najpopularniejsze ulice (linki), kalkulatory, krótkie FAQ, metodologia w skrócie.

### 3. Strona dzielnicy (np. Podgórze)
Ten sam układ co miasto. Dodatkowo porównanie z miastem („+6% względem mediany Krakowa”) i tabela osiedli w dzielnicy: Płaszów 14 499 (1394) · Stare Podgórze 18 215 (485) · Zabłocie 19 142 (433) · Przewóz 10 887 (87) · Kabel 18 174 (56). Do tego mapa osiedli i sąsiednie dzielnice.

### 4. Strona osiedla (np. Zabłocie)
Karta liczb, trend roczny, pierwotny i wtórny, porównanie z dzielnicą i miastem (trzy słupki), ulice na osiedlu, sąsiednie osiedla. Mini-mapa z obrysem osiedla.

### 5. Strona ulicy (np. Myśliwska)
Mniej danych, bo okno obejmuje 24 miesiące. Mediana **13 778 zł/m²**, 1057 transakcji. Porównanie z osiedlem i dzielnicą. Rozkład cen jako prosty histogram lub zakres kwartylowy. Inne ulice w okolicy. Kompaktowy szablon, który dobrze wygląda także przy małej ilości danych.

### 6. Kalkulatory (osobne strony, także jako widżety osadzane na stronach obszarów)
- **Rata kredytu i zdolność kredytowa:** kwota, wkład własny, okres, oprocentowanie; wynik: rata, łączny koszt, wykres kapitał i odsetki. Tu umieszczamy moduł partnerski kredytów.
- **Koszty zakupu mieszkania:** cena, rynek pierwotny lub wtórny; wynik: PCC 2%, taksa notarialna, wpisy do księgi wieczystej, prowizja pośrednika, razem.
- **Opłacalność najmu:** cena, czynsz najmu, koszty; wynik: rentowność brutto i netto, okres zwrotu.
- Na stronach obszarów: „Ile kosztuje 50 m² na Zabłociu?” – suwak metrażu × mediana obszaru → szacunkowa cena z zakresem i przycisk przejścia do kalkulatora raty.

### 7. Strona „Skąd dane i metodologia”
Źródło, okres danych, reguły czyszczenia (tylko wolny rynek, lokale mieszkalne, pełna własność), co oznacza mediana i kwartyle, dlaczego nie pokazujemy pojedynczych transakcji, częstotliwość aktualizacji.

## Komponenty do zaprojektowania
Wyszukiwarka z podpowiedziami · karta kluczowych liczb (mediana, zakres, n, zmiana r/r, „dane do”) · przełącznik rynku (wszystkie / pierwotny / wtórny) · wykres trendu (linia + słupki liczby transakcji) · choropleth z legendą · tabela rankingowa z paskami · porównanie obszar vs dzielnica vs miasto · okruszki · widżet kalkulatora · moduł partnerski · miejsce reklamowe · stan „za mało danych” · plakietka źródła i daty · FAQ (akordeon) · stopka z atrybucjami.

## Czego oczekuję od projektu
1. Kierunek wizualny: kolory, typografia, styl wykresów i map, w dwóch wariantach do wyboru.
2. Makiety mobile i desktop dla: strony miasta, strony osiedla, strony ulicy i kalkulatora raty.
3. Mini-system komponentów z listy powyżej.
