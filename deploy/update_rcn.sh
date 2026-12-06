#!/usr/bin/env bash
# Cotygodniowa aktualizacja danych RCN (timer sprzedanoza-update). Ping do healthchecks.io, jeśli ustawiony.
set -uo pipefail
APP=/srv/sprzedanoza
set -a; . $APP/.env; set +a
hc() { [ -n "${HC_UPDATE_URL:-}" ] && curl -fsS -m 10 --retry 3 --data-raw "${2:-}" "$HC_UPDATE_URL$1" >/dev/null || true; }
hc /start
OUT=$($APP/app/deploy/manage.sh update_feeds 2>&1); RC=$?
echo "$OUT"
if [ $RC -eq 0 ]; then hc "" "$(echo "$OUT" | tail -c 9000)"; else hc /fail "$(echo "$OUT" | tail -c 9000)"; fi
exit $RC
