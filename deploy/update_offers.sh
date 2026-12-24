#!/usr/bin/env bash
# Codzienne pobieranie cen ofertowych deweloperów z dane.gov.pl (timer sprzedanoza-offers).
# Ping do healthchecks.io, jeśli w .env ustawiono HC_OFFERS_URL.
set -uo pipefail
APP=/srv/sprzedanoza
set -a; . $APP/.env; set +a
export OFFERS_RAW_DIR=$APP/offers
hc() { [ -n "${HC_OFFERS_URL:-}" ] && curl -fsS -m 10 --retry 3 --data-raw "${2:-}" "$HC_OFFERS_URL$1" >/dev/null || true; }
hc /start
OUT=$($APP/app/deploy/manage.sh update_offers "$@" 2>&1); RC=$?
echo "$OUT"
if [ $RC -eq 0 ]; then hc "" "$(echo "$OUT" | tail -c 9000)"; else hc /fail "$(echo "$OUT" | tail -c 9000)"; fi
exit $RC
