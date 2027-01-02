# Strony publiczne (stan 7.12.2026)

Wdrożenie projektu z Claude Design (`docs/design/HANDOFF.md`, paczka `docs/design/SprzedanoZa-pakiet.zip`).

## Adresy
| Adres | Szablon | Dane |
|---|---|---|
| `/` | `site/home.html` | kafelki miast (R12) |
| `/krakow/`, `/krakow/dzielnica/<slug>/` | `site/area.html` | R12 (3 rynki, bieżące i poprzednie okno), Q (8 kwartałów), Y, dzielnice/osiedla, ulice R24 |
| `/krakow/osiedle/<slug>/` | `site/neighbourhood.html` | R12, Y, porównanie z dzielnicą i miastem, mini-mapa z granic OSM |
| `/krakow/ulica/<slug>/` | `site/street.html` | R24 z P10/P90; wariant „za mało danych”, gdy brak statystyki |
| `/krakow/ranking/` | `site/ranking.html` | dzielnice i osiedla (R12), zmiana r/r rynku wtórnego, m² za 500 tys. (`pages/rankings.py`) |
| `/raporty/<slug>/` | `site/report.html` | liczby zamrożone w `Report.payload` (`build_report`) |
| `/kalkulatory/` | `site/calc_index.html` | lista kalkulatorów (`views.CALCULATORS`) |
| `/kalkulatory/rata-kredytu/?cena=` | `site/calc_mortgage.html` + `loan.js` | `costs.loan_plan`, mediany miast |
| `/kalkulatory/zdolnosc-kredytowa/?dochod=&raty=&miasto=` | `site/calc_capacity.html` + `capacity.js` | `costs.credit_capacity`, mediany R12 dzielnic (`data.district_prices`) |
| `/kalkulatory/koszty-zakupu/?cena=&rynek=pierwotny` | `site/calc_costs.html` + `calc-tools.js` + `costs.js` | stawki w `pages/costs.py` (RULES), plan gotówki `costs.start_plan` |
| `/kalkulatory/oplacalnosc-najmu/?cena=` | `site/calc_rent.html` + `rent.js` (i `purchaseCosts` z `calc-tools.js`) | mediana Krakowa × 50 m², czynsz ze stawek miast `RENT_PPM` w `views.py` |
| `/polityka-prywatnosci/`, `/kontakt/` | `site/privacy.html`, `site/contact.html` | dane administratora z `.env` (`OPERATOR_NAME`, `OPERATOR_ADDRESS`, `OPERATOR_ID`, `CONTACT_EMAIL`); bez nich 404 dla odwiedzających, ostrzeżenie w podglądzie |
| `/poradniki/`, `/poradniki/<slug>/`, `/o-serwisie/` | `site/guides.html`, `site/guides/<slug>.html`, `site/about.html` | teksty w szablonach, liczby i przykłady na bieżąco z R12 (`pages/guides.py`). **Publikacja:** data w `Guide.published` / `ABOUT_PUBLISHED`, dopiero po akceptacji właściciela; bez niej strona jest tylko w podglądzie (404, bez linków i mapy strony) |
| `/metodologia/`, `/szukaj/`, `/szukaj/podpowiedzi`, `/sitemap.xml` | | |

## Widoczność
- Lokalnie (`DJANGO_DEBUG=1`) i dla zalogowanej obsługi (`is_staff`): wszystkie strony, także szkice, z paskiem „Podgląd”.
- Pozostali: dopiero po `SITE_PUBLIC=1` i tylko strony `approved`. Wcześniej `/` pokazuje „Wkrótce”, reszta 404.
- `robots`: `index, follow` tylko dla stron zatwierdzonych, kwalifikujących się (≥ 20 transakcji) i po przeglądzie; sitemap zawiera tylko takie strony.
- Linki między stronami prowadzą wyłącznie do stron, które się kwalifikują i są widoczne dla danego odbiorcy.

