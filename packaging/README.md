# Empaquetado de Medusa

El cliente se empaqueta con PyInstaller y el servidor sigue desplegándose con
Docker (ver `deploy/`).

## Linux / Windows / macOS

```bash
pip install . pyinstaller
pyinstaller packaging/Medusa.spec --noconfirm
```

Resultado:

- Linux y Windows: `dist/Medusa/` (ejecutable `Medusa` o `Medusa.exe`).
- macOS: `dist/Medusa.app`.

## Descargas automáticas

`.github/workflows/release.yml` compila en las tres plataformas al empujar un
tag `v*` y publica los archivos en la release de GitHub:

| Plataforma | Archivo |
|---|---|
| Linux x86_64 | `Medusa-linux-x86_64.tar.gz` (incluye `install.sh`) |
| Windows x86_64 | `Medusa-windows-x86_64.zip` |
| macOS arm64 | `Medusa-macos-arm64.dmg` |

Para generar una versión:

```bash
git tag v0.2.0
git push origin v0.2.0
```

## Notas

- Los datos del usuario viven en `~/.medusa` (Linux/macOS) o en
  `%USERPROFILE%\.medusa` (Windows), fuera del paquete: actualizar la app no
  toca las bóvedas ni las conversaciones.
- El servidor embebido se incluye en el ejecutable; si no hay un servidor
  disponible en la URL configurada, el cliente levanta uno local.
