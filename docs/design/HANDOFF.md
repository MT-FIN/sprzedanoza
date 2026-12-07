# SprzedanoZa.pl – przekazanie projektu do wdrożenia

Ten dokument opisuje projekt graficzny i zachowanie serwisu SprzedanoZa.pl. Jest przeznaczony dla osoby albo modelu, który buduje stronę. Czytaj go razem z `brief.md` (pierwotne wymagania) i zrzutami z folderu `zrzuty/`.

**Zasada nadrzędna:** makiety w `makiety/` to prototypy z narzędzia projektowego, a nie kod produkcyjny. Odwzoruj wygląd, układ, zachowanie i obliczenia, ale napisz kod od nowa w docelowym stacku: strony renderowane po stronie serwera, lekkie, mobile first, z minimalną ilością JavaScriptu.

---

## 0. Zawartość paczki

```
SprzedanoZa-pakiet/
├── HANDOFF.md            ← ten dokument
├── brief.md              ← pierwotny brief projektowy
├── zrzuty/               ← zrzuty ekranu makiet (PNG, pełna długość strony)
│   ├── 01-miasto-desktop.png        (1440 px)
│   ├── 02-miasto-mobile.png         (390 px)
│   ├── 03-osiedle-desktop.png
│   ├── 04-osiedle-mobile.png
│   ├── 05-ulica-desktop.png
│   ├── 06-ulica-mobile.png
│   ├── 07-kalkulator-desktop.png
│   ├── 08-kalkulator-mobile.png
│   ├── 09-komponenty.png            (arkusz komponentów)
│   ├── 10-logo.png                  (koncepcje logo; wybrana: metka + „SprzedanoZa.pl”)
│   └── 11-kierunek-wizualny.png     (plansza kolorów i typografii)
└── makiety/              ← kod HTML prototypów (patrz rozdz. 13)
```

Proponowana kolejność pracy:
1. Tokeny (kolory, typografia, odstępy).
2. Nagłówek, stopka, nagłówek strony obszaru (hero).
3. Szablon strony miasta, który służy też jako szablon dzielnicy.
4. Szablony osiedla i ulicy.
5. Kalkulator raty.
6. Pozostałe strony (rozdz. 12).

---

## 1. Marka

- **Nazwa:** SprzedanoZa.pl. W logo i w zwykłym tekście zawsze z wielkim S i wielkim Z, żeby było widać „sprzedano za”.
- **Logo:** metka cenowa z napisem „m²”, a obok napis „SprzedanoZa” i „.pl” w kolorze czerwonym.
  - Na granacie: metka #8FB0FF, dziurka i „m²” #0B1626, napis #FFFFFF, „.pl” #FF5A5F.
  - Na jasnym tle: metka #1F4FD1, dziurka i „m²” #FFFFFF, napis #0F1B2D, „.pl” #D7263D.
  - Krój: Schibsted Grotesk 800, letter-spacing −0.035em. W nagłówku metka ma 34 px, a napis 21 px.
  - Czerwień występuje **wyłącznie w logo**. Nie używaj jej na wykresach ani przy zmianach cen, bo myliłaby się ze „spadkiem” albo „ostrzeżeniem”.
  - Metka jako SVG (viewBox 0 0 48 48) jest w `makiety/Naglowek.dc.html`. Favicon 16 px to sama metka bez napisu „m²” (patrz `zrzuty/10-logo.png`, koncepcja D).
- **Hasło:** „Ile naprawdę płaci się za m² – z aktów notarialnych, nie z ogłoszeń.”
- **Ton:** rzeczowy, statystyczny, przystępny. Bez zdjęć stockowych.

---

## 2. Tokeny

### Kolory

