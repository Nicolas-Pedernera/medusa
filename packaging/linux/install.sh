#!/bin/sh
# Instala Medusa en ~/.local/opt/medusa y crea el acceso del menú.
set -e

here=$(cd "$(dirname "$0")" && pwd)
dest="${HOME}/.local/opt/medusa"

rm -rf "$dest"
mkdir -p "$dest"
cp -R "$here/Medusa/." "$dest/"

mkdir -p "${HOME}/.local/bin" \
         "${HOME}/.local/share/applications" \
         "${HOME}/.local/share/icons/hicolor/512x512/apps"

ln -sf "$dest/Medusa" "${HOME}/.local/bin/medusa"
cp "$here/medusa.png" "${HOME}/.local/share/icons/hicolor/512x512/apps/medusa.png"

cat > "${HOME}/.local/share/applications/medusa.desktop" <<EOF
[Desktop Entry]
Name=Medusa
Comment=Mensajería privada con cifrado extremo a extremo
Exec=${dest}/Medusa
Icon=medusa
Terminal=false
Type=Application
Categories=Network;InstantMessaging;
EOF

# Si el paquete trae server_url.txt, fija el servidor por defecto una sola vez.
if [ -f "$here/server_url.txt" ] && [ ! -f "${HOME}/.medusa/config.json" ]; then
    mkdir -p "${HOME}/.medusa"
    url=$(head -n 1 "$here/server_url.txt" | tr -d '[:space:]')
    if [ -n "$url" ]; then
        printf '{"server_url": "%s"}\n' "$url" > "${HOME}/.medusa/config.json"
        echo "Servidor configurado: $url"
    fi
fi

echo "Medusa instalada en $dest"
echo "Podés abrirla desde el menú o ejecutando: medusa"
