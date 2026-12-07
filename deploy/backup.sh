#!/usr/bin/env bash
# Copia de seguridad consistente de la base del servidor Medusa (SQLite).
#
# Uso: deploy/backup.sh [destino]
# Variables: KEEP_DAYS (por defecto 14).
set -euo pipefail

DEST="${1:-/var/backups/medusa}"
KEEP_DAYS="${KEEP_DAYS:-14}"
STAMP="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$DEST"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

if ! docker compose ps server >/dev/null 2>&1; then
    echo "No hay un servidor Medusa corriendo" >&2
    exit 1
fi

# Backup online dentro del contenedor (no bloquea ni copia el WAL a medias).
docker compose exec -T server python - <<'PY'
import sqlite3

src = sqlite3.connect("/data/server.db")
dst = sqlite3.connect("/data/backup.db")
src.backup(dst)
dst.close()
src.close()
PY
docker compose cp server:/data/backup.db "$TMP/server.db"
docker compose exec -T server rm -f /data/backup.db

gzip -c "$TMP/server.db" > "$DEST/medusa-$STAMP.db.gz"
find "$DEST" -name 'medusa-*.db.gz' -mtime +"$KEEP_DAYS" -delete

echo "Backup: $DEST/medusa-$STAMP.db.gz"
