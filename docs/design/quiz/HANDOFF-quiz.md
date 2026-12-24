# SprzedanoZa.pl – quiz „Zgadnij cenę mieszkania”: przekazanie do wdrożenia

Ten dokument opisuje projekt i działanie quizu. Uzupełnia główną paczkę serwisu (`HANDOFF.md`), w której są tokeny, nagłówek, stopka i zasady danych. Quiz korzysta z nich bez zmian.

**Zasada nadrzędna:** prototyp w `makiety/` to wzór wyglądu, zachowania i logiki, a nie kod produkcyjny. Logikę gry (rozdz. 4) można przenieść niemal 1:1. Wygląd odwzoruj w docelowym stacku. **Zachowaj prawdziwą mapę z granicami OSM**, jeśli już ją macie: prototyp używa uproszczonej mapy kafelkowej, ale stany mapy z rozdz. 3 dotyczą każdej wersji.

---

## 0. Zawartość paczki

```
SprzedanoZa-quiz/
├── HANDOFF-quiz.md       ← ten dokument
├── zrzuty/               ← pełne strony, ekran po ekranie
│   ├── 1-start-desktop.png         (1440 px)   1-start-telefon.png         (390 px)
│   ├── 2-pytanie-desktop.png                   2-pytanie-telefon.png
│   ├── 3-wynik-rundy-desktop.png               3-wynik-rundy-telefon.png
│   └── 4-podsumowanie-desktop.png              4-podsumowanie-telefon.png
└── makiety/
    ├── Quiz.dc.html                 ← cały quiz: wszystkie ekrany i logika gry
    ├── Quiz-*.dc.html               ← tylko podglądy poszczególnych ekranów (bez własnej treści)
    ├── Naglowek.dc.html, Stopka.dc.html   ← wspólne komponenty serwisu, do wglądu
```

Format `.dc.html` opisuje rozdz. 13 głównego `HANDOFF.md`. W skrócie: HTML ze stylami inline, pętle `<sc-for>`, warunki `<sc-if>`, pola `{{ nazwa }}` uzupełniane przez metodę `renderVals()` w bloku `<script type="text/x-dc">`. Plików nie da się uruchomić poza narzędziem projektowym; służą do czytania.

---

## 1. Miejsce w serwisie

- Adres: np. `/quiz/` albo `/krakow/quiz/` (przy kolejnych miastach `/{miasto}/quiz/`).
- Wejścia: link w nawigacji albo stopce, baner na stronie miasta, karta wyniku udostępniona w social mediach.
- Strona: nagłówek serwisu, granatowy nagłówek strony z siatką, karta quizu nachodząca na nagłówek o 68 px, pod kartą reklama (stała wysokość), sekcja „Jak liczymy punkty” i „Tytuły”, stopka.
- Nagłówek strony: etykieta „Quiz · Kraków” (Plex Mono, wersaliki, `#8FB0FF`), H1 „Zgadnij cenę mieszkania” (Schibsted Grotesk 800, 32 → 56 px). Opis „Pokażemy Ci okolicę na mapie…” jest widoczny **tylko na ekranie startowym**. W trakcie gry znika, żeby na telefonie pole odpowiedzi mieściło się na pierwszym ekranie (390 × 844).

---

## 2. Przebieg gry

```
START ──Zaczynamy──▶ PYTANIE ──Sprawdź──▶ WYNIK RUNDY ──Następna runda──▶ PYTANIE … (5 rund)
                                                     └─(po 5. rundzie) Zobacz wynik──▶ PODSUMOWANIE ──Zagraj jeszcze raz──▶ START
```

- 5 rund, w każdej do 100 punktów, razem do 500.
- Na początku każdej rundy pole odpowiedzi ustawia się na 15 000 zł/m² (zaokrąglona mediana miasta).
- Bez logowania. Postęp gry tylko w pamięci strony (stan klienta). Możesz zapisywać wynik w `localStorage`, np. do porównania z poprzednią grą, ale to nie jest wymagane.