## Decyzje podjęte przy wdrożeniu (rozdz. 12 HANDOFF)
- **Zmiana r/r** = mediana ostatnich 12 mies. vs poprzednich 12 mies. (stabilniejsza dla małych obszarów niż kwartał do kwartału). `compute_stats` liczy dwa okna R12.
- **Kartogram**: kafelki wszędzie, układ wyliczany automatycznie z położenia obszarów (`charts.tile_grid`). Progi kolorów: dla Krakowa z projektu, dla innych miast z kwintyli median dzielnic.
- **Mapa obszarów** (8.12.2026): na stronach miasta i dzielnicy domyślny widok „Mapa” – dzielnice/osiedla w prawdziwych granicach OSM jako SVG z serwera (`data.area_map`, bez bibliotek i podkładów zewnętrznych), kolory jak w kafelkach; „Kafelki” jako drugi widok. Mapa, kafelki, panel i tabela mają wspólny wybór. Geometria uproszczona do ok. 1 px i trzymana w pamięci podręcznej (24 h). Na telefonie etykiety małych obszarów są ukryte (`.sm`). Podpis „granice © OpenStreetMap” wymagany przez ODbL.
- **Odmiana nazw**: `Area.name_locative` („na Zabłociu”) z `data/locatives/<miasto>.tsv` (`load_locatives`); ulice: `Street.title_phrase` albo reguła `geo.grammar` (odmienia tylko pewne końcówki przymiotnikowe, inaczej mianownik).
- **Ulica → osiedle/dzielnica**: `Street.main_neighbourhood/main_district` = obszar z największą liczbą transakcji (`compute_stats`).
- **Interpunkcja w Schibsted Grotesk**: kropka, przecinek, dwukropek i średnik z IBM Plex Sans (`fonts.css`, `unicode-range`), bo krój ma bardzo szerokie odstępy przy tych znakach.
- **Reklamy**: `ADS_MODE=placeholder` pokazuje zarezerwowane, oznaczone miejsca; `adsense` wstawia jednostki; `off` – nic.
- **Kalkulatory kosztów i najmu** (8.12.2026): stawki tylko w `pages/costs.py` (`RULES`, ze źródłami w docstringu); serwer liczy wynik startowy (widoczny bez JS i dla Google), `calc-tools.js` dostaje te same stawki z `<script id="calc-rules">` i liczy tymi samymi wzorami – testy `CostsTests` mają wartości policzone ręcznie. Taksa po nowelizacji z 5.11.2026 (Dz.U. 2026 poz. 1370): wniosek do KW 300 zł, wypis 12 zł/str., nowe progi > 2 mln zł. Przy zmianie przepisów: poprawić `RULES`, testy i teksty FAQ/„Jak liczymy”.
- **Kalkulator kosztów zakupu, wersja rozbudowana** (2.01.2027): gotówka na start (wkład, koszty, bank, remont), kroki „kiedy i za co zapłacisz”, porównanie wtórny/deweloper, lista oszczędności, ściągawka według ceny i gotówka w miastach. Algorytm jest w dwóch miejscach: `costs.purchase_costs` / `start_plan` oraz `calc-tools.js` / `costs.js` – zmieniać razem. Założenia do przeglądu co pół roku: `BANK_VALUATION` i `BANK_INSURANCE` po 400 zł (serwisy finansowe: wycena 300–1000 zł, polisa ok. 300–800 zł rocznie), `FINISH_PER_M2` 2200 zł (muratordom.pl: 1800–3500 zł/m² w 2026), `RENOVATION` 30 000 zł (nasze założenie), zadatek 10% (zwyczaj). PCC przy wspólnym zakupie: kalkulator trzyma się stanowiska KIS (14.12.2026), FAQ opisuje odmienne wyroki NSA (III FSK 281/25, III FSK 525/25; źródło: pit.pl, 22.12.2026) – sprawdzać, czy urząd zmienił zdanie.
- **Kalkulator najmu, wersja rozbudowana** (1.01.2027): przykłady z 5 miast (mediana × metraż, czynsz z ogłoszeń), gotówka albo kredyt, zysk po 10–25 latach w porównaniu z obligacjami, wykres rok po roku, „co, jeśli”, próg czynszu, tabela rentowności w miastach. Algorytm jest w dwóch miejscach: `costs.rent_plan` / `rent_needed` i `rent.js` (`plan`, `needed`) – zmieniać razem. Dane do odświeżania: `RENT_PPM` (stawki z ogłoszeń, VI 2026, co pół roku), stopa obligacji `alt` i opis EDO w szablonie (co kwartał). Założenia 2,5% wzrostu czynszów i cen to cel inflacyjny NBP, nie prognoza. Parametr `rent_example_ppm` nie jest już używany.
- **Kalkulator raty, wersja rozbudowana** (1.01.2027): raty równe i malejące, nadpłaty (co miesiąc, jednorazowo; skraca okres albo zmniejsza ratę), zmiana oprocentowania po N latach, prowizja i ubezpieczenia w RRSO, wykres salda z wyborem miesiąca, tabela „co, jeśli stopy się zmienią” z własną stopą (0,1–25%), ile m² w miastach, harmonogram lata/miesiące z CSV, ściągawka rat. Algorytm jest w dwóch miejscach: `costs.loan_plan` i `costs.rrso` (wynik startowy, testy) oraz `loan.js` (`plan`, `rrso`) – zmieniać razem; `loan.js` da się wczytać w Node i porównać. Obliczenia zapisują się w adresie po `#` (nie trafiają na serwer). Oprocentowanie startowe to `views.MORTGAGE_RATE` (średnia NBP dla nowych kredytów) – aktualizować razem z podpisem pod polem i FAQ. Zdolność korzysta z tej samej stopy; najem i poradniki nadal biorą `mortgage_rate_example` (domyślnie 7%).
- **Kalkulator zdolności, wersja rozbudowana** (1.01.2027): kwota to mniejsza z dwóch: raty do 50% dochodu przy obecnej stopie oraz rata mieszcząca się w dochodzie po kosztach utrzymania przy stopie +2,5 p.p.; okres do zdolności najwyżej 25 lat, limity liczone jak 5% miesięcznie. Koszty utrzymania: minimum socjalne IPiSS (`costs.CAPACITY`, publikacja co kwartał – aktualizować ze zmianą daty w „Jak liczymy”). Zakres „w bankach zwykle” (0,8–1,1 wyniku) i zdanie o 5–8% ponad medianę pochodzą z zestawienia 11 banków z XII 2026; pilnuje tego `test_capacity_close_to_banks`. Tabela „Co zmieni Twoją zdolność”, „Ile trzeba zarabiać” (`costs.income_needed`), wkład własny ogranicza cenę (min. 10%). Algorytm jest w dwóch miejscach: `costs.py` i `capacity.js`. Wynik jest wyższy niż w dawnej wersji (40% dochodu przy 7%).
- **Kalkulatory: adresy pod SEO** (14.12.2026): każdy kalkulator ma własny adres, tytuł, H1 i FAQ – także zdolność kredytowa (wcześniej `#zdolnosc` na stronie raty; Google nie widzi fragmentu po `#`, a „kalkulator zdolności kredytowej” to osobne zapytanie). Stare linki `#zdolnosc` przekierowuje `calc.js`. `/kalkulatory/` to strona zbiorcza zamiast przekierowania. Wspólny przełącznik `inc/calc_nav.html` na każdej stronie kalkulatora przenosi cenę (`?cena=`; ze strony zdolności – cenę, na jaką Cię stać); canonical bez parametrów. Zdolność: rata do 40% dochodu netto, wkład 20% (`costs.CAPACITY_DSTI`, `CAPACITY_DOWN`) – ten sam wzór w `calc.js`, wynik startowy i tabela dzielnic liczone na serwerze (widoczne bez JS).
- **Polityka prywatności** (8.12.2026) opisuje stan faktyczny: brak cookies serwisu (poza możliwym `__cf_bm` Cloudflare), logi nginx 14 dni (logrotate), bez dziennika dostępu gunicorna, hosting IONOS SE (Berlin), Cloudflare (USA, DPF + SCC), dane RCN tylko jako agregaty (art. 6 ust. 1 lit. f, obowiązek z art. 14). Sekcja o reklamach Google pojawia się dopiero przy `ADS_MODE=adsense`. **Przed włączeniem AdSense** potrzebna jest certyfikowana przez Google platforma zgód (CMP, TCF) – wymóg Google dla EOG – i aktualizacja polityki. Każda nowa usługa (analityka, formularz, newsletter) = aktualizacja polityki i daty.
- **Blok „Co wpływa na cenę”** (10.12.2026) na stronach miasta, dzielnicy, osiedla i ulicy.
  - **Dane:** `compute_stats` zapisuje skład transakcji (`stats.Composition`, same liczniki):
    - udział rynku pierwotnego;
    - udział lokali < 30 m² i z ≥ 4 izbami;
    - mediana metrażu;
    - największa liczba transakcji pod jednym adresem.

    Okna: R12 bieżące i rok wcześniej oraz R24, a dla ulic tylko R24. Do tego mediany segmentów miasta (`PriceStat.segment` = `m2_lt30`, `rooms_4plus`).
  - **Teksty:** `pages/factors.py` składa je z reguł. Osiedle porównujemy z dzielnicą, dzielnicę z miastem, ulicę z jej osiedlem. Kierunek wpływu („podnosi/obniża”) wynika z różnicy median rynków w obszarze (albo w obszarze odniesienia) i median segmentów miasta. Ze zmiany r/r liczymy też wariant „przy niezmienionym składzie”.
  - **Bez wyraźnych różnic w składzie** blok mówi wprost, że różnica wynika z położenia i cech budynków, których rejestr nie opisuje.
  - **Kraków (Q3 2026):** blok jest na wszystkich 341 stronach; 102 strony mają typowy skład.
  - **Kalibracja:** progi są na górze `factors.py`, testy w `PriceFactorsTests`.
  - **Uwaga:** „izby” według RCN to zwykle pokoje, czasem razem z kuchnią; opisane w podpisie bloku.
