---
title: Política de privacidad
permalink: /legal/privacy.html
---
# Política de privacidad de Medusa

**Última actualización:** 8 de diciembre de 2026

Medusa es una aplicación de mensajería con cifrado de extremo a extremo (E2EE).
Esta política explica qué datos tratan el servidor y los clientes, y cuáles no.

Responsable del proyecto: **Medusa** (Nicolas Pedernera).
Contacto: **Nicolas-Pedernera@users.noreply.github.com**

## 1. Resumen

- Los mensajes viajan y se guardan **cifrados de extremo a extremo**: el servidor
  no puede leer su contenido.
- No pedimos nombre real, email, teléfono ni acceso a la agenda de contactos.
- No vendemos datos ni mostramos publicidad.
- Tu cuenta vive en **un dispositivo**: las claves privadas se guardan en una
  bóveda local cifrada con tu contraseña.

## 2. Datos que trata el servidor

El servidor relay guarda lo mínimo necesario para entregar mensajes:

| Dato | Para qué | Cuánto dura |
|---|---|---|
| ID de usuario numérico (10 dígitos, aleatorio) | Identificar la cuenta sin datos personales | Hasta eliminar la cuenta |
| Hash de la contraseña (scrypt + sal) | Iniciar sesión sin guardar la contraseña | Hasta eliminar la cuenta |
| Claves públicas (identidad DH, firma, preclave firmada y preclaves de un solo uso) | Establecer sesiones cifradas | Las preclaves de un solo uso se consumen; el resto, hasta eliminar la cuenta |
| Token de sesión (aleatorio) | Autorizar el dispositivo | Hasta cerrar sesión o eliminar la cuenta |
| Sobres cifrados + ID remitente/destinatario + fecha | Entregar el mensaje al destinatario | Se borran al entregarse; si no se entrega, quedan en cola |
| Copia cifrada de tu bóveda | Abrir la misma cuenta en otro dispositivo (web/escritorio) | Hasta que la reemplaces; se borra al eliminar la cuenta |
| Pares de IDs que intercambiaron mensajes | Avisar presencia solo a contactos existentes | Hasta eliminar la cuenta |

La copia de la bóveda está cifrada con una clave derivada de tu contraseña
(scrypt + AES-256-GCM): el servidor **no puede abrirla** ni leer tus claves,
contactos ni historial.

El servidor **no recibe**: nombres, apodos (viajan cifrados dentro de los
mensajes), contenido en claro, claves privadas, historial descifrado, ubicación
ni contactos de la agenda.

Los registros de acceso con direcciones IP están **desactivados por defecto** y
la documentación automática de la API también. El operador del servidor puede
activarlos para diagnóstico; en ese caso se menciona en la configuración del
servicio.

## 3. Datos en tu dispositivo

Se guardan localmente en `~/.medusa` (escritorio) o en el almacenamiento privado
de la app (Android):

- Bóveda cifrada con tu contraseña (scrypt + AES-256-GCM): claves privadas,
  sesiones e historial.
- Ajustes, apodos locales y adjuntos descifrados que decidas guardar.

Estos datos **no se suben** al servidor. Si borrás la app o la bóveda sin copia,
se pierden: no hay recuperación.

## 4. Permisos en Android

| Permiso | Uso | Obligatorio |
|---|---|---|
| Internet / estado de red | Conectar al servidor | Sí |
| Cámara | Escanear códigos y videollamadas | No (funciones opcionales) |
| Micrófono | Notas de voz y llamadas | No |
| Huella / biometría | Desbloquear la app | No |

No se usan para publicidad ni analítica.

## 5. Terceros

- **Hosting y túnel del servidor**: el proveedor de infraestructura procesa
  metadatos de red (IP, puerto, fecha) para transportar la conexión.
- **Google Play** (si comprás la app para Android): procesa el pago y la
  instalación según su propia política. Medusa no recibe los datos de tu tarjeta.
- No usamos SDKs de publicidad, analítica ni rastreadores.

No compartimos ni vendemos datos personales.

## 6. Seguridad

Los mensajes se cifran en tu dispositivo con X3DH y Double Ratchet
(AES-256-GCM). El servidor solo reenvía sobres cifrados. La conexión con el
servidor debe usar HTTPS/WSS en producción. Ningún sistema es perfecto: si
encontrás una vulnerabilidad, reportala de forma privada según
[SECURITY.md](https://github.com/Nicolas-Pedernera/medusa/blob/main/SECURITY.md).

## 7. Tus derechos

Podés solicitar acceso, copia o eliminación de los datos asociados a tu cuenta
escribiendo al contacto de arriba o abriendo un issue en GitHub. Como el
contenido está cifrado, la copia que el servidor puede dar es metadata; tu
historial completo está en tu bóveda local.

Todavía no existe un botón de eliminación automática de cuenta: se está
implementando. Mientras tanto, el operador elimina la cuenta y sus datos a
pedido.

## 8. Menores

Medusa no está dirigida a menores de 13 años y no recopila datos de forma
consciente de menores.

## 9. Cambios

Si la política cambia, se actualiza este documento con su fecha y el
[historial de cambios](https://github.com/Nicolas-Pedernera/medusa/blob/main/CHANGELOG.md).

## 10. Contacto

- GitHub: https://github.com/Nicolas-Pedernera/medusa
- Email: **Nicolas-Pedernera@users.noreply.github.com**
