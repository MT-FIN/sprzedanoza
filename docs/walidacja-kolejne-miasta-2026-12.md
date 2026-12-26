# Kandydaci na kolejne miasta – sprawdzenie danych (26.12.2026)

Źródło: krajowy WFS RCN, lokale z aktów 2025–2026 (próbki, bez importu do bazy); granice: OpenStreetMap (ODbL).
„Czyste” = wolny rynek, lokal mieszkalny, udział 1/1, 15–250 m², 2–80 tys. zł/m². Zasady zbliżone do importu, ale nie identyczne.

| Miasto (TERYT) | Okno 12 mies. | Czyste | Mediana zł/m² | pierwotny / wtórny | Obszary ≥20 | Historia |
|---|---|---|---|---|---|---|
| Katowice (2469) | XII 2025 – XI 2026 | 4 257 | 9 900 | 11 200 / 8 079 | 21 z 22 dzielnic | bez luk w próbkach od 2019 |
| Szczecin (3262) | X 2025 – IX 2026 | 4 064 | 10 300 | 11 700 / 9 489 | 28 z 37 osiedli, 4 dzielnice | pełna od 2023; wcześniej braki |
| Lublin (0663) | X 2025 – IX 2026 | 4 099 | 10 701 | 11 023 / 9 964 | 21 z 27 dzielnic | bez luk w próbkach od 2019 |
| Łódź (1061) | X 2025 – VIII 2026 (11 mies.) | 8 813 | 9 232 | 10 029 / 7 819 | 43 z 57 i 29 z 36 osiedli, 5 dzielnic | prawie brak 2020, 2022, 2023 i I–IX 2025 |
| Gdynia (2262) | VI 2025 – V 2026 | 2 859 | 11 933 | 12 373 / 11 665 | 20 z 21 dzielnic | bez luk w próbkach od 2019 |

Próbka historii: marzec każdego roku 2019–2024, rekordy wydane względem zliczonych. Pełne miesiące oceniono na oko z liczby aktów.

- We wszystkich miastach czyste rekordy mają punkt, ulicę, numer budynku, rodzaj rynku i liczbę izb (99–100%).
- **Lublin:** sprzedaż deweloperska jest oznaczona jako `sprzedazBezprzetargowa` + `rynekPierwotny` (3 693 lokale). Bez osobnej reguły importu rynek pierwotny znika.
- **Szczecin i Lublin:** brak `LOK_CENA_BRUTTO` (0%), więc odpadają transakcje wielolokalowe (Szczecin ok. 1,2 tys., Lublin ok. 0,6 tys. w dwa lata).
- **Łódź:** źródło jest uzupełniane (na początku grudnia nie było lat 2021 i 2024). Zmiana r/r dopiero po uzupełnieniu 2025 r.
- **Gdynia:** dane pełne do V 2026. Sopot (2264): ok. 500 rekordów rocznie, w 2026 tylko 10.

Rekomendacja: Katowice, potem Szczecin i Lublin; Gdynia po sprawdzeniu źródła powiatowego; Łódź po uzupełnieniu 2025 r.
