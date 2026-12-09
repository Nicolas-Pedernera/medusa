![Medusa](docs/assets/branding/banner.png)

# Medusa

**Mensajería privada con cifrado de extremo a extremo (E2EE) real.**
Sin anuncios, sin rastreo y sin exponer datos del servidor en la interfaz.

[![Última versión](https://img.shields.io/github/v/release/Nicolas-Pedernera/medusa)](https://github.com/Nicolas-Pedernera/medusa/releases)
[![Licencia](https://img.shields.io/badge/licencia-propietaria-lightgrey)](LICENSE)
![Plataformas](https://img.shields.io/badge/plataformas-Linux%20%7C%20Windows%20%7C%20macOS%20%7C%20Android-blueviolet)

Sitio web: **[medusa-private.vercel.app](https://medusa-private.vercel.app)**

El servidor **solo reenvía texto cifrado**: no puede leer mensajes, no guarda
claves privadas y no tiene forma de descifrar el historial. Implementa el mismo
esquema base que Signal: **X3DH + Double Ratchet**.

> Uso legítimo: privacidad y comunicación segura. No está pensada para evadir la ley.

---

## Descargas

| Plataforma | Archivo | Cómo instalar |
|---|---|---|
| **Linux** (recomendado) | `medusa_*_amd64.deb` | **Doble clic** → Instalar en el centro de aplicaciones |
| **Linux** (avanzado) | `Medusa-linux-x86_64.tar.gz`, AppImage | `tar -xzf ...` y `./install.sh`; el AppImage requiere FUSE |
| **Windows** | `Medusa-windows-x86_64-setup.exe` *(próximamente)* | Doble clic al instalador |
| **macOS (Apple Silicon)** | `Medusa-macos-arm64.dmg` *(próximamente)* | Abrir el DMG y arrastrar Medusa a Aplicaciones |
| **Android** | Google Play *(próximamente)* / APK | Instalar el APK o esperar la publicación |

Todas las versiones están en
**[GitHub Releases](https://github.com/Nicolas-Pedernera/medusa/releases)**.

- Los instaladores incluyen el servidor público por defecto: no hay que
  configurar nada para empezar.
- macOS y Windows pueden mostrar un aviso de "desarrollador no verificado"
  porque todavía no hay certificados de firma comerciales (Apple Developer /
  Authenticode). Es esperable: la app no está firmada por esas autoridades.

## Precio

Modelo previsto: **pago único, sin suscripción**.

- **Android**: compra en Google Play cuando la app esté publicada.
- **Escritorio**: descarga y prueba gratis desde GitHub Releases mientras el
  proyecto está en beta; los enlaces de compra se publican acá cuando estén
  activos.
- Los detalles de precio y estrategia están en
  [`docs/PRODUCTO.md`](docs/PRODUCTO.md) y [`docs/MONETIZACION.md`](docs/MONETIZACION.md).

## Privacidad

- [Política de privacidad](docs/legal/privacy.md)
- [Términos de uso](docs/legal/terms.md)
- [Seguridad y reporte de vulnerabilidades](SECURITY.md)

## Características

- 🆔 **Acceso con ID numérico**: cada cuenta recibe un ID aleatorio de 10 dígitos que se comparte solo con contactos.
- 🙈 **Sin directorio de usuarios**: no hay listado global; los contactos se agregan a mano por ID.
- 🖥️ **Plataforma privada**: la dirección del servidor no aparece en la UI.
- 🔐 **E2EE real**: X3DH para el acuerdo de claves y Double Ratchet por mensaje.
- 🧂 **Forward secrecy**: cada mensaje usa una clave nueva.
- 📨 **Mensajes fuera de orden**: el Double Ratchet guarda claves saltadas.
- 🎙️ **Audios, imágenes y videos**: notas de voz y archivos compartidos, todo cifrado E2E.
- 🛡️ **Protección de pantalla**: bloqueo de capturas donde el sistema lo permite y ocultamiento del chat al perder el foco.
- 🌐 **Sin internet**: el servidor puede correr en tu equipo o en red local; sin servidor, el cliente abre tu bóveda en modo solo lectura.
- 👻 **Modo invisible**: podés ocultar tu estado en línea desde Ajustes.
- ✓✓ **Confirmaciones**: tildes de entrega y lectura, desactivables.
- ⚡ **Tiempo real** por WebSocket, con **cola offline** en el servidor.
- 🗝️ **Bóveda local cifrada**: claves privadas, sesiones e historial protegidos con la contraseña (scrypt + AES-256-GCM).
- 👤 **TOFU + huellas**: detecta cambios de identidad (posible MITM).
- 🔥 **Autodestrucción**: temporizador configurable (5 segundos a 7 días).
- 🏷️ **Apodos cifrados**: cambiá cómo te ven tus contactos sin cambiar tu ID.
- 🎨 **Apariencia**: temas Oscuro / Claro / Clásico y fondo de chat personalizado.
- 📱 **Android nativo** (Kotlin + Compose): chats, emojis, PIN/huella y llamadas WebRTC.
- 🧪 **Tests**: cripto, integración real cliente↔servidor y smoke test de GUI.

## Capturas

| Acceso | Chat | Ajustes |
|---|---|---|
| ![Acceso](docs/assets/screenshots/medusa-acceso.png) | ![Chat](docs/assets/screenshots/medusa-conversacion.png) | ![Ajustes](docs/assets/screenshots/medusa-ajustes.png) |

Capturas de Android para Google Play: [`docs/play/capturas/`](docs/play/capturas/).

---

## Cómo funciona

```
┌──────────────────┐        solo ciphertext        ┌──────────────────┐
│  Cliente A       │ ────────────────────────────► │    Servidor      │
│  PySide6/Android │                               │  FastAPI + WS    │
│  X3DH + Ratchet  │ ◄──────────────────────────── │  relay + bundles │
└──────────────────┘                               └──────────────────┘
                                                          ▲
                                                          │ solo ciphertext
                                                          ▼
                                                   ┌──────────────────┐
                                                   │  Cliente B       │
                                                   └──────────────────┘
```

### 1. Registro y claves públicas

Al crear una cuenta el cliente genera:

| Clave | Algoritmo | Uso |
|---|---|---|
| Identidad DH | X25519 | Diffie-Hellman del handshake |
| Identidad de firma | Ed25519 | Firmar la preclave firmada |
| Preclave firmada (SPK) | X25519 + firma | Punto de entrada del ratchet |
| Preclaves de un solo uso (OTPK) | X25519 | Handshake X3DH (se consumen) |

El servidor asigna un **ID numérico único** y guarda **solo claves públicas**.
Las privadas quedan en la bóveda local cifrada del dispositivo.

### 2. Contactos por ID

No existe un directorio de usuarios. Para hablar con alguien:

1. La otra persona comparte su **ID de 10 dígitos**.
2. Lo agregás desde **+ → Agregar contacto por ID**.
3. Recién ahí se puede iniciar el chat.

### 3. Primer mensaje: X3DH

```
DH1 = DH(IK_A, SPK_B)
DH2 = DH(EK_A, IK_B)
DH3 = DH(EK_A, SPK_B)
DH4 = DH(EK_A, OTPK_B)      # si queda alguna preclave de un solo uso
SK  = HKDF-SHA256(0xFF*32 || DH1 || DH2 || DH3 || DH4)
```

La firma Ed25519 de la SPK autentica el bundle.

### 4. Mensajes siguientes: Double Ratchet

- Ratchet DH (X25519) → nuevos secretos raíz al recibir respuesta.
- Ratchet simétrico (HMAC-SHA256) → una clave distinta por mensaje.
- AES-256-GCM con **datos asociados** que autentican remitente, destinatario, header y X3DH.

Si el servidor altera un solo byte, el descifrado falla.

### 5. El servidor

- Reparte bundles públicos y consume OTPKs de forma atómica.
- Enruta sobres cifrados y guarda cola para usuarios desconectados.
- Gestiona cuentas con contraseña hasheada con **scrypt**.
- **Nunca** recibe claves privadas ni texto plano.

---

## Requisitos

- Python **3.11+** (probado en 3.14) para el cliente de escritorio.
- JDK 17 + Android SDK para compilar el cliente Android.
- Entorno gráfico (PySide6 en escritorio).

## Instalación desde el código

```bash
git clone https://github.com/Nicolas-Pedernera/medusa.git
cd medusa
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .                   # o: pip install -r requirements.txt
```

## Uso rápido

**1) Servidor**

```bash
python3 run_server.py
# o, si instalaste el paquete:
medusa-server
```

Por defecto escucha en `http://127.0.0.1:8000`.

> En red local: el servidor se anuncia por UDP y los demás clientes Medusa de la
> misma red lo encuentran solos, sin internet. Para que la comunicación no se
> corte, dejá el servidor corriendo en un equipo fijo: si lo hospeda un cliente,
> el servidor se detiene cuando ese cliente se cierra.

**2) Cliente**

```bash
python3 run_client.py
# o:
medusa-client
```

**3) Crear cuenta**

- Elegí una contraseña (mínimo 8 caracteres) y tocá **Crear cuenta nueva**.
- La app te muestra tu **ID de 10 dígitos**. Guardalo.
- Pasalo a tus contactos para que te agreguen.

**4) Agregar un contacto**

- Tocá **+** en el panel de contactos.
- Ingresá el ID que te compartieron.
- Seleccioná el contacto y chateá.

**5) Personalizar**

- Engranaje **⚙ → Ajustes**: apodo, copia de tu número, autodestrucción, tema y fondo.
- Clic derecho sobre un contacto: apodo local, copiar ID o eliminar.

> La cuenta queda atada a este dispositivo: el ID y la contraseña no alcanzan para
> abrirla en otro equipo, porque las claves privadas viven en la bóveda local.
> Para moverla, exportá la bóveda desde **Ajustes → Bóveda** (escritorio) e
> importala en la web al iniciar sesión, o al revés. Usá una sola app a la vez.

---

## Configuración

### Cliente

La dirección del servidor **no se muestra** en la interfaz. Precedencia:

1. `MEDUSA_SERVER` (variable de entorno).
2. `~/.medusa/config.json` → `{"server_url": "https://..."}`.
3. `default_server.txt` incluido en el instalador.
4. `http://127.0.0.1:8000` (desarrollo).

| Variable | Default | Descripción |
|---|---|---|
| `MEDUSA_SERVER` | `http://127.0.0.1:8000` | URL del servidor (solo operador) |
| `MEDUSA_HOME` | `~/.medusa` | Carpeta de bóvedas, temas y configuración local |

### Servidor

| Variable | Default | Descripción |
|---|---|---|
| `MEDUSA_HOST` | `127.0.0.1` | Interfaz donde escucha el servidor |
| `MEDUSA_PORT` | `8000` | Puerto del servidor |
| `MEDUSA_DB` | `server.db` | Ruta de la base SQLite |
| `MEDUSA_DOCS` | `0` | `1` habilita `/docs` (apagado por privacidad) |
| `MEDUSA_ACCESS_LOG` | `0` | `1` guarda logs de acceso con IPs |

### Despliegue

Ver **[deploy/README.md](deploy/README.md)** para Oracle Cloud Always Free,
Docker + Caddy con TLS automático y la alternativa con Cloudflare Tunnel.

## Empaquetado

Ver **[packaging/README.md](packaging/README.md)**. Los instaladores se compilan
con PyInstaller y se publican automáticamente al empujar un tag `v*`
([`.github/workflows/release.yml`](.github/workflows/release.yml)).

## Tests

```bash
pip install -e ".[dev]"
pytest
```

| Test | Qué valida |
|---|---|
| `tests/test_crypto.py` | X3DH, ida/vuelta, fuera de orden, ciphertext y firma manipulados |
| `tests/test_integration.py` | Servidor real + dos clientes + WebSocket + cola offline |
| `tests/test_gui_smoke.py` | Ventana principal: contactos por ID, recepción y envío (offscreen) |

Android: `cd android && ./gradlew testDebugUnitTest`.

## Estructura

```
medusa/
├── crypto/          # X3DH, Double Ratchet, identidades, sobres
├── client/          # API, bóveda local, IDs, gestor de sesiones, UI PySide6
└── server/          # FastAPI, WebSocket, SQLite
tests/               # cripto, integración y GUI
android/             # cliente Android nativo (Kotlin + Compose)
packaging/           # PyInstaller + instaladores .deb
docs/                # producto, legal, capturas y material de Play
run_server.py        # arranque del servidor
run_client.py        # arranque del cliente
```

---

## Modelo de seguridad

**Protege contra**

- Lectura de mensajes por parte del servidor o de la red.
- Modificación de mensajes en tránsito (AES-GCM + AD).
- Recuperación de mensajes pasados si se compromete una clave de sesión (forward secrecy).
- Suplantación de bundles sin la clave de firma (Ed25519).
- Cambios silenciosos de identidad (TOFU + huella visible).
- Enumeración de usuarios desde la app (no hay directorio público).

**No cubre (todavía)**

- **Dispositivo comprometido**: si alguien controla tu equipo y tu contraseña, puede abrir la bóveda.
- **Múltiples dispositivos**: una cuenta = un dispositivo (no hay sincronización).
- **Metadatos**: el servidor ve qué IDs hablan y cuándo (aunque no el contenido).
- **TLS**: producción debe ir detrás de HTTPS/WSS.
- **Rate limiting / abuso**: pendiente para despliegue público.
- **Recuperación de cuenta**: si se pierde la bóveda o la contraseña, no hay recuperación.
- **Rotación de SPK**: pendiente.
- **Autodestrucción**: borra la copia local de ambos lados, pero no puede impedir capturas ni un dispositivo modificado.
- **Capturas de pantalla**: en Windows se excluye la ventana; en Linux/macOS se mitiga ocultando el contenido al perder el foco.

---

## Roadmap

- [x] TLS/WSS y despliegue con Docker (ver `deploy/`).
- [x] Autodestrucción, apodos cifrados, temas y fondos personalizados.
- [x] Cliente **Android** nativo: chats, emojis, PIN/huella y llamadas WebRTC.
- [x] Instaladores de escritorio (Linux/Windows/macOS) y .deb para Linux.
- [x] Cliente Android con el mismo protocolo y servidor.
- [ ] Publicación del cliente Android en Google Play (ver `docs/play/`).
- [ ] Eliminación de cuenta desde la app.
- [ ] Códigos de invitación / registro cerrado.
- [ ] Rotación automática de preclaves firmadas.
- [ ] Verificación de huellas con QR / código de seguridad.
- [ ] Grupos con sender keys.
- [ ] Multi-dispositivo.
- [ ] Publicación paga con pago único (ver `docs/MONETIZACION.md`).

## Contribuir

Leé **[CONTRIBUTING.md](CONTRIBUTING.md)**. Para problemas de seguridad usá
**[SECURITY.md](SECURITY.md)**, nunca un issue público.

## Licencia

Software propietario (*source-available*). © 2026 Medusa.
Ver **[LICENSE](LICENSE)**.
