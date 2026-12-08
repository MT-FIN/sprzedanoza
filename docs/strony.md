# Strony publiczne (stan 7.12.2026)

Wdrożenie projektu z Claude Design (`docs/design/HANDOFF.md`, paczka `docs/design/SprzedanoZa-pakiet.zip`).

## Adresy
| Adres | Szablon | Dane |
|---|---|---|
| `/` | `site/home.html` | kafelki miast (R12) |
| `/krakow/`, `/krakow/dzielnica/<slug>/` | `site/area.html` | R12 (3 rynki, bieżące i poprzednie okno), Q (8 kwartałów), Y, dzielnice/osiedla, ulice R24 |
| `/krakow/osiedle/<slug>/` | `site/neighbourhood.html` | R12, Y, porównanie z dzielnicą i miastem, mini-mapa z granic OSM |
| `/krakow/ulica/<slug>/` | `site/street.html` | R24 z P10/P90; wariant „za mało danych”, gdy brak statystyki |
| `/kalkulatory/rata-kredytu/?cena=` | `site/calc_mortgage.html` + `calc.js` | mediana miasta do podpowiedzi |
| `/kalkulatory/koszty-zakupu/?cena=&rynek=pierwotny` | `site/calc_costs.html` + `calc-tools.js` | stawki w `pages/costs.py` (RULES) |
| `/kalkulatory/oplacalnosc-najmu/?cena=` | `site/calc_rent.html` + `calc-tools.js` | mediana miasta × 50 m², czynsz z parametru `rent_example_ppm` (domyślnie 60 zł/m²) |
| `/polityka-prywatnosci/`, `/kontakt/` | `site/privacy.html`, `site/contact.html` | dane administratora z `.env` (`OPERATOR_NAME`, `OPERATOR_ADDRESS`, `OPERATOR_ID`, `CONTACT_EMAIL`); bez nich 404 dla odwiedzających, ostrzeżenie w podglądzie |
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
- **Polityka prywatności** (8.12.2026) opisuje stan faktyczny: brak cookies serwisu (poza możliwym `__cf_bm` Cloudflare), logi nginx 14 dni (logrotate), bez dziennika dostępu gunicorna, hosting IONOS SE (Berlin), Cloudflare (USA, DPF + SCC), dane RCN tylko jako agregaty (art. 6 ust. 1 lit. f, obowiązek z art. 14). Sekcja o reklamach Google pojawia się dopiero przy `ADS_MODE=adsense`. **Przed włączeniem AdSense** potrzebna jest certyfikowana przez Google platforma zgód (CMP, TCF) – wymóg Google dla EOG – i aktualizacja polityki. Każda nowa usługa (analityka, formularz, newsletter) = aktualizacja polityki i daty.
- **Moduł partnerski** wyświetla się dopiero po ustawieniu `PARTNER_MORTGAGE_URL` (bez fikcyjnego partnera).

## Do zrobienia
- Uzupełnić dane administratora w `.env` na serwerze i skonfigurować skrzynkę kontaktową (Cloudflare Email Routing).
- Platforma zgód (CMP) przed AdSense.
- Przełącznik rynku zmienia na razie tylko blok nagłówka; wykres i tabela pokazują wszystkie transakcje.
- Pamięć podręczna stron (na razie liczone przy każdym żądaniu).