| Token | Wartość | Zastosowanie |
|---|---|---|
| `navy` | `#0B1626` | nagłówek serwisu, nagłówek strony obszaru (hero), karty wyróżnione (wynik kalkulatora, panel wybranej dzielnicy, blok „Skąd mamy dane”), stopka |
| `ink` | `#0F1B2D` | główny tekst na jasnym tle |
| `ink-2` | `#3B4659` | tekst drugorzędny |
| `muted` | `#5A6474` | podpisy, osie, metadane (kontrast 5,9:1 na białym) |
| `line` | `#E1E6EE` | obramowania kart |
| `line-soft` | `#EDF0F4` | linie siatki wykresu, separatory wierszy |
| `bg` | `#F3F5F8` | tło strony |
| `surface` | `#FFFFFF` | karty |
| `accent` | `#1F4FD1` | jedyny kolor akcentowy: linki, przyciski, linia wykresu, rynek pierwotny |
| `accent-soft` | `#EEF3FE` | tło wyróżnień (szacunek ceny, aktywny wiersz) |
| `accent-light` | `#8FB0FF` | akcent na granacie (zł/m², metka, wykresy na ciemnym) |
| `secondary-market` | `#B45309` (jasne tło) / `#F0A35E` (granat) | rynek wtórny; odsetki w kalkulatorze |
| `negative-text` | `#A3520C` | różnica „poniżej mediany miasta” w tabeli |
| `positive-dot` | `#5FD39A` | kropka „dane aktualne” w plakietce źródła |
| Tekst na granacie | `#FFFFFF`, `#E6ECF5`, `#C9D6EA`, `#A9B6C8` | kolejno: główny, mocny, drugorzędny, podpisy |

**Skala mapy** (mediana, tys. zł/m²; jasność rośnie razem z ceną):

| Klasa | Przedział | Tło | Tekst |
|---|---|---|---|
| 0 | < 12 500 | `#E4EBFA` | `#0F1B2D` |
| 1 | 12 500 – 13 999 | `#BACBF2` | `#0F1B2D` |
| 2 | 14 000 – 15 499 | `#7F9EE5` | `#0F1B2D` |
| 3 | 15 500 – 16 999 | `#3D66D2` | `#FFFFFF` |
| 4 | ≥ 17 000 | `#1B3A93` | `#FFFFFF` |

Progi są dobrane pod Kraków. Dla innych miast licz je z kwantyli median dzielnic albo trzymaj jedną skalę ogólnopolską (do decyzji, patrz rozdz. 12).

**Tło nagłówka strony obszaru (siatka „geodezyjna”):**
```css
background-color: #0B1626;
background-image:
  linear-gradient(rgba(255,255,255,.045) 1px, transparent 1px),
  linear-gradient(90deg, rgba(255,255,255,.045) 1px, transparent 1px);
background-size: 40px 40px;
```
Na stronie miasta po prawej stronie dochodzi dekoracyjny rysunek działek (SVG, `opacity .16`, `aria-hidden`). Jest w `Miasto.dc.html`.

**Miejsce reklamowe:** `repeating-linear-gradient(135deg, #EDF0F4 0 12px, #E8ECF1 12px 24px)`.

### Typografia

Google Fonts: **Schibsted Grotesk** (500/700/800), **IBM Plex Sans** (400/500/600/700), **IBM Plex Mono** (500). Wszystkie trzy kroje mają polskie znaki. Hostuj je u siebie (self-host, `font-display: swap`) z podzbiorami **latin + latin-ext**. Gdy brakuje podzbioru `latin`, interpunkcja (kropka, przecinek, półpauza) wypada z kroju zastępczego i pojawiają się dziwne odstępy, np. „transakcje ,” albo „SprzedanoZa .pl”.

Wszędzie, gdzie stoją liczby: `font-variant-numeric: tabular-nums`.

| Rola | Krój | Rozmiar (mobile → desktop) | Waga | Inne |
|---|---|---|---|---|
| Liczba kluczowa (mediana w nagłówku strony) | Schibsted Grotesk | 64 → 112 px, `line-height .95` | 800 | `letter-spacing −0.04em`; „zł/m²” 22–34 px, kolor `accent-light` |
| H1 | Schibsted Grotesk | 30 → 52 px, `line-height 1.05` | 800 | `−0.025em` |
| H2 sekcji | Schibsted Grotesk | 22 → 28 px | 700 | `−0.015em` |
| Etykieta sekcji („01 / TREND”) | IBM Plex Mono | 12 px, wersaliki | 500 | `letter-spacing .08em`, kolor `accent` |
| Liczby w kafelkach statystyk | IBM Plex Sans | 20–26 px | 700 | |
| Tekst | IBM Plex Sans | 15–16 px, `line-height 1.55–1.65` | 400 | |
| Podpisy | IBM Plex Sans | 12–13 px | 400 | kolor `muted` |
| Plakietka źródła | IBM Plex Mono | 12 px | 500 | |

