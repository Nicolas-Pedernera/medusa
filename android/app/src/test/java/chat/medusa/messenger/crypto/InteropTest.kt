package chat.medusa.messenger.crypto

import chat.medusa.messenger.data.PeerRecord
import chat.medusa.messenger.data.Settings
import chat.medusa.messenger.data.StoredMessage
import chat.medusa.messenger.data.VaultData
import chat.medusa.messenger.util.intOrNull
import chat.medusa.messenger.util.objOrNull
import chat.medusa.messenger.util.str
import java.io.File
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Interoperabilidad con el cliente de escritorio (Python). Los vectores se
 * generan con `android/tools/gen_crypto_vectors.py`.
 */
class InteropTest {
    private val json = Json { ignoreUnknownKeys = true }

    private val vectors: JsonObject by lazy {
        val text = checkNotNull(javaClass.classLoader?.getResource("crypto_vectors.json"))
            .readText()
        json.parseToJsonElement(text).jsonObject
    }

    private fun JsonObject.obj(key: String): JsonObject = getValue(key).jsonObject
    private fun JsonObject.arr(key: String): JsonArray = getValue(key).jsonArray

    private fun hex(data: ByteArray): String =
        data.joinToString("") { (it.toInt() and 0xFF).toString(16).padStart(2, '0') }

    @Test
    fun `los datos asociados coinciden byte a byte con Python`() {
        val envelopes = vectors.arr("envelopes").map { it.jsonObject }
        val expected = vectors.arr("ad_hex").map { it.jsonPrimitive.content }
        envelopes.forEachIndexed { index, envelope ->
            val ad = SessionCrypto.adBytes(
                sender = envelope.str("sender"),
                recipient = envelope.str("recipient"),
                header = envelope.getValue("header").jsonObject,
                x3dh = envelope.objOrNull("x3dh"),
                ttl = envelope.intOrNull("ttl"),
            )
            assertEquals("AD del sobre $index", expected[index], hex(ad))
        }
    }

    @Test
    fun `descifra sobres generados por Python y el ratchet queda igual`() {
        val bobIdentity = IdentityKeys.fromJson(vectors.obj("bob_identity"))
        val bobSpk = SignedPreKey.fromJson(vectors.obj("bob_signed_prekey"))
        val bobOtpk = OneTimePreKey.fromJson(vectors.obj("bob_otpk"))
        val envelopes = vectors.arr("envelopes").map { it.jsonObject }
        val plaintexts = vectors.arr("plaintexts").map { it.jsonPrimitive.content }

        val first = SessionCrypto.decryptFirst(envelopes[0], bobIdentity, bobSpk, bobOtpk)
        assertEquals(plaintexts[0], first.plaintext)

        val ratchet = first.ratchet
        assertEquals(plaintexts[1], SessionCrypto.decryptExisting(envelopes[1], ratchet))
        assertEquals(plaintexts[2], SessionCrypto.decryptExisting(envelopes[2], ratchet))

        // Tras un salto DH cada lado genera un par de claves nuevo al azar:
        // comparamos solo la parte determinista del estado.
        val expectedState = json.decodeFromString<RatchetState>(
            vectors.getValue("bob_ratchet_after").toString(),
        )
        val actualState = ratchet.toState()
        assertEquals(expectedState.dhRemotePub, actualState.dhRemotePub)
        assertEquals(expectedState.ckRecv, actualState.ckRecv)
        assertEquals(expectedState.nRecv, actualState.nRecv)
        assertEquals(expectedState.nSend, actualState.nSend)
        assertEquals(expectedState.pn, actualState.pn)
        assertEquals(expectedState.skipped, actualState.skipped)
    }

    @Test
    fun `produce un sobre que Python podra descifrar`() {
        val aliceRatchet = DoubleRatchet.fromState(
            json.decodeFromString<RatchetState>(
                vectors.getValue("alice_ratchet_after").toString(),
            ),
        )
        val envelope = SessionCrypto.encryptNext(
            sender = vectors.getValue("alice_id").jsonPrimitive.content,
            recipient = vectors.getValue("bob_id").jsonPrimitive.content,
            ratchet = aliceRatchet,
            plaintext = vectors.getValue("kotlin_message").jsonPrimitive.content
                .toByteArray(Charsets.UTF_8),
            ttl = vectors.getValue("kotlin_ttl").jsonPrimitive.content.toInt(),
        )
        val out = File("build/crosscheck/kotlin_envelope.json")
        out.parentFile?.mkdirs()
        out.writeText(envelope.toString())
        assertTrue(out.isFile)
    }

    @Test
    fun `la boveda serializa y vuelve igual`() {
        val data = VaultData(
            userId = "1234567890",
            serverUrl = "https://servidor",
            identity = buildJsonObject { put("dh_priv", "abc") },
            signedPrekey = buildJsonObject { put("id", 1) },
            otpks = mutableListOf(buildJsonObject { put("id", 1) }),
            peers = mutableMapOf("peer" to PeerRecord("a", "b", "c", 1.0)),
            sessions = mutableMapOf(
                "peer" to RatchetState(
                    rootKey = "r",
                    dhSelfPriv = "p",
                    dhSelfPub = "P",
                    ckSend = "s",
                    skipped = mapOf("k" to "v"),
                ),
            ),
            messages = mutableMapOf(
                "peer" to mutableListOf(
                    StoredMessage(id = "1", from = "peer", text = "hola", ts = 1.0),
                ),
            ),
            contacts = mutableListOf("peer"),
            seenIds = mutableListOf(1L),
            aliases = mutableMapOf("peer" to "Alias"),
            peerNames = mutableMapOf("peer" to "Nick"),
            settings = Settings(autoDestruct = true, autoDestructSeconds = 30),
        )
        val encoded = json.encodeToString(data)
        val decoded = json.decodeFromString<VaultData>(encoded)
        assertEquals(data, decoded)
    }

    @Test
    fun `el JSON canonico escapa igual que Python`() {
        val element = json.parseToJsonElement(
            """{"b":"ñ\u0001\"","a":[1,true,null]}""",
        )
        assertEquals(
            "{\"a\":[1,true,null],\"b\":\"ñ\\u0001\\\"\"}",
            CryptoUtils.canonicalJson(element),
        )
    }
}
