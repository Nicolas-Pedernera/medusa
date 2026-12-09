#!/bin/sh
# Mantiene un túnel público localtunnel con un subdominio fijo.
#
# Uso:
#   MEDUSA_TUNNEL_SUBDOMAIN=medusa-chat ./deploy/public-tunnel.sh
#
# Si el subdominio está ocupado, localtunnel asigna uno aleatorio: el script
# lo detecta y reintenta hasta conseguir el pedido.
set -u

want="${MEDUSA_TUNNEL_SUBDOMAIN:-chat-medusa}"
port="${MEDUSA_TUNNEL_PORT:-8000}"

if [ -n "${LT_BIN:-}" ]; then
    set -- "$LT_BIN"
else
    set -- npx -y localtunnel
fi

while :; do
    log=$(mktemp)
    "$@" --port "$port" --subdomain "$want" >"$log" 2>&1 &
    pid=$!

    url=""
    i=0
    while [ "$i" -lt 40 ]; do
        url=$(grep -o 'https://[^ ]*' "$log" | head -n 1)
        [ -n "$url" ] && break
        kill -0 "$pid" 2>/dev/null || break
        i=$((i + 1))
        sleep 1
    done

    case "$url" in
        https://"$want".*)
            echo "Túnel activo: $url"
            wait "$pid"
            ;;
        *)
            echo "Subdominio $want no disponible (obtuve: ${url:-ninguno}); reintento en 15s"
            kill "$pid" 2>/dev/null
            wait "$pid" 2>/dev/null
            sleep 15
            ;;
    esac
    rm -f "$log"
done