Płynne rozmiary: w makietach `clamp()` z jednostkami `cqi` (zapytania kontenerowe). W produkcji możesz użyć `clamp(min, Xvw, max)` albo media queries.

### Odstępy, promienie, cienie

- Skala odstępów: 4 · 8 · 12 · 16 · 20 · 24 · 28 · 32 px. Między sekcjami 32 px (strony obszarów) albo 28 px (ulica, kalkulator).
- Padding kart: 18 px na telefonie → 32 px na desktopie.
- Promienie: 4 (plakietki „Partner”), 8–12 (kafelki, pola), 14–16 (karty), 18–20 (karty kalkulatora i logo), 999 px (przyciski, przełączniki, chipy).
- Cień kart: `0 1px 2px rgba(11,22,38,.04)`. Karty kalkulatora: `0 12px 32px rgba(11,22,38,.10)` (biała) i `.18` (granatowa).
- Cel dotyku: min. 44 × 44 px.

### Układ i punkty przełamania

- Kontener: `max-width: 1200px`, padding boczny 20 px.
- Treść i panel boczny: `flex-wrap`, treść `flex: 999 1 600px`, panel `flex: 0 0 300px`. **Poniżej 900 px panel boczny znika całkowicie**, razem z reklamą 300 × 600.
- Nagłówek serwisu: **poniżej 760 px** linki nawigacji chowają się, pojawia się przycisk „Menu”, a wyszukiwarka przechodzi do drugiego wiersza na pełną szerokość.
- Nagłówek strony obszaru: dwie kolumny (lewa `flex: 3 1 520px`, prawa `flex: 2 1 320px`), które na telefonie układają się jedna pod drugą.

---

## 3. Nagłówek i stopka

**Nagłówek** (`Naglowek.dc.html`): granatowy, z dolną linią `rgba(255,255,255,.08)`. Elementy:
- logo,
- wyszukiwarka: pole 44 px, tło `rgba(255,255,255,.07)`, obramowanie `.18`, ikona lupy, skrót klawiszowy „/”, placeholder „Wpisz miasto, dzielnicę, osiedle lub ulicę”,
- nawigacja: Miasta · Kalkulatory · Skąd dane.

Nagłówek serwisu i nagłówek strony obszaru mają ten sam kolor, więc wizualnie stanowią jeden blok.

**Stopka** (`Stopka.dc.html`): granatowa. Zawiera:
- logo,
- jedno zdanie o serwisie,
- linki w dwóch kolumnach: metodologia, kalkulator raty, koszty zakupu, opłacalność najmu, polityka prywatności, kontakt,
- separator, a pod nim atrybucję: **„Ceny: Rejestr Cen Nieruchomości (GUGiK) · Adresy: PRG (GUGiK) · Granice: © OpenStreetMap contributors”** oraz „© 2026 SprzedanoZa.pl”.

---

## 4. Szablony stron

Adresy URL: `/krakow/` → `/krakow/dzielnica/podgorze/` → `/krakow/osiedle/zablocie/` → `/krakow/ulica/mysliwska/`. Na każdej stronie są okruszki.

### 4.1 Miasto (`01/02-miasto-*.png`, `Miasto.dc.html`)
Kolejność sekcji:
1. **Nagłówek strony obszaru (hero, granatowy):**
   - okruszki, etykieta („Miasto · 18 dzielnic · Rejestr Cen Nieruchomości”),
   - H1 „Ceny mieszkań w Krakowie” i w drugim wierszu „– transakcje, nie oferty” w kolorze `accent-light`,
   - przełącznik rynku,
   - opis „Mediana ceny za m² · {rynek} · ostatnie 12 miesięcy” i liczba kluczowa,
   - „Połowa transakcji: Q1 – Q3 zł/m²” z paskiem zakresu kwartylowego,
   - po prawej panel 2 × 2: Transakcje · Zmiana r/r (z mikrowykresem) · Rynek pierwotny · Rynek wtórny,
   - informacja o rynku pierwotnym i plakietka źródła.