- **Moduł partnerski** wyświetla się dopiero po ustawieniu `PARTNER_MORTGAGE_URL` (bez fikcyjnego partnera).

## Do zrobienia
- ~~Dane administratora i skrzynka kontaktowa~~ – zrobione 8.12.2026 (dane w `.env`, Email Routing działa).
- Platforma zgód (CMP) przed AdSense.
- Przełącznik rynku zmienia na razie tylko blok nagłówka; wykres i tabela pokazują wszystkie transakcje.
- Pamięć podręczna stron (na razie liczone przy każdym żądaniu).

## Sprawdź cenę mieszkania (`/sprawdz-cene/`, 14.12.2026)
Cena z ogłoszenia na tle podobnych transakcji. Kod: `src/pages/checker.py` (obliczenia), `views.price_check`,
szablon `templates/site/price_check.html`, skrypt `static/site/js/check.js`.

- **Porównania:** ten sam rynek, 24 miesiące do `data_until`, metraż od połowy do dwukrotności podanego. Poziomy:
  ulica → osiedle → dzielnica → miasto; pierwszy z co najmniej 20 transakcjami. Tylko statystyki zbiorcze.
- **Korekty z danych** (liczone na miasto i rynek; wspólna pamięć na dysku „pages”, liczona od razu przez `clear_page_cache` przy wdrożeniu i po `update_feeds`, bo na zimno trwa ok. 4 s):
  - trend: indeks o stałym składzie – cena za m² po korekcie za metraż względem mediany swojego osiedla, mediana
    kwartalna, wygładzona ±1 kwartał, przeliczenie na ostatni kwartał danych (maks. ±15%). Sama mediana miasta
    na rynku pierwotnym myliła wzrost cen ze zmianą lokalizacji sprzedaży (Mogilska: +13,4% zamiast +10,2%);
  - metraż: cena względem mediany osiedla × rynek × rok w przedziałach metrażu, interpolacja liniowa;
  - piętro: to samo dla przedziałów kondygnacji (w RCN kondygnacja 1 = parter).
- **Stan mieszkania:** szacunek redakcyjny (`checker.CONDITIONS`), pokazany jako „szacunek”. Rynek wtórny:
  −12% / −5% / 0 / +5% / +10%; pierwotny: deweloperski 0, pod klucz +8%.
- **Miejsce postojowe, komórka:** odejmowane od ceny oferty (w RCN to osobne lokale).
- **Werdykt:** percentyl ceny oferty w rozkładzie po korektach: <P10, P10–25, P25–75, P75–90, >P90.
- **Prywatność:** wklejone ogłoszenie analizuje tylko przeglądarka; parametry trafiają do serwera w adresie (dzienniki
  14 dni). Wyniki z parametrami mają `noindex` i nie trafiają do pamięci podręcznej stron.
- **Wejścia:** menu, stopka, blok „Ile kosztuje” na stronach obszarów (`?gdzie=`), pasek szacunku na stronach ulic.
- **Do zrobienia (wersja 2):** zdjęcie lub zrzut ogłoszenia (model AI, limit zapytań, bez zapisu obrazu).

## Ceny według metrażu (15.12.2026)
- Koszyki metrażu (`stats.models.SIZE_BUCKETS`): do 35, 35–50, 50–70, od 70 m² – segmenty `size_*` w `PriceStat` (R12, wszystkie rynki) dla miasta, dzielnic i osiedli; ulice bez koszyków (za mało transakcji).
- Sekcja „Ceny według metrażu” na stronach miasta, dzielnicy i osiedla: mediana zł/m², różnica wobec całego obszaru, mediana ceny całego lokalu, liczba transakcji. Koszyk od 10 transakcji, sekcja od 2 koszyków; zdanie o różnicy małe/duże przy różnicy ≥ 3%.
- Szacunek „Ile kosztuje 50 m²” liczy z mediany koszyka, do którego wpada wybrany metraż (serwer i `site.js`), bez koszyka – z mediany całego obszaru.
- Bez podziału koszyków na rynek pierwotny/wtórny i bez osobnych stron dla koszyków (ryzyko „scaled content”).

## Ranking dzielnic i raport cen (21.12.2026)

