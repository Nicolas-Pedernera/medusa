package chat.medusa.messenger.core

import android.content.Context
import chat.medusa.messenger.call.CallManager
import chat.medusa.messenger.crypto.CryptoUtils
import chat.medusa.messenger.crypto.DoubleRatchet
import chat.medusa.messenger.crypto.IdentityChangedError
import chat.medusa.messenger.crypto.IdentityKeys
import chat.medusa.messenger.crypto.InvalidPreKeySignature
import chat.medusa.messenger.crypto.OneTimePreKey
import chat.medusa.messenger.crypto.PreKeyBundle
import chat.medusa.messenger.crypto.SessionCrypto
import chat.medusa.messenger.crypto.SessionError
import chat.medusa.messenger.crypto.SignedPreKey
import chat.medusa.messenger.data.ContactRequest
import chat.medusa.messenger.data.PeerRecord
import chat.medusa.messenger.data.Prefs
import chat.medusa.messenger.data.StoredMessage
import chat.medusa.messenger.data.Vault
import chat.medusa.messenger.data.VaultData
import chat.medusa.messenger.data.VaultException
import chat.medusa.messenger.net.ApiClient
import chat.medusa.messenger.net.ApiError
import chat.medusa.messenger.net.ConnectionState
import chat.medusa.messenger.net.RealtimeClient
import chat.medusa.messenger.util.intOrNull
import chat.medusa.messenger.util.objOrNull
import chat.medusa.messenger.util.str
import chat.medusa.messenger.util.stringOrNull
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.double
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put

class MedusaError(message: String) : Exception(message)

/**
 * Dueño del estado de la sesión: bóveda, claves, sesiones de doble ratchet,
 * historial y conexión en tiempo real. Toda mutación pasa por [mutex].
 */
class MedusaRepository(context: Context) {
    companion object {
        const val OTPK_BATCH = 50
        const val OTPK_LOW_WATERMARK = 10
        const val MESSAGES_PER_PEER = 2000
        const val SEEN_IDS_LIMIT = 2000

        fun normalizeUserId(value: String): String {
            val digits = value.replace(Regex("[\\s\\-.]"), "")
            if (!Regex("^\\d{9,10}$").matches(digits)) {
                throw MedusaError("El ID debe tener 10 dígitos.")
            }
            return digits
        }

        fun formatUserId(value: String): String {
            val digits = value.filter { it.isDigit() }
            return if (digits.length == 9 || digits.length == 10) {
                "${digits.substring(0, 3)} ${digits.substring(3, 6)} ${digits.substring(6)}"
            } else {
                value
            }
        }

        private fun now(): Double = System.currentTimeMillis() / 1000.0
    }

    private val appContext = context.applicationContext
    val prefs = Prefs(appContext)
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val mutex = Mutex()

    private val _state = MutableStateFlow(UiState(theme = prefs.theme))
    val state: StateFlow<UiState> = _state.asStateFlow()

    private var vault: Vault? = null
    private var api: ApiClient? = null
    private var realtime: RealtimeClient? = null
    private var token: String = ""
    private var userId: String = ""
    private var offlineMode = false
    private var identity: IdentityKeys? = null
    private var signedPreKey: SignedPreKey? = null
    private val otpks = LinkedHashMap<Int, OneTimePreKey>()
    private val sessions = LinkedHashMap<String, DoubleRatchet>()
    private val peerOnline = mutableMapOf<String, Boolean>()

    /** Llamadas WebRTC; la señalización viaja por el mismo canal cifrado. */
    val callManager = CallManager(appContext) { peer, signal ->
        scope.launch {
            mutex.withLock {
                try {
                    sendCallSignalLocked(peer, signal)
                } catch (exc: Exception) {
                    currentError = friendly(exc)
                    refresh()
                }
            }
        }
    }

    @Volatile private var openPeer: String? = null
    @Volatile private var connection = ConnectionState.OFFLINE
    @Volatile private var connectionDetail = ""
    @Volatile private var currentError: String? = null
    @Volatile private var currentNotice: String? = null
    @Volatile private var busy = false

    private var purgeJob: Job? = null
    private val events = Channel<JsonObject>(Channel.UNLIMITED)