2. **Pasek skrótów** (biały, przewijany w poziomie na telefonie, bez widocznego paska przewijania): Trend cen · Dzielnice · Ile kosztuje mieszkanie · Ulice · Pytania.
3. **Reklama 1**, czyli po pierwszym bloku danych.
4. **01 / Trend:** wykres kwartalny i roczny.
5. **02 / Dzielnice:** kartogram i panel wybranej dzielnicy, pod nimi tabela rankingowa.
6. **03 / Szacunek:** „Ile kosztuje 50 m² w Krakowie?” z modułem partnerskim.
7. **Reklama 2**, w środku treści.
8. **04 / Ulice:** najpopularniejsze ulice jako karty.
9. **05 / Kalkulatory:** trzy karty.
10. **06 / Skąd mamy dane:** granatowy blok z trzema punktami i linkiem do metodologii.
11. **07 / Pytania:** FAQ.
12. **Panel boczny** (≥ 900 px): „Najdrożej · najtaniej” i reklama 300 × 600.

### 4.2 Dzielnica
Ten sam szablon co miasto. Różnice:
- w nagłówku strony dochodzą pigułki porównania „+6,1% vs Kraków”,
- zamiast tabeli dzielnic jest tabela osiedli dzielnicy, a kartogram pokazuje osiedla,
- dochodzi sekcja „Sąsiednie dzielnice”.

Ta strona nie ma osobnej makiety. Wzoruj się na stronie miasta i elementach strony osiedla.

### 4.3 Osiedle (`03/04-osiedle-*.png`, `Osiedle.dc.html`)
1. **Nagłówek strony:**
   - okruszki Kraków / Podgórze / Zabłocie, H1 „Ceny mieszkań na Zabłociu”,
   - przełącznik rynku i liczba kluczowa,
   - pigułki „+20,5% vs Podgórze” i „+27,8% vs Kraków”, zakres kwartylowy,
   - po prawej **mini-mapa z obrysem osiedla**, panel 2 × 2, informacja o rynku pierwotnym, plakietka źródła.
2. Reklama 1.
3. **01 / Porównanie:** trzy pionowe słupki (osiedle / dzielnica / miasto), oś od zera, wartość nad słupkiem.
4. **02 / Trend:** roczne słupki osiedla.
5. **03 / Szacunek** z modułem partnerskim.
6. **04 / Ulice:** karty ulic osiedla.
7. **05 / Okolica:** osiedla dzielnicy z paskami, bieżące osiedle wyróżnione plakietką „ta strona”, kreska = mediana dzielnicy.
8. Panel boczny: reklama 300 × 600.

### 4.4 Ulica (`05/06-ulica-*.png`, `Ulica.dc.html`)
Kompaktowy szablon, który dobrze wygląda przy małej ilości danych.
1. **Nagłówek strony:**
   - okruszki do ulicy i H1,
   - liczba kluczowa z opisem „ostatnie 24 miesiące”,
   - pasek trzech wartości: transakcje w 24 mies. · vs osiedle · vs dzielnica (różnice ujemne w kolorze `#F0A35E`),
   - plakietka „Okno 24 mies. · Dane do … · N transakcji” i zdanie wyjaśniające okno.
2. Dwie karty obok siebie: **01 / Porównanie** (poziome paski: ulica, osiedle, dzielnica) i **02 / Rozkład** (wykres pudełkowy P10–Q1–mediana–Q3–P90).
3. Reklama.
4. Pasek szacunku „Mieszkanie 50 m² przy …: ok. X tys. zł” z przyciskiem „Sprawdź ratę” i modułem partnerskim.
5. **03 / Okolica:** inne ulice.

