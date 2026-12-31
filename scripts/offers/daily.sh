#!/usr/bin/env bash
# Codzienne ceny ofertowe: pobranie na tym komputerze (WSL) i wysłanie na serwer. Uruchamia Harmonogram zadań Windows
# (scripts/offers/install_task.ps1) przez Git Bash. Od 31.12.2026 WYŁĄCZONE: pobiera serwer, to tylko rezerwa.
# Uwaga: zastępuje oferty na serwerze lokalnymi – przed użyciem docs/ceny-ofertowe.md, „Powrót na komputer”.
set -uo pipefail
cd "$(dirname "$0")/../.."
mkdir -p data/raw/offers
LOG=data/raw/offers/daily.log
exec >>"$LOG" 2>&1
echo "=== $(date '+%F %T') start"
MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- bash scripts/offers/fetch.sh "$@"; RC=$?
if [ -f data/raw/offers/export.gz ]; then
  ssh -i ~/.ssh/sprzedanoza_ed25519 -o BatchMode=yes -o ConnectTimeout=20 root@85.214.12.197 \
    'sudo -u sprzedanoza /srv/sprzedanoza/app/deploy/manage.sh import_offers -' < data/raw/offers/export.gz \
    && mv data/raw/offers/export.gz data/raw/offers/export-wyslany.gz || RC=1
fi
echo "=== $(date '+%F %T') koniec, kod $RC"
exit $RC
