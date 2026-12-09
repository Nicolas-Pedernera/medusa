# Data safety (Play Console)

Respuestas para la sección **Seguridad de los datos** de Google Play, según el
comportamiento actual del cliente Android y del servidor relay.

## Prácticas de seguridad

| Pregunta | Respuesta |
|---|---|
| ¿La app recopila o comparte datos de usuario? | **Sí** (recopila; no comparte con terceros) |
| ¿Los datos se cifran en tránsito? | **Sí** (HTTPS/WSS) |
| ¿Los datos se cifran en reposo en el servidor? | **No** (los sobres ya llegan cifrados E2E; el servidor no tiene la clave) |
| ¿Ofrece eliminación de datos? | **Sí, a pedido** por ahora (el borrado en la app está pendiente) |
| ¿Hay un mecanismo de solicitud de eliminación? | Sí: contacto del desarrollador |
| ¿Usa datos para publicidad? | **No** |
| ¿Comparte datos con terceros con fines publicitarios? | **No** |
| ¿Tiene SDKs de terceros que recopilen datos? | **No** |

## Tipos de datos

| Categoría Play | Dato | ¿Recopila? | ¿Comparte? | Finalidad | Obligatorio | Eliminable |
|---|---|---|---|---|---|---|
| Información personal | IDs de usuario (ID numérico) | Sí | No | Funcionalidad de la app, gestión de cuenta | Sí | Sí |
| Archivos y documentos | Copia cifrada de la bóveda (claves y contactos) | Sí | No | Sincronizar la cuenta entre dispositivos | No | Sí |
| Mensajes | Mensajes dentro de la app (sobres cifrados) | Sí | No | Funcionalidad de la app | Sí | Sí |
| Fotos y videos | Fotos/videos enviados como adjuntos | Sí | No | Funcionalidad de la app | No | Sí |
| Audio | Notas de voz y audio de llamadas | Sí | No | Funcionalidad de la app | No | Sí |
| Ubicación | — | No | | | | |
| Contactos | — | No (no accede a la agenda) | | | | |
| Información financiera | — | No (Google Play procesa el pago) | | | | |
| Historial de navegación | — | No | | | | |
| Identificadores del dispositivo | — | No | | | | |

Notas:

- Los mensajes se cifran de extremo a extremo: el servidor solo guarda el sobre
  cifrado y lo borra al entregarlo.
- La cámara y el micrófono se usan solo cuando el usuario hace una llamada, graba
  una nota de voz o escanea algo; no se recopila nada en segundo plano.
- La huella digital de identidad se deriva de claves públicas y no es un dato
  biométrico.
- El ID numérico se genera aleatoriamente: no es un dato personal por sí mismo.

## Declaraciones adicionales

- **Anuncios**: la app no contiene anuncios.
- **Público objetivo**: 13+.
- **Acceso a la app**: requiere cuenta; dar credenciales de prueba en Play
  Console.

> Revisar esta tabla antes de cada envío: Play puede cambiar las categorías y la
> app puede sumar funciones (grupos, multi-dispositivo, etc.).
