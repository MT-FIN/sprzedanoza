# Plan wdrożenia SprzedanoZa.pl na VPS (6.12.2026)

Serwer: VPS Linux S `sprzedanoza-prod`, **85.214.12.197** (2 vCore, 4 GB RAM, 120 GB NVMe), Berlin, Ubuntu 24.04.4 LTS. Domena: sprzedanoza.pl.
Dostęp: `ssh -i ~/.ssh/sprzedanoza_ed25519 root@85.214.12.197` (tylko klucz; hasło root w menedżerze haseł właściciela, do konsoli awaryjnej w panelu).
Kto robi co: **Ty**: kroki w panelach (dostawca, rejestrator, Cloudflare, GitHub), bo wymagają logowania na Twoje konta. **Claude**: wszystko w kodzie i na serwerze przez SSH z tego komputera; każde polecenie zatwierdzasz.

## Architektura
```
Użytkownik ─► Cloudflare (DNS, HTTPS, cache, ochrona) ─► VPS Berlin
                                                         ├─ nginx (TLS Let's Encrypt, pliki statyczne, nagłówki)
                                                         ├─ gunicorn + Django (3 procesy, systemd)
                                                         ├─ PostgreSQL 17 + PostGIS (tylko localhost)
                                                         └─ timery systemd: import RCN, statystyki, kopie zapasowe
Kopie bazy ─► Cloudflare R2 (poza serwerem, darmowe do 10 GB)
Poczta kontakt@sprzedanoza.pl ─► Cloudflare Email Routing ─► Twoja obecna skrzynka
```
Dodatkowe koszty: 0 zł. Cloudflare Free, R2 do 10 GB, Email Routing, UptimeRobot i GitHub (repozytorium prywatne) są bezpłatne.

## Do czasu startu serwis jest niewidoczny dla Google
Na razie mamy tylko panel admina i szkice stron, bez szablonów publicznych. Do startu:
- `robots.txt` blokuje wszystko, a nginx dodaje nagłówek `X-Robots-Tag: noindex`;
- pod `/` stoi strona „Wkrótce”;
- panel admina jest pod nieoczywistym adresem i za Cloudflare Access (logowanie kodem z e-maila).

Dzięki temu Google nie zaindeksuje pustej ani roboczej wersji. Złe pierwsze wrażenie przy scaled content trudno potem odkręcić.

---

## Etap 0. Dostępy i decyzje (Ty, ok. 30 min)
- [x] **Adres IP serwera** i Ubuntu 24.04 (85.214.12.197).
- [x] **Dostęp SSH** (klucz dodany przy tworzeniu serwera). Claude wygeneruje osobny klucz `~/.ssh/sprzedanoza_ed25519` i poda klucz publiczny. Dodajesz go w panelu dostawcy albo przy pierwszym logowaniu hasłem root. Hasła root nie podawaj w czacie: wpiszesz je sam, gdy SSH o nie poprosi.
- [ ] **Zapora w panelu dostawcy:** otwarte porty 22, 80 i 443.
- [x] **Konto GitHub i prywatne repozytorium**: https://github.com/MT-FIN/sprzedanoza, deploy key serwera (tylko odczyt) dodany `sprzedanoza` (kod dziś nie jest w gicie). Alternatywa bez GitHuba: wysyłka plików przez `rsync`. Jest prostsza, ale bez historii zmian i bez łatwego cofania.
- [ ] **Konto Cloudflare (Free):** dodaj domenę i zmień serwery DNS (nameservery) u rejestratora na te z Cloudflare. Propagacja zajmuje od kilku minut do 24 h, więc warto zrobić to od razu.
- [x] **Adres docelowy poczty** dla kontakt@sprzedanoza.pl (8.12.2026).

