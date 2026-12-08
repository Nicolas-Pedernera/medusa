package chat.medusa.messenger.call

import chat.medusa.messenger.util.intOrNull
import chat.medusa.messenger.util.stringOrNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put

enum class CallStatus { IDLE, OUTGOING, INCOMING, CONNECTING, ACTIVE, ENDED }

data class CallUiState(
    val status: CallStatus = CallStatus.IDLE,
    val peer: String = "",
    val video: Boolean = false,
    val callId: String = "",
    val muted: Boolean = false,
    val cameraEnabled: Boolean = true,
    val error: String? = null,
)

/**
 * Señalización de llamadas. Viaja cifrada dentro de un sobre normal del chat,
 * así el servidor nunca ve que hay una llamada ni su SDP/ICE.
 */
data class CallSignal(
    val type: String,
    val callId: String,
    val video: Boolean = false,
    val sdp: String? = null,
    val candidate: String? = null,
    val sdpMid: String? = null,
    val sdpMLineIndex: Int? = null,
) {
    fun toJson(): JsonObject = buildJsonObject {
        put("type", type)
        put("call_id", callId)
        put("video", video)
        sdp?.let { put("sdp", it) }
        candidate?.let { put("candidate", it) }
        sdpMid?.let { put("sdp_mid", it) }
        sdpMLineIndex?.let { put("sdp_mline_index", it) }
    }

    companion object {
        fun fromJson(data: JsonObject): CallSignal? {
            val type = data.stringOrNull("type") ?: return null
            return CallSignal(
                type = type,
                callId = data.stringOrNull("call_id") ?: "",
                video = data["video"]?.jsonPrimitive?.booleanOrNull == true,
                sdp = data.stringOrNull("sdp"),
                candidate = data.stringOrNull("candidate"),
                sdpMid = data.stringOrNull("sdp_mid"),
                sdpMLineIndex = data.intOrNull("sdp_mline_index"),
            )
        }
    }
}
