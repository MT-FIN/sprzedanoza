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

# pojedynki z quizu (pseudonimy): kasowane po 30 dniach i nietrzymane w kopiach – tak obiecuje polityka prywatności
$APP/app/deploy/manage.sh purge_duels || echo "purge_duels: błąd"
pg_dump -Fc -Z 6 --exclude-table-data=pages_duel -f "$F.tmp" "$PGDATABASE"
mv "$F.tmp" "$F"
echo "Kopia: $F ($(du -h "$F" | cut -f1))"
find $APP/backups -name 'sprzedanoza-*.dump' -mtime +7 -delete

if [ -n "${RCLONE_REMOTE:-}" ] && [ "$TAG" = daily ]; then
  # --s3-no-head: rclone 1.60 po wysłaniu sprawdza plik zapytaniem HEAD ?versionId=, którego R2 nie obsługuje (501).
  # Integralność zapewnia Content-MD5 weryfikowany przez R2 przy zapisie.
  rclone copy --quiet --s3-no-head "$F" "$RCLONE_REMOTE/daily/"
  rclone delete --quiet --min-age 30d "$RCLONE_REMOTE/daily/"
  if [ "$(date +%d)" = 01 ]; then
    rclone copy --quiet --s3-no-head "$F" "$RCLONE_REMOTE/monthly/"
    rclone delete --quiet --min-age 370d "$RCLONE_REMOTE/monthly/"
  fi
  echo "Wysłano do $RCLONE_REMOTE"
fi

# zajętość dysku: powyżej 80% kopia zgłasza błąd do healthchecks.io (alert e-mailem)
USED=$(df --output=pcent / | tail -1 | tr -dc 0-9)
echo "Dysk: ${USED}% zajęte"
if [ "$USED" -gt 80 ]; then
  [ -n "${HC_BACKUP_URL:-}" ] && [ "$TAG" = daily ] && curl -fsS -m 10 --retry 3 --data-raw "Dysk zajęty w ${USED}%" "$HC_BACKUP_URL/fail" >/dev/null || true
  exit 0
fi
hc ""
