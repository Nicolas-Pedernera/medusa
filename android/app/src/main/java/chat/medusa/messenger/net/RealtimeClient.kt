package chat.medusa.messenger.net

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener

enum class ConnectionState { OFFLINE, CONNECTING, ONLINE }

/**
 * Mantiene el WebSocket del servidor y reconecta solo. Emite los eventos JSON
 * (`welcome`, `message`, `presence`, `ack`) a quien los consuma.
 */
class RealtimeClient(
    private val api: ApiClient,
    private val token: String,
    private val invisible: Boolean,
    private val onEvent: (JsonObject) -> Unit,
    private val onStatus: (ConnectionState, String) -> Unit,
) {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    @Volatile private var closed = false
    private var socket: WebSocket? = null
    private var reconnectJob: Job? = null

    fun connect() {
        if (closed) return
        onStatus(ConnectionState.CONNECTING, "")
        val listener = object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                if (closed) {
                    webSocket.close(1000, null)
                    return
                }
                onStatus(ConnectionState.ONLINE, "")
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                if (text == "pong") return
                val event = runCatching { api.json.parseToJsonElement(text).jsonObject }.getOrNull()
                    ?: return
                onEvent(event)
            }

            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
                webSocket.close(1000, null)
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                scheduleReconnect(code, reason)
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                scheduleReconnect(response?.code ?: 0, t.message ?: "error de conexión")
            }
        }
        socket = try {
            api.openWebSocket(token, invisible, listener)
        } catch (exc: Exception) {
            onStatus(ConnectionState.OFFLINE, exc.message ?: "no se pudo conectar")
            null
        }
    }

    private fun scheduleReconnect(code: Int, reason: String) {
        if (closed) return
        onStatus(ConnectionState.OFFLINE, reason)
        if (code == 4401) {
            // Token inválido: no tiene sentido reintentar.
            return
        }
        if (reconnectJob?.isActive == true) return
        reconnectJob = scope.launch {
            delay(2000)
            if (!closed) connect()
        }
    }

    fun close() {
        closed = true
        reconnectJob?.cancel()
        socket?.close(1000, "bye")
        socket?.cancel()
        scope.cancel()
        onStatus(ConnectionState.OFFLINE, "")
    }
}
