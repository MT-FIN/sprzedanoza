#!/usr/bin/env bash
# Zapytanie SQL do lokalnej bazy: bash scripts/dev/sql.sh "SELECT 1"
PGPASSWORD=seo exec ~/micromamba/envs/seo/bin/psql -h localhost -U seo -d seo -X -P pager=off -c "$1"
