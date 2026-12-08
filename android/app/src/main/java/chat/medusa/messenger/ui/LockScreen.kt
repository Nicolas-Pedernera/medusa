package chat.medusa.messenger.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Backspace
import androidx.compose.material.icons.outlined.Fingerprint
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import chat.medusa.messenger.security.AppLock
import kotlinx.coroutines.delay

@Composable
fun LockScreen(
    lock: AppLock,
    biometricAvailable: Boolean,
    onBiometric: () -> Unit,
) {
    var entered by rememberSaveable { mutableStateOf("") }
    var error by remember { mutableStateOf(false) }

    BackHandler(enabled = true) { /* bloquea el botón atrás */ }

    LaunchedEffect(entered) {
        if (entered.length == 4) {
            delay(120)
            if (!lock.verifyPin(entered)) {
                error = true
                entered = ""
            }
        }
    }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background),
        contentAlignment = Alignment.Center,
    ) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(12.dp),
            modifier = Modifier.padding(24.dp),
        ) {
            Text(
                text = "Medusa",
                style = MaterialTheme.typography.headlineMedium,
                fontWeight = FontWeight.Black,
                color = MaterialTheme.colorScheme.primary,
            )
            Text(
                text = "App bloqueada",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.height(12.dp))

            Row(horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                repeat(4) { index ->
                    Box(
                        modifier = Modifier
                            .size(16.dp)
                            .clip(CircleShape)
                            .background(
                                if (index < entered.length) {
                                    MaterialTheme.colorScheme.primary
                                } else {
                                    MaterialTheme.colorScheme.surfaceVariant
                                },
                            ),
                    )
                }
            }
            Text(
                text = if (error) "Código incorrecto" else "Ingresá tu código de 4 dígitos",
                style = MaterialTheme.typography.labelMedium,
                color = if (error) {
                    MaterialTheme.colorScheme.error
                } else {
                    MaterialTheme.colorScheme.onSurfaceVariant
                },
                modifier = Modifier.padding(top = 4.dp),
            )
            Spacer(Modifier.height(8.dp))

            val rows = listOf(listOf("1", "2", "3"), listOf("4", "5", "6"), listOf("7", "8", "9"))
            rows.forEach { row ->
                Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    row.forEach { digit -> KeypadButton(digit) { entered += digit; error = false } }
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                if (biometricAvailable) {
                    KeypadButton(icon = {
                        Icon(Icons.Outlined.Fingerprint, contentDescription = "Huella")
                    }) { onBiometric() }
                } else {
                    Spacer(Modifier.size(72.dp))
                }
                KeypadButton("0") { entered += "0"; error = false }
                KeypadButton(icon = {
                    Icon(Icons.Outlined.Backspace, contentDescription = "Borrar")
                }) { entered = entered.dropLast(1); error = false }
            }
            if (biometricAvailable) {
                TextButton(onClick = onBiometric) { Text("Usar huella digital") }
            }
        }
    }
}

@Composable
private fun KeypadButton(
    digit: String? = null,
    icon: (@Composable () -> Unit)? = null,
    onClick: () -> Unit,
) {
    TextButton(
        onClick = onClick,
        modifier = Modifier.size(72.dp),
        shape = CircleShape,
    ) {
        if (digit != null) {
            Text(digit, fontSize = 26.sp, fontWeight = FontWeight.Medium)
        } else {
            icon?.invoke()
        }
    }
}
