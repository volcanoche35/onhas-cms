#!/usr/bin/env bash
# Onhas CMS — tek komutla canlıya alma.
# Kullanım:  bash deploy.sh
# Sırlar dosyadan okunur: .secret_key (oturum anahtarı), .smtp_pass (Purelymail uygulama şifresi).
set -euo pipefail
cd /var/www/onhas-cms

[ -f .secret_key ] || { echo "HATA: .secret_key yok"; exit 1; }
KEY=$(cat .secret_key)
SMTP_PASS="$(cat .smtp_pass 2>/dev/null || true)"

docker build -q -t onhas-cms:deploy .
docker tag onhas-cms:deploy onhas-cms:latest
docker rm -f onhas-cms >/dev/null 2>&1 || true

docker run -d --name onhas-cms --restart unless-stopped --network coolify \
  -v /var/www/onhas-cms/instance:/app/instance \
  -v /var/www/onhas-cms/static/uploads:/app/static/uploads \
  -e SECRET_KEY="$KEY" \
  -e SMTP_HOST=smtp.purelymail.com \
  -e SMTP_PORT=587 \
  -e SMTP_USER=info@onhas.com.tr \
  -e SMTP_PASS="$SMTP_PASS" \
  -e CONTACT_TO=info@onhas.com.tr \
  -e SMTP_FROM=info@onhas.com.tr \
  onhas-cms:latest >/dev/null

sleep 6
curl -s -o /dev/null -w "canlı: http %{http_code}\n" https://www.onhas.com.tr/
