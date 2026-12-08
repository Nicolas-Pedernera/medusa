![Medusa](docs/assets/branding/banner.png)

Mensajería de escritorio **privada** con **cifrado extremo a extremo (E2EE)** real,
pensada como producto de privacidad. Se entra con **ID + contraseña**, sin exponer
ningún dato del servidor en la interfaz.

El servidor **solo reenvía texto cifrado**: no puede leer mensajes, no guarda claves
privadas y no tiene forma de descifrar el historial. Implementa el mismo esquema base
que Signal: **X3DH + Double Ratchet**.

> Proyecto privado en desarrollo. Uso legítimo: privacidad y comunicación segura.

---

## Características

- 🆔 **Acceso con ID numérico**: cada cuenta recibe un ID aleatorio de 10 dígitos que se comparte solo con contactos.
- 🙈 **Sin directorio de usuarios**: no hay listado global; los contactos se agregan a mano por ID.
- 🖥️ **Plataforma privada**: la dirección del servidor no aparece en la UI (se configura por entorno).
- 🔐 **E2EE real**: X3DH para el acuerdo de claves y Double Ratchet por mensaje.
- 🧂 **Forward secrecy**: cada mensaje usa una clave nueva.
- 📨 **Mensajes fuera de orden**: el Double Ratchet guarda claves saltadas.
- 🎙️ **Audios, imágenes y videos**: notas de voz grabadas y archivos compartidos, todo cifrado E2E.
- 🛡️ **Protección de pantalla**: bloqueo de capturas donde el sistema lo permite y ocultamiento del chat al perder el foco.
- 🌐 **Sin internet**: el servidor puede correr en tu equipo o en red local; sin servidor, el cliente abre tu bóveda en modo solo lectura.
- 👻 **Modo invisible**: podés ocultar tu estado en línea desde Ajustes.
- ✓✓ **Confirmaciones**: tildes de entrega y lectura, desactivables desde Ajustes.
- ⚡ **Tiempo real** por WebSocket, con **cola offline** en el servidor.
- 🗝️ **Bóveda local cifrada**: claves privadas, sesiones e historial protegidos con la contraseña (scrypt + AES-256-GCM).
- 👤 **TOFU + huellas**: detecta cambios de identidad (posible MITM) y muestra huellas verificables.
- 🔥 **Autodestrucción**: temporizador configurable (5 segundos a 7 días) por mensaje nuevo.
- 🏷️ **Apodos cifrados**: cambiá cómo te ven tus contactos sin cambiar tu ID.
- 🎨 **Apariencia**: temas Oscuro / Claro / Clásico y fondo de chat con una imagen tuya.
- ⚙️ **Ajustes integrados**: perfil, chats y apariencia en una sola pantalla.
- 🧪 **Tests**: cripto, integración real cliente↔servidor y smoke test de GUI.

---

## Capturas

| Acceso | Chat | Ajustes |
|---|---|---|
| ![Acceso](docs/assets/screenshots/medusa-acceso.png) | ![Chat](docs/assets/screenshots/medusa-conversacion.png) | ![Ajustes](docs/assets/screenshots/medusa-ajustes.png) |

---

## Cómo funciona

```
┌──────────────────┐        solo ciphertext        ┌──────────────────┐
│  Cliente A       │ ────────────────────────────► │    Servidor      │
│  PySide6         │                               │  FastAPI + WS    │
│  X3DH + Ratchet  │ ◄──────────────────────────── │  relay + bundles │
└──────────────────┘                               └──────────────────┘
                                                          ▲
                                                          │ solo ciphertext
                                                          ▼
                                                   ┌──────────────────┐
                                                   │  Cliente B       │
                                                   │  PySide6         │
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

El iniciador descarga el bundle del destinatario y deriva un secreto compartido:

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

- Python **3.11+** (probado en 3.14).
- Linux, macOS o Windows.
- Entorno gráfico para el cliente (PySide6).

---

## Instalación

```bash
# Cloná el repositorio privado y entrá a la carpeta del proyecto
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

**2) Cliente**

```bash
python3 run_client.py
# o:
medusa-client
```

**3) Crear cuenta**

- Elegí una contraseña (mínimo 8 caracteres) y tocá **Crear cuenta nueva**.
- La app te muestra tu **ID de 10 dígitos** y lo copia al portapapeles. Guardalo.
- Pasalo a tus contactos para que te agreguen.

**4) Agregar un contacto**

- Tocá **+** en el panel de contactos.
- Ingresá el ID que te compartieron.
- Seleccioná el contacto y chateá.

**5) Personalizar**

