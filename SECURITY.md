# Política de seguridad

## Versiones soportadas

Solo la última versión publicada recibe correcciones de seguridad. Revisá la
lista de [releases](https://github.com/Nicolas-Pedernera/medusa/releases) para
ver cuál es la más reciente.

| Versión | Soporte |
|---|---|
| Última release (0.2.x) | ✅ |
| Anteriores | ❌ |

## Cómo reportar una vulnerabilidad

**No abras un issue público** con detalles de la falla.

1. Preferido: entrá a la pestaña **Security** del repositorio y usá
   **Report a vulnerability** (GitHub Security Advisories privados).
2. Alternativa: escribí a **Nicolas-Pedernera@users.noreply.github.com** con el
   asunto `Security: Medusa`.

Incluí:

- Versión y plataforma (Android, Linux, Windows, macOS).
- Pasos para reproducir el problema.
- Impacto que estimás (lectura de mensajes, suplantación, robo de bóveda, etc.).
- Prueba de concepto o logs, si los tenés.

## Qué esperar

- Acuse de recibo en un plazo de **72 horas hábiles**.
- Evaluación inicial y plan de corrección en un plazo de **7 días**.
- Coordinamos la divulgación: publicamos el advisory cuando haya versión
  corregida, con crédito a quien reporte si lo desea.
- Por ahora **no hay programa de recompensas (bug bounty)**.

## Alcance

Dentro del alcance:

- Protocolo criptográfico: X3DH, Double Ratchet, sobres y serialización.
- Bóveda local y derivación de claves (scrypt + AES-256-GCM).
- Servidor relay: API HTTP, WebSocket, base SQLite y autenticación.
- Clientes Android y de escritorio: almacenamiento de claves, pantallas de
  bloqueo, manejo de adjuntos y llamadas WebRTC.

Fuera del alcance (limitaciones conocidas, documentadas en el README):

- Dispositivo comprometido o malware con acceso a la sesión desbloqueada.
- Falta de recuperación de cuenta.
- Metadatos visibles para el servidor (IDs y horarios).
- Falta de rate limiting en despliegues públicos.
- Ingeniería social, phishing o capturas de pantalla por parte del contacto.
