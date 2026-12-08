package chat.medusa.messenger.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val EMOJI_GROUPS: List<Pair<String, List<String>>> = listOf(
    "Caras" to listOf(
        "😀", "😃", "😄", "😁", "😆", "😅", "😂", "🤣", "😊", "😇",
        "🙂", "🙃", "😉", "😌", "😍", "🥰", "😘", "😗", "😙", "😚",
        "😋", "😛", "😝", "😜", "🤪", "🤨", "🧐", "🤓", "😎", "🥳",
        "😏", "😒", "😞", "😔", "😟", "😕", "🙁", "😣", "😖", "😫",
        "😩", "🥺", "😢", "😭", "😤", "😠", "😡", "🤬", "🤯", "😳",
        "🥵", "🥶", "😱", "😨", "😰", "😥", "😓", "🤗", "🤔", "🤭",
        "🤫", "🤥", "😶", "😐", "😑", "😬", "🙄", "😯", "😦", "😧",
        "😮", "😲", "🥱", "😴", "🤤", "😪", "😵", "🤐", "🥴", "🤢",
        "🤮", "🤧", "😷", "🤒", "🤕", "🤑", "🤠", "😈", "👿", "👻",
    ),
    "Gestos" to listOf(
        "👍", "👎", "👌", "🤌", "✌️", "🤞", "🤟", "🤘", "🤙", "👈",
        "👉", "👆", "👇", "☝️", "👋", "🤚", "🖐️", "✋", "🖖", "👏",
        "🙌", "🤝", "🙏", "✍️", "💪", "🦾", "🤳", "💅", "👀", "🫶",
    ),
    "Corazones" to listOf(
        "❤️", "🧡", "💛", "💚", "💙", "💜", "🖤", "🤍", "🤎", "💔",
        "❣️", "💕", "💞", "💓", "💗", "💖", "💘", "💝", "💟", "♥️",
    ),
    "Animales" to listOf(
        "🐶", "🐱", "🐭", "🐹", "🐰", "🦊", "🐻", "🐼", "🐨", "🐯",
        "🦁", "🐮", "🐷", "🐸", "🐵", "🐔", "🐧", "🐦", "🦄", "🐝",
        "🦋", "🐢", "🐙", "🦈", "🐬", "🐳", "🦉", "🐺", "🦝", "🐴",
    ),
    "Comida" to listOf(
        "🍎", "🍌", "🍓", "🍉", "🍇", "🍍", "🥑", "🍅", "🥕", "🌽",
        "🍕", "🍔", "🌮", "🌯", "🍟", "🍣", "🍜", "🍝", "🍰", "🎂",
        "🍩", "🍪", "🍫", "🍿", "☕", "🍺", "🍷", "🥂", "🧉", "🍵",
    ),
    "Objetos" to listOf(
        "🔥", "✨", "⭐", "🌟", "💫", "⚡", "☀️", "🌙", "🌈", "☁️",
        "❄️", "🎉", "🎊", "🎁", "🎈", "🔒", "🔑", "🛡️", "📱", "💻",
        "🎵", "🎶", "📷", "📎", "📍", "✅", "❌", "⚠️", "❓", "💯",
    ),
)

@Composable
fun EmojiPicker(onPick: (String) -> Unit, modifier: Modifier = Modifier) {
    LazyVerticalGrid(
        columns = GridCells.Fixed(8),
        modifier = modifier
            .fillMaxWidth()
            .height(232.dp),
        contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp),
    ) {
        EMOJI_GROUPS.forEach { (label, emojis) ->
            item(span = { GridItemSpan(maxLineSpan) }) {
                Text(
                    text = label.uppercase(),
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(start = 8.dp, top = 8.dp, bottom = 2.dp),
                )
            }
            items(emojis) { emoji ->
                Text(
                    text = emoji,
                    fontSize = 24.sp,
                    textAlign = TextAlign.Center,
                    modifier = Modifier
                        .clickable { onPick(emoji) }
                        .padding(vertical = 6.dp),
                )
            }
        }
    }
}
