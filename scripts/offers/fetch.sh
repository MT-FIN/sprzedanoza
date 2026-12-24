#!/usr/bin/env bash
# Część uruchamiana w WSL: baza lokalna, pobranie cenników, plik do wysłania (data/raw/offers/export.gz).
set -uo pipefail
cd "$(dirname "$0")/../.."
exec 9>/tmp/sprzedanoza-offers.lock
flock -n 9 || { echo "Poprzednie pobieranie jeszcze trwa."; exit 0; }
mkdir -p data/raw/offers
export OFFERS_RAW_DIR="$PWD/data/raw/offers"
rm -f data/raw/offers/export.gz
bash scripts/dev/wsl_db.sh start 9>&- || exit 1
bash scripts/dev/manage.sh migrate --noinput offers | tail -1
bash scripts/dev/manage.sh update_offers "$@"; RC=$?
bash scripts/dev/manage.sh export_offers data/raw/offers/export.tmp && mv data/raw/offers/export.tmp data/raw/offers/export.gz || exit 1
exit $RC