**Wariant „za mało danych”** (w makiecie przełączany ustawieniem „Stan”): w nagłówku strony zamiast liczby kluczowej jest komunikat „Za mało transakcji, by podać cenę dla tej ulicy” i trzy karty odsyłające do osiedla, dzielnicy i miasta. Karty porównania i rozkładu oraz szacunek znikają.

### 4.5 Kalkulator raty (`07/08-kalkulator-*.png`, `Kalkulator-raty.dc.html`)
- Granatowy nagłówek strony z H1, opisem i zakładkami **Rata kredytu / Zdolność kredytowa** (role `tablist` / `tab`). Karty poniżej nachodzą na nagłówek o 64 px.
- Lewa karta (biała) zawiera pola:
  - cena mieszkania (pole liczbowe 56 px i suwak 200 tys.–2 mln),
  - podpowiedź „50 m² w Krakowie po medianie ≈ 749 tys. zł”,
  - wkład własny (10–50%),
  - okres (szybkie przyciski 15/20/25/30 lat i suwak 5–35),
  - oprocentowanie (3–12%, krok 0,1; z dopiskiem, że to wartość przykładowa).
- Prawa karta (granatowa) pokazuje wynik:
  - rata (64–84 px) i wykres kołowy (`conic-gradient`) z udziałem odsetek,
  - kwota kredytu, odsetki łącznie, do spłaty razem,
  - słupki roczne: kapitał (`#8FB0FF`) i odsetki (`#F0A35E`).
- Pod wynikiem moduł partnerski.
- Zakładka „Zdolność”: pola dochód netto i inne zobowiązania. Wynik: maksymalna kwota kredytu, maksymalna rata i „to ok. X m² w Krakowie”, plus założenia.
- Niżej: reklama, potem sekcje „Jak liczymy” i „Ile naprawdę kosztuje m²” z linkami do stron obszarów.

---

## 5. Komponenty (arkusz: `09-komponenty.png`)

