#!/usr/bin/env bash
# Wdrożenie wersji na serwerze. Uruchamiać jako root:
#   bash /srv/sprzedanoza/app/deploy/deploy.sh            # najnowsza wersja z origin/main
#   bash /srv/sprzedanoza/app/deploy/deploy.sh <commit>   # konkretna wersja (np. cofnięcie)
set -euo pipefail

APP=/srv/sprzedanoza
U=sprzedanoza
REF=${1:-origin/main}
cd $APP/app
as_app() { sudo -u $U -H "$@"; }
log() { printf '\n\033[1m== %s\033[0m\n' "$*"; }

log "Kod: $REF"
as_app git fetch --quiet --tags origin
PREV=$(as_app git rev-parse --short HEAD)
as_app git checkout --quiet --detach "$REF"
NEW=$(as_app git rev-parse --short HEAD)
echo "$PREV → $NEW"

log "Zależności"
as_app uv pip install --quiet --python $APP/venv/bin/python -r requirements.txt

if as_app $APP/app/deploy/manage.sh migrate --check >/dev/null 2>&1; then
  echo "Brak nowych migracji"
else
  log "Kopia bazy przed migracją"
  as_app $APP/app/deploy/backup.sh pre-deploy
  as_app $APP/app/deploy/manage.sh migrate --noinput
fi

log "Pliki statyczne"
as_app $APP/app/deploy/manage.sh collectstatic --noinput --verbosity 0
as_app $APP/app/deploy/manage.sh check --deploy --fail-level WARNING

log "Konfiguracja nginx i systemd"
CERT=/etc/letsencrypt/live/sprzedanoza.pl/fullchain.pem
if [ -f "$CERT" ]; then SITE=deploy/nginx/sprzedanoza.conf; else SITE=deploy/nginx/sprzedanoza-http.conf; echo "Brak certyfikatu – tryb tylko HTTP (deploy/cert.sh)"; fi
install -m 644 $SITE /etc/nginx/sites-available/sprzedanoza
ln -sf /etc/nginx/sites-available/sprzedanoza /etc/nginx/sites-enabled/sprzedanoza
install -m 644 deploy/systemd/*.service deploy/systemd/*.timer /etc/systemd/system/
systemctl daemon-reload
install -d -o $U -g $U -m 750 $APP/offers   # oryginały cenników deweloperów (update_offers.sh)
# sprzedanoza-offers.timer celowo wyłączony: gov.pl nie przyjmuje połączeń z tego serwera (docs/ceny-ofertowe.md)
systemctl enable --quiet sprzedanoza.service sprzedanoza-update.timer sprzedanoza-backup.timer sprzedanoza-restore-test.timer
systemctl start --quiet sprzedanoza-update.timer sprzedanoza-backup.timer sprzedanoza-restore-test.timer
nginx -t -q   # osobno: przy błędzie set -e przerywa (w „a && b” by nie przerwał)
systemctl reload nginx

log "Restart aplikacji"
install -d -o $U -g $U -m 750 $APP/cache $APP/cache/pages
as_app $APP/app/deploy/manage.sh clear_page_cache   # nowe szablony – stare gotowe strony do kosza
systemctl restart sprzedanoza.service
for i in $(seq 1 20); do
  if curl -fsS --unix-socket /run/sprzedanoza/gunicorn.sock -H "Host: sprzedanoza.pl" http://localhost/healthz >/dev/null 2>&1; then
    # drugi raz po restarcie: do tej chwili stara wersja mogła zapisać strony ze starych szablonów
    as_app $APP/app/deploy/manage.sh clear_page_cache
    echo "healthz: ok"; echo "$(date -Is) $NEW (z $PREV)" >> $APP/deployed.log; exit 0
  fi
  sleep 1
done
echo "healthz: BŁĄD – logi: journalctl -u sprzedanoza -n 50; cofnięcie: deploy.sh $PREV" >&2
exit 1
