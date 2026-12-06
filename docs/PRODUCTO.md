# Producto, precio y Google Play

Documento interno de estrategia. No se muestra dentro de la app.

## 1. Modelo elegido: pago único

- **Precio base sugerido: USD 4,99** (pago único, sin suscripción).
- Precios regionales con las bandas de Google Play:
  - LATAM / India / Sudáfrica: **USD 1,99 – 2,99**
  - Europa / EE. UU. / Canadá: **USD 4,99 – 6,99**
- La compra incluye el uso del servidor mientras el proyecto siga activo.
  Evitá prometer "para siempre": redactá términos de servicio claros.

### Por qué 4,99

- Es un precio de impulso: se paga una vez, sin fricción mensual.
- Cubre la comisión de Google (15 % si el proyecto factura menos de USD 1 M
  al año) y deja margen para soporte.
- El servidor no tiene costo mensual si se usa Oracle Cloud Always Free
  (ver `deploy/README.md`).

### Costos reales

| Concepto | Costo |
|---|---|
| Cuenta de desarrollador de Google Play | USD 25 **una sola vez** |
| Servidor (Oracle Always Free) | USD 0/mes |
| Dominio propio | opcional (DuckDNS es gratis) |
| Comisión de Google por venta | 15 % (primer USD 1 M/año) |
| Certificado de firma Android | gratis (Play App Signing) |

## 2. La realidad de Google Play

- Google Play **solo acepta apps Android**. El cliente actual es de escritorio
  (Python + PySide6), así que **no se puede subir tal cual**.
- El pago de USD 25 es único, pero la cuenta requiere verificación de identidad
  y datos fiscales. **Google va a saber quién sos**, aunque el nombre público
  del desarrollador sea una marca o seudónimo. La app y la tienda pueden mostrar
  solo la marca; no hay anonimato total frente a Google.
- Google Play **no tiene apps pagas "privadas" para consumidores**. Las opciones
  reales son:
  1. **App paga pública** (la más simple): aparece en la tienda y se compra.
  2. **Closed testing**: hasta un número limitado de testers invitados; no se
     cobra a través de Play.
  3. **APK directo + licencia**: se vende fuera de Play (Gumroad, web propia).
     Más control y privacidad, pero más fricción y riesgo de piratería.
  
  Para "privada" en el sentido de *no aparecer en listados masivos*, la opción 3
  o una app paga con nombre de marca discreto se acercan más que Play público.

## 3. Camino técnico recomendado

### Opción A (recomendada): cliente Android nativo

- Kotlin + Jetpack Compose.
- Reutiliza el **mismo servidor** y el **mismo protocolo** (X3DH + Double
  Ratchet, sobres JSON).
- Es la opción más liviana, con mejor batería y la que Google Play espera.
- Requiere reimplementar la criptografía y la UI en Kotlin (el servidor no cambia).

### Opción B: Flutter

- Una sola base para Android, iOS, Windows y Linux.
- Más rápido para tener mobile + escritorio, pero la app pesa más y la UI hay
  que reescribirla igual.
- El servidor sigue siendo el mismo.

### Opción C: mantener escritorio

- Publicar en Microsoft Store / Gumroad y dejar Play para más adelante.
- El código actual ya está listo para desktop.

**Recomendación:** si el objetivo inmediato es Google Play, hacer el cliente
Android nativo (Opción A). Si querés mobile y escritorio con un solo código,
Flutter (Opción B). El servidor y la cripto ya están resueltos.

## 4. Qué falta para vender

- [ ] Cliente Android con el mismo protocolo.
- [ ] Pantalla de compra/verificación (si se vende fuera de Play).
- [ ] Política de privacidad y términos de servicio.
- [ ] Data safety form de Google Play.
- [ ] Ícono, capturas y ficha de tienda (sin datos del creador).
- [ ] Firma de release y Play App Signing.
- [ ] Pruebas en dispositivos reales.
- [ ] Sistema de soporte (email o formulario).
- [ ] Backups del servidor y monitoreo.

## 5. Privacidad del producto

- La app no muestra el nombre del creador.
- El servidor no guarda nombres, apodos ni contenido.
- El nickname viaja cifrado dentro de los mensajes.
- La autodestrucción borra la copia local de ambos lados; no puede impedir
  capturas de pantalla.
- Para publicar, igual necesitás una política de privacidad que explique qué
  metadatos guarda el servidor (IDs, claves públicas, fechas, cola cifrada).
