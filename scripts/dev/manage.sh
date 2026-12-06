#!/usr/bin/env bash
# Uruchamia manage.py w środowisku micromamba "seo" (WSL). Użycie: bash scripts/dev/manage.sh <komenda> [argumenty]
set -euo pipefail
export MAMBA_ROOT_PREFIX=~/micromamba
cd "$(dirname "$0")/../.."
export DJANGO_DEBUG=${DJANGO_DEBUG:-1}
export PGHOST=${PGHOST:-localhost} PGUSER=${PGUSER:-seo} PGPASSWORD=${PGPASSWORD:-seo} PGDATABASE=${PGDATABASE:-seo}
exec ~/.local/bin/micromamba run -n seo python manage.py "$@"