**Ranking** (`/<miasto>/ranking/`, `Page.kind = ranking`, liczony na bieżąco w `pages/rankings.py`):
- tabele dzielnic i osiedli: mediana R12, różnica wobec miasta, zmiana r/r, m² za 500 tys. zł, liczba transakcji, sortowanie;
- **zmiana r/r tylko z rynku wtórnego** i tylko przy ≥ 100 transakcjach wtórnych w obu oknach (`YOY_MIN_N`).
  Mediana wszystkich transakcji w obszarze zmienia się głównie ze składem (Tonie +44% r/r przy +16 pkt proc.
  rynku pierwotnego; na rynku wtórnym zmiany mieszczą się w ±12%);
- **znany rodzaj rynku** (26.12.2026): zmianę r/r dla rynku pierwotnego i wtórnego liczymy tylko, gdy w obu oknach
  ≥ 90% transakcji ma w rejestrze rodzaj rynku (`Site.r12_prev`, `MARKET_KNOWN_YOY`). Poznań w oknie IX 2024 – VIII 2025
  miał 20%, więc zmian nie pokazuje (wrócą same, gdy okno się przesunie). Tak samo wykres rynku w porównywarce;
- obszar z ≥ 50% transakcji spod jednego adresu (`Composition.n_top_address`) ma w tabeli dopisek;
- zdania „najdrożej / najtaniej”, FAQ i zestawienia w raporcie biorą tylko obszary z ≥ 20 transakcjami
  i bez dominującego adresu (`rankings.headline`) – np. Zacisze-Zalesie-Szczytniki (59% spod jednego adresu)
  i Jerzmanowo (10 transakcji, typowo 144 m², szeregowce) zostają w tabeli Wrocławia, ale nie w nagłówku;
- poziom główny: dzielnice, gdy jest ich ≥ 10 ze statystyką, inaczej osiedla (Wrocław, Poznań – dawne dzielnice);
- stronę zakłada `refresh_pages` jako szkic (kwalifikacja: ≥ 5 obszarów ze statystyką); link ze strony miasta
  pod tabelą dzielnic, gdy ranking jest widoczny.

**Raport** (`Report` + `Page.kind = raport`):
- `manage.py build_report --edition 2026-12` liczy dane z miast publicznych i zapisuje je w `Report.payload`;
  strona czyta tylko payload, więc cytowane liczby nie zmieniają się po cotygodniowej aktualizacji.
  Bez `--force` istniejącej edycji nie nadpisujemy; `--force` przelicza i odsyła stronę do przeglądu
  (`needs_review`). `--preview` – także miasta niezatwierdzone (lokalnie);
- sekcje: wnioski (zdania wyłącznie z liczb raportu), tabela miast, wykres kwartałów (8 ostatnich, kolory
  z palety kategorialnej w stałej kolejności, podpisy końców linii, dymek, tabela), najdroższe/najtańsze
  obszary, gdzie drożeje (rynek wtórny), metraż, metodologia i „jak cytować”;
- miasta mają różne daty „dane do” (rejestr uzupełnia powiaty z różnym opóźnieniem; w XII 2026 Warszawa
  tylko do 31.05.2026) – raport podaje datę przy każdym mieście i ostrzega, że porównania są orientacyjne;
- link do najnowszego widocznego raportu: strona główna i strony rankingów.

## Mapa Polski na stronie głównej (26.12.2026)

18 miast wojewódzkich na mapie w nagłówku. Miasto z zatwierdzoną stroną to link z medianą, pozostałe mają opis „w przygotowaniu”
(na telefonie nazwa po dotknięciu kropki). Nowe miasto włącza się samo po zatwierdzeniu strony. Kod: `src/pages/poland.py`,
`inc/poland_map.html`; kształty w `src/pages/poland_map.json` z `scripts/boundaries/mapa_polski.py` (PRG, GUGiK).

Pod nagłówkiem cztery kafelki narzędzi (`inc/tools.html`): Gdzie mnie stać?, Porównaj okolice, Sprawdź cenę, quiz. Sekcje numeruje `SectionNumbers`.

Karty miast (`rankings.home_cards`): mediana, zmiana r/r, 8 kwartałów i skrajne okolice według `headline()`, na poziomie głównym rankingu (dzielnice albo osiedla).

## Gdzie mnie stać? (`/gdzie-mnie-stac/`, 23.12.2026)

Budżet, metraż, miasto i rynek → mapa i lista dzielnic albo osiedli z trzema statusami. Kod: `src/pages/afford.py`, szablon `afford.html`, `static/site/js/afford.js`.

- **W budżecie**: budżet/m² ≥ mediana; **na styk**: między Q1 a medianą; **za drogo**: poniżej Q1.
- Rynek „wszystkie”: mediana koszyka metrażu obszaru (n ≥ 10), a bez niej całego obszaru. Rynek pierwotny/wtórny: mediana rynku bez podziału na metraż (takich koszyków nie liczymy).
- Poziom domyślny jak w rankingu: dzielnice, a we Wrocławiu i Poznaniu osiedla (przełącznik na stronie).
- Liczy tylko serwer; JS pobiera tę samą stronę z parametrami i podmienia `#wynik`. Bez JS działa przycisk formularza.
- W indeksie i mapie strony jest tylko adres bez parametrów; wyniki z parametrami mają noindex i nie trafiają do pamięci podręcznej stron.

## Interaktywne tabele i wykres (23.12.2026)

Kod: `static/site/js/interact.js` (na każdej stronie), `inc/table_tools.html`, `inc/city_pick.html`. Bez JS widać wszystkie dane, a kontrolki są ukryte.