    init {
        scope.launch {
            for (event in events) {
                try {
                    handleEvent(event)
                } catch (exc: Exception) {
                    currentError = friendly(exc)
                    refresh()
                }
            }
        }
    }

    // --- acciones de la UI ---------------------------------------------------

    fun dismissError() {
        currentError = null
        refresh()
    }

    fun dismissNotice() {
        currentNotice = null
        refresh()
    }

    fun register(serverUrl: String, password: String) = task { doRegister(serverUrl, password) }

    fun login(serverUrl: String, userIdInput: String, password: String) =
        task { doLogin(serverUrl, userIdInput, password) }

    fun logout() = task {
        mutex.withLock {
            realtime?.close()
            realtime = null
            api?.close()
            api = null
            runCatching { vault?.save() }
            vault = null
            token = ""
            userId = ""
            identity = null
            signedPreKey = null
            otpks.clear()
            sessions.clear()
            peerOnline.clear()
            openPeer = null
            offlineMode = false
            connection = ConnectionState.OFFLINE
            connectionDetail = ""
            purgeJob?.cancel()
            purgeJob = null
            currentError = null
            currentNotice = null
            _state.value = UiState(theme = prefs.theme)
        }
    }

    fun openChat(peer: String) = task {
        mutex.withLock {
            openPeer = peer
            markReadLocked(peer)
            refresh()
        }
    }

    fun closeChat() {
        openPeer = null
        refresh()
    }

    /** Marca como leídos los mensajes del chat abierto (avisa al contacto). */
    fun markChatRead() = scope.launch {
        mutex.withLock {
            val peer = openPeer ?: return@withLock
            markReadLocked(peer)
            refresh()
        }
    }

    /** Abre la conversación; si no es contacto, primero envía la solicitud. */
    fun startChat(input: String) = task {
        mutex.withLock {
            val peer = normalizeUserId(input)
            val v = vault ?: throw MedusaError("bóveda bloqueada")
            if (peer == userId) throw MedusaError("no podés agregarte a vos mismo")
            if (peer !in v.data.contacts && !hasPendingOutgoing(v.data, peer)) {
                if (offlineMode) throw MedusaError("sin conexión: no se puede verificar el ID")
                if (!api!!.userExists(token, peer)) {
                    throw MedusaError("ese ID no existe en la plataforma")
                }
                sendPayloadLocked(peer, requestPayloadLocked())
                upsertRequestLocked(peer, "", "out", "pending")
            }
            openPeer = peer
            markReadLocked(peer)
            persistLocked()
            refresh()
        }
    }

    fun sendText(text: String) = task {
        mutex.withLock {
            val peer = openPeer ?: throw MedusaError("no hay chat abierto")
            sendMessageLocked(peer, text)
            refresh()
        }
    }

    /** Inicia una llamada de voz o video con un contacto que ya tiene sesión. */
    fun startCall(peer: String, video: Boolean) {
        if (_state.value.phase != SessionPhase.UNLOCKED) return
        if (!sessions.containsKey(peer)) {
            currentError = "Primero enviá un mensaje a este contacto para establecer la sesión cifrada."
            refresh()
            return
        }
        callManager.startCall(peer, video)
    }

    private fun sendCallSignalLocked(peer: String, signal: JsonObject) {
        if (offlineMode) return
        val ratchet = sessions[peer] ?: return
        val payload = buildJsonObject { put("call", signal) }
            .toString()
            .toByteArray(Charsets.UTF_8)
        val envelope = SessionCrypto.encryptNext(userId, peer, ratchet, payload, null)
        try {
            api?.send(token, peer, envelope)
        } finally {
            persistLocked()
        }
    }

    /** Envía una solicitud de contacto; el chat se habilita cuando la acepten. */
    fun requestContact(input: String) = task {
        mutex.withLock {
            val peer = normalizeUserId(input)
            val v = vault ?: throw MedusaError("bóveda bloqueada")
            if (peer == userId) throw MedusaError("no podés agregarte a vos mismo")
            if (peer !in v.data.contacts && !hasPendingOutgoing(v.data, peer)) {
                if (offlineMode) throw MedusaError("sin conexión: no se puede verificar el ID")
                if (!api!!.userExists(token, peer)) {
                    throw MedusaError("ese ID no existe en la plataforma")
                }
                sendPayloadLocked(peer, requestPayloadLocked())
                upsertRequestLocked(peer, "", "out", "pending")
            }
            persistLocked()
            refresh()
        }
    }

