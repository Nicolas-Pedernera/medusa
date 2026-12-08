package chat.medusa.messenger.ui

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.filled.Call
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Videocam
import androidx.compose.material.icons.filled.DoneAll
import androidx.compose.material.icons.outlined.EmojiEmotions
import androidx.compose.material.icons.outlined.Keyboard
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.Timer
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledIconButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import chat.medusa.messenger.core.MedusaRepository
import chat.medusa.messenger.core.UiState
import chat.medusa.messenger.data.StoredMessage
import chat.medusa.messenger.ui.theme.Cyan
import kotlinx.coroutines.delay

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ChatScreen(repo: MedusaRepository, state: UiState, peer: String) {
    var draft by rememberSaveable(peer, stateSaver = TextFieldValue.Saver) {
        mutableStateOf(TextFieldValue(""))
    }
    var emojiOpen by rememberSaveable(peer) { mutableStateOf(false) }
    var showInfo by remember { mutableStateOf(false) }
    val messages = state.openMessages
    val listState = rememberLazyListState()
    var now by remember { mutableDoubleStateOf(System.currentTimeMillis() / 1000.0) }
    val keyboard = LocalSoftwareKeyboardController.current
    val focusManager = LocalFocusManager.current
    val context = LocalContext.current
    var pendingVideo by remember { mutableStateOf(false) }
    val permissionsLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions(),
    ) { result ->
        val required = if (pendingVideo) {
            listOf(Manifest.permission.RECORD_AUDIO, Manifest.permission.CAMERA)
        } else {
            listOf(Manifest.permission.RECORD_AUDIO)
        }
        if (required.all { result[it] == true }) repo.startCall(peer, pendingVideo)
    }

    fun ensureCallPermissions(video: Boolean) {
        pendingVideo = video
        val required = buildList {
            if (ContextCompat.checkSelfPermission(
                    context,
                    Manifest.permission.RECORD_AUDIO,
                ) != PackageManager.PERMISSION_GRANTED
            ) {
                add(Manifest.permission.RECORD_AUDIO)
            }
            if (video && ContextCompat.checkSelfPermission(
                    context,
                    Manifest.permission.CAMERA,
                ) != PackageManager.PERMISSION_GRANTED
            ) {
                add(Manifest.permission.CAMERA)
            }
        }
        if (required.isEmpty()) repo.startCall(peer, video)
        else permissionsLauncher.launch(required.toTypedArray())
    }

    fun insertEmoji(emoji: String) {
        val selection = draft.selection
        draft = draft.copy(
            text = draft.text.substring(0, selection.start) + emoji +
                draft.text.substring(selection.end),
            selection = TextRange(selection.start + emoji.length),
        )
    }

    LaunchedEffect(Unit) {
        while (true) {
            now = System.currentTimeMillis() / 1000.0
            delay(1000)
        }
    }
    LaunchedEffect(messages.size) {
        if (messages.isNotEmpty()) listState.animateScrollToItem(messages.lastIndex)
    }
    LaunchedEffect(messages.size) { repo.markChatRead() }
    BackHandler { repo.closeChat() }

    val name = state.displayNames[peer] ?: formatId(peer)
    val online = state.peerOnline[peer] == true
    val accepted = peer in state.contacts
    val incomingRequest = state.requests.firstOrNull {
        it.peer == peer && it.direction == "in" && it.status == "pending"
    }
    val outgoingRequest = state.requests.firstOrNull {
        it.peer == peer && it.direction == "out" && it.status == "pending"
    }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                navigationIcon = {
                    IconButton(onClick = { repo.closeChat() }) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Volver")
                    }
                },
                title = {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Avatar(name = name, size = 36.dp, online = online)
                        Spacer(Modifier.width(10.dp))
                        Column {
                            Text(
                                text = name,
                                style = MaterialTheme.typography.titleMedium,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                            Text(
                                text = if (online) "en línea" else "desconectado",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                },
                actions = {
                    IconButton(onClick = { ensureCallPermissions(video = false) }) {
                        Icon(Icons.Filled.Call, contentDescription = "Llamada de voz")
                    }
                    IconButton(onClick = { ensureCallPermissions(video = true) }) {
                        Icon(Icons.Filled.Videocam, contentDescription = "Videollamada")
                    }
                    IconButton(onClick = { showInfo = true }) {
                        Icon(
                            Icons.Outlined.Lock,
                            contentDescription = "Identidad del contacto",
                            tint = MaterialTheme.colorScheme.primary,
                        )
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.background,
                ),
            )
        },
        bottomBar = {
            ChatInput(
                draft = draft,
                onDraftChange = { draft = it },
                enabled = accepted && !state.offlineMode,
                emojiOpen = emojiOpen,
                onToggleEmoji = {
                    emojiOpen = !emojiOpen
                    if (emojiOpen) {
                        keyboard?.hide()
                        focusManager.clearFocus()
                    }
                },
                onPickEmoji = ::insertEmoji,
                onSend = {
                    val text = draft.text
                    draft = TextFieldValue("")
                    emojiOpen = false
                    repo.sendText(text)
                },
            )
        },
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
        ) {
            if (state.offlineMode) {
                Banner(
                    text = "Sin conexión: los mensajes no se pueden enviar.",
                    color = MaterialTheme.colorScheme.errorContainer,
                )
            }
            if (!accepted) {
                when {
                    incomingRequest != null -> RequestBanner(
                        nickname = incomingRequest.nickname,
                        onAccept = { repo.acceptRequest(peer) },
                        onReject = { repo.rejectRequest(peer) },
                    )
                    outgoingRequest != null -> Banner(
                        text = "Solicitud enviada. Esperando que te acepte…",
                        color = MaterialTheme.colorScheme.secondaryContainer,
                    )
                    else -> Banner(
                        text = "Compartí tu ID y esperá a que te acepten para chatear.",
                        color = MaterialTheme.colorScheme.secondaryContainer,
                    )
                }
            }
            if (state.settings.autoDestruct) {
                Banner(
                    text = "Autodestrucción activa · ${humanSeconds(state.settings.autoDestructSeconds)}",
                    color = MaterialTheme.colorScheme.secondaryContainer,
                )
            }
            if (messages.isEmpty()) {
                EmptyState(
                    title = "Mensajes cifrados de extremo a extremo",
                    subtitle = "Escribí abajo para empezar. Solo vos y $name pueden leerlos.",
                )
            } else {
                LazyColumn(
                    state = listState,
                    modifier = Modifier.weight(1f),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    items(messages, key = { it.id }) { message ->
                        MessageBubble(message = message, now = now)
                    }
                }
            }
        }
    }

    if (showInfo) {
        PeerInfoDialog(peer = peer, state = state, repo = repo, onDismiss = { showInfo = false })
    }
}

