package chat.medusa.messenger.crypto

import java.security.SecureRandom
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.bouncycastle.crypto.params.Ed25519PrivateKeyParameters
import org.bouncycastle.crypto.params.Ed25519PublicKeyParameters
import org.bouncycastle.crypto.signers.Ed25519Signer
import org.bouncycastle.math.ec.rfc7748.X25519
import org.bouncycastle.math.ec.rfc8032.Ed25519

/** Par de claves X25519 en crudo (32 bytes cada clave). */
data class X25519KeyPair(val priv: ByteArray, val pub: ByteArray)

fun generateX25519(): X25519KeyPair {
    val priv = ByteArray(32)
    X25519.generatePrivateKey(SecureRandom(), priv)
    val pub = ByteArray(32)
    X25519.generatePublicKey(priv, 0, pub, 0)
    return X25519KeyPair(priv, pub)
}

fun x25519PublicFromPrivate(priv: ByteArray): ByteArray {
    val pub = ByteArray(32)
    X25519.generatePublicKey(priv, 0, pub, 0)
    return pub
}

fun x25519Agreement(priv: ByteArray, pub: ByteArray): ByteArray {
    val out = ByteArray(32)
    X25519.calculateAgreement(priv, 0, pub, 0, out, 0)
    return out
}

fun ed25519Sign(signPriv: ByteArray, message: ByteArray): ByteArray {
    val signer = Ed25519Signer()
    signer.init(true, Ed25519PrivateKeyParameters(signPriv, 0))
    signer.update(message, 0, message.size)
    return signer.generateSignature()
}

fun ed25519Verify(signPub: ByteArray, message: ByteArray, signature: ByteArray): Boolean {
    val verifier = Ed25519Signer()
    verifier.init(false, Ed25519PublicKeyParameters(signPub, 0))
    verifier.update(message, 0, message.size)
    return verifier.verifySignature(signature)
}

class InvalidPreKeySignature(message: String) : Exception(message)

/** Claves de identidad: X25519 para DH y Ed25519 para firmar preclaves. */
class IdentityKeys(
    val dhPriv: ByteArray,
    val dhPub: ByteArray,
    val signPriv: ByteArray,
    val signPub: ByteArray,
) {
    companion object {
        fun generate(): IdentityKeys {
            val dh = generateX25519()
            val signPriv = ByteArray(32)
            Ed25519.generatePrivateKey(SecureRandom(), signPriv)
            val signPub = ByteArray(32)
            Ed25519.generatePublicKey(signPriv, 0, signPub, 0)
            return IdentityKeys(dh.priv, dh.pub, signPriv, signPub)
        }

        fun fromJson(data: JsonObject): IdentityKeys = IdentityKeys(
            dhPriv = CryptoUtils.b64d(data.getValue("dh_priv").jsonPrimitive.content),
            dhPub = CryptoUtils.b64d(data.getValue("dh_pub").jsonPrimitive.content),
            signPriv = CryptoUtils.b64d(data.getValue("sign_priv").jsonPrimitive.content),
            signPub = CryptoUtils.b64d(data.getValue("sign_pub").jsonPrimitive.content),
        )
    }

    fun toJson(): JsonObject = kotlinx.serialization.json.buildJsonObject {
        put("dh_priv", kotlinx.serialization.json.JsonPrimitive(CryptoUtils.b64e(dhPriv)))
        put("dh_pub", kotlinx.serialization.json.JsonPrimitive(CryptoUtils.b64e(dhPub)))
        put("sign_priv", kotlinx.serialization.json.JsonPrimitive(CryptoUtils.b64e(signPriv)))
        put("sign_pub", kotlinx.serialization.json.JsonPrimitive(CryptoUtils.b64e(signPub)))
    }

    override fun equals(other: Any?): Boolean =
        other is IdentityKeys && dhPriv.contentEquals(other.dhPriv) &&
            dhPub.contentEquals(other.dhPub) && signPriv.contentEquals(other.signPriv) &&
            signPub.contentEquals(other.signPub)

    override fun hashCode(): Int = listOf(dhPriv, dhPub, signPriv, signPub)
        .fold(1) { acc, bytes -> 31 * acc + bytes.contentHashCode() }
}

/** Datos que se firman para autenticar una preclave firmada. */
fun spkSigningData(spkId: Int, spkPub: ByteArray): ByteArray =
    // Contexto de firma heredado: no cambiar.
    "SecureMsg-SPK-v2|".toByteArray(Charsets.US_ASCII) +
        spkId.toString().toByteArray(Charsets.US_ASCII) + '|'.code.toByte() +
        spkPub

