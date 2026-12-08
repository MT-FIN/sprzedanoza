#!/usr/bin/env bash
# Test odtworzenia kopii (timer sprzedanoza-restore-test, raz w miesiącu; można uruchomić ręcznie jako root).
# Najnowszą kopię dzienną odtwarza do tymczasowej bazy, porównuje liczby rekordów z bazą produkcyjną
# i usuwa bazę testową. Wynik trafia do healthchecks.io (HC_RESTORE_URL), jeśli ustawiono.
set -euo pipefail
APP=/srv/sprzedanoza
set -a; . $APP/.env; set +a
DB=sprzedanoza_restore_test
hc() { [ -n "${HC_RESTORE_URL:-}" ] && curl -fsS -m 10 --retry 3 --data-raw "${2:-}" "$HC_RESTORE_URL$1" >/dev/null || true; }
psql_() { sudo -u postgres psql -At -v ON_ERROR_STOP=1 "$@"; }
cleanup() { sudo -u postgres dropdb --if-exists "$DB" >/dev/null 2>&1 || true; }
fail() { echo "BŁĄD: $1"; hc /fail "$1"; cleanup; exit 1; }
trap 'fail "przerwano w linii $LINENO"' ERR
hc /start

F=$(ls -1t $APP/backups/sprzedanoza-*-daily.dump 2>/dev/null | head -1)
[ -n "$F" ] || fail "brak kopii dziennej"
echo "Kopia: $F ($(du -h "$F" | cut -f1), $(date -r "$F" '+%F %H:%M'))"

cleanup
sudo -u postgres createdb "$DB"
# --no-owner: obiekty należą do postgres; rozszerzenie postgis odtwarza się z kopii
# plik czyta root i podaje na wejście (postgres nie ma dostępu do katalogu kopii)
sudo -u postgres pg_restore --no-owner --no-privileges --exit-on-error -d "$DB" < "$F"

report=""
for t in rcn_unit rcn_transaction stats_pricestat pages_page geo_area geo_street; do
  a=$(psql_ -d "$PGDATABASE" -c "select count(*) from $t")
  b=$(psql_ -d "$DB" -c "select count(*) from $t")
  report+="$t: produkcja $a, kopia $b"$'\n'
  # kopia jest z nocy, więc może być nieco starsza; alarm, gdy brakuje więcej niż 2% rekordów
  [ "$b" -ge $(( a * 98 / 100 )) ] || fail "za mało rekordów w kopii: $t ($b z $a)"
done
med=$(psql_ -d "$DB" -c "select round(median_ppm) from stats_pricestat s join geo_area a on a.id = s.area_id
  where a.kind = 'miasto' and s.period = 'R12' and s.market = 'all' and s.segment = 'all' order by s.period_end desc limit 1")
report+="mediana R12 miasta w kopii: $med zł/m²"
echo "$report"
cleanup
hc "" "$report"
echo "Test odtworzenia: OK"
