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
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Call
import androidx.compose.material.icons.filled.CallEnd
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material.icons.filled.MicOff
import androidx.compose.material.icons.filled.Videocam
import androidx.compose.material.icons.filled.VideocamOff
import androidx.compose.material3.FilledIconButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import chat.medusa.messenger.call.CallManager
import chat.medusa.messenger.call.CallStatus
import chat.medusa.messenger.call.CallUiState
import org.webrtc.SurfaceViewRenderer

private val AcceptGreen = Color(0xFF22C55E)
private val RejectRed = Color(0xFFEF4444)
private val ControlGray = Color(0xFF2A2A38)

@Composable
fun CallScreen(call: CallUiState, manager: CallManager, displayName: String) {
    BackHandler(enabled = call.status != CallStatus.ENDED) { manager.hangup() }

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(Color.Black)
            .statusBarsPadding()
            .navigationBarsPadding(),
    ) {
        if (call.video && call.status != CallStatus.INCOMING && call.status != CallStatus.ENDED) {
            RemoteVideo(manager = manager, modifier = Modifier.fillMaxSize())
        } else {
            Column(
                modifier = Modifier.fillMaxSize(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center,
            ) {
                Avatar(name = displayName, size = 96.dp)
                Spacer(Modifier.height(16.dp))
                Text(
                    text = displayName,
                    style = MaterialTheme.typography.headlineSmall,
                    color = Color.White,
                )
                Text(
                    text = statusLabel(call),
                    style = MaterialTheme.typography.bodyMedium,
                    color = Color.White.copy(alpha = 0.7f),
                )
            }
        }

        if (call.video && call.status != CallStatus.INCOMING && call.status != CallStatus.ENDED) {
            LocalVideo(
                manager = manager,
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .padding(16.dp)
                    .size(width = 110.dp, height = 150.dp)
                    .clip(RoundedCornerShape(16.dp)),
            )
        }

        Column(
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .fillMaxWidth()
                .padding(bottom = 36.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            if (call.video && call.status != CallStatus.INCOMING) {
                Text(
                    text = displayName,
                    style = MaterialTheme.typography.titleLarge,
                    color = Color.White,
                )
                Text(
                    text = statusLabel(call),
                    style = MaterialTheme.typography.bodySmall,
                    color = Color.White.copy(alpha = 0.7f),
                )
                Spacer(Modifier.height(20.dp))
            }

            when (call.status) {
                CallStatus.INCOMING -> Row(horizontalArrangement = Arrangement.spacedBy(48.dp)) {
                    CallAction(Icons.Filled.CallEnd, "Rechazar", RejectRed) { manager.reject() }
                    CallAction(Icons.Filled.Call, "Aceptar", AcceptGreen) { manager.accept() }
                }

                CallStatus.ENDED -> {
                    Text(
                        text = call.error ?: "Llamada finalizada",
                        style = MaterialTheme.typography.bodyMedium,
                        color = Color.White.copy(alpha = 0.8f),
                    )
                }

                else -> Row(horizontalArrangement = Arrangement.spacedBy(20.dp)) {
                    CallAction(
                        icon = if (call.muted) Icons.Filled.MicOff else Icons.Filled.Mic,
                        label = if (call.muted) "Activar" else "Silenciar",
                        background = ControlGray,
                    ) { manager.toggleMute() }
                    if (call.video) {
                        CallAction(
                            icon = if (call.cameraEnabled) Icons.Filled.Videocam else Icons.Filled.VideocamOff,
                            label = if (call.cameraEnabled) "Cámara" else "Cámara off",
                            background = ControlGray,
                        ) { manager.toggleCamera() }
                    }
                    CallAction(Icons.Filled.CallEnd, "Colgar", RejectRed) { manager.hangup() }
                }
            }
        }
    }
}

@Composable
private fun CallAction(
    icon: ImageVector,
    label: String,
    background: Color,
    onClick: () -> Unit,
) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        FilledIconButton(
            onClick = onClick,
            modifier = Modifier.size(64.dp),
            colors = IconButtonDefaults.filledIconButtonColors(containerColor = background),
        ) {
            Icon(icon, contentDescription = label, modifier = Modifier.size(28.dp), tint = Color.White)
        }
        Spacer(Modifier.height(6.dp))
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall,
            color = Color.White.copy(alpha = 0.8f),
        )
    }
}

@Composable
private fun RemoteVideo(manager: CallManager, modifier: Modifier = Modifier) {
    val egl = manager.eglContext()
    AndroidView(
        factory = { ctx ->
            SurfaceViewRenderer(ctx).apply {
                init(egl, null)
                setEnableHardwareScaler(true)
                setMirror(false)
                manager.attachRemoteRenderer(this)
            }
        },
        modifier = modifier,
        onRelease = { renderer ->
            manager.detachRemoteRenderer(renderer)
            renderer.release()
        },
        update = { },
    )
}

@Composable
private fun LocalVideo(manager: CallManager, modifier: Modifier = Modifier) {
    val egl = manager.eglContext()
    AndroidView(
        factory = { ctx ->
            SurfaceViewRenderer(ctx).apply {
                init(egl, null)
                setEnableHardwareScaler(true)
                setMirror(true)
                manager.attachLocalRenderer(this)
            }
        },
        modifier = modifier,
        onRelease = { renderer ->
            manager.detachLocalRenderer(renderer)
            renderer.release()
        },
        update = { },
    )
}

private fun statusLabel(call: CallUiState): String = when (call.status) {
    CallStatus.OUTGOING -> "Llamando…"
    CallStatus.INCOMING -> if (call.video) "Videollamada entrante" else "Llamada entrante"
    CallStatus.CONNECTING -> "Conectando…"
    CallStatus.ACTIVE -> "En llamada"
    CallStatus.ENDED -> call.error ?: "Llamada finalizada"
    CallStatus.IDLE -> ""
}