    fun acceptRequest(peer: String) = task {
        mutex.withLock {
            val v = vault ?: return@withLock
            if (sessions[peer] != null && !offlineMode) {
                runCatching {
                    sendPayloadLocked(peer, buildJsonObject { put("contact_accept", buildJsonObject { }) })
                }
            }
            if (peer !in v.data.contacts) v.data.contacts.add(peer)
            setRequestStatusLocked(peer, "accepted")
            persistLocked()
            refresh()
        }
    }

    fun rejectRequest(peer: String) = task {
        mutex.withLock {
            if (sessions[peer] != null && !offlineMode) {
                runCatching {
                    sendPayloadLocked(peer, buildJsonObject { put("contact_reject", buildJsonObject { }) })
                }
            }
            setRequestStatusLocked(peer, "rejected")
            persistLocked()
            refresh()
        }
    }

    private fun hasPendingOutgoing(v: VaultData, peer: String): Boolean =
        v.requests.any { it.peer == peer && it.direction == "out" && it.status == "pending" }

    private fun requestPayloadLocked(): JsonObject = buildJsonObject {
        put("contact_request", buildJsonObject { put("nick", vault?.data?.nickname ?: "") })
    }

    private fun upsertRequestLocked(peer: String, nickname: String, direction: String, status: String) {
        val v = vault ?: return
        val entry = ContactRequest(peer, nickname.take(32), now(), direction, status)
        val index = v.data.requests.indexOfFirst { it.peer == peer && it.direction == direction }
        if (index >= 0) v.data.requests[index] = entry else v.data.requests.add(entry)
    }

    private fun setRequestStatusLocked(peer: String, status: String) {
        val v = vault ?: return
        for (index in v.data.requests.indices) {
            val item = v.data.requests[index]
            if (item.peer == peer) v.data.requests[index] = item.copy(status = status)
        }
    }

    fun removeContact(peer: String) = task {
        mutex.withLock {
            vault?.data?.contacts?.remove(peer)
            persistLocked()
            refresh()
        }
    }

    fun setAlias(peer: String, alias: String) = task {
        mutex.withLock {
            val v = vault ?: return@withLock
            val clean = alias.trim().take(32)
            if (clean.isEmpty()) v.data.aliases.remove(peer) else v.data.aliases[peer] = clean
            persistLocked()
            refresh()
        }
    }

    fun setNickname(nickname: String) = task {
        mutex.withLock {
            val v = vault ?: return@withLock
            v.data.nickname = nickname.trim().replace(Regex("\\s+"), " ").take(32)
            persistLocked()
            refresh()
        }
    }

    fun setShowOnline(visible: Boolean) = task {
        mutex.withLock {
            val v = vault ?: return@withLock
            v.data.settings = v.data.settings.copy(showOnline = visible)
            persistLocked()
            if (!offlineMode) runCatching { api?.setPresence(token, visible) }
            realtime?.close()
            realtime = null
            if (!offlineMode) startRealtimeLocked()
            refresh()
        }
    }

    fun setAutoDestruct(enabled: Boolean, seconds: Int) = task {
        if (seconds <= 0) throw MedusaError("el tiempo de autodestrucción debe ser positivo")
        mutex.withLock {
            val v = vault ?: return@withLock
            v.data.settings = v.data.settings.copy(
                autoDestruct = enabled,
                autoDestructSeconds = seconds,
            )
            persistLocked()
            refresh()
        }
    }

    fun setReceipts(delivery: Boolean, read: Boolean) = task {
        mutex.withLock {
            val v = vault ?: return@withLock
            v.data.settings = v.data.settings.copy(
                deliveryReceipts = delivery,
                readReceipts = read,
            )
            persistLocked()
            refresh()
        }
    }

    fun setTheme(theme: String) {
        prefs.theme = theme
        refresh()
    }

    // --- tareas ---------------------------------------------------------------