## Etap 1. Przygotowanie kodu do produkcji (Claude, lokalnie) – ZROBIONE 6.12.2026
Pierwszy commit lokalnie (`main`); czeka na puste repozytorium na GitHubie. Testy: 15 zielonych, `check --deploy` bez uwag, `update_feeds --skip-fetch` dla Krakowa 39 s.
- [ ] `git init`, `.gitignore` (bez `.env`, `data/raw`, `__pycache__`), pierwszy commit, wysłanie do prywatnego repozytorium.
- [ ] Ustawienia produkcyjne: `DEBUG=0`, `SECRET_KEY` i `ALLOWED_HOSTS` z `.env`, `CSRF_TRUSTED_ORIGINS`, `SECURE_PROXY_SSL_HEADER`, ciasteczka tylko przez HTTPS, HSTS (najpierw krótki), logi do journald, adres admina z `.env`.
- [ ] Przypięte wersje w `requirements.txt` (Django 6.1.x, psycopg, gunicorn).
- [ ] Strona „Wkrótce”, `robots.txt` i endpoint `/healthz` (sprawdza połączenie z bazą) dla monitoringu.
- [ ] Folder `deploy/`:
  - `provision.sh`: jednorazowa konfiguracja serwera, idempotentna;
  - `deploy.sh`: `git pull` → zależności → kopia bazy → `migrate` → `collectstatic` → restart;
  - konfiguracja nginx, unity systemd (gunicorn, timery);
  - `backup.sh` i `update_rcn.sh`.
- [ ] Testy zielone lokalnie.

## Etap 2–4. Serwer, baza, aplikacja (Claude przez SSH) – ZROBIONE 6.12.2026
`deploy/provision.sh` → `git clone` do `/srv/sprzedanoza/app` → `deploy/deploy.sh`. PostgreSQL 17.12 + PostGIS 3.7.0, Python 3.13.18, gunicorn za nginx (na razie tylko HTTP), timery kopii (2:15) i importu (pn 3:30). Port 80 otwarty u dostawcy; 443 do sprawdzenia po certyfikacie.
- [ ] Logowanie tylko kluczem (root: `prohibit-password`); aplikacja działa jako nieuprzywilejowany użytkownik `sprzedanoza` (bez sudo i bez SSH). Osobny użytkownik z sudo nic tu nie dodaje – klucz do niego dawałby te same uprawnienia.
- [ ] `ufw`: 22, 80, 443; `fail2ban`; `unattended-upgrades` (automatyczne łatki bezpieczeństwa).
- [ ] Strefa czasowa Europe/Warsaw, plik wymiany (swap) 2 GB, synchronizacja czasu.

## Etap 3. Baza danych (Claude, ok. 20 min)
- [ ] PostgreSQL 17 i PostGIS z oficjalnego repozytorium PGDG. W Ubuntu 24.04 domyślnie jest PostgreSQL 16, a lokalnie mamy 17, więc wersje się zgadzają.
- [ ] Nasłuch tylko na localhost, osobna rola `sprzedanoza` z długim hasłem w `.env`.
- [ ] Strojenie pod 4 GB RAM: `shared_buffers=1GB`, `effective_cache_size=2.5GB`, `work_mem=16MB`, `maintenance_work_mem=256MB`, `random_page_cost=1.1` (NVMe).

## Etap 4. Aplikacja (Claude, ok. 30 min)
- [ ] Python 3.13 przez `uv` (ta sama wersja co lokalnie), venv w `/srv/sprzedanoza/venv`, kod w `/srv/sprzedanoza/app`.
- [ ] Biblioteki systemowe GDAL, GEOS i PROJ z apt; test `manage.py check --deploy`.
- [ ] gunicorn (3 procesy) jako usługa systemd, nginx jako reverse proxy z plikami statycznymi i kompresją.
- [ ] `migrate`, `collectstatic`, konto administratora (hasło wpisujesz Ty).

