package chat.medusa.messenger.core

import chat.medusa.messenger.data.ContactRequest
import chat.medusa.messenger.data.Settings
import chat.medusa.messenger.data.StoredMessage
import chat.medusa.messenger.net.ConnectionState

enum class SessionPhase { LOCKED, UNLOCKED }

data class ChatSummary(
    val peerId: String,
    val displayName: String,
    val lastText: String,
    val lastTs: Double,
    val unread: Int,
    val online: Boolean,
    val hasSession: Boolean,
)

data class UiState(
    val phase: SessionPhase = SessionPhase.LOCKED,
    val userId: String = "",
    val nickname: String = "",
    val fingerprint: String = "",
    val connection: ConnectionState = ConnectionState.OFFLINE,
    val connectionDetail: String = "",
    val offlineMode: Boolean = false,
    val contacts: List<String> = emptyList(),
    val requests: List<ContactRequest> = emptyList(),
    val chats: List<ChatSummary> = emptyList(),
    val openPeer: String? = null,
    val openMessages: List<StoredMessage> = emptyList(),
    val peerOnline: Map<String, Boolean> = emptyMap(),
    val displayNames: Map<String, String> = emptyMap(),
    val peerFingerprints: Map<String, String> = emptyMap(),
    val aliases: Map<String, String> = emptyMap(),
    val settings: Settings = Settings(),
    val theme: String = "dark",
    val busy: Boolean = false,
    val error: String? = null,
    val notice: String? = null,
)
