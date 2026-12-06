#!/usr/bin/env bash
# Jednorazowa (idempotentna) konfiguracja serwera Ubuntu 24.04 dla SprzedanoZa.pl.
# Uruchamiać jako root:  bash provision.sh
# Nie wymaga repozytorium – konfigurację aplikacji (nginx, systemd) instaluje potem deploy.sh.
set -euo pipefail

APP=/srv/sprzedanoza
U=sprzedanoza                      # użytkownik aplikacji (bez sudo, bez logowania przez SSH)
PG=17
log() { printf '\n\033[1m== %s\033[0m\n' "$*"; }

log "System: strefa czasowa, aktualizacje, pakiety"
timedatectl set-timezone Europe/Warsaw
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get -y -q -o Dpkg::Options::=--force-confold upgrade
apt-get install -y -q nginx certbot ufw fail2ban unattended-upgrades git curl ca-certificates \
  gdal-bin libgdal-dev rclone postgresql-common jq

log "Automatyczne łatki bezpieczeństwa"
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'CONF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
CONF

log "Swap 2 GB"
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
sysctl -qw vm.swappiness=10 && echo 'vm.swappiness=10' > /etc/sysctl.d/99-swappiness.conf

log "SSH: tylko klucze"
cat > /etc/ssh/sshd_config.d/10-hardening.conf <<'CONF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
CONF
sshd -t
systemctl reload ssh

log "Zapora: 22, 80, 443"
ufw allow OpenSSH >/dev/null
ufw allow 'Nginx Full' >/dev/null
ufw --force enable >/dev/null
ufw status | head -8

log "PostgreSQL $PG + PostGIS (repozytorium PGDG)"
if [ ! -f /etc/apt/sources.list.d/pgdg.sources ] && [ ! -f /etc/apt/sources.list.d/pgdg.list ]; then
  /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y >/dev/null
fi
apt-get install -y -q postgresql-$PG postgresql-$PG-postgis-3
cat > /etc/postgresql/$PG/main/conf.d/sprzedanoza.conf <<'CONF'
# VPS S: 4 GB RAM, NVMe
listen_addresses = 'localhost'
shared_buffers = 1GB
effective_cache_size = 2560MB
work_mem = 16MB
maintenance_work_mem = 256MB
random_page_cost = 1.1
effective_io_concurrency = 200
max_connections = 50
CONF
systemctl restart postgresql@$PG-main

log "Użytkownik aplikacji i katalogi"
id $U >/dev/null 2>&1 || useradd --system --home-dir $APP --create-home --shell /bin/bash $U
install -d -o $U -g $U -m 751 $APP   # nginx (www-data) musi przejść do static/
install -d -o $U -g $U -m 750 $APP/backups $APP/.ssh
install -d -o $U -g www-data -m 750 $APP/static
install -d -m 755 /var/www/certbot

log "Sekrety (.env) – tworzone raz, nie nadpisywane"
if [ ! -f $APP/.env ]; then
  rnd() { openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | head -c "$1"; }
  cat > $APP/.env <<CONF
DJANGO_SECRET_KEY=$(rnd 60)
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=sprzedanoza.pl,www.sprzedanoza.pl
DJANGO_CSRF_TRUSTED_ORIGINS=https://sprzedanoza.pl
DJANGO_ADMIN_URL=zaplecze-$(rnd 10 | tr 'A-Z' 'a-z')/
DJANGO_STATIC_ROOT=$APP/static
SITE_PUBLIC=0
PGDATABASE=sprzedanoza
PGUSER=sprzedanoza
PGPASSWORD=$(rnd 32)
PGHOST=127.0.0.1
PGPORT=5432
# Monitoring (healthchecks.io) i kopie poza serwerem (rclone, np. r2:sprzedanoza-backup) – uzupełnić w etapie 7
HC_UPDATE_URL=
HC_BACKUP_URL=
RCLONE_REMOTE=
CONF
  chown $U:$U $APP/.env && chmod 600 $APP/.env
fi
PGPW=$(grep '^PGPASSWORD=' $APP/.env | cut -d= -f2-)

log "Rola i baza danych"
sudo -u postgres psql -qtAc "SELECT 1 FROM pg_roles WHERE rolname='sprzedanoza'" | grep -q 1 \
  || sudo -u postgres psql -qc "CREATE ROLE sprzedanoza LOGIN"
sudo -u postgres psql -qc "ALTER ROLE sprzedanoza PASSWORD '$PGPW'"
sudo -u postgres psql -qtAc "SELECT 1 FROM pg_database WHERE datname='sprzedanoza'" | grep -q 1 \
  || sudo -u postgres createdb -O sprzedanoza -E UTF8 -T template0 --locale=C.UTF-8 sprzedanoza
sudo -u postgres psql -q -d sprzedanoza -c "CREATE EXTENSION IF NOT EXISTS postgis"
sudo -u postgres psql -qtAc "SELECT 'PostgreSQL ' || current_setting('server_version') || ', PostGIS ' || postgis_lib_version()" -d sprzedanoza

log "uv + Python 3.13 + venv"
cd $APP  # uv szuka uv.toml w katalogu bieżącym – /root jest niedostępny dla użytkownika aplikacji
if ! command -v uv >/dev/null; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh >/dev/null
fi
[ -x $APP/venv/bin/python ] || sudo -u $U -H uv venv --quiet --python 3.13 $APP/venv
sudo -u $U $APP/venv/bin/python --version

log "Klucz do pobierania kodu z GitHuba (deploy key, tylko odczyt)"
[ -f $APP/.ssh/id_ed25519 ] || sudo -u $U ssh-keygen -q -t ed25519 -N "" -C "sprzedanoza-server" -f $APP/.ssh/id_ed25519
sudo -u $U sh -c "ssh-keyscan -t ed25519 github.com 2>/dev/null > $APP/.ssh/known_hosts"
echo "Dodaj w GitHub → repozytorium → Settings → Deploy keys (bez prawa zapisu):"
cat $APP/.ssh/id_ed25519.pub

log "Cloudflare: prawdziwe IP odwiedzających w logach nginx"
{
  echo "# Generowane przez provision.sh – zakresy IP Cloudflare"
  for ip in $(curl -fsS https://www.cloudflare.com/ips-v4) $(curl -fsS https://www.cloudflare.com/ips-v6); do echo "set_real_ip_from $ip;"; done
  echo "real_ip_header CF-Connecting-IP;"
} > /etc/nginx/conf.d/cloudflare-realip.conf
rm -f /etc/nginx/sites-enabled/default
nginx -t -q   # osobno: przy błędzie set -e przerywa (w „a && b” by nie przerwał)
systemctl reload nginx

log "Gotowe. Dalej: git clone (po dodaniu deploy key) i deploy/deploy.sh"