    private fun task(block: suspend () -> Unit) {
        scope.launch {
            busy = true
            refresh()
            try {
                block()
            } catch (exc: Exception) {
                currentError = friendly(exc)
            } finally {
                busy = false
                refresh()
            }
        }
    }

    private suspend fun doRegister(serverUrl: String, password: String) = mutex.withLock {
        if (password.length < 8) {
            throw MedusaError("la contraseña debe tener al menos 8 caracteres")
        }
        val client = ApiClient(serverUrl)
        try {
            val newIdentity = IdentityKeys.generate()
            val spk = SignedPreKey.generate(newIdentity, 1)
            val newOtpks = (1..OTPK_BATCH).map { OneTimePreKey.generate(it) }
            val bundle = buildJsonObject {
                put("identity_dh", CryptoUtils.b64e(newIdentity.dhPub))
                put("identity_sign", CryptoUtils.b64e(newIdentity.signPub))
                put("spk_id", spk.id)
                put("spk_pub", CryptoUtils.b64e(spk.pub))
                put("spk_sig", CryptoUtils.b64e(spk.sig))
                put("otpks", JsonArray(newOtpks.map { it.publicJson() }))
            }
            val response = client.register(password, bundle)
            val newUserId = response.str("user_id")
            val newToken = response.str("token")
            val data = VaultData(
                userId = newUserId,
                serverUrl = client.baseUrl,
                identity = newIdentity.toJson(),
                signedPrekey = spk.toJson(),
                otpks = newOtpks.map { it.toJson() }.toMutableList(),
                nextOtpkId = OTPK_BATCH + 1,
                createdAt = now(),
            )
            val newVault = Vault.create(appContext, newUserId, password, data)
            prefs.serverUrl = client.baseUrl
            prefs.rememberedId = newUserId
            currentNotice = "Tu ID es $newUserId. Guardalo junto a tu contraseña: " +
                "son la única forma de abrir tus claves en otro dispositivo."
            attachLocked(newVault, client, newToken, offline = false)
        } catch (exc: Exception) {
            client.close()
            throw exc
        }
    }

    private suspend fun doLogin(serverUrl: String, userIdInput: String, password: String) =
        mutex.withLock {
            val normalized = normalizeUserId(userIdInput)
            val client = ApiClient(serverUrl)
            try {
                val loaded = Vault.load(appContext, normalized, password)
                var newToken = ""
                var offline = false
                try {
                    newToken = client.login(normalized, password).str("token")
                } catch (exc: ApiError) {
                    if (exc.status != 0) throw exc
                    offline = true
                }
                prefs.serverUrl = client.baseUrl
                prefs.rememberedId = normalized
                attachLocked(loaded, client, newToken, offline)
            } catch (exc: Exception) {
                client.close()
                throw exc
            }
        }

    private fun attachLocked(v: Vault, client: ApiClient, loginToken: String, offline: Boolean) {
        vault = v
        api = client
        token = loginToken
        userId = v.data.userId
        offlineMode = offline
        identity = IdentityKeys.fromJson(v.data.identity)
        signedPreKey = SignedPreKey.fromJson(v.data.signedPrekey)
        otpks.clear()
        v.data.otpks.forEach { item ->
            val otpk = OneTimePreKey.fromJson(item)
            otpks[otpk.id] = otpk
        }
        sessions.clear()
        v.data.sessions.forEach { (peer, state) -> sessions[peer] = DoubleRatchet.fromState(state) }
        peerOnline.clear()
        openPeer = null

        realtime?.close()
        realtime = null
        if (!offline) startRealtimeLocked()

        purgeJob?.cancel()
        purgeJob = scope.launch {
            while (isActive) {
                delay(1000)
                purgeExpired()
            }
        }
        refresh()
    }

    private fun startRealtimeLocked() {
        val client = api ?: return
        val v = vault ?: return
        realtime = RealtimeClient(
            api = client,
            token = token,
            invisible = !v.data.settings.showOnline,
            onEvent = { event -> events.trySend(event) },
            onStatus = { status, detail ->
                connection = status
                connectionDetail = detail
                _state.value = _state.value.copy(
                    connection = status,
                    connectionDetail = detail,
                )
            },
        ).also { it.connect() }
    }