- **Sortowanie**: `table[data-sortable]`, przycisk `data-sort="klucz"`, wartość w `data-<klucz>` wiersza (liczba bez formatowania). Pusta wartość = brak danych i zawsze trafia na koniec.
- **Filtry** (tabele od 8 wierszy): nazwa bez względu na polskie znaki, dzielnica, cena wobec mediany, zmiana r/r, a w „Gdzie mnie stać?” – status budżetu. Po zmianie budżetu filtr i sortowanie zostają; zmiana miasta lub poziomu czyści filtry.
- **Wybór miast w raporcie**: jeden stan dla całej strony (tabela miast, wykres, tabela kwartałów, karty dzielnic, metraż), co najmniej jedno miasto. Lista „Gdzie drożeje” i wnioski dotyczą zawsze wszystkich miast. Kolor miasta się nie zmienia.
- **Wykres raportu**: „Cena zł/m²” albo „Zmiana w %” od pierwszego kwartału, w którym dane mają wszystkie widoczne miasta; oś dopasowuje się do wybranych miast, kliknięcie kwartału zatrzymuje dymek.
- **Wykres trendu** na stronach miast i okolic reaguje też na najechanie kursorem.

## Porównywarka okolic (`/porownaj/`, 23.12.2026)

Do czterech miast, dzielnic lub osiedli obok siebie, także z różnych miast. Kod: `src/pages/compare.py`, widok `compare_page`, szablon `compare.html`, wspólny wykres `inc/mchart.html`.

- Wybór jest w adresie: `?o=krakow/dzielnica/debniki&o=krakow/dzielnica/podgorze`, dodatkowo `metraz`, `rynek`, `okres=rok`. Bez JS działa pole „Dodaj” (parametr `dodaj` → przekierowanie na najlepsze trafienie).
- Tylko obszary z widoczną stroną (co najmniej 20 transakcji); pozostałe pomijamy z komunikatem.
- Wykres: kwartały dla miast i dzielnic, a gdy jest osiedle – lata (kwartałów dla osiedli nie liczymy).
- Zmiana r/r jak w rankingu: rynek wtórny, co najmniej 100 transakcji w obu latach.
- W indeksie i mapie strony jest tylko `/porownaj/`; zestawienia mają noindex, a linki do nich `rel="nofollow"`.

## Co nowego w okolicy (23.12.2026)

Blok na stronach miast, dzielnic i osiedli oraz sekcja na stronie głównej. Kod: `src/pages/news.py`, `inc/news.html`.

- Podstawa: data wpisu aktu w rejestrze (`Transaction.version_ts`), nie data naszego importu. Okno kończy się na ostatnim wpisie dla miasta: 4 tygodnie, a przy mniej niż 10 aktach 12 tygodni; poniżej 10 aktów bloku nie ma.
- Liczymy tylko akty podpisane najwyżej rok przed końcem okna, bo data wpisu zmienia się też przy hurtowych poprawkach starych aktów (Gdańsk).
- To porcja nowych danych, nie zmiana cen – blok mówi o tym wprost i odsyła do trendu.
- Wynik dla całego miasta liczy się raz i leży w pamięci „pages” (`news.warm()` po imporcie i wdrożeniu).
- Pomiar z 23.12.2026: we wszystkich 5 miastach wpisy przybywają co tydzień (150–800), ale akt trafia do rejestru po ok. 6–14 tygodniach, a w Warszawie po 23–25.

## Mapa połączona z tabelą (23.12.2026)
Strony miast (dzielnice) i dzielnic (osiedla). Kod: `data.map_layers`, `templates/site/inc/areas_map.html`, obsługa `[data-map]` w `static/site/js/site.js`.

- **Tabela → mapa**: najechanie na wiersz obrysowuje obszar, kliknięcie go wybiera (mapa, kafelki, panel), przycisk „na mapie” dodatkowo przewija do mapy (działa też z klawiatury).
- **Filtr → mapa**: obszary spoza wyników filtra są przygaszone (zdarzenie `sz:filtered` z `interact.js`); gdy wybrany obszar odpadnie, panel pokazuje pierwszy z listy.
- **Kolor na mapie**: cena, zmiana r/r, liczba transakcji. Zmiana warstwy sortuje tabelę według tej samej kolumny. Bez JavaScriptu zostaje cena.
- **Zmiana r/r**: rynek wtórny, co najmniej 100 transakcji w obu latach, jak w rankingu; warstwa i kolumna od 3 obszarów z danymi. Brąz = spadek, szary = zmiana poniżej 1%, niebieski = wzrost.
- **Liczba transakcji**: pięć klas z kwintyli; warstwy nie ma, gdy progi się zlewają (np. 5 dzielnic Wrocławia i Poznania).

## Moje okolice (`/moje-okolice/`, 23.12.2026)
Lista do 12 miast, dzielnic, osiedli i ulic oznaczonych gwiazdką. Kod: `src/pages/favs.py`, `templates/site/favs.html`, `inc/fav_btn.html`, `static/site/js/favs.js`.

- **Bez kont i cookie**: lista jest tylko w `localStorage` (klucz `sz-okolice`). Serwer dostaje ścieżki stron (`/moje-okolice/dane?p=…`) i oddaje te same agregaty, co na stronach miejsc. Opisane w polityce prywatności.
- **Co się zmieniło**: przeglądarka pamięta ostatnio widzianą medianę i datę danych; po nowych danych karta pokazuje różnicę i znacznik „Nowe dane” (do pierwszego obejrzenia listy).
- **Gdzie**: gwiazdka w nagłówku strony miejsca, ikona z licznikiem w menu, blok z 4 kartami na stronie głównej (tylko gdy lista nie jest pusta).
- Strona listy ma `noindex` i nie ma jej w mapie witryny. Miejsce, które spadło poniżej progu, zostaje na liście z informacją zamiast ceny.

## Quiz „Zgadnij cenę” (`/zgadnij-cene/`, 24.12.2026)
5 rund: okolica na mapie, gracz zgaduje medianę zł/m² z 12 miesięcy. Wygląd, punkty i tytuły według projektu Claude Design: `docs/design/quiz/HANDOFF-quiz.md`. Kod: `src/pages/quiz.py`, `templates/site/quiz.html`, `static/site/js/quiz.js`.

