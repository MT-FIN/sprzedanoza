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
- **Moduł partnerski** wyświetla się dopiero po ustawieniu `PARTNER_MORTGAGE_URL` (bez fikcyjnego partnera).

## Do zrobienia
- Kalkulatory kosztów zakupu i opłacalności najmu (karty są oznaczone „Wkrótce”).
- Polityka prywatności i kontakt (przed AdSense), linki w stopce.
- Przełącznik rynku zmienia na razie tylko blok nagłówka; wykres i tabela pokazują wszystkie transakcje.
- Pamięć podręczna stron (na razie liczone przy każdym żądaniu).
