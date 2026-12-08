package chat.medusa.messenger.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import chat.medusa.messenger.core.MedusaRepository
import chat.medusa.messenger.ui.theme.BrandGradient
import chat.medusa.messenger.ui.theme.Online
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

@Composable
fun Avatar(name: String, size: Dp = 48.dp, online: Boolean? = null, modifier: Modifier = Modifier) {
    val initials = name.trim().takeIf { it.isNotEmpty() }?.let { value ->
        val parts = value.split(" ").filter { it.isNotBlank() }
        if (parts.size >= 2) parts[0].take(1) + parts[1].take(1) else value.take(2)
    }?.uppercase() ?: "?"
    Box(modifier = modifier.size(size)) {
        Box(
            modifier = Modifier
                .size(size)
                .clip(CircleShape)
                .background(BrandGradient),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                text = initials,
                color = Color(0xFF12092B),
                fontWeight = FontWeight.Bold,
                fontSize = (size.value / 2.6f).sp,
            )
        }
        if (online != null) {
            Box(
                modifier = Modifier
                    .align(Alignment.BottomEnd)
                    .size(size / 4)
                    .clip(CircleShape)
                    .background(if (online) Online else MaterialTheme.colorScheme.outline),
            )
        }
    }
}

@Composable
fun EmptyState(title: String, subtitle: String, modifier: Modifier = Modifier) {
    Column(
        modifier = modifier.fillMaxWidth().padding(horizontal = 32.dp, vertical = 56.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text(
            text = title,
            style = MaterialTheme.typography.titleMedium,
            color = MaterialTheme.colorScheme.onSurface,
            textAlign = TextAlign.Center,
        )
        Text(
            text = subtitle,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
    }
}

@Composable
fun SectionHeader(text: String, modifier: Modifier = Modifier) {
    Text(
        text = text.uppercase(),
        style = MaterialTheme.typography.labelSmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        letterSpacing = 1.2.sp,
        modifier = modifier.padding(horizontal = 20.dp, vertical = 8.dp),
    )
}

@Composable
fun FingerprintText(fingerprint: String, modifier: Modifier = Modifier) {
    Text(
        text = fingerprint.ifBlank { "—" },
        fontFamily = FontFamily.Monospace,
        fontSize = 13.sp,
        letterSpacing = 0.6.sp,
        textAlign = TextAlign.Center,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = modifier.fillMaxWidth(),
    )
}

@Composable
fun ConnectionDot(online: Boolean, modifier: Modifier = Modifier) {
    Box(
        modifier = modifier
            .size(8.dp)
            .clip(CircleShape)
            .background(if (online) Online else MaterialTheme.colorScheme.outline),
    )
}

fun formatId(value: String): String = MedusaRepository.formatUserId(value)

fun formatTime(ts: Double): String =
    SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date((ts * 1000).toLong()))

fun formatRelative(ts: Double): String {
    if (ts <= 0) return ""
    val now = System.currentTimeMillis()
    val millis = (ts * 1000).toLong()
    val diff = now - millis
    return when {
        diff < 60_000 -> "ahora"
        diff < 3_600_000 -> "${diff / 60_000} min"
        diff < 86_400_000 -> SimpleDateFormat("HH:mm", Locale.getDefault()).format(Date(millis))
        diff < 172_800_000 -> "ayer"
        else -> SimpleDateFormat("dd/MM", Locale.getDefault()).format(Date(millis))
    }
}

@Composable
fun RowSpacer() = Row(Modifier.fillMaxWidth()) {}