class SignedPreKey(
    val id: Int,
    val priv: ByteArray,
    val pub: ByteArray,
    val sig: ByteArray,
) {
    companion object {
        fun generate(identity: IdentityKeys, spkId: Int): SignedPreKey {
            val pair = generateX25519()
            val sig = ed25519Sign(identity.signPriv, spkSigningData(spkId, pair.pub))
            return SignedPreKey(spkId, pair.priv, pair.pub, sig)
        }

        fun fromJson(data: JsonObject): SignedPreKey = SignedPreKey(
            id = data.getValue("id").jsonPrimitive.content.toInt(),
            priv = CryptoUtils.b64d(data.getValue("priv").jsonPrimitive.content),
            pub = CryptoUtils.b64d(data.getValue("pub").jsonPrimitive.content),
            sig = CryptoUtils.b64d(data.getValue("sig").jsonPrimitive.content),
        )
    }

    fun verify(identitySignPub: ByteArray) {
        if (!ed25519Verify(identitySignPub, spkSigningData(id, pub), sig)) {
            throw InvalidPreKeySignature("firma de preclave inválida")
        }
    }

    fun toJson(): JsonObject = kotlinx.serialization.json.buildJsonObject {
        put("id", kotlinx.serialization.json.JsonPrimitive(id))
        put("priv", kotlinx.serialization.json.JsonPrimitive(CryptoUtils.b64e(priv)))
        put("pub", kotlinx.serialization.json.JsonPrimitive(CryptoUtils.b64e(pub)))
        put("sig", kotlinx.serialization.json.JsonPrimitive(CryptoUtils.b64e(sig)))
    }

}

class OneTimePreKey(val id: Int, val priv: ByteArray, val pub: ByteArray) {
    companion object {
        fun generate(otpkId: Int): OneTimePreKey {
            val pair = generateX25519()
            return OneTimePreKey(otpkId, pair.priv, pair.pub)
        }

        fun fromJson(data: JsonObject): OneTimePreKey = OneTimePreKey(
            id = data.getValue("id").jsonPrimitive.content.toInt(),
            priv = CryptoUtils.b64d(data.getValue("priv").jsonPrimitive.content),
            pub = CryptoUtils.b64d(data.getValue("pub").jsonPrimitive.content),
        )
    }

    fun toJson(): JsonObject = kotlinx.serialization.json.buildJsonObject {
        put("id", kotlinx.serialization.json.JsonPrimitive(id))
        put("priv", kotlinx.serialization.json.JsonPrimitive(CryptoUtils.b64e(priv)))
        put("pub", kotlinx.serialization.json.JsonPrimitive(CryptoUtils.b64e(pub)))
    }

    fun publicJson(): JsonObject = kotlinx.serialization.json.buildJsonObject {
        put("id", kotlinx.serialization.json.JsonPrimitive(id))
        put("pub", kotlinx.serialization.json.JsonPrimitive(CryptoUtils.b64e(pub)))
    }

}

/** Bundle público que un cliente descarga para iniciar una conversación. */
class PreKeyBundle(
    val userId: String,
    val identityDhPub: ByteArray,
    val identitySignPub: ByteArray,
    val spkId: Int,
    val spkPub: ByteArray,
    val spkSig: ByteArray,
    val otpkId: Int? = null,
    val otpkPub: ByteArray? = null,
) {
    fun verify() {
        if (!ed25519Verify(identitySignPub, spkSigningData(spkId, spkPub), spkSig)) {
            throw InvalidPreKeySignature("firma de preclave inválida")
        }
    }

    companion object {
        fun fromJson(data: JsonObject): PreKeyBundle {
            val otpk = data["otpk"] as? JsonObject
            val userId = (data["user_id"] ?: data.getValue("username")).jsonPrimitive.content
            return PreKeyBundle(
                userId = userId,
                identityDhPub = CryptoUtils.b64d(data.getValue("identity_dh").jsonPrimitive.content),
                identitySignPub = CryptoUtils.b64d(data.getValue("identity_sign").jsonPrimitive.content),
                spkId = data.getValue("spk_id").jsonPrimitive.content.toInt(),
                spkPub = CryptoUtils.b64d(data.getValue("spk_pub").jsonPrimitive.content),
                spkSig = CryptoUtils.b64d(data.getValue("spk_sig").jsonPrimitive.content),
                otpkId = otpk?.get("id")?.jsonPrimitive?.content?.toInt(),
                otpkPub = otpk?.get("pub")?.let { CryptoUtils.b64d(it.jsonPrimitive.content) },
            )
        }
    }
}
