package chat.medusa.messenger.security

import android.content.Context
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.Base64
import javax.crypto.SecretKeyFactory
import javax.crypto.spec.PBEKeySpec
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/**
 * Bloqueo de la app con código de 4 dígitos y huella.
 *
 * Es una barrera de conveniencia sobre una sesión ya desbloqueada: la bóveda
 * sigue abriéndose con la contraseña maestra. El PIN se guarda como hash
 * PBKDF2-SHA256 con sal aleatoria, nunca en claro.
 */
class AppLock(context: Context) {
    private val prefs = context.getSharedPreferences("medusa_lock", Context.MODE_PRIVATE)
    private val _locked = MutableStateFlow(false)
    val locked: StateFlow<Boolean> = _locked

    val pinEnabled: Boolean get() = prefs.contains(KEY_PIN)
    val biometricEnabled: Boolean get() = prefs.getBoolean(KEY_BIOMETRIC, false)

    fun setPin(pin: String) {
        require(pin.length == 4 && pin.all { it.isDigit() }) { "el código debe tener 4 dígitos" }
        val salt = ByteArray(16).also { SecureRandom().nextBytes(it) }
        val hash = derive(pin, salt)
        prefs.edit()
            .putString(KEY_PIN, "${encode(salt)}:${encode(hash)}")
            .apply()
        _locked.value = false
    }

    fun disablePin() {
        prefs.edit().clear().apply()
        _locked.value = false
    }

    fun setBiometricEnabled(enabled: Boolean) {
        prefs.edit().putBoolean(KEY_BIOMETRIC, enabled).apply()
    }

    fun verifyPin(pin: String): Boolean {
        val stored = prefs.getString(KEY_PIN, null) ?: return false
        val parts = stored.split(":")
        if (parts.size != 2) return false
        val salt = decode(parts[0])
        val expected = decode(parts[1])
        val ok = MessageDigest.isEqual(derive(pin, salt), expected)
        if (ok) _locked.value = false
        return ok
    }

    fun lock() {
        if (pinEnabled) _locked.value = true
    }

    fun unlock() {
        _locked.value = false
    }

    private fun derive(pin: String, salt: ByteArray): ByteArray {
        val spec = PBEKeySpec(pin.toCharArray(), salt, ITERATIONS, 256)
        return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
            .generateSecret(spec)
            .encoded
    }

    private fun encode(data: ByteArray): String = Base64.getEncoder().encodeToString(data)

    private fun decode(data: String): ByteArray = Base64.getDecoder().decode(data)

    companion object {
        private const val KEY_PIN = "pin"
        private const val KEY_BIOMETRIC = "biometric"
        private const val ITERATIONS = 120_000
    }
}