@Composable
private fun ChatInput(
    draft: TextFieldValue,
    onDraftChange: (TextFieldValue) -> Unit,
    enabled: Boolean,
    emojiOpen: Boolean,
    onToggleEmoji: () -> Unit,
    onPickEmoji: (String) -> Unit,
    onSend: () -> Unit,
) {
    Surface(color = MaterialTheme.colorScheme.surface) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .imePadding(),
        ) {
            if (emojiOpen) {
                EmojiPicker(onPick = onPickEmoji)
            }
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 8.dp, vertical = 8.dp),
                verticalAlignment = Alignment.Bottom,
            ) {
                IconButton(onClick = onToggleEmoji) {
                    Icon(
                        imageVector = if (emojiOpen) {
                            Icons.Outlined.Keyboard
                        } else {
                            Icons.Outlined.EmojiEmotions
                        },
                        contentDescription = if (emojiOpen) "Teclado" else "Emojis",
                    )
                }
                OutlinedTextField(
                    value = draft,
                    onValueChange = onDraftChange,
                    modifier = Modifier.weight(1f),
                    placeholder = { Text("Mensaje cifrado…") },
                    maxLines = 5,
                    shape = RoundedCornerShape(24.dp),
                    enabled = enabled,
                )
                Spacer(Modifier.width(8.dp))
                FilledIconButton(
                    onClick = onSend,
                    enabled = enabled && draft.text.isNotBlank(),
                    modifier = Modifier.size(52.dp),
                ) {
                    Icon(Icons.AutoMirrored.Filled.Send, contentDescription = "Enviar")
                }
            }
        }
    }
}

