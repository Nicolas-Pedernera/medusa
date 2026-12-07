#!/usr/bin/env bash
# Prepara una VM Ubuntu (Oracle Cloud Always Free) y deja Medusa 24/7.
#
# Uso, dentro del proyecto ya clonado en la VM:
#   DOMAIN=chat-tunombre.duckdns.org bash deploy/oracle-bootstrap.sh
#
# Requiere haber abierto los puertos 80/tcp y 443/tcp en Oracle
# (Networking -> Security Lists) y que el dominio apunte a la IP pública.
set -euo pipefail

DOMAIN="${DOMAIN:?Fijá DOMAIN, por ejemplo: DOMAIN=chat-tunombre.duckdns.org}"
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

if ! command -v docker >/dev/null 2>&1; then
    curl -fsSL https://get.docker.com | sudo sh
fi

sudo apt-get update -qq
sudo apt-get install -y -qq ufw

sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 443/udp
sudo ufw --force enable

cd "$REPO_DIR"
sudo DOMAIN="$DOMAIN" docker compose --profile tls up -d --build

# Copia de seguridad diaria a las 3:30, con retención de 14 días.
sudo install -m 755 deploy/backup.sh /usr/local/bin/medusa-backup
sudo mkdir -p /var/backups/medusa
echo "30 3 * * * cd $REPO_DIR && /usr/local/bin/medusa-backup >> /var/log/medusa-backup.log 2>&1" |
    sudo tee /etc/cron.d/medusa-backup >/dev/null
sudo chmod 644 /etc/cron.d/medusa-backup

echo
echo "Listo. Servidor: https://$DOMAIN"
echo "Verificá con: curl https://$DOMAIN/api/health"
