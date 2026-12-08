# Firma del APK/AAB para Google Play

El build de release actual **no está firmado** (`android/app/build.gradle.kts` no
define `signingConfig`). Play exige un AAB firmado.

## 1. Crear la upload key (una sola vez)

```bash
keytool -genkeypair -v \
  -keystore ~/keystores/medusa-upload.jks \
  -alias medusa \
  -keyalg RSA -keysize 4096 -validity 10000
```

Guardá el `.jks` fuera del repo (nunca lo commitees) y anotá:
- Ruta del keystore
- Alias (`medusa`)
- Contraseña del keystore
- Contraseña de la clave

**Hacé 2 copias de respaldo.** Si perdés la upload key, Play permite pedir una
restauración, pero es un trámite.

## 2. Configurar las contraseñas fuera del repo

En `~/.gradle/gradle.properties`:

```properties
MEDUSA_RELEASE_STORE_FILE=/home/USUARIO/keystores/medusa-upload.jks
MEDUSA_RELEASE_STORE_PASSWORD=********
MEDUSA_RELEASE_KEY_ALIAS=medusa
MEDUSA_RELEASE_KEY_PASSWORD=********
```

En `android/app/build.gradle.kts`, dentro de `android { ... }`:

```kotlin
signingConfigs {
    create("release") {
        storeFile = file(System.getenv("MEDUSA_RELEASE_STORE_FILE")
            ?: providers.gradleProperty("MEDUSA_RELEASE_STORE_FILE").get())
        storePassword = System.getenv("MEDUSA_RELEASE_STORE_PASSWORD")
            ?: providers.gradleProperty("MEDUSA_RELEASE_STORE_PASSWORD").get()
        keyAlias = System.getenv("MEDUSA_RELEASE_KEY_ALIAS")
            ?: providers.gradleProperty("MEDUSA_RELEASE_KEY_ALIAS").get()
        keyPassword = System.getenv("MEDUSA_RELEASE_KEY_PASSWORD")
            ?: providers.gradleProperty("MEDUSA_RELEASE_KEY_PASSWORD").get()
    }
}
buildTypes {
    release {
        signingConfig = signingConfigs.getByName("release")
        // ...
    }
}
```

## 3. Compilar

```bash
cd android
JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64 ./gradlew bundleRelease
```

Salida: `android/app/build/outputs/bundle/release/app-release.aab`.

Subí ese AAB a Play Console (Prueba interna primero). Al aceptar **Play App
Signing**, Google guarda la clave de firma de distribución y vos conservás la
upload key.

## 4. Cada actualización

- Incrementar `versionCode` y `versionName` en `android/app/build.gradle.kts`.
- Volver a compilar y subir el AAB.
