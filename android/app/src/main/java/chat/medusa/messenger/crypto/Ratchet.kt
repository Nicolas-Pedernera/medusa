package chat.medusa.messenger.crypto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put

open class RatchetError(message: String) : Exception(message)

class TooManySkipped(message: String) : RatchetError(message)

/** Encabezado público que viaja en cada sobre. */
data class RatchetHeader(val dh: String, val pn: Int, val n: Int) {
    fun toJson(): JsonObject = buildJsonObject {
        put("dh", dh)
        put("pn", pn)
        put("n", n)
    }

    companion object {
        fun fromJson(data: JsonObject): RatchetHeader = RatchetHeader(
            dh = data.getValue("dh").jsonPrimitive.content,
            pn = data.getValue("pn").jsonPrimitive.content.toInt(),
            n = data.getValue("n").jsonPrimitive.content.toInt(),
        )
    }
}

data class EncryptedPart(val header: RatchetHeader, val nonce: ByteArray, val ciphertext: ByteArray)

/** Estado serializable del ratchet (mismo esquema que la bóveda de escritorio). */
@Serializable
data class RatchetState(
    @SerialName("root_key") val rootKey: String,
    @SerialName("dh_self_priv") val dhSelfPriv: String,
    @SerialName("dh_self_pub") val dhSelfPub: String,
    @SerialName("dh_remote_pub") val dhRemotePub: String? = null,
    @SerialName("ck_send") val ckSend: String? = null,
    @SerialName("ck_recv") val ckRecv: String? = null,
    @SerialName("n_send") val nSend: Int = 0,
    @SerialName("n_recv") val nRecv: Int = 0,
    @SerialName("pn") val pn: Int = 0,
    @SerialName("skipped") val skipped: Map<String, String> = emptyMap(),
)

/**
 * Double Ratchet (Signal): ratchet Diffie-Hellman (X25519) + ratchet simétrico
 * (HMAC-SHA256) para derivar una clave distinta por mensaje, con forward secrecy
 * y tolerancia a mensajes fuera de orden o perdidos.
 */
