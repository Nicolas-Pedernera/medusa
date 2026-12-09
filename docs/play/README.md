# Publicación en Google Play

Checklist y material listo para cargar en Play Console. La cuenta y el pago de
los USD 25 los hace el titular.

## Estado

| Elemento | Estado |
|---|---|
| Cuenta de desarrollador (USD 25) | ⏳ la hace el usuario |
| App Android funcional (`chat.medusa.messenger`) | ✅ |
| Ícono de la app | ✅ (mipmaps del repo) |
| Ícono Play 512×512 | ✅ `icon-512.png` |
| Gráfico destacado 1024×500 | ✅ `feature-graphic.png` |
| Capturas de teléfono | ✅ `capturas/` (1080×1920) |
| Ficha de tienda (es/en) | ✅ `ficha-es.md`, `ficha-en.md` |
| Data safety | ✅ respuestas en `data-safety.md` |
| Clasificación de contenido | ✅ respuestas en `content-rating.md` |
| Firma de release (upload key) | ⏳ `signing.md` |
| Política de privacidad pública | ✅ https://nicolas-pedernera.github.io/medusa/legal/privacy.html |
| Eliminación de cuenta desde la app | ❌ **pendiente (bloqueante para Play)** |
| Email de soporte real | ⏳ reemplazar el de placeholder |
| Cuenta de prueba para revisión | ⏳ crear al subir la app |
| AAB firmado (`bundleRelease`) | ⏳ después de la firma |
| Pruebas en dispositivos reales | ⏳ |

## Pasos en Play Console

1. **Crear la app**: nombre `Medusa`, idioma predeterminado español (Latinoamérica),
   tipo "Aplicación", gratis o paga según el modelo (ver `docs/PRODUCTO.md`).
2. **Configuración de la ficha**: completar con `ficha-es.md` y `ficha-en.md`.
3. **Presencia en la tienda**: ícono 512×512, gráfico destacado 1024×500 y al
   menos 2 capturas de teléfono.
4. **Contenido de la app**:
   - Política de privacidad: URL pública de `docs/legal/privacy.md`.
   - Acceso a la app: crear un usuario de prueba y dejar ID + contraseña para el
     revisor (el servidor tiene que estar online durante la revisión).
   - Anuncios: `No`.
   - Clasificación de contenido: responder según `content-rating.md`.
   - Público objetivo: mayores de 13 (no apta para familias).
   - Seguridad de los datos: cargar según `data-safety.md`.
   - Funciones de salud, noticias, COVID, financieras: `No`.
   - Eliminación de datos: ver el bloqueante de abajo.
5. **Firma**: generar la upload key, compilar `bundleRelease` y subir el AAB
   (`signing.md`).
6. **Prueba interna** → **prueba cerrada** → **producción**.

## Bloqueantes antes de enviar

- [ ] **Eliminación de cuenta en la app**: Play exige que las apps con cuentas
      permitan borrarlas y ofrezcan un enlace web de eliminación. Hoy solo se
      puede pedir al operador. Hay que implementar el endpoint en el servidor,
      el botón (con confirmación) en Ajustes de Android y la página web.
- [ ] **Email de soporte real**: hoy `Nicolas-Pedernera@users.noreply.github.com`
      es un placeholder; Play manda correos ahí.
- [ ] **Servidor estable durante la revisión**: mantener el túnel
      `https://crave-tidiness-poser.ngrok-free.dev` activo o desplegar en Oracle Cloud.
- [ ] **Contraseña de prueba**: crear una cuenta de revisión y probar que el
      login funciona desde una instalación limpia.
- [ ] **Firma**: AAB firmado con la upload key (nunca commitear el keystore).
- [ ] **Política de privacidad publicada** con URL accesible sin login.
- [ ] **Permisos sensibles**: justificar cámara y micrófono (llamadas WebRTC y
      notas de voz) si Play los pide.

## Notas

- Google Play solo acepta apps Android; el cliente de escritorio se distribuye
  por GitHub Releases.
- El ID de aplicación es `chat.medusa.messenger`; no se puede cambiar después de
  publicar.
- `targetSdk = 36` cumple los requisitos actuales de Play.
- Cada subida debe incrementar `versionCode` (`android/app/build.gradle.kts`).
