package chat.medusa.messenger.crypto

import java.io.ByteArrayOutputStream
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.Base64
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/**
 * Utilidades criptográficas compartidas. Deben coincidir byte a byte con el
 * cliente de escritorio (Python) para que ambos hablen el mismo protocolo.
 */
object CryptoUtils {
    // Constantes de dominio del protocolo. NO cambiar: rompería la compatibilidad.
    val INFO_X3DH: ByteArray = "SecureMsg-X3DH-v1".toByteArray(Charsets.US_ASCII)
    val INFO_RATCHET: ByteArray = "SecureMsg-Ratchet-RK-v1".toByteArray(Charsets.US_ASCII)
    val INFO_VAULT: ByteArray = "SecureMsg-Vault-v1".toByteArray(Charsets.US_ASCII)

    private val random = SecureRandom()

    fun randomBytes(size: Int): ByteArray = ByteArray(size).also { random.nextBytes(it) }

    fun b64e(data: ByteArray): String = Base64.getEncoder().encodeToString(data)

    fun b64d(data: String): ByteArray = Base64.getDecoder().decode(data)

    fun sha256(data: ByteArray): ByteArray = MessageDigest.getInstance("SHA-256").digest(data)

    fun hmacSha256(key: ByteArray, data: ByteArray): ByteArray {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(key, "HmacSHA256"))
        return mac.doFinal(data)
    }

    /** HKDF-SHA256 (RFC 5869). */
    fun hkdf(ikm: ByteArray, salt: ByteArray, info: ByteArray, length: Int = 32): ByteArray {
        val prk = hmacSha256(salt, ikm)
        val out = ByteArrayOutputStream()
        var previous = ByteArray(0)
        var counter = 1
        while (out.size() < length) {
            val mac = Mac.getInstance("HmacSHA256")
            mac.init(SecretKeySpec(prk, "HmacSHA256"))
            mac.update(previous)
            mac.update(info)
            mac.update(counter.toByte())
            previous = mac.doFinal()
            out.write(previous)
            counter++
        }
        return out.toByteArray().copyOf(length)
    }

    fun aesGcmEncrypt(key: ByteArray, nonce: ByteArray, plaintext: ByteArray, ad: ByteArray): ByteArray {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, SecretKeySpec(key, "AES"), GCMParameterSpec(128, nonce))
        cipher.updateAAD(ad)
        return cipher.doFinal(plaintext)
    }

    fun aesGcmDecrypt(key: ByteArray, nonce: ByteArray, ciphertext: ByteArray, ad: ByteArray): ByteArray {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, SecretKeySpec(key, "AES"), GCMParameterSpec(128, nonce))
        cipher.updateAAD(ad)
        return cipher.doFinal(ciphertext)
    }

    fun constantTimeEquals(a: ByteArray, b: ByteArray): Boolean = MessageDigest.isEqual(a, b)

    /** Huella legible de una identidad (verificación manual / TOFU). */
    fun fingerprint(vararg publicKeys: ByteArray): String {
        val digest = MessageDigest.getInstance("SHA-256")
        for (key in publicKeys) {
            digest.update((key.size ushr 8).toByte())
            digest.update((key.size and 0xFF).toByte())
            digest.update(key)
        }
        val hex = digest.digest()
            .joinToString("") { (it.toInt() and 0xFF).toString(16).padStart(2, '0') }
            .take(32)
            .uppercase()
        return hex.chunked(4).joinToString(" ")
    }

    // --- JSON canónico (equivalente a json.dumps(sort_keys=True, separators=(",", ":"))) ---

    /**
     * Serializa un [JsonElement] igual que Python con
     * `sort_keys=True, separators=(",", ":"), ensure_ascii=False`.
     * Es lo que autentica AES-GCM como datos asociados: no puede diferir.
     */
    fun canonicalJson(element: JsonElement): String = buildString { appendCanonical(element) }

    private fun StringBuilder.appendCanonical(element: JsonElement) {
        when (element) {
            is JsonNull -> append("null")
            is JsonObject -> {
                append('{')
                var first = true
                for (key in element.keys.sorted()) {
                    if (!first) append(',')
                    first = false
                    appendJsonString(key)
                    append(':')
                    appendCanonical(element.getValue(key))
                }
                append('}')
            }
            is JsonArray -> {
                append('[')
                element.forEachIndexed { index, child ->
                    if (index > 0) append(',')
                    appendCanonical(child)
                }
                append(']')
            }
            is JsonPrimitive -> {
                if (element.isString) appendJsonString(element.content) else append(element.content)
            }
        }
    }

    private fun StringBuilder.appendJsonString(value: String) {
        append('"')
        for (ch in value) {
            when (ch) {
                '"' -> append("\\\"")
                '\\' -> append("\\\\")
                '\b' -> append("\\b")
                '\u000C' -> append("\\f")
                '\n' -> append("\\n")
                '\r' -> append("\\r")
                '\t' -> append("\\t")
                else -> if (ch < ' ') append("\\u%04x".format(ch.code)) else append(ch)
            }
        }
        append('"')
    }
}