## Etap 5. Domena, HTTPS, poczta (Ty i Claude)
Stan 6.12.2026: DNS w Cloudflare (peyton/rita.ns.cloudflare.com, delegacja w NASK od 12:53), certyfikat Let's Encrypt do 6.03.2027 (`certbot renew --dry-run` OK), nginx na HTTPS, przekierowania http→https i www→bez www działają. Do zrobienia: proxy Cloudflare (pomarańczowa chmurka) + Full (strict), Email Routing, Cloudflare Access, Search Console.
- [ ] Rekordy DNS w Cloudflare: `sprzedanoza.pl` i `www` (A → IP serwera, proxy włączone); `www` przekierowuje 301 na domenę bez www.
- [ ] Certyfikat Let's Encrypt (`deploy/cert.sh`, odnawianie automatyczne). Kolejność: rekordy w Cloudflare najpierw **DNS only** (szara chmurka) → `cert.sh` → `deploy.sh` (przełącza nginx na HTTPS) → włączenie proxy (pomarańczowa chmurka), SSL **Full (strict)**, „Always Use HTTPS”.
- [ ] Cloudflare Access na ścieżce admina (darmowy dla 50 osób).
- [x] Email Routing (8.12.2026): kontakt@ przekierowane na skrzynkę właściciela, test OK. W DNS: MX route1-3.mx.cloudflare.net, SPF `v=spf1 include:_spf.mx.cloudflare.net ~all`, DKIM `cf2024-1._domainkey`. Brak DMARC (opcjonalnie: Email → DMARC Management). Tylko odbiór – odpowiedzi wychodzą z prywatnego adresu; wysyłka jako kontakt@ wymaga SMTP (np. Brevo).
- [ ] Weryfikacja domeny w Google Search Console (rekord TXT). Bez wysyłania mapy strony aż do startu.

## Etap 6. Dane (Claude) – przeniesione 6.12.2026 (zrzut 29 MB, baza 289 MB; liczności i mediana zgodne)
- [ ] Lokalnie `pg_dump -Fc` (baza ma 559 MB, zrzut będzie mniejszy), przesłanie przez `scp`, na serwerze `pg_restore`.
- [ ] Kontrola liczności: 112 941 lokali, 86 794 czystych, 2805 statystyk, 341 stron. Mediana R12 dla Krakowa: 14 983 zł/m².
- [ ] Próbny przebieg aktualizacji już na serwerze: `fetch_rcn` (ostatnie 12 miesięcy) → … → `refresh_pages`. To sprawdza cały łańcuch importu w środowisku produkcyjnym.

**7.12.2026 – szablony stron wdrożone** (commit 8ef6343, kopia przed migracją `backups/sprzedanoza-20261207-2011-pre-deploy.dump`). Na serwerze: `load_locatives` (124), `compute_stats` (3050 statystyk, dane do 30.09.2026), `refresh_pages` (341 stron kwalifikuje się). Dla gości nadal „Wkrótce” i 404 na podstronach; obsługa po zalogowaniu widzi wszystko z paskiem „Podgląd”. Czasy renderowania na serwerze 0,01–0,17 s.

## Etap 7. Automatyzacja i monitoring (Claude, ok. 1 h)
- [ ] **Import RCN co tydzień** (noc z niedzieli na poniedziałek, timer systemd): `fetch_rcn` za ostatnie 12 miesięcy → `normalize_rcn` → `geocode_units` → `assign_areas` → `refresh_feed_months` → `compute_stats` → `refresh_pages`. Zapisuje log, a przy błędzie wysyła e-mail.
- [x] **Kopia bazy co noc:** `pg_dump` do `/var/backups` (7 dni na serwerze) i wysyłka `rclone` do Cloudflare R2 (30 dni i 12 kopii miesięcznych). **Raz w miesiącu test odtworzenia** kopii do tymczasowej bazy.
- [ ] Monitoring:
  - UptimeRobot sprawdza `/healthz` co 5 min i wysyła alert e-mailem;
  - healthchecks.io pilnuje, czy import i kopia się wykonały (alert, jeśli timer nie zadziałał).
- [ ] Rotacja logów i alert przy zajętości dysku powyżej 80%.

