package chat.medusa.messenger.data

import android.content.Context
import chat.medusa.messenger.R

/** Preferencias del dispositivo. No contienen secretos. */
class Prefs(context: Context) {
    private val defaultServer = context.getString(R.string.default_server_url)
    private val prefs = context.getSharedPreferences("medusa_prefs", Context.MODE_PRIVATE)

    var serverUrl: String
        get() = prefs.getString("server_url", defaultServer)?.ifBlank { defaultServer } ?: defaultServer
        set(value) {
            prefs.edit().putString("server_url", value.trim().trimEnd('/')).apply()
        }

    var rememberedId: String
        get() = prefs.getString("remembered_id", "") ?: ""
        set(value) {
            prefs.edit().putString("remembered_id", value.trim()).apply()
        }

    /** "dark", "light" o "system". */
    var theme: String
        get() = prefs.getString("theme", "dark") ?: "dark"
        set(value) {
            prefs.edit().putString("theme", value).apply()
        }
}