    // --- eventos del servidor ---------------------------------------------------

    private suspend fun handleEvent(event: JsonObject) = mutex.withLock {
        when (event.stringOrNull("type")) {
            "welcome" -> {
                event.intOrNull("otpk_count")?.let { remaining ->
                    runCatching { refillIfNeededLocked(remaining) }
                }
            }
            "message" -> receiveMessageLocked(event)
            "presence" -> {
                val user = event.stringOrNull("user")
                if (user != null) {
                    peerOnline[user] = event["online"]?.jsonPrimitive?.booleanOrNull == true
                }
            }
            else -> Unit
        }
        refresh()
    }

    private fun receiveMessageLocked(item: JsonObject) {
        val v = vault ?: return
        val msgId = item.intOrNull("id")?.toLong()
        if (msgId != null && v.data.seenIds.contains(msgId)) return

        val envelope = item["envelope"] as? JsonObject ?: return
        SessionCrypto.validateEnvelope(envelope)
        val peer = envelope.str("sender")
        val from = item.stringOrNull("from")
        if (from != null && from != peer) {
            throw SessionError("el remitente del sobre no coincide con el servidor")
        }
        if (envelope.str("recipient") != userId) {
            throw SessionError("el sobre no está dirigido a este usuario")
        }

        var ratchet = sessions[peer]
        var plaintext: String? = null

        if (envelope.str("type") == "prekey") {
            val info = envelope.objOrNull("x3dh")
                ?: throw SessionError("mensaje prekey sin bloque X3DH")
            tofuCheckLocked(
                peer,
                CryptoUtils.b64d(info.str("ik_dh")),
                CryptoUtils.b64d(info.str("ik_sign")),
            )
            val spkId = info.str("spk_id").toInt()
            val opkId = info.intOrNull("opk_id")
            val opk = opkId?.let { otpks[it] }

            if (ratchet != null) {
                try {
                    plaintext = SessionCrypto.decryptExisting(envelope, ratchet)
                } catch (_: Exception) {
                    plaintext = null
                }
            }
            if (plaintext == null) {
                val spk = signedPreKey ?: throw SessionError("no hay preclave firmada local")
                if (spkId != spk.id) {
                    throw SessionError("el mensaje usa una preclave firmada desconocida")
                }
                val result = SessionCrypto.decryptFirst(envelope, identity!!, spk, opk)
                plaintext = result.plaintext
                sessions[peer] = result.ratchet
                ratchet = result.ratchet
                if (opk != null) otpks.remove(opk.id)
            }
        } else {
            if (ratchet == null) {
                throw SessionError("llegó un mensaje de $peer sin sesión establecida")
            }
            plaintext = SessionCrypto.decryptExisting(envelope, ratchet)
        }

        val receivedTs = item["ts"]?.jsonPrimitive?.doubleOrNull ?: now()
        val ttl = envelope.intOrNull("ttl")
        var text = plaintext ?: ""
        val parsed = runCatching {
            api!!.json.parseToJsonElement(plaintext).jsonObject
        }.getOrNull()

        if (parsed?.get("receipt") is JsonObject) {
            val receipt = parsed.getValue("receipt") as JsonObject
            val ids = (receipt["ids"] as? JsonArray)
                ?.mapNotNull { it.jsonPrimitive.content.toLongOrNull() }
                ?.toSet() ?: emptySet()
            val isRead = receipt["read"]?.jsonPrimitive?.booleanOrNull == true
            v.data.messages[peer]?.let { log ->
                for (index in log.indices) {
                    val message = log[index]
                    if (message.mine && message.id.toLongOrNull() in ids) {
                        log[index] = message.copy(delivered = true, read = message.read || isRead)
                    }
                }
            }
            if (msgId != null) {
                v.data.seenIds.add(msgId)
                trimSeenIds(v.data)
            }
            persistLocked()
            return
        }

        val contactRequest = parsed?.get("contact_request") as? JsonObject
        if (contactRequest != null) {
            val nick = contactRequest.stringOrNull("nick")?.trim()?.take(32) ?: ""
            if (peer in v.data.contacts) {
                runCatching {
                    sendPayloadLocked(peer, buildJsonObject { put("contact_accept", buildJsonObject { }) })
                }
            } else {
                upsertRequestLocked(peer, nick, "in", "pending")
            }
            if (msgId != null) {
                v.data.seenIds.add(msgId)
                trimSeenIds(v.data)
            }
            persistLocked()
            return
        }
        if (parsed?.get("contact_accept") != null) {
            if (peer !in v.data.contacts) v.data.contacts.add(peer)
            setRequestStatusLocked(peer, "accepted")
            if (msgId != null) {
                v.data.seenIds.add(msgId)
                trimSeenIds(v.data)
            }
            persistLocked()
            return
        }
        if (parsed?.get("contact_reject") != null) {
            setRequestStatusLocked(peer, "rejected")
            if (msgId != null) {
                v.data.seenIds.add(msgId)
                trimSeenIds(v.data)
            }
            persistLocked()
            return
        }

        val callSignal = parsed?.get("call") as? JsonObject
        if (callSignal != null) {
            callManager.onSignal(peer, callSignal)
            if (msgId != null) {
                v.data.seenIds.add(msgId)
                trimSeenIds(v.data)
            }
            persistLocked()
            return
        }

        if (parsed != null) {
            (parsed["text"] as? JsonPrimitive)?.takeIf { it.isString }?.let { text = it.content }
            val remoteNick = parsed.stringOrNull("nick")
                ?.trim()
                ?.replace(Regex("\\s+"), " ")
                ?.take(32)
            if (!remoteNick.isNullOrBlank()) v.data.peerNames[peer] = remoteNick
        }

        val message = StoredMessage(
            id = msgId?.toString() ?: "local-${System.nanoTime()}",
            from = peer,
            text = text,
            ts = receivedTs,
            mine = false,
            expiresAt = ttl?.let { receivedTs + it },
        )
        if (msgId != null) {
            v.data.seenIds.add(msgId)
            trimSeenIds(v.data)
        }
        appendMessageLocked(peer, message)
        // Un mensaje de alguien que no está aceptado equivale a una solicitud.
        if (peer !in v.data.contacts &&
            v.data.requests.none { it.peer == peer && it.direction == "in" && it.status == "pending" }
        ) {
            upsertRequestLocked(peer, v.data.peerNames[peer] ?: "", "in", "pending")
        }
        persistLocked()

        if (v.data.settings.deliveryReceipts && msgId != null) {
            try {
                sendReceiptLocked(peer, listOf(msgId), read = false)
            } catch (_: Exception) {
                // El mensaje ya quedó guardado; el recibo es best-effort.
            }
        }
    }