---

## 3. Ekrany

Wszystkie ekrany są w jednej karcie: białej, z promieniem 20 px i cieniem `0 12px 32px rgba(11,22,38,.10)`.

**Pasek rundy** (na każdym ekranie poza startem): po lewej „RUNDA 2 Z 5” (Plex Mono 12 px, `#1F4FD1`) i 5 kresek postępu (rozegrana: `#1F4FD1`, bieżąca: `#0B1626`, przyszła: `#E1E6EE`), po prawej suma punktów („65 pkt”, Schibsted 24 px). Na podsumowaniu napis brzmi „KONIEC · 5 Z 5”.

### 3.1 Start (`1-start-*.png`)
- Dwie kolumny, które na telefonie układają się jedna pod drugą.
- Lewa kolumna:
  - H2 „Myślisz, że znasz ceny w Krakowie?”,
  - trzy kroki z numerami w kółkach: 1. Na mapie podświetlimy dzielnicę albo osiedle. 2. Podaj, ile według Ciebie płaci się tam za m². 3. Im bliżej mediany z aktów notarialnych, tym więcej punktów – trafienie co do złotówki to 100.,
  - przycisk „Zaczynamy →” (54 px, pigułka, `#1F4FD1`) i dopisek „5 rund · ok. 2 minuty · bez logowania”.
- Prawa kolumna: mapa w stanie **zapowiedzi**. Pola są szare, a okolice z bieżącej gry mają tło `#EEF3FE`, przerywaną ramkę 2 px w kolorze `#1F4FD1` i znak „?”.

### 3.2 Pytanie (`2-pytanie-*.png`)
- H2 „Ile kosztuje m²: {nazwa}?”, pod nim typ i miasto („dzielnica · Kraków”, „osiedle w dzielnicy Podgórze · Kraków”).
- Mapa w stanie **pytania**: wszystkie obszary szare (`#EDF0F4`, opisy `#5A6474`), zgadywany obszar kobaltowy (`#1F4FD1`) ze znakiem „?” i podwójnym pierścieniem (biały 3 px i granatowy 3 px). **Żadne mediany nie są widoczne.** Pod mapą atrybucja „Granice: © OpenStreetMap contributors”.
- Panel odpowiedzi:
  - etykieta „Mediana ceny za m² z 12 miesięcy”,
  - **pole tekstowe** 76 px (`inputmode="numeric"`), Schibsted 40 px, obramowanie 2 px `#1F4FD1`, wartość formatowana „15 000”, przyrostek „zł/m²”; przy wpisywaniu odfiltruj wszystko poza cyframi,
  - cztery przyciski −1000 / −100 / +100 / +1000 (44 px, z `aria-label` „Mniej o 1000 zł” itd.),
  - suwak 8 000–24 000, krok 100, z opisami końców,
  - podpowiedź z ikoną żarówki: „Podpowiedź: mediana w całym Krakowie to 14 983 zł/m².”,
  - przycisk „Sprawdź”.
- Zakres odpowiedzi: przy „Sprawdź” przytnij wartość do 5 000–30 000. Gdy pole jest puste, przyjmij 15 000.

### 3.3 Wynik rundy (`3-wynik-rundy-*.png`)
- Mapa w stanie **odsłony**: wszystkie obszary w kolorach skali median (pięć klas jak na stronie miasta), z wartościami w tys. zł/m². Zgadywany obszar zachowuje podwójny pierścień. Pod mapą legenda.
- Panel (`aria-live="polite"`):
  - „+65” (Schibsted 56 px, `#1F4FD1`) z komentarzem i podpisem „punktów na 100”,
  - dwa pola obok siebie: **Prawdziwa mediana** na granacie (biała liczba) i **Twoja odpowiedź** na białym (liczba `#B45309`, pod nią „za nisko o 8,6%” / „za wysoko o …” / „co do złotówki!”),
  - skala 8 000–24 000: szara linia, jasnoniebieskie pole odpowiedzi punktowanych (mediana × 0,75 … mediana × 1,25), granatowy znacznik „prawda” nad linią i pomarańczowa kropka „Ty” na linii; pod spodem opis „Jasne pole = odpowiedzi, które dają punkty (do ±25% od mediany).”,
  - plakietka źródła: „{n} transakcji · Dane do {data}”,
  - przycisk „Następna runda →” (w ostatniej rundzie: „Zobacz wynik”) i link do strony obszaru („Ceny w dzielnicy Nowa Huta”, „Ceny na Zabłociu”).

