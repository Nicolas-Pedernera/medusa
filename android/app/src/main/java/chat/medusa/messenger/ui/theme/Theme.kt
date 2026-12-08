package chat.medusa.messenger.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color

val Violet = Color(0xFFA78BFA)
val Cyan = Color(0xFF22D3EE)
val Ink = Color(0xFF0B0B12)
val SurfaceDark = Color(0xFF14141F)
val SurfaceVariantDark = Color(0xFF1E1E2C)
val TextPrimary = Color(0xFFECECF4)
val TextMuted = Color(0xFF9B9BB0)
val Danger = Color(0xFFF87171)
val Online = Color(0xFF34D399)

val BrandGradient = Brush.linearGradient(listOf(Violet, Cyan))

private val DarkScheme = darkColorScheme(
    primary = Violet,
    onPrimary = Color(0xFF1A1033),
    primaryContainer = Color(0xFF2B2350),
    onPrimaryContainer = Color(0xFFE9E2FF),
    secondary = Cyan,
    onSecondary = Color(0xFF002028),
    secondaryContainer = Color(0xFF0D3B42),
    onSecondaryContainer = Color(0xFFB8F4FC),
    background = Ink,
    onBackground = TextPrimary,
    surface = SurfaceDark,
    onSurface = TextPrimary,
    surfaceVariant = SurfaceVariantDark,
    onSurfaceVariant = TextMuted,
    error = Danger,
    onError = Color(0xFF2B0B0B),
    outline = Color(0xFF35354A),
    outlineVariant = Color(0xFF26263A),
)

private val LightScheme = lightColorScheme(
    primary = Color(0xFF6D4AD0),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFE9E2FF),
    onPrimaryContainer = Color(0xFF22005D),
    secondary = Color(0xFF0E7490),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFB8F4FC),
    onSecondaryContainer = Color(0xFF001F26),
    background = Color(0xFFF7F6FB),
    onBackground = Color(0xFF1B1B24),
    surface = Color.White,
    onSurface = Color(0xFF1B1B24),
    surfaceVariant = Color(0xFFEDEBF4),
    onSurfaceVariant = Color(0xFF5B5A6E),
    error = Color(0xFFB3261E),
    outline = Color(0xFFC9C6D6),
)

@Composable
fun MedusaTheme(theme: String, content: @Composable () -> Unit) {
    val dark = when (theme) {
        "light" -> false
        "system" -> isSystemInDarkTheme()
        else -> true
    }
    MaterialTheme(
        colorScheme = if (dark) DarkScheme else LightScheme,
        content = content,
    )
}