**Stan 8.12.2026:**
- Kopia nocna (2:15) i aktualizacja (pn 3:30) działają (pierwsze przebiegi 7–8.12). Kopia sprawdza też dysk: > 80% → `/fail` do healthchecks.io.
- Test odtworzenia `deploy/restore_test.sh` (timer: 2. dnia miesiąca 4:30, root): pierwszy przebieg 8.12 OK – liczności tabel zgodne, mediana R12 Krakowa 14 983 zł/m².
- Dziennik dostępu gunicorna wyłączony; ruch loguje tylko nginx (14 dni) – zgodnie z polityką prywatności.
- R2 (9.12.2026): zasobnik `sprzedanoza-kopie` w jurysdykcji UE (endpoint `https://<ACCOUNT_ID>.eu.r2.cloudflarestorage.com`), token ograniczony do zasobnika; pierwsza kopia wysłana, suma MD5 zgodna. rclone 1.60 po wysłaniu robi HEAD `?versionId=`, którego R2 nie obsługuje (501) – stąd `--s3-no-head` w `backup.sh`. Uwaga: nie diagnozować rclone z `-vv` – poziom DEBUG wypisuje klucze z `RCLONE_CONFIG_*`.
- healthchecks.io (9.12.2026): 3 sprawdzenia typu OnCalendar, Europe/Warsaw, tag `sprzedanoza` – kopia `*-*-* 02:15:00` (grace 1 h), aktualizacja RCN `Mon *-*-* 03:30:00` (3 h), test odtworzenia `*-*-02 04:30:00` (2 h). Adresy w `.env` (`HC_*_URL`). Kopia i test odtworzenia wysłały sygnały 9.12; aktualizacja – pierwszy sygnał 14.12.
- UptimeRobot (9.12.2026): monitor HTTP(s) `https://sprzedanoza.pl/healthz` co 5 min, alert e-mailem. Wykrył, że widoki odrzucały HEAD (405) – poprawione (`require_safe`). Email Routing działa od 8.12.

**Świeżość danych Krakowa (8.12.2026):** usługa krajowa ma za 2026-10 tylko 570 rekordów, za 2026-11 – 39 (typowo 1300–1900/mies.), więc dane są kompletne do 30.09.2026. To opóźnienie rejestru, nie błąd importu (pobrane = zliczone w źródle). Wrzesień przeszedł próg wolumenu ledwo (1051 rekordów, 73% mediany przy progu 70%). Do sprawdzenia po aktualizacji 14.12: czy wrzesień i październik przybywają; jeśli wrzesień wyraźnie urośnie, podnieść `VOLUME_RATIO` albo porównywać z tym samym miesiącem rok wcześniej.

## Etap 8. Odbiór (Ty i Claude, ok. 15 min)
- [ ] https://sprzedanoza.pl pokazuje stronę „Wkrótce”; `robots.txt` blokuje indeksowanie; nagłówek `X-Robots-Tag` jest obecny.
- [ ] Admin działa tylko po zalogowaniu przez Cloudflare Access i Django.
- [ ] Restart serwera: wszystko wstaje samo.
- [ ] `deploy.sh` z drobną zmianą działa; cofnięcie do poprzedniej wersji (`git checkout <tag>` + restart) też działa.
- [ ] Wpis w `docs/dev-setup.md` i `CLAUDE.md`: adres, ścieżki, komendy, gdzie są kopie.

**Łącznie:** ok. 1 h Twojej pracy (panele) i 4–6 h pracy Claude, rozłożone na 1–2 dni ze względu na propagację DNS.

---

## Później: start publiczny (osobny plan)
Warunki startu:
1. Szablony stron według projektu z Claude Design.
2. Kalkulatory.
3. Zatwierdzone strony Krakowa.
4. Strona metodologii.
5. Polityka prywatności i cookies z banerem zgód (Consent Mode v2, wymagany dla AdSense w EOG).

### Lista techniczna przed startem (14.12.2026)
Zrobione w kodzie:
- [x] Pamięć podręczna gotowych stron (`config/middleware.py`, pliki w `/srv/sprzedanoza/cache/pages`, 6 h). Działa dopiero przy `SITE_PUBLIC=1`, tylko dla niezalogowanych i adresów bez parametrów. Czyszczona przy zapisie strony lub parametru w panelu, po cotygodniowej aktualizacji RCN i przy każdym wdrożeniu (`manage.py clear_page_cache`). Nagłówek `X-Page-Cache: hit/miss`.
- [x] Strona 404 w wyglądzie serwisu (przed startem minimalna, jak „Wkrótce”), `templates/500.html` bez bazy i plików statycznych.
- [x] `server_tokens off` w naszym vhoście nginx (wspólny `nginx.conf` z perfhub bez zmian).