### 3.4 Podsumowanie (`4-podsumowanie-*.png`)
- Lewa kolumna: **karta wyniku** na granacie z siatką:
  - logo SprzedanoZa.pl i etykieta „Quiz · Kraków”,
  - „Mój wynik”, liczba „346/500” (Schibsted 64 → 96 px, „/500” w kolorze `#8FB0FF`),
  - tytuł („Bystry kupujący”), pasek postępu (wynik / 500),
  - zdanie zachęty: „Brakuje 4 pkt do tytułu „…”. Zagrasz jeszcze raz?” (przy najwyższym tytule: „Najwyższy tytuł. Znasz rynek lepiej niż ogłoszenia.”).

  Ta karta jest jednocześnie wzorem **obrazka do udostępniania** (rozdz. 5).
- Pod kartą przyciski „Udostępnij wynik” (z ikoną) i „Zagraj jeszcze raz”.
- Prawa kolumna: tabela „Twoje odpowiedzi” (`<table>`):
  - kolumny Okolica (`th scope="row"`, pod nazwą różnica w %), Ty (`#A3520C`), Prawda (pogrubiona), Punkty (liczba `#1F4FD1` i mini-pasek 56 px),
  - pod tabelą źródło,
  - na telefonie tabela mieści się bez przewijania.
- Pod obiema kolumnami, na jasnoszarym pasku, dwie karty-linki: „Ceny we wszystkich dzielnicach” (strona miasta) i „Policz ratę kredytu” (kalkulator).

---

## 4. Logika gry (z `Quiz.dc.html`, metoda `renderVals()`)

**Punkty za rundę:**
```
różnica% = |odpowiedź / mediana − 1| × 100
punkty   = max(0, round(100 × (1 − różnica% / 25)))
```
Trafienie daje 100, każdy 1% różnicy odejmuje 4 punkty, a od 25% różnicy w górę jest 0.

**Opis różnicy:** `(odpowiedź / mediana − 1) × 100`, jedno miejsce po przecinku, polski przecinek. Wartość ujemna to „za nisko o X%”, dodatnia „za wysoko o X%”, a gdy |d| < 0,05%, napis brzmi „co do złotówki!”.

**Komentarz do wyniku rundy:**

| Punkty | Komentarz |
|---|---|
| ≥ 95 | Strzał w dziesiątkę! |
| 75–94 | Bardzo blisko |
| 50–74 | Nieźle |
| 1–49 | Daleko, ale punktuje |
| 0 | Pudło |

**Tytuły (suma z 5 rund):**

| Suma | Tytuł |
|---|---|
| 450–500 | Rzeczoznawca |
| 350–449 | Notariusz by się nie powstydził |
| 250–349 | Bystry kupujący |
| 150–249 | Czytelnik ogłoszeń |
| 0–149 | Turysta |

**Pozycje na skali wyniku:** `pozycja% = clamp((wartość − 8 000) / 16 000 × 100, 0, 100)`. Dla innych miast dobierz zakres skali i suwaka do rozpiętości median, np. od ok. 0,6 × najniższej do ok. 1,3 × najwyższej, zaokrąglone do tysięcy.

**Rundy w prototypie** (stała lista, mediany z 12 miesięcy do 30.09.2026):

