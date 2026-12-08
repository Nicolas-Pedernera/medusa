# Monetización

Documento operativo. La estrategia de producto y precios está en
[`PRODUCTO.md`](PRODUCTO.md); acá está lo que hay que configurar para cobrar.

## Modelo

**Pago único, sin suscripción.** La app Android se vende en Google Play; el
escritorio se distribuye desde GitHub Releases.

| Canal | Producto | Estado |
|---|---|---|
| Google Play | App Android paga | ⏳ cuenta y app sin publicar |
| Venta directa (web/checkout) | Licencia de escritorio | ⏳ sin implementar |
| Donaciones | Apoyo al proyecto | ⏳ sin cuenta configurada |

Precio base sugerido: **USD 4,99** (ajustable por región; ver `PRODUCTO.md`).

## Qué falta para cobrar en escritorio

1. **Elegir el canal de venta**: Gumroad, Lemon Squeezy, Stripe Payment Links o
   similar. Todos cobran comisión (3–10 %) y resuelven impuestos/recibos.
2. **Crear la cuenta y el producto** (la hace el titular, con sus datos
   fiscales).
3. **Sistema de licencias** (a implementar):
   - Generación de claves de licencia.
   - Validación en el cliente (online la primera vez, luego caché firmada).
   - Pantalla "Licencia" en Ajustes con estado y botón de compra.
   - Sin esto, el escritorio es descarga libre y la monetización queda solo en Play.
4. **Enlazar la compra**: agregar la URL real en README y en la app.

## Qué falta para cobrar en Google Play

- Cuenta de desarrollador verificada (USD 25, una vez).
- Ficha de tienda y formularios de contenido: ver [`play/README.md`](play/README.md).
- Precio configurado en Play Console por país.
- Cuenta bancaria / de pagos para recibir liquidaciones.
- Impuestos: Play retiene según el país; completar los datos fiscales.

## Recomendación de corto plazo

1. Publicar Android en Play como app paga (o gratis con compra interna si se
   quiere botón "Probar antes de comprar").
2. Mantener el escritorio gratis en beta mientras se valida el producto.
3. Recién después agregar licencias de escritorio: es una feature de ingeniería
   (generación, validación y soporte de claves), no solo un link de pago.

## Avisos que conviene tener

- No prometer "para siempre": el servidor tiene costos de operación.
- Definir política de reembolsos (Play la gestiona en Android; en venta directa
  hay que escribirla en los términos).
- La licencia actual es propietaria: no permite revender ni redistribuir el
  software sin autorización.