Po stronie właściciela (panel Cloudflare, rejestrator, Google):
- [x] (14.12.2026) Cloudflare Access na ścieżce panelu (Zero Trust → Access → aplikacja „self-hosted” na `sprzedanoza.pl/<DJANGO_ADMIN_URL>`, logowanie kodem z e-maila tylko dla własnego adresu).
- [-] (pominięte 14.12.2026: rejestrator obsługuje DNSSEC tylko na własnych serwerach DNS) DNSSEC: Cloudflare → DNS → Settings → Enable DNSSEC, rekord DS wpisać u rejestratora domeny.
- [ ] Google Search Console: usługa „Domena”, rekord TXT w Cloudflare DNS.
- [ ] Zmiana hasła konta administratora w panelu.
- [ ] (opcjonalnie) Cloudflare Web Analytics – bez cookies.

Przełączniki w `/srv/sprzedanoza/.env` w dniu startu (potem restart usługi) – **ustawione 14.12.2026**, kopia sprzed zmiany: `.env.bak-20261214-start`:
- `SITE_PUBLIC=1` – zdejmuje `noindex` i blokadę w `robots.txt`, włącza pamięć podręczną;
- `ADS_MODE=off` – do czasu akceptacji AdSense (inaczej odwiedzający widzą puste ramki „Reklama”);
- `DJANGO_HSTS_SECONDS=31536000` – po sprawdzeniu, że HTTPS działa wszędzie.

Po starcie:
- mapa strony `https://sprzedanoza.pl/sitemap.xml` w Search Console;
- sprawdzenie nagłówka `X-Page-Cache` i czasów odpowiedzi;
- reguły cache HTML w Cloudflare dopiero wtedy, gdy ruch tego wymaga (wymaga czyszczenia przez API po imporcie).

Skalowanie: gdy obciążenie będzie stale powyżej 60% RAM lub CPU albo po imporcie wszystkich powiatów, przechodzimy na VPS M.

## Ryzyka i zabezpieczenia
| Ryzyko | Zabezpieczenie |
|---|---|
| Utrata danych | Kopie nocne poza serwerem i comiesięczny test odtworzenia; dane RCN da się też pobrać ponownie |
| Nieudany deploy z migracją | `deploy.sh` robi kopię bazy przed `migrate`; tag w gicie dla każdej wersji |
| Przejęcie serwera | Tylko klucze SSH, fail2ban, automatyczne łatki, baza niedostępna z zewnątrz, admin za Cloudflare Access |
| Zmiana lub awaria usługi WFS GUGiK | Import nie nadpisuje danych przy błędzie (status PARTIAL, bez oznaczania braków), a alert przychodzi e-mailem |
| Przedwczesna indeksacja | `robots.txt` i `noindex` do startu |

**Awaria aktualizacji 21.12.2026:** usługa GUGiK w nocy odpowiadała bez wyniku, a na serwerze brakowało `pyproj` (Gdańsk) – żadne miasto się nie zaktualizowało. Poprawki: klient WFS ponawia puste i niepełne odpowiedzi (`rcn/wfs.py`), a usługa `sprzedanoza-update` po błędzie próbuje znowu co 3 godziny (najwyżej 4 uruchomienia na dobę). `pyproj` jest w `requirements.txt`.

**IndexNow (26.12.2026):** po cotygodniowej aktualizacji `update_feeds` zgłasza Bingowi strony zmienione w ostatniej dobie (`manage.sh indexnow`, wszystkie: `--all`, podgląd: `--dry-run`). Klucz jest publiczny. `<lastmod>` w mapie strony pokazuje teraz także datę zmiany danych.
