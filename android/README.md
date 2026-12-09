# Cliente Android (Medusa)

Cliente nativo en **Kotlin + Jetpack Compose**. Habla el mismo protocolo que el
cliente de escritorio: mismo servidor, mismos sobres v2 (X3DH + Double Ratchet).

## Compilar

Requisitos: JDK 17+ y Android SDK 36.

```bash
cd android
./gradlew :app:assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

Si hace falta, creá `android/local.properties` con `sdk.dir=/ruta/al/Android/Sdk`.

## Servidor

La dirección del servidor **nunca se muestra en la interfaz**. Se define en
`app/src/main/res/values/strings.xml` (`default_server_url`): release usa
`https://crave-tidiness-poser.ngrok-free.dev`, y debug la sobreescribe en
`app/src/debug/res/values/strings.xml` con `http://10.0.2.2:8000` (el emulador
llega así al equipo anfitrión). El tráfico sin cifrar solo se permite en debug;
la build de release exige HTTPS.

## Qué incluye (MVP)

- Registro e inicio de sesión con ID numérico + contraseña.
- Bóveda local cifrada (scrypt + AES-256-GCM, mismo formato de contenedor que
  el cliente de escritorio).
- Contactos por ID con **solicitud y aceptación**: nadie se agrega sin consentimiento.
- Chats 1:1 de texto e historial dentro de la bóveda.
- El servidor no se muestra en la UI de release (solo en builds debug).
- Recibos de entrega/lectura, presencia, TOFU + huella verificable.
- Autodestrucción (TTL), apodo, alias local, temas claro/oscuro/sistema.
- Tu ID siempre visible (banner en Chats y perfil en Ajustes) con copiar.
- Selector de emojis insertando en la posición del cursor.
- Bloqueo de la app con PIN de 4 dígitos y huella digital (BiometricPrompt).
- Llamadas de voz y videollamadas 1:1 con WebRTC; la señalización
  (offer/answer/ICE) viaja cifrada dentro del sobre normal del chat.
- Reconexión automática del WebSocket.

## Pendientes

- Adjuntos (imagen, video, audio, archivo) y notas de voz.
- Notificaciones con la app en segundo plano (servicio en primer plano o FCM).
  Las llamadas entrantes solo suenan con la app abierta.
- TURN propio (coturn) para llamadas detrás de NAT estricto: por defecto se usa
  un STUN público de Google, que revela la IP al descubrir la ruta.
- Importar/exportar la bóveda para pasar la cuenta entre dispositivos.
- Verificación de huellas por QR, grupos.
- Firma de release y ficha de Google Play (ver `docs/PRODUCTO.md`).

## Arquitectura

```
app/src/main/java/chat/medusa/messenger/
├── crypto/   # X25519/Ed25519, X3DH, Double Ratchet, sobres y AD canónica
├── data/     # bóveda cifrada, modelos y preferencias
├── net/      # API HTTP + WebSocket (OkHttp)
├── core/     # MedusaRepository: cuentas, sesiones, envío/recepción
└── ui/       # pantallas Compose y tema
```

## Compatibilidad de protocolo

Los vectores se generan con el cliente Python:

```bash
python3 android/tools/gen_crypto_vectors.py
cd android && ./gradlew :app:testDebugUnitTest
cd .. && python3 android/tools/verify_kotlin_envelope.py
```

`InteropTest` descifra sobres creados por Python y produce una respuesta que el
verificador Python vuelve a descifrar. También compara la serialización JSON
canónica de los datos asociados byte a byte.

## Seguridad

- `allowBackup=false` y bóveda en el almacenamiento privado de la app.
- Las claves privadas nunca salen del dispositivo; el servidor solo ve sobres
  cifrados.
- ID y contraseña son la única forma de abrir la bóveda: no hay recuperación.
- El PIN de 4 dígitos es una barrera de conveniencia sobre la sesión abierta;
  se guarda como hash PBKDF2-SHA256 con sal y nunca reemplaza a la contraseña.
- Sin TLS el contenido sigue cifrado de extremo a extremo, pero el token y los
  metadatos viajan expuestos: usá HTTPS en producción.

## Tests

```bash
cd android
./gradlew :app:testDebugUnitTest
```
