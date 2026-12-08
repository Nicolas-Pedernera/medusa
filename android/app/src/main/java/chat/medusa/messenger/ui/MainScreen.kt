package chat.medusa.messenger.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.outlined.Forum
import androidx.compose.material.icons.outlined.People
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import chat.medusa.messenger.R
import chat.medusa.messenger.core.MedusaRepository
import chat.medusa.messenger.core.UiState
import chat.medusa.messenger.net.ConnectionState
import chat.medusa.messenger.security.AppLock

private data class Tab(val label: String, val icon: @Composable () -> Unit)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MainScreen(repo: MedusaRepository, state: UiState, lock: AppLock) {
    var tab by rememberSaveable { mutableIntStateOf(0) }
    var showAdd by remember { mutableStateOf(false) }
    var addForChat by remember { mutableStateOf(true) }
    val tabs = listOf(
        Tab("Chats") { Icon(Icons.Outlined.Forum, contentDescription = null) },
        Tab("Contactos") { Icon(Icons.Outlined.People, contentDescription = null) },
        Tab("Ajustes") { Icon(Icons.Outlined.Settings, contentDescription = null) },
    )

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                title = {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Image(
                            painter = painterResource(R.drawable.logo),
                            contentDescription = null,
                            modifier = Modifier.size(36.dp),
                        )
                        androidx.compose.foundation.layout.Spacer(Modifier.width(10.dp))
                        Column {
                            Text(
                                text = "Medusa",
                                style = MaterialTheme.typography.titleLarge,
                                fontWeight = FontWeight.Bold,
                            )
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                ConnectionDot(online = state.connection == ConnectionState.ONLINE)
                                androidx.compose.foundation.layout.Spacer(Modifier.width(6.dp))
                                Text(
                                    text = connectionLabel(state),
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.background,
                ),
            )
        },
        bottomBar = {
            NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
                tabs.forEachIndexed { index, item ->
                    NavigationBarItem(
                        selected = tab == index,
                        onClick = { tab = index },
                        icon = item.icon,
                        label = { Text(item.label) },
                    )
                }
            }
        },
        floatingActionButton = {
            if (tab < 2) {
                FloatingActionButton(
                    onClick = {
                        addForChat = tab == 0
                        showAdd = true
                    },
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary,
                ) {
                    Icon(Icons.Filled.Add, contentDescription = "Agregar")
                }
            }
        },
    ) { padding ->
        Column(Modifier.padding(padding)) {
            when (tab) {
                0 -> ChatsScreen(
                    state = state,
                    onOpenChat = { peer ->
                        repo.openChat(peer)
                    },
                )
                1 -> ContactsScreen(
                    repo = repo,
                    state = state,
                    onOpenChat = { peer -> repo.openChat(peer) },
                )
                else -> SettingsScreen(repo = repo, state = state, lock = lock)
            }
        }
    }

    if (showAdd) {
        AddContactDialog(
            startChat = addForChat,
            repo = repo,
            onDismiss = { showAdd = false },
        )
    }
}

private fun connectionLabel(state: UiState): String = when {
    state.offlineMode -> "sin conexión · solo lectura"
    state.connection == ConnectionState.ONLINE -> "en línea"
    state.connection == ConnectionState.CONNECTING -> "conectando…"
    else -> "reconectando…"
}
