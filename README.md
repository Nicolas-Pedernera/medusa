# 🔒 SecureMsg

Mensajería de escritorio con **cifrado extremo a extremo (E2EE)** real, pensada como
producto de privacidad. El servidor **solo reenvía texto cifrado**: no puede leer
mensajes, no guarda claves privadas y no tiene forma de descifrar el historial.

Implementa el mismo esquema base que Signal: **X3DH + Double Ratchet**.

> Proyecto privado en desarrollo. Uso legítimo: privacidad y comunicación segura.

---

## Características

- 🔐 **E2EE real**: X3DH para el acuerdo de claves y Double Ratchet por mensaje.
- 🧂 **Forward secrecy**: cada mensaje usa una clave nueva; comprometer una no expone los anteriores.
- 📨 **Mensajes fuera de orden**: el Double Ratchet guarda claves saltadas.
- 🖥️ **Cliente de escritorio** en Python + PySide6 (tema oscuro).
- ⚡ **Tiempo real** por WebSocket, con **cola offline** en el servidor.
- 🗝️ **Bóveda local cifrada**: claves privadas, sesiones e historial protegidos con la contraseña (scrypt + AES-256-GCM).
- 👤 **TOFU + huellas**: detecta cambios de identidad (posible MITM) y muestra huellas verificables.
- 🧪 **Tests**: cripto, integración real cliente↔servidor y smoke test de GUI.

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

El cliente sube **solo las partes públicas** al servidor y guarda las privadas en una
bóveda local cifrada.

### 2. Primer mensaje: X3DH

El iniciador descarga el bundle del destinatario y deriva un secreto compartido:

```
DH1 = DH(IK_A, SPK_B)
DH2 = DH(EK_A, IK_B)
DH3 = DH(EK_A, SPK_B)
DH4 = DH(EK_A, OTPK_B)      # si queda alguna preclave de un solo uso
SK  = HKDF-SHA256(0xFF*32 || DH1 || DH2 || DH3 || DH4)
```

El primer sobre incluye las claves públicas necesarias para que el receptor repita el
cálculo. La firma Ed25519 de la SPK autentica el bundle.

### 3. Mensajes siguientes: Double Ratchet

- Ratchet DH (X25519) → nuevos secretos raíz al recibir respuesta.
- Ratchet simétrico (HMAC-SHA256) → una clave distinta por mensaje.
- AES-256-GCM con **datos asociados** que autentican remitente, destinatario, header y X3DH.

Si el servidor altera un solo byte, el descifrado falla.

### 4. El servidor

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
git clone git@github.com:Nicolas-Pedernera/securemsg.git
cd securemsg
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .                   # o: pip install -r requirements.txt
```

## Uso rápido

**1) Servidor**

```bash
python3 run_server.py
# o, si instalaste el paquete:
securemsg-server
```

Por defecto escucha en `http://127.0.0.1:8000`.

**2) Clientes**

En otra terminal (o en otra máquina, apuntando al mismo servidor):

```bash
python3 run_client.py
# o:
securemsg-client
```

- En la primera ventana: **Crear cuenta en este dispositivo**.
- Abrí una segunda instancia, apuntá al mismo servidor y creá otro usuario.
- Seleccioná el contacto y chateá. El primer mensaje muestra la transición `prekey → normal`.

> Cada usuario debe **registrarse desde el dispositivo donde va a usar la cuenta**:
> las claves privadas no se sincronizan entre equipos.

### Cuentas demo (si usás el servidor de desarrollo)

| Usuario | Contraseña |
|---|---|
| `alicia` | `clave-alicia-123` |
| `bruno` | `clave-bruno-123` |

---

## Configuración

Variables de entorno:

| Variable | Default | Descripción |
|---|---|---|
| `SECUREMSG_HOST` | `127.0.0.1` | Interfaz donde escucha el servidor |
| `SECUREMSG_PORT` | `8000` | Puerto del servidor |
| `SECUREMSG_DB` | `server.db` | Ruta de la base SQLite del servidor |
| `SECUREMSG_HOME` | `~/.securemsg` | Carpeta de bóvedas locales del cliente |

Las bóvedas quedan en `~/.securemsg/vaults/<usuario>.vault.json` con permisos `0600`.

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
| `tests/test_gui_smoke.py` | Ventana principal: contactos, recepción y envío (offscreen) |

---

## Estructura

```
securemsg/
├── crypto/          # X3DH, Double Ratchet, identidades, sobres
├── client/          # API, bóveda local, gestor de sesiones, UI PySide6
└── server/          # FastAPI, WebSocket, SQLite
tests/               # cripto, integración y GUI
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

**No cubre (todavía)**

- **Dispositivo comprometido**: si alguien controla tu equipo y tu contraseña, puede abrir la bóveda.
- **Múltiples dispositivos**: una cuenta = un dispositivo (no hay sincronización).
- **Metadatos**: el servidor ve quién habla con quién y cuándo (aunque no el contenido).
- **TLS**: para producción hay que publicar el servidor detrás de HTTPS/WSS (por ejemplo, Caddy o Nginx).
- **Rate limiting / abuso**: pendiente para despliegue público.
- **Rotación de SPK y recuperación de cuenta**: pendiente.

---

## Roadmap

- [ ] TLS/WSS y despliegue con Docker.
- [ ] Rotación automática de preclaves firmadas.
- [ ] Verificación de huellas con QR / código de seguridad.
- [ ] Adjuntos cifrados (imágenes, archivos).
- [ ] Grupos con sender keys.
- [ ] Multi-dispositivo.
- [ ] Notificaciones y bandeja del sistema.
- [ ] Empaquetado de instaladores (Windows/macOS/Linux).
- [ ] Planes/licencias para distribución comercial.

---

## Aviso

SecureMsg es una herramienta de privacidad para comunicación legítima. No está diseñada
ni debe usarse para evadir la ley, cometer delitos o dañar a terceros.

© 2026 Nicolás Pedernera. Todos los derechos reservados.
