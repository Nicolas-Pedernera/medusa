package chat.medusa.messenger.crypto

import chat.medusa.messenger.util.intOrNull
import chat.medusa.messenger.util.objOrNull
import chat.medusa.messenger.util.str
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

open class SessionError(message: String) : Exception(message)

class IdentityChangedError(message: String) : SessionError(message)

/**
 * Sobres cifrados listos para enviar por la red:
 *
 *     {
 *       "v": 2,
 *       "type": "prekey" | "normal",
 *       "sender": "123456789",
 *       "recipient": "987654321",
 *       "header": {"dh": <b64>, "pn": int, "n": int},
 *       "x3dh": {...} | null,          # solo en el primer mensaje
 *       "ttl": int | null,             # segundos de autodestrucción
 *       "nonce": <b64>,
 *       "ciphertext": <b64>
 *     }
 *
 * Los datos asociados (AD) de AES-GCM autentican remitente, destinatario,
 * header, bloque X3DH y TTL, de modo que el servidor no puede alterarlos sin
 * romper el descifrado.
 */
object SessionCrypto {
    const val ENVELOPE_VERSION = 2

    data class EncryptFirstResult(val envelope: JsonObject, val ratchet: DoubleRatchet)

    data class DecryptFirstResult(
        val plaintext: String,
        val ratchet: DoubleRatchet,
        val identityPair: Pair<ByteArray, ByteArray>,
    )

    fun adBytes(
        sender: String,
        recipient: String,
        header: JsonObject,
        x3dh: JsonObject?,
        ttl: Int?,
    ): ByteArray {
        val payload = buildJsonObject {
            put("v", ENVELOPE_VERSION)
            put("sender", sender)
            put("recipient", recipient)
            put("header", header)
            put("x3dh", x3dh ?: JsonNull)
            put("ttl", ttl?.let { JsonPrimitive(it) } ?: JsonNull)
        }
        return CryptoUtils.canonicalJson(payload).toByteArray(Charsets.UTF_8)
    }

    private fun makeEnvelope(
        msgType: String,
        sender: String,
        recipient: String,
        header: RatchetHeader,
        x3dh: JsonObject?,
        nonce: ByteArray,
        ciphertext: ByteArray,
        ttl: Int?,
    ): JsonObject = buildJsonObject {
        put("v", ENVELOPE_VERSION)
        put("type", msgType)
        put("sender", sender)
        put("recipient", recipient)
        put("header", header.toJson())
        put("x3dh", x3dh ?: JsonNull)
        put("ttl", ttl?.let { JsonPrimitive(it) } ?: JsonNull)
        put("nonce", CryptoUtils.b64e(nonce))
        put("ciphertext", CryptoUtils.b64e(ciphertext))
    }

    /** Crea una sesión nueva con X3DH y cifra el primer mensaje. */
    fun encryptFirst(
        sender: String,
        recipient: String,
        identity: IdentityKeys,
        bundle: PreKeyBundle,
        plaintext: ByteArray,
        ttl: Int? = null,
    ): EncryptFirstResult {
        if (bundle.userId != recipient) {
            throw SessionError("el bundle no corresponde al destinatario")
        }
        val initiated = X3dh.initiate(identity, bundle)
        val ratchet = DoubleRatchet.initiator(initiated.sharedSecret, bundle.spkPub)

        val x3dhInfo = buildJsonObject {
            put("ik_dh", CryptoUtils.b64e(identity.dhPub))
            put("ik_sign", CryptoUtils.b64e(identity.signPub))
            put("ek", CryptoUtils.b64e(initiated.ephemeralPub))
            put("spk_id", bundle.spkId)
            put("opk_id", bundle.otpkId?.let { JsonPrimitive(it) } ?: JsonNull)
        }
        val part = ratchet.encrypt(plaintext) { header ->
            adBytes(sender, recipient, header.toJson(), x3dhInfo, ttl)
        }
        return EncryptFirstResult(
            makeEnvelope("prekey", sender, recipient, part.header, x3dhInfo, part.nonce, part.ciphertext, ttl),
            ratchet,
        )
    }

