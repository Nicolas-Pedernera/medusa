# Despliegue gratuito 24/7

Objetivo: servidor siempre activo, con HTTPS/WSS, **sin costo mensual**.

## Instalación rápida en Oracle

Después de crear la VM (paso 1) y abrir los puertos **80/tcp** y **443/tcp**:

```bash
ssh ubuntu@TU_IP
git clone https://github.com/Nicolas-Pedernera/medusa.git
cd medusa
DOMAIN=chat-tunombre.duckdns.org bash deploy/oracle-bootstrap.sh
```

El script instala Docker, configura el firewall, levanta el servidor con TLS
y programa un backup diario de la base (retención de 14 días).

## Opción recomendada: Oracle Cloud Always Free

Oracle ofrece una VM ARM **Always Free** (sin fecha de vencimiento) con hasta
4 OCPU y 24 GB de RAM en total. Medusa usa muy pocos recursos: 1 OCPU y
1–2 GB sobran. La tarjeta se usa solo para verificar la cuenta; si te quedás
dentro de Always Free no se cobra.

> Oracle puede reclamar instancias Always Free que estén ociosas durante
> periodos prolongados. Con usuarios activos y un chequeo de salud periódico
> el riesgo es bajo, pero no es un SLA.

### 1. Crear la VM

1. Creá una cuenta en Oracle Cloud y elegí la región más cercana.
2. **Compute → Instances → Create instance**.
3. Imagen: **Ubuntu 24.04** (o 22.04).
4. Shape: **VM.Standard.A1.Flex** (ARM), 1 OCPU / 2 GB (Always Free).
5. Descargá la clave SSH y creá la instancia.
6. En **Networking → Security Lists**, abrí los puertos **80/tcp** y **443/tcp**
   (y **443/udp** si usás HTTP/3).

### 2. Preparar el sistema

```bash
ssh ubuntu@TU_IP

sudo apt update && sudo apt install -y git ufw
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

# Docker (opción más simple)
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
# cerrá sesión y volvé a entrar para aplicar el grupo
```

### 3. Publicar con Docker + Caddy (TLS automático)

Necesitás un dominio o subdominio gratuito. Por ejemplo, creá uno en
[DuckDNS](https://www.duckdns.org/) y apuntalo a la IP pública de la VM.

```bash
git clone <URL-DEL-REPO-PRIVADO> medusa
cd medusa

export DOMAIN=chat-tuNombre.duckdns.org
docker compose --profile tls up -d --build
```

Caddy obtiene y renueva el certificado HTTPS automáticamente. El servidor
queda escuchando solo en `127.0.0.1:8000` dentro del host.

Verificá:

```bash
curl https://$DOMAIN/api/health
```

### 4. Apuntar el cliente

En cada equipo cliente:

```bash
export MEDUSA_SERVER="https://$DOMAIN"
medusa-client
```

O creá `~/.medusa/config.json`:

```json
{ "server_url": "https://chat-tuNombre.duckdns.org" }
```

Para una app instalable, ese archivo (o `medusa/client/default_server.txt`)
se puede incluir en el instalador, así el usuario final nunca ve la dirección
del servidor.

### 5. Actualizaciones

```bash
cd medusa
git pull
docker compose --profile tls up -d --build
```

### 6. Copias de seguridad

La base SQLite vive en el volumen `medusa-data`. Hacé backups con SQLite
consistente:

```bash
docker compose exec -T server python - <<'PY'
import sqlite3
src = sqlite3.connect("/data/server.db")
dst = sqlite3.connect("/data/backup.db")
src.backup(dst)
PY
docker compose cp server:/data/backup.db ./server-backup.db
```

La base contiene cuentas, claves públicas, metadatos y mensajes **cifrados**.
Si se pierde, los usuarios pueden seguir usando sus bóvedas locales, pero se
pierde la cola de mensajes pendientes y el registro de cuentas.

---

## Opción sin VPS: tu equipo + Cloudflare Tunnel

Si preferís no alquilar nada, podés correr el servidor en una PC, Raspberry Pi
o mini PC y exponerlo con **Cloudflare Tunnel** (gratis). Requiere un dominio
gestionado en Cloudflare; no hace falta abrir puertos en el router.

```bash
# Servidor local
MEDUSA_DB=./server.db ./run_server.py

# En otra terminal
cloudflared tunnel --url http://127.0.0.1:8000
```

Cloudflare te da una URL HTTPS temporal. Para una URL estable, creá un túnel
con nombre y un registro DNS. Si el equipo se apaga, el servicio se cae.

---

## Opción VPS tradicional

Cualquier VPS de 1 GB alcanza. Instalá el proyecto en `/opt/medusa`, creá
un usuario `medusa`, y usá:

```bash
sudo cp deploy/medusa.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now medusa
```

Poné Caddy o Nginx delante para TLS:

```
chat.tudominio.com {
    reverse_proxy 127.0.0.1:8000
}
```

## Notas de privacidad

- `MEDUSA_DOCS=1` habilita `/docs`; por defecto está apagado.
- Los access logs de Uvicorn están apagados por defecto (`MEDUSA_ACCESS_LOG=1`
  para activarlos), así no se almacenan IPs de los usuarios.
- El servidor no conoce nombres, apodos ni contenido: solo IDs, claves públicas
  y sobres cifrados.
- Usá HTTPS/WSS siempre en producción.