- **Miasta**: wybór na ekranie startowym, do tego tryb „5 miast” (po jednej okolicy z każdego). Dane miasta: `/zgadnij-cene/dane?miasto=…` (pamięć podręczna 10 minut).
- **Pula okolic**: dzielnice i osiedla (Wrocław i Poznań: osiedla) z widoczną stroną, od 20 transakcji i bez dominującej jednej inwestycji. Osiedle ma własny obrys.
- **Punkty**: 100 minus 4 za każdy 1% różnicy, 0 od 25%.
- **Losowanie** (w przeglądarce): najwyżej jedna okolica z ceną w granicach 8% od mediany miasta (w trybie „5 miast” czasem więcej), bo pole odpowiedzi startuje od tej mediany. Kto nic nie zmienia, dostaje zwykle 194–278 z 500 punktów (symulacja 4000 gier na miasto).
- **Wyzwanie**: link `?miasto=…&gra=id-id-…&wynik=…` daje te same okolice i wynik znajomego. Adresy z parametrami mają `noindex`. Zwykła gra niczego nie zapisuje; zapis jest tylko w pojedynku.

### Pojedynek 1 na 1 (1.01.2027)
Kod: `src/pages/duels.py` (zasady), `templates/site/duel.html` (wynik), `static/site/js/duel.js` (udostępnianie, czekanie, lista), model `pages.Duel`.

- **Przebieg**: gracz a kończy zwykłą grę, podaje pseudonim i dostaje link `/zgadnij-cene/pojedynek/<kod>/`. Gracz b gra te same okolice i po każdej rundzie widzi odpowiedź rywala. Potem pod tym samym linkiem jest wynik. Liczy się pierwszy rywal, który skończy.
- **Ceny są zamrożone** w `Duel.rounds`, więc tygodniowa aktualizacja nie zmienia wyniku. Punkty liczy serwer tym samym wzorem co `quiz.js`.
- **Bez kont**: kto jest a, a kto b, pamięta przeglądarka (`sz-pojedynki`, `sz-pseudonim` w localStorage). Oszukać można, bo ceny są publiczne – bez nagród to nie szkodzi.
- **Rewanż**: `?rewanz=<kod>`, jeden na pojedynek (`parent`, `a_was`), stan serii liczy `duels.series()` (tylko pojedyncze pojedynki).
- **Mecz do 2 albo 3 wygranych** (`target`, parametr `do` przy tworzeniu): kilka pojedynków połączonych przez `parent`, `leg` to numer starcia, a `a_before`/`b_before` stan sprzed starcia (zapisany, bo starsze starcia mogą wygasnąć). Następne starcie zaczyna zawsze gracz b, czyli ten, kto właśnie odpowiedział – gracze się nie zderzą, a każdy wysyła link raz na turę. Miasto i pseudonimy są stałe przez cały mecz, remis nie daje punktu. Zasady: `duels.match()`, `duels.going()`.
- **Wygląd punktów**: wynik na metce z ceną (`.mtk`, motyw z logo), pod nim kształty okolic z gry wypełnione w tylu procentach, ile było punktów (`.okol`; `inc/duel_side.html`, po zwykłej grze `quiz.js`). W tekście do wysłania zostają kwadraty emoji, bo czat nie pokaże kształtów.
- **Pseudonimy**: 2–16 znaków, litery, cyfry, spacja, myślnik; filtr wulgaryzmów w `clean_name()`.
- **Dane**: kasowane po 30 dniach (`purge_duels` w `deploy/backup.sh` i przy tworzeniu), bez kopii zapasowych (`--exclude-table-data`). Limit 3000 nowych na dobę. Strony pojedynków mają `noindex` i `no-store`.

Różnice wobec projektu: mapa w prawdziwych granicach zamiast kafelków; po rundzie okolice z kolejnych rund zostają na mapie jako „?” (projekt pokazywał ceny wszystkich, czyli też przyszłe odpowiedzi); obrazki do udostępniania są gotowe, po jednym na tytuł (`static/site/img/og-quiz-*.png`), a liczba punktów jest w tytule linku; zakres odpowiedzi sięga końca suwaka, bo najdroższe osiedla przekraczają 30 tys. zł/m².

## Podpowiedzi w pustej wyszukiwarce

Po kliknięciu w puste pole (`site.js`, `hints()`), we wszystkich formularzach `data-search`:
- **Ostatnio oglądane**: do 4 miejsc z localStorage (`sz-ostatnie`, zapisujemy 6). Wpis tworzy strona miejsca (`ctx["seen"]` → `data-seen` w `base.html`). Lista nie trafia na serwer, bo strony publiczne są wspólne w pamięci podręcznej; opis w polityce prywatności. Bez ceny, bo zapisana mogłaby być nieaktualna.
- **Proponowane** (miasta): `/szukaj/podpowiedzi` z pustym `q` zwraca `suggested` – widoczne miasta od największej liczby transakcji z 12 miesięcy.
- Porównywarka pomija ulice, a bieżącej strony nie podpowiadamy.

## Ceny w mojej okolicy

Przycisk na stronie głównej (`data-geo`) i pierwszy wiersz podpowiedzi w pustym polu. Kod: `locate()` w `site.js`, `src/pages/nearby.py`, adres `POST /szukaj/w-poblizu`.
- O lokalizację pytamy dopiero po kliknięciu. Punkt jest zaokrąglany w przeglądarce do 3 miejsc po przecinku (ok. 100 m) i idzie w treści POST, nie w adresie, więc nie trafia do dzienników. Nie zapisujemy go.
- Wynik to najmniejszy obszar z widoczną stroną: osiedle, dzielnica, miasto. Przy dokładności gorszej niż 2 km od razu miasto.
- Poza naszymi miastami podajemy najbliższe miasto z danymi i odległość do jego granicy.
- W porównywarce wybór dopisuje okolicę do porównania, w „Moich okolicach” do listy.

## Obrazki do udostępniania i panel boczny

