#!/usr/bin/env bash
# Lokalny PostgreSQL + PostGIS w WSL (środowisko micromamba "seo"). Użycie: bash scripts/dev/wsl_db.sh [start|stop|status]
set -euo pipefail
export MAMBA_ROOT_PREFIX=~/micromamba

PGDATA=~/pgdata
LOG=~/pgdata.log
E=~/micromamba/envs/seo/bin
run() { local c=$1; shift; "$E/$c" "$@"; }  # bez "micromamba run" – pg_ctl start zawieszał go na dziedziczonym stdout

case "${1:-start}" in
  start)
    if [ ! -f "$PGDATA/PG_VERSION" ]; then
      run initdb -D "$PGDATA" -U postgres --auth=trust --encoding=UTF8 --locale=C.UTF-8 >/dev/null
      echo "listen_addresses = 'localhost'" >> "$PGDATA/postgresql.conf"
      echo "Zainicjalizowano klaster w $PGDATA"
    fi
    if ! run pg_ctl -D "$PGDATA" status >/dev/null 2>&1; then
      run pg_ctl -D "$PGDATA" -l "$LOG" -w start >/dev/null
    fi
    run psql -U postgres -h localhost -tAc "SELECT 1 FROM pg_roles WHERE rolname='seo'" | grep -q 1 \
      || run psql -U postgres -h localhost -c "CREATE ROLE seo LOGIN PASSWORD 'seo' SUPERUSER" >/dev/null
    run psql -U postgres -h localhost -tAc "SELECT 1 FROM pg_database WHERE datname='seo'" | grep -q 1 \
      || run psql -U postgres -h localhost -c "CREATE DATABASE seo OWNER seo" >/dev/null
    run psql -U seo -h localhost -d seo -c "CREATE EXTENSION IF NOT EXISTS postgis" >/dev/null
    run psql -U seo -h localhost -d seo -tAc "SELECT 'PostgreSQL ' || current_setting('server_version') || ', PostGIS ' || postgis_lib_version()"
    ;;
  stop) run pg_ctl -D "$PGDATA" stop ;;
  status) run pg_ctl -D "$PGDATA" status ;;
esac