@Composable
private fun MessageBubble(message: StoredMessage, now: Double) {
    val mine = message.mine
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = if (mine) Arrangement.End else Arrangement.Start,
    ) {
        BoxWithConstraints {
            // Deja siempre un margen del lado contrario: se distingue de un vistazo
            // quién envía (derecha, color de marca) y quién recibe (izquierda, neutro).
            val bubbleColor = if (mine) {
                MaterialTheme.colorScheme.primary
            } else {
                MaterialTheme.colorScheme.surfaceVariant
            }
            val contentColor = if (mine) {
                MaterialTheme.colorScheme.onPrimary
            } else {
                MaterialTheme.colorScheme.onSurface
            }
            val metaColor = if (mine) {
                MaterialTheme.colorScheme.onPrimary.copy(alpha = 0.7f)
            } else {
                MaterialTheme.colorScheme.onSurfaceVariant
            }
            Surface(
                shape = RoundedCornerShape(
                    topStart = 18.dp,
                    topEnd = 18.dp,
                    bottomStart = if (mine) 18.dp else 4.dp,
                    bottomEnd = if (mine) 4.dp else 18.dp,
                ),
                color = bubbleColor,
                border = if (mine) null else BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                modifier = Modifier.widthIn(max = maxWidth * 0.82f),
            ) {
                Column(Modifier.padding(horizontal = 12.dp, vertical = 8.dp)) {
                    if (message.text.isNotBlank()) {
                        Text(
                            text = message.text,
                            style = MaterialTheme.typography.bodyLarge,
                            color = contentColor,
                        )
                    }
                    Row(
                        modifier = Modifier.align(Alignment.End),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        message.expiresAt?.let { expiresAt ->
                            val remaining = (expiresAt - now).toInt().coerceAtLeast(0)
                            Icon(
                                Icons.Outlined.Timer,
                                contentDescription = "Autodestrucción",
                                modifier = Modifier.size(12.dp),
                                tint = MaterialTheme.colorScheme.error,
                            )
                            Spacer(Modifier.width(2.dp))
                            Text(
                                text = remainingLabel(remaining),
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.error,
                            )
                            Spacer(Modifier.width(6.dp))
                        }
                        Text(
                            text = formatTime(message.ts),
                            style = MaterialTheme.typography.labelSmall,
                            color = metaColor,
                        )
                        if (mine) {
                            Spacer(Modifier.width(4.dp))
                            Icon(
                                imageVector = when {
                                    message.read -> Icons.Filled.DoneAll
                                    message.delivered -> Icons.Filled.DoneAll
                                    else -> Icons.Filled.Check
                                },
                                contentDescription = when {
                                    message.read -> "Leído"
                                    message.delivered -> "Entregado"
                                    else -> "Enviado"
                                },
                                modifier = Modifier.size(14.dp),
                                tint = if (message.read) Cyan else metaColor,
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun RequestBanner(nickname: String, onAccept: () -> Unit, onReject: () -> Unit) {
    Surface(color = MaterialTheme.colorScheme.secondaryContainer) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 6.dp),
        ) {
            Text(
                text = if (nickname.isBlank()) {
                    "Este contacto quiere agregarte."
                } else {
                    "$nickname quiere agregarte."
                },
                style = MaterialTheme.typography.labelMedium,
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.End,
            ) {
                TextButton(onClick = onReject) {
                    Text("Rechazar", color = MaterialTheme.colorScheme.error)
                }
                TextButton(onClick = onAccept) { Text("Aceptar") }
            }
        }
    }
}

@Composable
private fun Banner(text: String, color: androidx.compose.ui.graphics.Color) {
    Surface(color = color) {
        Text(
            text = text,
            style = MaterialTheme.typography.labelMedium,
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 8.dp),
            color = MaterialTheme.colorScheme.onSurface,
        )
    }
}

private fun remainingLabel(seconds: Int): String = when {
    seconds >= 3600 -> "${seconds / 3600} h"
    seconds >= 60 -> "${seconds / 60} min"
    else -> "${seconds} s"
}