| # | Okolica | Typ | Mediana zł/m² | Transakcje | Obszar na mapie |
|---|---|---|---|---|---|
| 1 | Łagiewniki-Borek Fałęcki | dzielnica | 16 416 | 235 | ŁAG |
| 2 | Nowa Huta | dzielnica | 12 481 | 501 | NH |
| 3 | Stare Miasto | dzielnica | 19 759 | 635 | SM |
| 4 | Zabłocie | osiedle w Podgórzu | 19 142 | 433 | POD (cała dzielnica, z opisem „Zabłocie leży w Podgórzu”) |
| 5 | Prądnik Biały | dzielnica | 14 700 | 2228 | PBI |

**W produkcji:** losuj 5 okolic na grę spośród obszarów z **co najmniej 20 transakcjami**, zgodnie z zasadą strony obszaru. Mieszaj typy (dzielnice i osiedla) oraz poziomy cen, a w jednej grze nie powtarzaj okolicy. Z prawdziwą mapą osiedle pokazuj własnym obrysem, a nie całą dzielnicą. Do wyniku i opisów zawsze bierz datę danych i liczbę transakcji z bieżącej aktualizacji.

**Przykładowe odpowiedzi** na zrzutach wyniku i podsumowania to 15 000 / 13 500 / 18 000 / 17 000 / 14 500, co daje 65 + 67 + 64 + 55 + 95 = 346 pkt.

---

## 5. Udostępnianie wyniku

- „Udostępnij wynik”: na telefonie natywne udostępnianie (`navigator.share`), na desktopie menu z opcjami „Kopiuj link”, Facebook, X, WhatsApp.
- Link prowadzi do strony quizu z parametrem wyniku, np. `/quiz/?wynik=346`. Taka strona ma własny **obrazek Open Graph** wygenerowany na serwerze według karty wyniku z 3.4 (1200 × 630 px, granat z siatką, logo, wynik, tytuł) i tytuł strony w stylu „Mam 346/500 w quizie SprzedanoZa.pl – a Ty?”.
- Osoba wchodząca z linku widzi zwykły ekran startowy, ewentualnie z dopiskiem „Twój znajomy ma 346 pkt. Pobijesz?”.

---

## 6. Monetyzacja

- Jedno miejsce reklamowe pod kartą quizu, z etykietą „Reklama” i **stałą wysokością** (280 px na telefonie, 110 px na desktopie), żeby zmiana ekranu ani ładowanie reklamy nie przesuwały treści.
- Nie wstawiaj reklam między rundami ani na nakładkach. Psułyby rytm gry i dają ryzyko przypadkowych kliknięć.
- Partner kredytowy nie występuje w quizie. Kontekst finansowy daje karta „Policz ratę kredytu” na podsumowaniu.

---

## 7. Dostępność i zachowanie

- Wszystkie elementy sterujące to prawdziwe `<button>`, `<input>` z `<label>` i `<a>`. Cele dotyku min. 44 px.
- Mapa ma `role="img"` z opisem, np. „Mapa dzielnic Krakowa, podświetlona: Nowa Huta”. Kolor nie jest jedynym nośnikiem informacji: zgadywany obszar ma też „?” i pierścień, a w odsłonie każdy obszar ma wartość liczbową.
- Wynik rundy ogłaszany przez `aria-live="polite"`. Po „Sprawdź” i „Następna runda” przenieś fokus na nagłówek karty, a na telefonie przewiń do niego.
- Bez animacji wymagających ruchu. Jeśli dodacie np. wjazd liczby punktów, wyłącz go przy `prefers-reduced-motion: reduce`.
- Tokeny, kroje i kolory są takie same jak w głównym `HANDOFF.md` (rozdz. 2).

---

## 8. Do decyzji

- Lista okolic: losowana co grę czy jedna „gra dnia” wspólna dla wszystkich (łatwiejsze porównywanie wyników).
- Poziomy trudności (dzielnice → osiedla → ulice) i quiz dla kolejnych miast.
- Czy zapisywać najlepszy wynik lokalnie (`localStorage`) i pokazywać go na starcie.
- Treść zachęty na stronie z linku do udostępnionego wyniku.