    // --- envío --------------------------------------------------------------

    /** Cifra y envía un payload cualquiera, creando la sesión si no existe. */
    private fun sendPayloadLocked(peer: String, payload: JsonObject, ttl: Int? = null): JsonObject {
        vault ?: throw MedusaError("bóveda bloqueada")
        if (offlineMode) {
            throw MedusaError("sin conexión al servidor: no se puede enviar (modo solo lectura)")
        }
        val bytes = payload.toString().toByteArray(Charsets.UTF_8)
        var ratchet = sessions[peer]
        var remaining: Int? = null
        val envelope: JsonObject
        if (ratchet == null) {
            val bundleJson = api!!.fetchBundle(token, peer)
            val bundle = PreKeyBundle.fromJson(bundleJson)
            tofuCheckLocked(peer, bundle.identityDhPub, bundle.identitySignPub)
            val result = SessionCrypto.encryptFirst(
                sender = userId,
                recipient = peer,
                identity = identity!!,
                bundle = bundle,
                plaintext = bytes,
                ttl = ttl,
            )
            envelope = result.envelope
            sessions[peer] = result.ratchet
            remaining = bundleJson.intOrNull("otpk_remaining")
        } else {
            envelope = SessionCrypto.encryptNext(userId, peer, ratchet, bytes, ttl)
        }

        val response = try {
            api!!.send(token, peer, envelope)
        } catch (exc: Exception) {
            // El ratchet ya avanzó: persistimos para no reutilizar claves.
            persistLocked()
            throw exc
        }
        persistLocked()

        if (remaining != null && remaining < OTPK_LOW_WATERMARK) {
            runCatching { refillIfNeededLocked(remaining) }
        }
        return response
    }