| # | Komponent | Specyfikacja i zachowanie |
|---|---|---|
| 01 | **Wyszukiwarka z podpowiedziami** | Lista podpowiedzi `role=listbox`, każda pozycja to nazwa (z pogrubionym dopasowaniem), typ i obszar nadrzędny, a po prawej mediana. Obsługa strzałek i Enter. Podpowiadamy tylko obszary z min. 20 transakcjami. |
| 02 | **Karta kluczowych liczb** | Zawsze zawiera: medianę, zakres kwartylowy, liczbę transakcji, zmianę r/r i datę „dane do”. Na telefonie liczba kluczowa musi być widoczna bez przewijania (sprawdzone na 390 × 844). |
| 03 | **Przełącznik rynku** | Wszystkie / Pierwotny / Wtórny jako przyciski z `aria-pressed`. Na granacie zaznaczony segment jest biały, na jasnym tle granatowy. Zmienia liczbę kluczową, a docelowo także wykres i tabelę. W makiecie dla rynków osobno brakuje części danych (placeholdery). |
| 04 | **Wykres trendu** | SVG generowany na serwerze. Linia `accent` 3 px, delikatne wypełnienie pod linią (`accent`, krycie .07), punkty: puste kółka, a wybrany wypełniony. Pod spodem słupki liczby transakcji. Siatka pozioma z opisami osi. **Kliknięcie lub dotknięcie kwartału** pokazuje granatowy dymek z wartością, pionową linię pomocniczą i wartość dużym krojem nad wykresem (domyślnie ostatni kwartał). Opisy osi X w dwóch wierszach („III” / „2026”). Pod wykresem legenda, plakietka źródła, zdanie podsumowania i rozwijana „Pokaż dane w tabeli” (`<details>`). |
| 05 | **Kartogram (choropleth) z legendą** | Na telefonie i w makietach są kafelki 6 × 5 ułożone jak dzielnice na mapie. Kafelek to `button`: skrót nazwy i wartość w tys. zł/m². Wybrany ma podwójny pierścień (biały i granatowy). Klik wybiera dzielnicę, co aktualizuje granatowy panel obok (nazwa, mediana, n, różnica vs miasto w pigułce, pasek z kreską mediany miasta, link) i podświetla wiersz w tabeli. Legenda to 5 klas. **Mapa pokazuje wyłącznie obszary, nigdy punkty.** Wariant z prawdziwymi granicami OSM na desktop do decyzji (rozdz. 12). |
| 06 | **Tabela rankingowa z paskami** | Prawdziwa `<table>` z kolumnami #, Dzielnica, Mediana, Transakcje. Nagłówki to przyciski sortujące z `aria-sort` (domyślnie mediana malejąco). Pasek 8 px w skali 10–20 tys. zł/m², pionowa kreska = mediana miasta. Pod medianą różnica vs miasto (powyżej: `accent`, poniżej: `#A3520C`). # to pozycja w rankingu median niezależnie od sortowania. |
| 07 | **Porównanie obszar / dzielnica / miasto** | Słupki od zera. Bieżący obszar w kolorze `accent`, dzielnica `#9DB3E8`, miasto `#C9D3E2`. Różnice w % także tekstem. |
| 08 | **Okruszki** | Na granacie oddzielone „/”. Na telefonie zawijają się. Dane strukturalne `BreadcrumbList`. |
| 09 | **Widżet kalkulatora („Ile kosztuje X m²”)** | Suwak 25–120 m². Wynik = mediana × metraż, w tys. zł. Zakres = Q1 × m … Q3 × m. Przycisk „Sprawdź ratę” prowadzi do kalkulatora z ceną (`?cena=`). Na desktopie dwie kolumny: suwak oraz wynik na tle `accent-soft`. |
| 10 | **Moduł partnerski** | Pasek pod widżetem albo osobna karta. Plakietka „Partner” (obramowana, wersaliki 10 px), tekst z kwotą z kontekstu strony („Mieszkanie za 749 tys. zł – sprawdź ratę i porównaj oferty kredytu”), przycisk „Porównaj oferty”. Neutralny, nie może dominować nad danymi. |
| 11 | **Miejsce reklamowe** | Etykieta „Reklama” nad kontenerem. **Stała, zarezerwowana wysokość**, żeby reklama nie przesuwała treści (CLS = 0): w treści 280 px na telefonie i 110 px na desktopie (728 × 90), w panelu bocznym 600 px (300 × 600, tylko desktop). |
| 12 | **Stan „za mało danych”** | (a) W polu statystyki: „Za mało danych · mniej niż 10 transakcji”. (b) Wariant blokowy z odesłaniem w górę hierarchii (osiedle → dzielnica → miasto), patrz wariant strony ulicy. |
| 13 | **Plakietka źródła i daty** | Mono 12 px, pigułka. Na granacie zielona kropka i „Dane do 30.09.2026 · 13 732 transakcje”. Stoi przy każdym bloku liczb, wykresie i mapie. |
| 14 | **FAQ (akordeon)** | Natywne `<details>/<summary>`, ikona „+” w kółku po prawej. Działa bez JavaScriptu. Dodaj dane strukturalne `FAQPage`. |
| 15 | **Stopka z atrybucjami** | Patrz rozdz. 3. |

---

## 6. Logika i wzory

Wszystkie obliczenia z makiet są w blokach `<script type="text/x-dc">` (metoda `renderVals()`).

