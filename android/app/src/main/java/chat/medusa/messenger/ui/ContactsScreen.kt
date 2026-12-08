package chat.medusa.messenger.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.ChatBubbleOutline
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import chat.medusa.messenger.core.MedusaRepository
import chat.medusa.messenger.core.UiState
import chat.medusa.messenger.data.ContactRequest

@Composable
fun ContactsScreen(
    repo: MedusaRepository,
    state: UiState,
    onOpenChat: (String) -> Unit,
) {
    var infoPeer by remember { mutableStateOf<String?>(null) }
    val incoming = state.requests.filter { it.direction == "in" && it.status == "pending" }
    val outgoing = state.requests.filter { it.direction == "out" && it.status == "pending" }

    if (state.contacts.isEmpty() && incoming.isEmpty() && outgoing.isEmpty()) {
        EmptyState(
            title = "Sin contactos",
            subtitle = "Compartí tu ID y agregá a alguien con su ID de 10 dígitos. " +
                "La otra persona tiene que aceptar la solicitud. No existe un " +
                "directorio público: solo podés hablar con quien conozcas.",
        )
    } else {
        LazyColumn(modifier = Modifier.fillMaxSize()) {
            if (incoming.isNotEmpty()) {
                item { SectionHeader("Solicitudes recibidas") }
                items(incoming, key = { "in-${it.peer}" }) { request ->
                    IncomingRequestRow(
                        request = request,
                        onAccept = { repo.acceptRequest(request.peer) },
                        onReject = { repo.rejectRequest(request.peer) },
                    )
                }
            }
            if (outgoing.isNotEmpty()) {
                item { SectionHeader("Solicitudes enviadas") }
                items(outgoing, key = { "out-${it.peer}" }) { request ->
                    OutgoingRequestRow(request)
                }
            }
            if (state.contacts.isNotEmpty()) {
                item { SectionHeader("Contactos") }
                items(state.contacts, key = { it }) { peer ->
                    ContactRow(
                        peer = peer,
                        state = state,
                        onClick = { onOpenChat(peer) },
                        onInfo = { infoPeer = peer },
                    )
                    HorizontalDivider(
                        color = MaterialTheme.colorScheme.outlineVariant,
                        modifier = Modifier.padding(start = 84.dp),
                    )
                }
            }
        }
    }

    infoPeer?.let { peer ->
        PeerInfoDialog(
            peer = peer,
            state = state,
            repo = repo,
            onDismiss = { infoPeer = null },
        )
    }
}

@Composable
private fun IncomingRequestRow(
    request: ContactRequest,
    onAccept: () -> Unit,
    onReject: () -> Unit,
) {
    val name = request.nickname.ifBlank { formatId(request.peer) }
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Avatar(name = name, size = 48.dp)
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(
                text = name,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                text = "Quiere agregarte · ${formatId(request.peer)}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        TextButton(onClick = onAccept) { Text("Aceptar") }
        TextButton(onClick = onReject) {
            Text("Rechazar", color = MaterialTheme.colorScheme.error)
        }
    }
}

@Composable
private fun OutgoingRequestRow(request: ContactRequest) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Avatar(name = formatId(request.peer), size = 48.dp)
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(
                text = formatId(request.peer),
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            Text(
                text = "Esperando que acepte…",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun ContactRow(
    peer: String,
    state: UiState,
    onClick: () -> Unit,
    onInfo: () -> Unit,
) {
    val name = state.displayNames[peer] ?: formatId(peer)
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .padding(horizontal = 16.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Avatar(name = name, size = 52.dp, online = state.peerOnline[peer] == true)
        Spacer(Modifier.width(12.dp))
        Column(modifier = Modifier.weight(1f)) {
            Text(
                text = name,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                text = formatId(peer),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        IconButton(onClick = onClick) {
            Icon(Icons.Outlined.ChatBubbleOutline, contentDescription = "Abrir chat")
        }
        IconButton(onClick = onInfo) {
            Icon(Icons.Outlined.Info, contentDescription = "Información")
        }
    }
}