    private fun sendMessageLocked(peer: String, text: String) {
        val v = vault ?: throw MedusaError("bóveda bloqueada")
        if (peer !in v.data.contacts) {
            throw MedusaError("esperá que el contacto acepte tu solicitud")
        }
        val clean = text.trim()
        if (clean.isEmpty()) throw MedusaError("el mensaje está vacío")

        val ttl = if (v.data.settings.autoDestruct) v.data.settings.autoDestructSeconds else null
        val payload = buildJsonObject {
            put("text", clean)
            put("nick", v.data.nickname)
        }
        val response = sendPayloadLocked(peer, payload, ttl)
        val msgId = response.getValue("id").jsonPrimitive.content
        val ts = response.getValue("ts").jsonPrimitive.double
        appendMessageLocked(
            peer,
            StoredMessage(
                id = msgId,
                from = userId,
                text = clean,
                ts = ts,
                mine = true,
                expiresAt = ttl?.let { ts + it },
            ),
        )
        persistLocked()
    }

    private fun sendReceiptLocked(peer: String, ids: List<Long>, read: Boolean) {
        if (ids.isEmpty()) return
        val ratchet = sessions[peer] ?: return
        if (offlineMode) return
        val body = buildJsonObject {
            put("nick", vault?.data?.nickname ?: "")
            put("receipt", buildJsonObject {
                put("ids", JsonArray(ids.map { JsonPrimitive(it) }))
                put("read", read)
            })
        }.toString().toByteArray(Charsets.UTF_8)
        val envelope = SessionCrypto.encryptNext(userId, peer, ratchet, body, null)
        try {
            api!!.send(token, peer, envelope)
        } finally {
            // El ratchet avanzó aunque falle el envío.
            persistLocked()
        }
    }

    private fun markReadLocked(peer: String) {
        val v = vault ?: return
        if (!v.data.settings.readReceipts) return
        val ids = mutableListOf<Long>()
        val log = v.data.messages[peer] ?: return
        for (index in log.indices) {
            val message = log[index]
            if (!message.mine && !message.readAcked) {
                val id = message.id.toLongOrNull()
                if (id != null) {
                    log[index] = message.copy(readAcked = true)
                    ids += id
                }
            }
        }
        if (ids.isEmpty()) return
        persistLocked()
        try {
            sendReceiptLocked(peer, ids, read = true)
        } catch (_: Exception) {
            // Best-effort: el contacto lo verá como entregado, no leído.
        }
    }

    private fun refillIfNeededLocked(remaining: Int?) {
        val v = vault ?: return
        if (offlineMode) return
        val count = remaining ?: api!!.myPrekeys(token)
        if (count >= OTPK_LOW_WATERMARK) return
        val created = mutableListOf<OneTimePreKey>()
        var nextId = v.data.nextOtpkId
        repeat(OTPK_BATCH) {
            created += OneTimePreKey.generate(nextId)
            nextId++
        }
        api!!.uploadPrekeys(token, created.map { it.publicJson() })
        created.forEach { otpks[it.id] = it }
        v.data.nextOtpkId = nextId
        persistLocked()
    }

    // --- estado y persistencia ----------------------------------------------

    private fun tofuCheckLocked(peer: String, identityDh: ByteArray, identitySign: ByteArray) {
        val v = vault ?: return
        val known = v.data.peers[peer]
        if (known != null) {
            if (!CryptoUtils.b64d(known.identityDh).contentEquals(identityDh) ||
                !CryptoUtils.b64d(known.identitySign).contentEquals(identitySign)
            ) {
                throw IdentityChangedError(
                    "la clave de identidad de $peer cambió. Posible interceptación.",
                )
            }
        } else {
            v.data.peers[peer] = PeerRecord(
                identityDh = CryptoUtils.b64e(identityDh),
                identitySign = CryptoUtils.b64e(identitySign),
                fingerprint = CryptoUtils.fingerprint(identityDh, identitySign),
                firstSeen = now(),
            )
        }
    }

    private fun appendMessageLocked(peer: String, message: StoredMessage) {
        val log = vault?.data?.messages?.getOrPut(peer) { mutableListOf() } ?: return
        log.add(message)
        while (log.size > MESSAGES_PER_PEER) log.removeAt(0)
    }

