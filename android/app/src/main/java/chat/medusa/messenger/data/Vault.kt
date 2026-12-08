package chat.medusa.messenger.data

import android.content.Context
import chat.medusa.messenger.crypto.CryptoUtils
import chat.medusa.messenger.util.int
import chat.medusa.messenger.util.str
import java.io.File
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.put
import org.bouncycastle.crypto.generators.SCrypt

class VaultException(message: String, cause: Throwable? = null) : Exception(message, cause)

/**
 * Bóveda local cifrada con contraseña.
 *
 * El archivo en disco contiene TODA la información sensible del cliente
 * (claves privadas, estados de sesión, historial) cifrada con AES-256-GCM.
 * La clave se deriva de la contraseña con scrypt; sin ella el archivo es opaco.
 * El formato es el mismo que usa el cliente de escritorio.
 */
class Vault private constructor(
    val file: File,
    private val key: ByteArray,
    private val salt: ByteArray,
    var data: VaultData,
) {
    companion object {
        const val VERSION = 1
        const val KDF_N = 1 shl 14
        const val KDF_R = 8
        const val KDF_P = 1

        // Formato de bóveda v1: no cambiar o las bóvedas existentes no abren.
        val AAD: ByteArray = "SecureMsg-Vault-v1".toByteArray(Charsets.US_ASCII)

        private val json = Json {
            ignoreUnknownKeys = true
            encodeDefaults = true
            explicitNulls = true
        }

        fun defaultFile(context: Context, userId: String): File =
            File(File(context.filesDir, "vaults"), "$userId.vault.json")

        fun exists(context: Context, userId: String): Boolean =
            defaultFile(context, userId).isFile

        fun create(context: Context, userId: String, password: String, data: VaultData): Vault {
            val salt = CryptoUtils.randomBytes(16)
            val key = deriveKey(password, salt)
            val vault = Vault(defaultFile(context, userId), key, salt, data)
            vault.save()
            return vault
        }

        fun load(context: Context, userId: String, password: String): Vault {
            val file = defaultFile(context, userId)
            if (!file.exists()) {
                throw VaultException("no hay claves locales en este dispositivo para ese usuario")
            }
            val raw = try {
                json.parseToJsonElement(file.readText()).jsonObject
            } catch (exc: Exception) {
                throw VaultException("la bóveda está corrupta", exc)
            }
            val kdf = raw.getValue("kdf").jsonObject
            val salt = CryptoUtils.b64d(kdf.str("salt"))
            val key = deriveKey(password, salt, kdf.int("n"), kdf.int("r"), kdf.int("p"))
            val plaintext = try {
                CryptoUtils.aesGcmDecrypt(
                    key,
                    CryptoUtils.b64d(raw.str("nonce")),
                    CryptoUtils.b64d(raw.str("ciphertext")),
                    AAD,
                )
            } catch (exc: Exception) {
                throw VaultException("contraseña incorrecta o bóveda dañada", exc)
            }
            val data = try {
                json.decodeFromString<VaultData>(plaintext.toString(Charsets.UTF_8))
            } catch (exc: Exception) {
                throw VaultException("la bóveda tiene un formato desconocido", exc)
            }
            return Vault(file, key, salt, data)
        }

        fun deriveKey(
            password: String,
            salt: ByteArray,
            n: Int = KDF_N,
            r: Int = KDF_R,
            p: Int = KDF_P,
        ): ByteArray = SCrypt.generate(password.toByteArray(Charsets.UTF_8), salt, n, r, p, 32)
    }

    fun save() {
        val nonce = CryptoUtils.randomBytes(12)
        val plaintext = json.encodeToString(data).toByteArray(Charsets.UTF_8)
        val ciphertext = CryptoUtils.aesGcmEncrypt(key, nonce, plaintext, AAD)
        val payload = buildJsonObject {
            put("version", VERSION)
            put("kdf", buildJsonObject {
                put("salt", CryptoUtils.b64e(salt))
                put("n", KDF_N)
                put("r", KDF_R)
                put("p", KDF_P)
            })
            put("nonce", CryptoUtils.b64e(nonce))
            put("ciphertext", CryptoUtils.b64e(ciphertext))
        }
        file.parentFile?.mkdirs()
        val tmp = File(file.parentFile, file.name + ".tmp")
        tmp.writeText(json.encodeToString(payload))
        if (!tmp.renameTo(file)) {
            file.delete()
            if (!tmp.renameTo(file)) {
                throw VaultException("no se pudo escribir la bóveda")
            }
        }
    }
}
