package chat.medusa.messenger.util

import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonPrimitive

fun JsonObject.str(key: String): String = getValue(key).jsonPrimitive.content

fun JsonObject.int(key: String): Int = getValue(key).jsonPrimitive.int

fun JsonObject.stringOrNull(key: String): String? {
    val value = this[key] ?: return null
    if (value is JsonNull) return null
    return (value as? JsonPrimitive)?.takeIf { it.isString }?.content
}

fun JsonObject.intOrNull(key: String): Int? {
    val value = this[key] ?: return null
    if (value is JsonNull) return null
    return (value as? JsonPrimitive)?.content?.toIntOrNull()
}

fun JsonObject.objOrNull(key: String): JsonObject? = this[key] as? JsonObject

fun intPrimitive(value: Int): JsonPrimitive = JsonPrimitive(value)