    private fun trimSeenIds(v: VaultData) {
        while (v.seenIds.size > SEEN_IDS_LIMIT) v.seenIds.removeAt(0)
    }

    private fun persistLocked() {
        val v = vault ?: return
        trimSeenIds(v.data)
        v.data.sessions = sessions.mapValues { (_, ratchet) -> ratchet.toState() }.toMutableMap()
        v.data.otpks = otpks.values.sortedBy { it.id }.map { it.toJson() }.toMutableList()
        identity?.let { v.data.identity = it.toJson() }
        signedPreKey?.let { v.data.signedPrekey = it.toJson() }
        v.save()
    }

    private suspend fun purgeExpired() {
        mutex.withLock {
            val v = vault ?: return@withLock
            val current = now()
            var changed = false
            for (log in v.data.messages.values) {
                if (log.removeAll { it.expiresAt != null && it.expiresAt <= current }) {
                    changed = true
                }
            }
            if (changed) {
                persistLocked()
                refresh()
            }
        }
    }

    private fun refresh() {
        val v = vault
        if (v == null) {
            _state.value = UiState(theme = prefs.theme)
            return
        }
        val data = v.data
        val names = mutableMapOf<String, String>()
        val all = (data.contacts + data.messages.keys + data.peerNames.keys).distinct()
        all.forEach { peer -> names[peer] = displayNameLocked(peer) }
        val chats = all.map { peer ->
            val log = data.messages[peer].orEmpty()
            val last = log.lastOrNull()
            ChatSummary(
                peerId = peer,
                displayName = names[peer] ?: formatUserId(peer),
                lastText = preview(last),
                lastTs = last?.ts ?: 0.0,
                unread = log.count { !it.mine && !it.readAcked },
                online = peerOnline[peer] == true,
                hasSession = sessions.containsKey(peer),
            )
        }.sortedWith(compareByDescending<ChatSummary> { it.lastTs }.thenByDescending { it.peerId })

        _state.value = UiState(
            phase = SessionPhase.UNLOCKED,
            userId = userId,
            nickname = data.nickname,
            fingerprint = identity?.let { CryptoUtils.fingerprint(it.dhPub, it.signPub) } ?: "",
            connection = connection,
            connectionDetail = connectionDetail,
            offlineMode = offlineMode,
            contacts = data.contacts.sorted(),
            requests = data.requests.toList(),
            chats = chats,
            openPeer = openPeer,
            openMessages = openPeer?.let { data.messages[it]?.toList() } ?: emptyList(),
            peerOnline = peerOnline.toMap(),
            displayNames = names,
            peerFingerprints = data.peers.mapValues { (_, record) -> record.fingerprint },
            aliases = data.aliases.toMap(),
            settings = data.settings,
            theme = prefs.theme,
            busy = busy,
            error = currentError,
            notice = currentNotice,
        )
    }

    private fun displayNameLocked(peer: String): String {
        val data = vault?.data ?: return formatUserId(peer)
        return data.aliases[peer] ?: data.peerNames[peer] ?: formatUserId(peer)
    }

    private fun preview(message: StoredMessage?): String {
        if (message == null) return ""
        if (message.text.isNotBlank()) return message.text
        return when (message.kind) {
            "image" -> "📷 Imagen"
            "video" -> "🎬 Video"
            "audio" -> "🎙️ Audio"
            "file" -> "📎 Archivo"
            else -> ""
        }
    }

    private fun friendly(exc: Throwable): String = when (exc) {
        is MedusaError -> exc.message ?: "error"
        is VaultException -> exc.message ?: "error de bóveda"
        is ApiError -> exc.detail
        is SessionError -> exc.message ?: "error de sesión"
        is InvalidPreKeySignature -> exc.message ?: "firma inválida"
        is java.net.UnknownHostException -> "no se pudo resolver el servidor"
        is java.net.ConnectException -> "no se pudo conectar al servidor"
        else -> exc.message?.takeIf { it.isNotBlank() }
            ?: "error inesperado (${exc::class.simpleName})"
    }

    private fun now(): Double = System.currentTimeMillis() / 1000.0
}
