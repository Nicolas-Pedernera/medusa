package chat.medusa.messenger.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Edit
import androidx.compose.material.icons.outlined.Timer
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.biometric.BiometricManager
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import chat.medusa.messenger.core.MedusaRepository
import chat.medusa.messenger.core.UiState
import chat.medusa.messenger.security.AppLock
import kotlinx.coroutines.delay

@Composable
fun SettingsScreen(repo: MedusaRepository, state: UiState, lock: AppLock) {
    var showNickname by remember { mutableStateOf(false) }
    var showSeconds by remember { mutableStateOf(false) }
    var confirmLogout by remember { mutableStateOf(false) }
    var copied by remember { mutableStateOf("") }
    var pinEnabled by remember { mutableStateOf(lock.pinEnabled) }
    var biometricEnabled by remember { mutableStateOf(lock.biometricEnabled) }
    var showPinDialog by remember { mutableStateOf(false) }
    val clipboard = LocalClipboardManager.current
    val context = LocalContext.current
    val biometricAvailable = remember {
        BiometricManager.from(context).canAuthenticate(
            BiometricManager.Authenticators.BIOMETRIC_STRONG or
                BiometricManager.Authenticators.BIOMETRIC_WEAK,
        ) == BiometricManager.BIOMETRIC_SUCCESS
    }

    LaunchedEffect(copied) {
        if (copied.isNotEmpty()) {
            delay(1500)
            copied = ""
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState()),
    ) {
        Card(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            shape = RoundedCornerShape(24.dp),
            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        ) {
            Row(
                modifier = Modifier.padding(16.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Avatar(
                    name = state.nickname.ifBlank { formatId(state.userId) },
                    size = 56.dp,
                )
                Spacer(Modifier.width(12.dp))
                Column(Modifier.weight(1f)) {
                    Text(
                        text = state.nickname.ifBlank { "Sin apodo" },
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold,
                    )
                    Text(
                        text = formatId(state.userId),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                IconButton(onClick = { showNickname = true }) {
                    Icon(Icons.Outlined.Edit, contentDescription = "Editar apodo")
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Column(Modifier.padding(16.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = "Huella de identidad",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.weight(1f),
                    )
                    TextButton(onClick = {
                        clipboard.setText(AnnotatedString(state.fingerprint))
                        copied = "fingerprint"
                    }) {
                        Text(if (copied == "fingerprint") "Copiada" else "Copiar")
                    }
                }
                FingerprintText(state.fingerprint)
                Text(
                    text = "Comparala con tu contacto en persona para descartar una interceptación.",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 8.dp),
                )
            }
        }

        SectionHeader("Privacidad")
        SwitchRow(
            title = "Mostrar en línea",
            subtitle = "Si lo apagás, tus contactos no ven tu estado.",
            checked = state.settings.showOnline,
            onCheckedChange = { repo.setShowOnline(it) },
        )
        SwitchRow(
            title = "Recibos de entrega",
            subtitle = "Avisar cuando un mensaje llega.",
            checked = state.settings.deliveryReceipts,
            onCheckedChange = { repo.setReceipts(it, state.settings.readReceipts) },
        )
        SwitchRow(
            title = "Recibos de lectura",
            subtitle = "Avisar cuando leés un mensaje.",
            checked = state.settings.readReceipts,
            onCheckedChange = { repo.setReceipts(state.settings.deliveryReceipts, it) },
        )

        SectionHeader("Bloqueo de la app")
        SwitchRow(
            title = "Código de 4 dígitos",
            subtitle = "Pide un PIN al volver a la app.",
            checked = pinEnabled,
            onCheckedChange = { enabled ->
                if (enabled) {
                    showPinDialog = true
                } else {
                    lock.disablePin()
                    pinEnabled = false
                    biometricEnabled = false
                }
            },
        )
        SwitchRow(
            title = "Huella digital",
            subtitle = when {
                !pinEnabled -> "Activá primero el código de 4 dígitos."
                !biometricAvailable -> "Este dispositivo no tiene huella configurada."
                else -> "Desbloqueá con tu huella."
            },
            checked = biometricEnabled,
            enabled = pinEnabled && biometricAvailable,
            onCheckedChange = { enabled ->
                lock.setBiometricEnabled(enabled)
                biometricEnabled = enabled
            },
        )
        if (pinEnabled) {
            TextButton(
                onClick = { showPinDialog = true },
                modifier = Modifier.padding(horizontal = 20.dp),
            ) {
                Text("Cambiar código")
            }
        }

        SectionHeader("Mensajes")
        SwitchRow(
            title = "Autodestrucción",
            subtitle = "Los mensajes nuevos se borran solos de ambos dispositivos.",
            checked = state.settings.autoDestruct,
            onCheckedChange = { repo.setAutoDestruct(it, state.settings.autoDestructSeconds) },
        )
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .clickable { showSeconds = true }
                .padding(horizontal = 20.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(
                Icons.Outlined.Timer,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.width(12.dp))
            Text(
                text = "Tiempo de autodestrucción",
                style = MaterialTheme.typography.bodyLarge,
                modifier = Modifier.weight(1f),
            )
            Text(
                text = humanSeconds(state.settings.autoDestructSeconds),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.primary,
            )
        }

        SectionHeader("Apariencia")
        Row(
            modifier = Modifier.padding(horizontal = 20.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            listOf("dark" to "Oscuro", "light" to "Claro", "system" to "Sistema").forEach { (value, label) ->
                FilterChip(
                    selected = state.theme == value,
                    onClick = { repo.setTheme(value) },
                    label = { Text(label) },
                )
            }
        }

        if ((context.applicationInfo.flags and
                android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0
        ) {
            SectionHeader("Servidor (solo debug)")
            Text(
                text = repo.prefs.serverUrl,
                style = MaterialTheme.typography.bodySmall,
                fontFamily = FontFamily.Monospace,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 20.dp),
            )
        }

        SectionHeader("Cuenta")
        OutlinedButton(
            onClick = { confirmLogout = true },
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp),
        ) {
            Text("Cerrar sesión", color = MaterialTheme.colorScheme.error)
        }

        Text(
            text = "Medusa 0.1.0 · Las claves privadas nunca salen del dispositivo.",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
            modifier = Modifier
                .fillMaxWidth()
                .padding(24.dp),
        )
    }

    if (showNickname) {
        NicknameDialog(
            current = state.nickname,
            onSave = { repo.setNickname(it); showNickname = false },
            onDismiss = { showNickname = false },
        )
    }
    if (showSeconds) {
        SecondsDialog(
            current = state.settings.autoDestructSeconds,
            onSave = {
                repo.setAutoDestruct(state.settings.autoDestruct, it)
                showSeconds = false
            },
            onDismiss = { showSeconds = false },
        )
    }
    if (showPinDialog) {
        PinDialog(
            title = if (pinEnabled) "Cambiar código" else "Crear código",
            onSave = { pin ->
                lock.setPin(pin)
                pinEnabled = true
                showPinDialog = false
            },
            onDismiss = { showPinDialog = false },
        )
    }
    if (confirmLogout) {
        ConfirmDialog(
            title = "Cerrar sesión",
            text = "Tu bóveda queda cifrada en este dispositivo. Para volver a entrar " +
                "necesitás tu ID y tu contraseña.",
            confirmLabel = "Cerrar sesión",
            onConfirm = {
                confirmLogout = false
                repo.logout()
            },
            onDismiss = { confirmLogout = false },
        )
    }
}

@Composable
private fun SwitchRow(
    title: String,
    subtitle: String,
    checked: Boolean,
    enabled: Boolean = true,
    onCheckedChange: (Boolean) -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(enabled = enabled) { onCheckedChange(!checked) }
            .padding(horizontal = 20.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(
                title,
                style = MaterialTheme.typography.bodyLarge,
                color = if (enabled) {
                    MaterialTheme.colorScheme.onSurface
                } else {
                    MaterialTheme.colorScheme.onSurfaceVariant
                },
            )
            Text(
                subtitle,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Spacer(Modifier.width(12.dp))
        Switch(checked = checked, onCheckedChange = onCheckedChange, enabled = enabled)
    }
}

fun humanSeconds(seconds: Int): String = when {
    seconds % 3600 == 0 -> "${seconds / 3600} h"
    seconds % 60 == 0 -> "${seconds / 60} min"
    else -> "$seconds s"
}
