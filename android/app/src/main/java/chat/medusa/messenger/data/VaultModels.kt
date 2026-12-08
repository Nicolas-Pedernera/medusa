package chat.medusa.messenger.data

import chat.medusa.messenger.crypto.RatchetState
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
data class PeerRecord(
    val identityDh: String,
    val identitySign: String,
    val fingerprint: String,
    val firstSeen: Double,
)

/**
 * Mensaje guardado en la bóveda local. `id` es el ID numérico del servidor en
 * texto, o `local-<nanos>` si el servidor no asignó uno.
 */
@Serializable
data class StoredMessage(
    val id: String,
    val from: String,
    val text: String = "",
    val ts: Double,
    val mine: Boolean = false,
    val expiresAt: Double? = null,
    val kind: String? = null,
    val mediaPath: String? = null,
    val mediaName: String? = null,
    val mediaMime: String? = null,
    val delivered: Boolean = false,
    val read: Boolean = false,
    val readAcked: Boolean = false,
)

/** Solicitud de contacto pendiente (enviada o recibida) hasta que se acepte. */
@Serializable
data class ContactRequest(
    val peer: String,
    val nickname: String = "",
    val ts: Double = 0.0,
    /** "in" = la recibimos, "out" = la enviamos. */
    val direction: String,
    /** "pending", "accepted" o "rejected". */
    val status: String = "pending",
)

@Serializable
data class Settings(
    val showOnline: Boolean = true,
    val autoDestruct: Boolean = false,
    val autoDestructSeconds: Int = 60,
    val deliveryReceipts: Boolean = true,
    val readReceipts: Boolean = true,
)

/**
 * Todo lo sensible del cliente. Se guarda cifrado dentro de la bóveda; nunca
 * sale del dispositivo en claro.
 */
@Serializable
data class VaultData(
    var version: Int = 1,
    var userId: String = "",
    var serverUrl: String = "",
    var identity: JsonObject = JsonObject(emptyMap()),
    var signedPrekey: JsonObject = JsonObject(emptyMap()),
    var otpks: MutableList<JsonObject> = mutableListOf(),
    var nextOtpkId: Int = 1,
    var peers: MutableMap<String, PeerRecord> = mutableMapOf(),
    var sessions: MutableMap<String, RatchetState> = mutableMapOf(),
    var messages: MutableMap<String, MutableList<StoredMessage>> = mutableMapOf(),
    var contacts: MutableList<String> = mutableListOf(),
    var requests: MutableList<ContactRequest> = mutableListOf(),
    var seenIds: MutableList<Long> = mutableListOf(),
    var createdAt: Double = 0.0,
    var nickname: String = "",
    var aliases: MutableMap<String, String> = mutableMapOf(),
    var peerNames: MutableMap<String, String> = mutableMapOf(),
    var settings: Settings = Settings(),
)