- Tocá el engranaje **⚙** para abrir **Ajustes**.
- **Perfil**: cambiá tu apodo (viaja cifrado; tu ID no cambia) y copiá tu número.
- **Chats**: activá la autodestrucción y elegí el tiempo (5 s a 7 días).
- **Apariencia**: tema Oscuro / Claro / Clásico y fondo de chat con una imagen tuya.
- Clic derecho sobre un contacto: cambiar apodo local, copiar ID o eliminar.

> La cuenta queda atada a este dispositivo: el ID y la contraseña no alcanzan para
> abrirla en otro equipo, porque las claves privadas viven en la bóveda local.

---

## Configuración

### Cliente

La dirección del servidor **no se muestra** en la interfaz. Se define así:

```bash
export MEDUSA_SERVER="https://chat.tudominio.com"
```

o en `~/.medusa/config.json`:

```json
{ "server_url": "https://chat.tudominio.com" }
```

Para una app instalable, el instalador puede incluir
`medusa/client/default_server.txt` con la URL; el usuario final nunca ve ni
elige servidor.

| Variable | Default | Descripción |
|---|---|---|
| `MEDUSA_SERVER` | `http://127.0.0.1:8000` | URL del servidor (solo operador) |
| `MEDUSA_HOME` | `~/.medusa` | Carpeta de bóvedas, temas y configuración local |

### Servidor

| Variable | Default | Descripción |
|---|---|---|
| `MEDUSA_HOST` | `127.0.0.1` | Interfaz donde escucha el servidor |
| `MEDUSA_PORT` | `8000` | Puerto del servidor |
| `MEDUSA_DB` | `server.db` | Ruta de la base SQLite del servidor |
| `MEDUSA_DOCS` | `0` | `1` habilita `/docs` (apagado por privacidad) |
| `MEDUSA_ACCESS_LOG` | `0` | `1` guarda logs de acceso con IPs |

### Despliegue gratuito 24/7

Ver **[deploy/README.md](deploy/README.md)** para Oracle Cloud Always Free,
Docker + Caddy con TLS automático y la alternativa con Cloudflare Tunnel.

### Publicación y precio

Ver **[docs/PRODUCTO.md](docs/PRODUCTO.md)** para el análisis de Google Play,
precio único y el camino al cliente Android.

---

## Tests

```bash
pip install -e ".[dev]"
pytest
```

| Test | Qué valida |
|---|---|
| `tests/test_crypto.py` | X3DH, ida/vuelta, fuera de orden, ciphertext y firma manipulados, serialización |
| `tests/test_integration.py` | Servidor real + dos clientes + WebSocket + cola offline + que el servidor no guarde texto plano |
| `tests/test_gui_smoke.py` | Ventana principal: contactos por ID, recepción y envío (offscreen) |

---

## Estructura

```
medusa/
├── crypto/          # X3DH, Double Ratchet, identidades, sobres
├── client/          # API, bóveda local, IDs, gestor de sesiones, UI PySide6
└── server/          # FastAPI, WebSocket, SQLite
tests/               # cripto, integración y GUI
android/             # cliente Android nativo (Kotlin + Compose)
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
- **TLS**: para producción hay que publicar el servidor detrás de HTTPS/WSS (Caddy, Nginx, etc.).
- **Rate limiting / abuso**: pendiente para despliegue público.
- **Recuperación de cuenta**: si se pierde la bóveda o la contraseña, no hay recuperación.
- **Rotación de SPK**: pendiente.
- **Autodestrucción**: borra la copia local de ambos lados, pero no puede impedir capturas de pantalla ni que el otro dispositivo esté modificado.
- **Capturas de pantalla**: en Windows se excluye la ventana de las capturas; en Linux/macOS no existe forma confiable de impedirlas (se mitiga ocultando el contenido al perder el foco).

---

## Roadmap

- [x] TLS/WSS y despliegue con Docker (ver `deploy/`).
- [x] Autodestrucción, apodos cifrados, temas y fondos personalizados.
- [x] Cliente **Android** nativo: chats, emojis, PIN/huella y llamadas WebRTC (MVP en `android/`, ver `android/README.md`).
- [ ] Publicación del cliente Android en Google Play (ver `docs/PRODUCTO.md`).
- [ ] Códigos de invitación / registro cerrado.
- [ ] Rotación automática de preclaves firmadas.
- [ ] Verificación de huellas con QR / código de seguridad.
- [ ] Adjuntos cifrados (imágenes, archivos).
- [ ] Grupos con sender keys.
- [ ] Multi-dispositivo.
- [ ] Empaquetado de instaladores (Windows/macOS/Linux).
- [ ] Publicación paga con pago único.

---

## Aviso

Medusa es una herramienta de privacidad para comunicación legítima. No está diseñada
ni debe usarse para evadir la ley, cometer delitos o dañar a terceros.

© 2026 Medusa. Todos los derechos reservados.
