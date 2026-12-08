package chat.medusa.messenger.net

import java.io.Closeable
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.WebSocket
import okhttp3.WebSocketListener

class ApiError(val status: Int, val detail: String) : Exception(detail)

/** Cliente HTTP + WebSocket contra el servidor Medusa. */
class ApiClient(baseUrl: String) : Closeable {
    val baseUrl: String = run {
        val trimmed = baseUrl.trim().trimEnd('/')
        if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) trimmed
        else "http://$trimmed"
    }

    val json = Json {
        ignoreUnknownKeys = true
        encodeDefaults = true
    }

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .pingInterval(20, TimeUnit.SECONDS)
        .build()

    private val jsonMediaType = "application/json".toMediaType()

    private fun request(
        method: String,
        path: String,
        token: String? = null,
        body: JsonObject? = null,
    ): JsonObject {
        val builder = Request.Builder().url(baseUrl + path)
        if (token != null) builder.header("Authorization", "Bearer $token")
        val requestBody = body?.toString()?.toRequestBody(jsonMediaType)
        builder.method(method, requestBody)
        val response = try {
            client.newCall(builder.build()).execute()
        } catch (exc: IOException) {
            throw ApiError(0, "no se pudo conectar al servidor: ${exc.message ?: "error de red"}")
        }
        response.use {
            val text = it.body?.string().orEmpty()
            if (!it.isSuccessful) {
                val detail = runCatching {
                    json.parseToJsonElement(text).jsonObject.getValue("detail").jsonPrimitive.content
                }.getOrNull() ?: text.ifBlank { "HTTP ${it.code}" }
                throw ApiError(it.code, detail)
            }
            return try {
                json.parseToJsonElement(text).jsonObject
            } catch (exc: Exception) {
                throw ApiError(it.code, "respuesta inválida del servidor")
            }
        }
    }

    // --- API -----------------------------------------------------------------

    fun register(password: String, bundle: JsonObject): JsonObject = request(
        "POST", "/api/register",
        body = buildJsonObject {
            put("password", password)
            put("bundle", bundle)
        },
    )

    fun login(userId: String, password: String): JsonObject = request(
        "POST", "/api/login",
        body = buildJsonObject {
            put("user_id", userId)
            put("password", password)
        },
    )

    fun userExists(token: String, userId: String): Boolean = try {
        request("GET", "/api/users/$userId", token)
        true
    } catch (exc: ApiError) {
        if (exc.status == 404) false else throw exc
    }

    fun fetchBundle(token: String, userId: String): JsonObject =
        request("GET", "/api/bundle/$userId", token)

    fun uploadPrekeys(token: String, otpks: List<JsonObject>): Int =
        request(
            "POST", "/api/prekeys", token,
            body = buildJsonObject { put("otpks", JsonArray(otpks)) },
        ).getValue("otpk_count").jsonPrimitive.content.toInt()

    fun myPrekeys(token: String): Int =
        request("GET", "/api/my-prekeys", token)
            .getValue("otpk_count").jsonPrimitive.content.toInt()

    fun send(token: String, to: String, envelope: JsonObject): JsonObject = request(
        "POST", "/api/send", token,
        body = buildJsonObject {
            put("to", to)
            put("envelope", envelope)
        },
    )

    fun setPresence(token: String, visible: Boolean) {
        request(
            "POST", "/api/presence", token,
            body = buildJsonObject { put("visible", visible) },
        )
    }

    // --- WebSocket -------------------------------------------------------------

    fun wsUrl(token: String, invisible: Boolean): String {
        val base = baseUrl.toHttpUrl()
        val httpUrl = base.newBuilder()
            .addPathSegment("ws")
            .addQueryParameter("token", token)
            .apply { if (invisible) addQueryParameter("invisible", "1") }
            .build()
        // HttpUrl solo admite http/https: el esquema se cambia al final.
        return if (base.isHttps) {
            httpUrl.toString().replaceFirst("https", "wss")
        } else {
            httpUrl.toString().replaceFirst("http", "ws")
        }
    }

    fun openWebSocket(token: String, invisible: Boolean, listener: WebSocketListener): WebSocket {
        val request = Request.Builder().url(wsUrl(token, invisible)).build()
        return client.newWebSocket(request, listener)
    }

    override fun close() {
        client.connectionPool.evictAll()
        client.dispatcher.executorService.shutdown()
    }
}
