#!/usr/bin/env bash
# Pierwszy certyfikat Let's Encrypt (HTTP-01, webroot). Warunek: DNS sprzedanoza.pl i www wskazują na serwer
# (w Cloudflare na czas wydania: „DNS only” – szara chmurka). Odnawianie: timer certbot.timer z pakietu.
set -euo pipefail
certbot certonly --webroot -w /var/www/certbot -d sprzedanoza.pl -d www.sprzedanoza.pl \
  --non-interactive --agree-tos --register-unsafely-without-email --keep-until-expiring \
  --deploy-hook "systemctl reload nginx"
echo "Certyfikat gotowy – uruchom ponownie deploy.sh (przełączy nginx na HTTPS)."