- `/obraz/<adres strony>.png` (miasto, dzielnica, osiedle, ulica, ranking) i `/obraz/start.png` (pozostałe strony; quiz ma własne). 1200 × 630, dane w `src/pages/og.py`, rysowanie w `src/pages/og_draw.py` (Pillow, fonty strony w woff2).
- Tylko dla widocznych stron i tylko z agregatów pokazanych na stronie. Miejsce bez statystyki ma obrazek ogólny.
- Gotowe pliki leżą w pamięci `pages`, czyszczonej po aktualizacji danych. Parametr `v` w adresie zmienia się z danymi.
- Panel w prawej kolumnie (`inc/side_panel.html`, od 900 px): cena, gwiazdka, porównanie (bez ulic), sprawdzenie ceny, rata. Stoi nad reklamą.

## Strona miasta: mapa w nagłówku i zwijana tabela

- `inc/hero_map.html`: te same kształty i kolory co duża mapa (`amap`), od 900 px szerokości; kliknięcie otwiera stronę dzielnicy.
- Tabela obszarów od 13 wierszy pokazuje 5 pierwszych i 5 ostatnich według bieżącego sortowania (`data-short`, `interact.js`). Wszystkie wiersze są w HTML, a filtr tabeli rozwija listę.

## Mapka na stronie ulicy

- `src/pages/streetmap.py`, `inc/street_map.html`. `Street.geom` jest puste (nie mamy osi ulic), więc pas powstaje z punktów adresowych PRG: adresy skupione co 25 m, połączone najkrótszą siecią, otoczone buforem i wygładzone (osiedle pod jedną nazwą to obszar, nie plątanina kresek). Przerw ponad 400 m nie łączymy.
- To adresy wszystkich budynków, nie miejsca transakcji; podpis mówi to wprost. Bez adresów mapki nie ma.

## Ceny według budynków (tylko podgląd lokalny)

Kod: `src/pages/buildings.py`, tabela na stronie ulicy. Włącza ją `BUILDINGS_ENABLED` (= `DEBUG`), więc na produkcji jest wyłączona do czasu decyzji użytkownika i opinii prawnej. Przed publikacją trzeba zmienić metodologię.
- Tylko mediana, typowy metraż i liczba transakcji; budynek od 10 transakcji w 24 miesiącach. Bez numerów lokali i pojedynczych cen.
- Numer z `NR_PORZ` w rejestrze, potwierdzony w PRG na tej samej ulicy. Najbliższy adres PRG się nie nadaje: we Wrocławiu numer zgadza się w ok. 50% transakcji, w Krakowie, Warszawie i Gdańsku w ok. 90%.
- Poznań nie podaje adresów w rejestrze, więc nie ma tam tabeli.
- Zasięg (26.12.2026): 1614 budynków przy 653 ulicach (Warszawa 662, Wrocław 369, Gdańsk 296, Kraków 287).

## Spis ulic (/<miasto>/ulice/)

Lista A–Z wszystkich widocznych ulic miasta (`data.street_index`), w mapie strony, widoczna razem ze stroną miasta. Osiedla i dzielnice mają pod kartami pełną listę swoich ulic. Powód: 26.12.2026 do 207 stron ulic nie prowadził żaden link. Okruszki pomijają obszary bez własnej strony.

## Menu główne (31.12.2026)
`inc/menu.html` – jedna struktura na komputer i telefon: Ceny mieszkań (miasta z medianą, ranking, ulice), Narzędzia, Kalkulatory, Wiedza, przycisk „Sprawdź cenę” w kształcie metki z logo (`.nv-cta`, na telefonie z podpisem i odcinkiem „zł/m²”) i gwiazdka „Moje okolice”.
- **Dane:** `pages/menu.py`, zmienna `MENU` w `context.py`. Tylko widoczne miasta i strony; wynik leży w pamięci stron, więc odświeża go ta sama aktualizacja lub zatwierdzenie strony. Podgląd liczy je za każdym razem.
- **Podświetlenie grupy:** `SECTIONS` w `pages/menu.py`. Nowe narzędzie lub dział trzeba dopisać tam i w `inc/menu.html`.
- **Zachowanie** (`site.js`): od 760 px panel otwiera najechanie myszą (z krótkim opóźnieniem), kliknięcie lub klawiatura; Escape zamyka. Poniżej 760 px grupy rozwija dotknięcie. Bez JS działa samo najechanie.

## Dla mediów (`/dla-mediow/`, 31.12.2026)
`pages/press.py` (dane, CSV), `pages/press_draw.py` (PNG 1600 × 900), `site/press.html`. Wszystko z najnowszego widocznego raportu (`Report.payload`), więc liczby są zamrożone razem z nim; bez raportu strona daje 404.
- **Publikacja:** `press.PUBLISHED` = data. `None` oznacza sam podgląd: bez linków w menu i stopce, bez mapy strony.
- **Kontakt:** `PRESS_EMAIL` (puste = `CONTACT_EMAIL`) i `PRESS_PHONE` (puste = bez telefonu) w `.env`.
- **Wygląd grafik** (`press_draw.STYLES`, przypisanie w `press.files()`): jasna „papier” i ciemna „granat” (plik z końcówką `-ciemna`, przełącznik na stronie), „mapa” tylko dla ceny za metr, „metki” odłożone na grafiki do postów (w podglądzie `ceny-za-metr.png?styl=metki`). Nowy wykres sprawdzać w jasnej i ciemnej. Po zmianie wyglądu podbić `press.LOOK` (adres grafiki, cache).
- **Slider:** do 959 px każdy wykres jest osobną kartą, następna wystaje z prawej, a strzałki są nad wykresem (na dole karty nikt ich nie widział). Szerzej: jedna karta, miniatury pod spodem.
- **Zmiany rok do roku:** dwa wykresy (miasta; dzielnice z największą zmianą). Rynek wtórny na pierwszym miejscu, brak wartości = „brak porównania”. Korzystają z `sec_yoy`, `yoy` i `movers_*` raportu.
- **Grafiki:** `press.GRAPHICS`. Parametr `v` zmienia się z przeliczeniem raportu. Wykresu kwartałów celowo nie ma: mediana obu rynków razem skacze po zmianie zestawu nowych inwestycji (Warszawa, IV kw. 2025: +10%, rynek wtórny bez zmian). Można go dodać, gdy raport będzie zawierał kwartały rynku wtórnego.

## Plan zakupu mieszkania (`/plan-zakupu/`, 2.01.2027)