    /** Cifra un mensaje dentro de una sesión ya establecida. */
    fun encryptNext(
        sender: String,
        recipient: String,
        ratchet: DoubleRatchet,
        plaintext: ByteArray,
        ttl: Int? = null,
    ): JsonObject {
        val part = ratchet.encrypt(plaintext) { header ->
            adBytes(sender, recipient, header.toJson(), null, ttl)
        }
        return makeEnvelope("normal", sender, recipient, part.header, null, part.nonce, part.ciphertext, ttl)
    }

    /** Abre un mensaje de tipo `prekey` y devuelve la sesión recién creada. */
    fun decryptFirst(
        envelope: JsonObject,
        identity: IdentityKeys,
        signedPreKey: SignedPreKey,
        oneTimePreKey: OneTimePreKey?,
    ): DecryptFirstResult {
        val x3dhInfo = envelope.objOrNull("x3dh")
            ?: throw SessionError("falta el bloque X3DH en el mensaje inicial")

        if (x3dhInfo.str("spk_id").toInt() != signedPreKey.id) {
            throw SessionError("la preclave firmada usada ya no está disponible")
        }

        val usedOpkId = x3dhInfo.intOrNull("opk_id")
        if (usedOpkId != null && (oneTimePreKey == null || oneTimePreKey.id != usedOpkId)) {
            throw SessionError("falta la preclave de un solo uso indicada")
        }

        val shared = X3dh.respond(
            identity = identity,
            signedPreKey = signedPreKey,
            oneTimePrekeyPriv = oneTimePreKey?.priv,
            initiatorIdentityDhPub = CryptoUtils.b64d(x3dhInfo.str("ik_dh")),
            initiatorEphemeralPub = CryptoUtils.b64d(x3dhInfo.str("ek")),
        )

        val ratchet = DoubleRatchet.responder(shared, signedPreKey.priv, signedPreKey.pub)
        val plaintext = decryptExisting(envelope, ratchet)
        val identityPair = CryptoUtils.b64d(x3dhInfo.str("ik_dh")) to
            CryptoUtils.b64d(x3dhInfo.str("ik_sign"))
        return DecryptFirstResult(plaintext, ratchet, identityPair)
    }

    /** Descifra un mensaje usando la sesión existente (muta el ratchet). */
    fun decryptExisting(envelope: JsonObject, ratchet: DoubleRatchet): String {
        val header = envelope.getValue("header") as JsonObject
        val ad = adBytes(
            sender = envelope.str("sender"),
            recipient = envelope.str("recipient"),
            header = header,
            x3dh = envelope.objOrNull("x3dh"),
            ttl = envelope.intOrNull("ttl"),
        )
        val raw = ratchet.decrypt(
            header = RatchetHeader.fromJson(header),
            nonce = CryptoUtils.b64d(envelope.str("nonce")),
            ciphertext = CryptoUtils.b64d(envelope.str("ciphertext")),
            ad = ad,
        )
        return raw.toString(Charsets.UTF_8)
    }

    fun validateEnvelope(envelope: JsonObject) {
        val required = setOf("type", "sender", "recipient", "header", "nonce", "ciphertext")
        val missing = required - envelope.keys
        if (missing.isNotEmpty()) {
            throw SessionError("sobre incompleto: faltan ${missing.sorted()}")
        }
        val type = envelope.str("type")
        if (type !in setOf("prekey", "normal")) {
            throw SessionError("tipo de sobre inválido")
        }
        if (envelope.intOrNull("v") != ENVELOPE_VERSION) {
            throw SessionError("versión de sobre no soportada")
        }
        if (type == "prekey" && envelope.objOrNull("x3dh") == null) {
            throw SessionError("mensaje prekey sin bloque X3DH")
        }
        val ttl = envelope.intOrNull("ttl")
        if (envelope.containsKey("ttl") && envelope["ttl"] !is JsonNull && ttl == null) {
            throw SessionError("TTL de autodestrucción inválido")
        }
        if (ttl != null && ttl <= 0) {
            throw SessionError("TTL de autodestrucción inválido")
        }
    }
}