class DoubleRatchet(
    var rootKey: ByteArray,
    var dhSelfPriv: ByteArray,
    var dhSelfPub: ByteArray,
    var dhRemotePub: ByteArray?,
    var ckSend: ByteArray?,
    var ckRecv: ByteArray?,
    var nSend: Int = 0,
    var nRecv: Int = 0,
    var pn: Int = 0,
    val skipped: MutableMap<String, ByteArray> = LinkedHashMap(),
) {
    companion object {
        const val MAX_SKIP = 1000
        const val MAX_SKIPPED_TOTAL = 2000

        private fun kdfRk(rootKey: ByteArray, dhOutput: ByteArray): Pair<ByteArray, ByteArray> {
            val out = CryptoUtils.hkdf(dhOutput, salt = rootKey, info = CryptoUtils.INFO_RATCHET, length = 64)
            return out.copyOfRange(0, 32) to out.copyOfRange(32, 64)
        }

        private fun kdfCk(chainKey: ByteArray): Pair<ByteArray, ByteArray> =
            CryptoUtils.hmacSha256(chainKey, byteArrayOf(1)) to
                CryptoUtils.hmacSha256(chainKey, byteArrayOf(2))

        /** Inicia el ratchet (Alice) apoyándose en la SPK de Bob. */
        fun initiator(sharedSecret: ByteArray, remoteRatchetPub: ByteArray): DoubleRatchet {
            val dhSelf = generateX25519()
            val (root, ckSend) = kdfRk(sharedSecret, x25519Agreement(dhSelf.priv, remoteRatchetPub))
            return DoubleRatchet(
                rootKey = root,
                dhSelfPriv = dhSelf.priv,
                dhSelfPub = dhSelf.pub,
                dhRemotePub = remoteRatchetPub,
                ckSend = ckSend,
                ckRecv = null,
            )
        }

        /** Lado de Bob: su ratchet inicial es la propia preclave firmada. */
        fun responder(sharedSecret: ByteArray, ownRatchetPriv: ByteArray, ownRatchetPub: ByteArray): DoubleRatchet =
            DoubleRatchet(
                rootKey = sharedSecret,
                dhSelfPriv = ownRatchetPriv,
                dhSelfPub = ownRatchetPub,
                dhRemotePub = null,
                ckSend = null,
                ckRecv = null,
            )

        fun fromState(state: RatchetState): DoubleRatchet = DoubleRatchet(
            rootKey = CryptoUtils.b64d(state.rootKey),
            dhSelfPriv = CryptoUtils.b64d(state.dhSelfPriv),
            dhSelfPub = CryptoUtils.b64d(state.dhSelfPub),
            dhRemotePub = state.dhRemotePub?.let { CryptoUtils.b64d(it) },
            ckSend = state.ckSend?.let { CryptoUtils.b64d(it) },
            ckRecv = state.ckRecv?.let { CryptoUtils.b64d(it) },
            nSend = state.nSend,
            nRecv = state.nRecv,
            pn = state.pn,
            skipped = LinkedHashMap(state.skipped.mapValues { (_, value) -> CryptoUtils.b64d(value) }),
        )
    }

    fun encrypt(plaintext: ByteArray, ad: (RatchetHeader) -> ByteArray): EncryptedPart {
        val sendChain = ckSend ?: throw RatchetError("no hay cadena de envío disponible")
        val (messageKey, nextChain) = kdfCk(sendChain)
        ckSend = nextChain
        val header = RatchetHeader(dh = CryptoUtils.b64e(dhSelfPub), pn = pn, n = nSend)
        val adBytes = ad(header)
        val nonce = CryptoUtils.randomBytes(12)
        val ciphertext = CryptoUtils.aesGcmEncrypt(messageKey, nonce, plaintext, adBytes)
        nSend += 1
        return EncryptedPart(header, nonce, ciphertext)
    }

    fun decrypt(header: RatchetHeader, nonce: ByteArray, ciphertext: ByteArray, ad: ByteArray): ByteArray {
        val snapshot = toState()
        return try {
            val messageKey = takeMessageKey(header)
            CryptoUtils.aesGcmDecrypt(messageKey, nonce, ciphertext, ad)
        } catch (exc: Exception) {
            restore(snapshot)
            throw exc
        }
    }

    private fun takeMessageKey(header: RatchetHeader): ByteArray {
        val skippedKey = "${header.dh}:${header.n}"
        skipped.remove(skippedKey)?.let { return it }

        val remotePub = CryptoUtils.b64d(header.dh)
        if (dhRemotePub == null || !dhRemotePub!!.contentEquals(remotePub)) {
            skipMessageKeys(header.pn)
            dhRatchet(remotePub)
        }

        skipMessageKeys(header.n)
        val recvChain = ckRecv ?: throw RatchetError("no hay cadena de recepción disponible")
        val (messageKey, nextChain) = kdfCk(recvChain)
        ckRecv = nextChain
        nRecv += 1
        return messageKey
    }

    private fun skipMessageKeys(until: Int) {
        val recvChain = ckRecv ?: run {
            if (until == 0) return
            throw RatchetError("cadena de recepción inexistente")
        }
        if (until - nRecv > MAX_SKIP) {
            throw TooManySkipped("demasiados mensajes salteados (${until - nRecv})")
        }
        var chain = recvChain
        while (nRecv < until) {
            val (messageKey, nextChain) = kdfCk(chain)
            chain = nextChain
            val key = "${dhRemotePub?.let { CryptoUtils.b64e(it) } ?: ""}:$nRecv"
            skipped[key] = messageKey
            nRecv += 1
        }
        ckRecv = chain
        while (skipped.size > MAX_SKIPPED_TOTAL) {
            skipped.remove(skipped.keys.first())
        }
    }

    private fun dhRatchet(remotePub: ByteArray) {
        pn = nSend
        nSend = 0
        nRecv = 0
        dhRemotePub = remotePub

        val first = kdfRk(rootKey, x25519Agreement(dhSelfPriv, remotePub))
        rootKey = first.first
        ckRecv = first.second

        val newDh = generateX25519()
        dhSelfPriv = newDh.priv
        dhSelfPub = newDh.pub

        val second = kdfRk(rootKey, x25519Agreement(dhSelfPriv, remotePub))
        rootKey = second.first
        ckSend = second.second
    }

    // --- serialización ------------------------------------------------------

    fun toState(): RatchetState = RatchetState(
        rootKey = CryptoUtils.b64e(rootKey),
        dhSelfPriv = CryptoUtils.b64e(dhSelfPriv),
        dhSelfPub = CryptoUtils.b64e(dhSelfPub),
        dhRemotePub = dhRemotePub?.let { CryptoUtils.b64e(it) },
        ckSend = ckSend?.let { CryptoUtils.b64e(it) },
        ckRecv = ckRecv?.let { CryptoUtils.b64e(it) },
        nSend = nSend,
        nRecv = nRecv,
        pn = pn,
        skipped = skipped.mapValues { (_, value) -> CryptoUtils.b64e(value) },
    )

    fun restore(state: RatchetState) {
        rootKey = CryptoUtils.b64d(state.rootKey)
        dhSelfPriv = CryptoUtils.b64d(state.dhSelfPriv)
        dhSelfPub = CryptoUtils.b64d(state.dhSelfPub)
        dhRemotePub = state.dhRemotePub?.let { CryptoUtils.b64d(it) }
        ckSend = state.ckSend?.let { CryptoUtils.b64d(it) }
        ckRecv = state.ckRecv?.let { CryptoUtils.b64d(it) }
        nSend = state.nSend
        nRecv = state.nRecv
        pn = state.pn
        skipped.clear()
        state.skipped.forEach { (key, value) -> skipped[key] = CryptoUtils.b64d(value) }
    }

}
