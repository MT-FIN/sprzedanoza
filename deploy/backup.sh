#!/usr/bin/env bash
# Kopia bazy: pg_dump (format custom) do /srv/sprzedanoza/backups, 7 dni lokalnie;
# jeśli ustawiono RCLONE_REMOTE – także poza serwerem (30 dni dziennych + kopia z 1. dnia miesiąca na 1 rok).
# Użycie: backup.sh [etykieta]   (domyślnie: daily)
set -euo pipefail
APP=/srv/sprzedanoza
set -a; . $APP/.env; set +a
TAG=${1:-daily}
F=$APP/backups/sprzedanoza-$(date +%Y%m%d-%H%M)-$TAG.dump
hc() { [ -n "${HC_BACKUP_URL:-}" ] && [ "$TAG" = daily ] && curl -fsS -m 10 --retry 3 "$HC_BACKUP_URL$1" >/dev/null || true; }
trap 'hc /fail' ERR
hc /start

pg_dump -Fc -Z 6 -f "$F.tmp" "$PGDATABASE"
mv "$F.tmp" "$F"
echo "Kopia: $F ($(du -h "$F" | cut -f1))"
find $APP/backups -name 'sprzedanoza-*.dump' -mtime +7 -delete

if [ -n "${RCLONE_REMOTE:-}" ] && [ "$TAG" = daily ]; then
  rclone copy --quiet "$F" "$RCLONE_REMOTE/daily/"
  rclone delete --quiet --min-age 30d "$RCLONE_REMOTE/daily/"
  if [ "$(date +%d)" = 01 ]; then
    rclone copy --quiet "$F" "$RCLONE_REMOTE/monthly/"
    rclone delete --quiet --min-age 370d "$RCLONE_REMOTE/monthly/"
  fi
  echo "Wysłano do $RCLONE_REMOTE"
fi
hc ""