- **Formatowanie liczb:** `toLocaleString('pl-PL')`, czyli spacja nierozdzielająca w tysiącach. Uwaga: w polskim zapisie liczby czterocyfrowe nie mają separatora („1057”, „9000”). Procenty z przecinkiem i znakiem: „+2,4%”, „−13,3%” (prawdziwy minus U+2212).
- **Odmiana:** „1 transakcja · 2–4 transakcje · 5+ transakcji” (z wyjątkiem 12–14: „transakcji”). Tak samo dzielnica / dzielnice / dzielnic.
- **Różnica vs obszar nadrzędny:** `(mediana / mediana_nadrzędna − 1) × 100`, jedno miejsce po przecinku.
- **Zmiana r/r:** ostatni kwartał vs ten sam kwartał rok wcześniej (III kw. 2026 vs III kw. 2025: 15 222 / 14 858 → +2,4%). Docelowo może to być mediana 12 mies. vs poprzednie 12 mies. (do decyzji).
- **Pasek zakresu kwartylowego:** skala 10–20 tys. zł/m², pudełko od Q1 do Q3, kreska na medianie.
- **Wykres trendu:** domena Y stała dla szablonu (kwartalnie 13 500–15 500, rocznie 9 000–15 000 dla Krakowa). Docelowo licz ją z danych z marginesem i zaokrąglaj do „ładnych” wartości.
- **Klasy kartogramu:** progi z rozdz. 2.
- **Rata równa (annuitetowa):** `L = cena × (1 − wkład%)`, `i = oprocentowanie / 12 / 100`, `n = lata × 12`, `rata = L × i / (1 − (1 + i)^−n)` (dla `i = 0`: `L / n`). Odsetki łącznie: `rata × n − L`.
- **Harmonogram roczny:** pętla miesięczna, w której `odsetki_m = saldo × i` oraz `kapitał_m = rata − odsetki_m`, sumowane w lata. Wysokość słupka liczona względem `12 × rata`.
- **Zdolność (uproszczona):** `maks_rata = max(0, 0,4 × dochód − inne_zobowiązania)` i `maks_kwota = maks_rata × (1 − (1 + i)^−n) / i`. Metraż: `maks_kwota / 0,8 / mediana_miasta`. To wyraźnie oznaczone założenie, nie ocena banku.
- **Szacunek ceny:** `mediana × metraż`, zaokrąglone do tys. zł. Zakres: Q1 × m … Q3 × m.

---

## 7. Zasady danych (twarde)

- Pokazujemy **tylko agregaty**: mediany, kwartyle (oraz P10/P90 na stronie ulicy), liczby transakcji. **Nigdy pojedynczych mieszkań, adresów lokali ani punktów transakcji na mapie.**
- Statystykę pokazujemy od **10 transakcji**, a stronę obszaru generujemy od **20**. Poniżej progu pokazujemy stan „za mało danych” (komponent 12).
- Okno danych: miasto, dzielnica i osiedle 12 miesięcy, ulica **24 miesiące**. Okno zawsze stoi w opisie i w plakietce.
- Rynek pierwotny i wtórny pokazujemy osobno, zawsze z informacją: „Ceny pierwotne z aktów notarialnych dotyczą często umów zawartych 1–3 lata wcześniej.”
- Przy każdej liczbie stoi źródło i data („Dane do 30.09.2026 · N transakcji”).
- Filtry danych (dla metodologii): tylko wolny rynek, lokale mieszkalne, pełna własność. Aktualizacja co miesiąc.

---

## 8. Monetyzacja

- Trzy miejsca na reklamy display: po pierwszym bloku danych, w środku treści, w panelu bocznym (tylko desktop). Każde z etykietą „Reklama” i stałą wysokością (komponent 11).
- Moduł partnerski kredytów występuje kontekstowo przy szacunku ceny, na stronie ulicy i pod wynikiem kalkulatora. Zawsze z etykietą „Partner” i kwotą z kontekstu.

---

## 9. Technika, SEO, wydajność

- Strony renderowane po stronie serwera, mobile first. JavaScript tylko w małych, interaktywnych wyspach:
  - przełącznik rynku (może przeładowywać dane albo przełączać ukryte bloki wyrenderowane na serwerze),
  - wybór kwartału na wykresie,
  - wybór dzielnicy na kartogramie,
  - sortowanie tabeli,
  - suwak metrażu,
  - kalkulator.

  Bez JavaScriptu strona ma pokazywać wszystkie dane (domyślny stan, tabela posortowana po medianie, wykres z wyróżnionym ostatnim kwartałem).
- Wykresy i kartogram jako SVG/HTML z serwera, bez ciężkich bibliotek. Pod wykresem zawsze tabela danych w `<details>`.
- Tytuł strony: „Ceny mieszkań Kraków – transakcje | SprzedanoZa.pl”. Opis meta z medianą i datą.
- Dane strukturalne: `BreadcrumbList`, `FAQPage`. Kanoniczne adresy URL według schematu z rozdz. 4.
- Kalkulator może przyjmować parametry w URL (`?cena=749000`), żeby linki „Sprawdź ratę” przenosiły kwotę.

---

