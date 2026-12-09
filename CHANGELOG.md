# Historial de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es/1.1.0/).
El proyecto usa [versionado semántico](https://semver.org/lang/es/).

## [0.2.2] - 2026-12-08

### Agregado

- URL pública del servidor incluida en los instaladores de escritorio
  (`packaging/default_server.txt`), sin exponerla en la interfaz.
- Documentación legal: política de privacidad y términos de uso.
- Material de publicación para Google Play: ficha de tienda, Data safety,
  clasificación de contenido y guía de firma.
- Documentos de comunidad: contribución, seguridad, código de conducta,
  plantillas de issues y PR.

### Cambiado

- Android: iconos del launcher regenerados con el logo actual de Medusa.
- Android: marca de agua del logo en la pantalla de chats.
- Android: burbujas de chat diferenciadas (enviadas a la derecha con color de
  marca; recibidas a la izquierda con fondo neutro y borde).
- Android: se quitó la dirección del servidor de la interfaz (Ajustes y acceso).
- Android: logo de Medusa junto al nombre en la barra superior.
- Empaquetado: los instaladores de release usan el túnel público fijo
  `https://crave-tidiness-poser.ngrok-free.dev` como servidor por defecto.

### Corregido

- Emulador Android: no se podía escribir con el teclado físico al crear cuenta
  (`hw.keyboard` del AVD).

## [0.2.1] - 2026-12-08

### Agregado

- Primera versión pública para escritorio (Linux): `.deb`, `tar.gz` y AppImage.
- Cliente Android nativo con chats E2E, PIN/huella y llamadas WebRTC.
- Contactos con solicitud y aceptación.

## [0.2.0] - 2026-12-07

- Primer empaquetado del cliente de escritorio y del servidor relay.

[0.2.2]: https://github.com/Nicolas-Pedernera/medusa/releases/tag/v0.2.2
[0.2.1]: https://github.com/Nicolas-Pedernera/medusa/releases/tag/v0.2.1
[0.2.0]: https://github.com/Nicolas-Pedernera/medusa/releases/tag/v0.2.0