Kreator: budżet → metraż → okolica → kompromisy → „Twój plan” (arkusz A4, zapis do PDF przez druk w przeglądarce).
- Kod: `src/pages/plan.py` (tabela cen okolic, tylko agregaty n ≥ 10), widok `plan_page`, `templates/site/plan.html`, `static/site/js/plan.js`, style `.pz-*`.
- Liczy wyłącznie przeglądarka. Zdolność bierze z `capacity.js`, koszty z `calc-tools.js`. Przy zmianie stawek w `costs.py` nic tu nie trzeba poprawiać.
- Budżet: najwyższa cena (co 1000 zł), przy której kredyt mieści się w zdolności, a oszczędności bez rezerwy starczają na wkład, koszty, opłaty banku i remont. „Wszystko jedno” liczymy jak rynek wtórny.
- Wkład 10% albo 20%: oba budżety widać obok siebie, startujemy od 20%. Kredyt powyżej 80% ceny liczymy drożej o `LOW_DOWN_MARGIN` = 0,3 p.p. (także w porównywarce). To założenie: PKO BP +0,25, Pekao +0,2/+0,4, mBank +0,36/+0,45, BPS +0,25 p.p. do spadku długu do 80% wartości. Przyjmuje go 10 z 14 banków, 20% wymagają Millennium, BNP Paribas, ING i UniCredit (kredytpolska.pl, 2.01.2027). Limity 80% i 90%: Rekomendacja S KNF, pkt 15.5. Sprawdzać co kwartał.
- Statusy okolic jak w „Gdzie mnie stać?”: mediana w budżecie, na styk (od dolnego kwartyla), za drogo.
- Stan w localStorage `sz-plan`, zapisywany dopiero po zmianie. W PDF nie ma dochodu, a budżet można ukryć.
- Druk: nazwana strona `@page plan`, reguły działają tylko na stronie z `.pz`. Pełny plan z 5 okolicami mieści się na jednej stronie.
- Kod QR (`static/site/img/qr-plan.svg`) prowadzi na `https://sprzedanoza.pl/plan-zakupu/`.
- Oferty z porównywarki (`sz-oferty`) pokazuje w „Twoim planie” i w PDF, chyba że budżet jest ukryty.
- Dalej: negocjacje i formalności (do sprawdzenia przez eksperta).

## Formalności (`/formalnosci-zakupu/`, 2.01.2027)
Lista kroków od sprawdzenia księgi wieczystej do spraw po zakupie. Warianty: używane/od dewelopera, z kredytem/za gotówkę.
- **Opublikowana 2.01.2027 decyzją właściciela, zanim treść sprawdził prawnik** (sprawdza ją pod publicznym adresem). Po jego uwagach: poprawić treść i `LAW_DATE`, dodać link w menu, zgłosić adres przez IndexNow. Wycofanie: `formalities.PUBLISHED = None`.
- Kod: `src/pages/formalities.py` (treść), `templates/site/formalities.html`, `static/site/js/formalnosci.js`, style `.fm-*`. Stan w localStorage `sz-formalnosci`; przy pierwszym wejściu rynek i kredyt z `sz-plan`.
- Terminy: decyzja 21 dni od wniosku i co najmniej 14 dni związania (ustawa o kredycie, art. 14), wady 14 i 30 dni (ustawa deweloperska, art. 41), IN-1 14 dni (gov.pl). Sprawdzone w tekstach ustaw 2.01.2027.
- Do pilnowania: rządowy projekt zmian w ustawie deweloperskiej (zakaz podnoszenia ceny, wyższy zwrot opłaty rezerwacyjnej; druk 3530, 2.01.2027 w Sejmie) oraz projekt logowania do ksiąg wieczystych.

## Porównywarka ofert (`/porownaj-oferty/`, 2.01.2027)

Do 4 ofert obok siebie: cena na tle aktów, typowy przedział, koszty zakupu, remont, pełny koszt, gotówka na start, rata z czynszem.
- Użytkownik wkleja treść ogłoszenia. Stron portali nie pobieramy: blokują automaty i zabraniają tego w regulaminach.
- `static/site/js/ad-tools.js`: odczyt ogłoszenia i pole miejsca, wspólne z „Sprawdź cenę”. Cena: najpierw „cena …”, potem pierwsza kwota od 100 tys. zł (dalej bywają „podobne ogłoszenia”). Miejsce tylko przy pełnej zgodności nazwy; `miejsca?miasto=` zawęża do miasta z ogłoszenia.
- `static/site/js/offers.js`: tabela i koszty. Ocena z `/porownaj-oferty/wynik` (`views.offer_result`), czyli `checker.check`, same statystyki zbiorcze, bez pamięci podręcznej.
- Oszczędności, dochód i kredyt bierze z planu (`sz-plan`), jeśli jest. Oferty zapisuje w localStorage `sz-oferty`.
- Remont: generalny i deweloperski `FINISH_PER_M2` × m², odświeżenie `RENOVATION`, pozostałe stany 0 zł. Szacunek redakcyjny.
- „Sprawdź cenę” ma przy wyniku przycisk „Dodaj do porównania ofert”.
- **Rozmowa o cenie** (`#negocjacje`): propozycja na suwaku, skutek dla kosztu, raty i gotówki, argumenty z danych, pytania i wiadomość do skopiowania. Suwak startuje od mediany, ale od 2% do 10% poniżej ceny z ogłoszenia (założenie redakcyjne). Nie podajemy „typowej zniżki”, bo nie mamy danych o cenie ofertowej i końcowej tego samego mieszkania.

## Statystyki odwiedzin

Cloudflare Web Analytics, włączone w panelu Cloudflare 2.01.2027 (skrypt dokleja Cloudflare, w kodzie serwisu go nie ma). Opis w polityce prywatności, sekcja „Statystyki odwiedzin”. Przy wyłączeniu albo zmianie narzędzia trzeba poprawić politykę i jej datę. „Unique visitors” w Cloudflare liczy też boty, więc do oceny ruchu służą Web Analytics i kliknięcia w Search Console.