## 10. Dostępność

- Kontrast WCAG AA (paleta jest pod to dobrana, nie rozjaśniaj szarości).
- Kolor nigdy nie jest jedynym nośnikiem informacji: kafelki mapy mają etykiety wartości, różnice są podane liczbą, legendy mają opisy.
- Prawdziwe `button`, `a`, `table`, `label`. Przełączniki z `aria-pressed`, zakładki z `role=tab` i `aria-selected`, sortowanie z `aria-sort`, wyniki kalkulatora w `aria-live="polite"`.
- Ikony dekoracyjne z `aria-hidden`. Kartogram i wykresy z opisem (`aria-label`) i tabelą danych.
- Cele dotyku min. 44 px.

---

## 11. Placeholdery do podstawienia danymi

W makietach w nawiasach kwadratowych albo jako przerywane słupki:
- liczba transakcji w kwartale (słupki na wykresie trendu miasta),
- kwartyle, zmiana r/r oraz mediany i n osobno dla rynku pierwotnego i wtórnego (w mieście kwartyle tylko dla „wszystkie”),
- trend roczny osiedla,
- kwartyle i P10/P90 ulicy,
- listy ulic (najpopularniejsze w mieście, ulice osiedla, inne ulice w okolicy),
- nazwa partnera kredytowego i jego link,
- oprocentowanie domyślne w kalkulatorze (obecnie przykładowe 7,0%).

Wszystkie pozostałe liczby w makietach pochodzą z briefu albo są z nich wyliczone.

---

## 12. Czego nie zaprojektowano i co jest do decyzji

- **Strona główna:** wyszukiwarka jako główny element, kafelki miast z medianą i trendem, skróty do kalkulatorów, „Skąd mamy dane”. Użyj komponentów i nagłówka strony obszaru.
- **Strona „Skąd dane i metodologia”:** tekst według briefu w układzie z nagłówkiem strony i sekcjami.
- **Strona dzielnicy:** patrz 4.2.
- **Kalkulatory „Koszty zakupu” i „Opłacalność najmu”:** układ jak kalkulator raty (pola po lewej, granatowy wynik po prawej).
- **Menu mobilne** po kliknięciu „Menu”: lista linków nawigacji pod nagłówkiem, na granacie.
- Progi kolorów mapy dla innych miast (rozdz. 2).
- Wariant mapy z prawdziwymi granicami OSM na desktopie albo kafelki wszędzie.
- Definicja „zmiany r/r” (rozdz. 6).

---

## 13. O plikach w `makiety/`

- Format `.dc.html` to prototypy narzędzia projektowego: HTML ze znacznikami `<x-dc>`, pętlami `<sc-for>`, warunkami `<sc-if>`, osadzaniem `<dc-import name="…">` i polami `{{ nazwa }}` uzupełnianymi przez metodę `renderVals()` w bloku `<script type="text/x-dc">`. Skryptu `support.js` nie ma w paczce i nie jest potrzebny: pliki służą do czytania, nie do uruchamiania.
- Style są inline, więc dokładne wartości (kolory, odstępy, rozmiary) można z nich odczytać 1:1.
- Pliki:
  - `Miasto`, `Osiedle`, `Ulica`, `Kalkulator-raty`: pełne strony; każda dopasowuje się do szerokości ekranu, więc to te same pliki pokazują wersję mobile,
  - `*-mobile.dc.html`: tylko podgląd tamtych stron w ramce 390 px z linią końca pierwszego ekranu (844 px), bez własnej treści,
  - `Naglowek`, `Stopka`: wspólne komponenty,
  - `Komponenty`: arkusz komponentów,
  - `Logo`: koncepcje logo (wybrana: D · Metka, zapis „SprzedanoZa.pl”),
  - `Main`: plansza kierunku wizualnego „Rejestr”, użytego w makietach,
  - `Kierunek-B`: odrzucony wariant alternatywny, tylko do wglądu.
- Ukrywanie panelu bocznego i przycisku menu jest w makietach zrobione sztuczką `clamp()` z jednostką `cqi`. W produkcji zastąp ją zwykłymi media queries albo container queries.
