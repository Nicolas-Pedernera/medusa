# Contribuir a Medusa

Gracias por querer ayudar. Medusa es un proyecto propietario y de código
abierto para lectura (*source-available*): podés estudiar el código, pero el uso
y la distribución se rigen por la [licencia](LICENSE). Al enviar un aporte
(issue, PR, parche) aceptás que se incorpore al proyecto bajo esa misma licencia.

## Antes de abrir un issue

- Revisá los issues abiertos y cerrados.
- Si es un problema de seguridad, **no lo publiques**: seguí [SECURITY.md](SECURITY.md).
- Para bugs, incluí versión, plataforma, pasos para reproducir y qué esperabas.

## Entorno de desarrollo

Requisitos: Python 3.11+ (probado en 3.14), Node no es necesario para el cliente.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Cliente de escritorio:

```bash
python3 run_server.py   # terminal 1
python3 run_client.py   # terminal 2
```

Android (requiere JDK 17 y Android SDK):

```bash
cd android
JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 ./gradlew assembleDebug
```

## Estilo

- **Python**: PEP 8, tipos cuando aportan claridad, sin dependencias nuevas sin
  justificación en el PR.
- **Kotlin**: seguí los patrones ya usados en `android/app/src/main/java`.
- **No cambies** constantes de dominio del protocolo (`INFO_X3DH`, `INFO_RATCHET`,
  formatos de sobre) sin una propuesta aparte: rompen compatibilidad.
- Los textos de UI van en español, con voseo, y el servidor **nunca** se muestra
  al usuario.

## Commits y pull requests

Formato sugerido: `tipo(área): resumen` (por ejemplo `fix(android): teclado en
registro`).

Un PR debería:

1. Tener un objetivo claro y acotado.
2. Pasar `pytest` (y `./gradlew testDebugUnitTest` si toca Android).
3. Actualizar docs o tests cuando cambia el comportamiento.

Respondemos lo antes posible; el proyecto lo mantiene una sola persona.
