#!/usr/bin/env bash
# manage.py na serwerze z sekretami z /srv/sprzedanoza/.env. Uruchamiać jako użytkownik sprzedanoza:
#   sudo -u sprzedanoza /srv/sprzedanoza/app/deploy/manage.sh <komenda>
set -euo pipefail
APP=/srv/sprzedanoza
set -a; . $APP/.env; set +a
cd $APP/app
exec $APP/venv/bin/python manage.py "$@"
