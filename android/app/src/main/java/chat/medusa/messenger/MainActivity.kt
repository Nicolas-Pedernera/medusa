package chat.medusa.messenger

import android.os.Bundle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricPrompt
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import chat.medusa.messenger.call.CallStatus
import chat.medusa.messenger.core.MedusaRepository
import chat.medusa.messenger.core.SessionPhase
import chat.medusa.messenger.ui.AuthScreen
import chat.medusa.messenger.ui.CallScreen
import chat.medusa.messenger.ui.ChatScreen
import chat.medusa.messenger.ui.LockScreen
import chat.medusa.messenger.ui.MainScreen
import chat.medusa.messenger.ui.NoticeDialog
import chat.medusa.messenger.ui.theme.MedusaTheme

class MainActivity : FragmentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val app = application as MedusaApp
        val repo = app.repository
        val lock = app.appLock

        setContent {
            val state by repo.state.collectAsStateWithLifecycle()
            val call by repo.callManager.state.collectAsStateWithLifecycle()
            val locked by lock.locked.collectAsStateWithLifecycle()
            val biometricAvailable = remember {
                BiometricManager.from(this@MainActivity).canAuthenticate(
                    BiometricManager.Authenticators.BIOMETRIC_STRONG or
                        BiometricManager.Authenticators.BIOMETRIC_WEAK,
                ) == BiometricManager.BIOMETRIC_SUCCESS
            }

            LaunchedEffect(state.phase) {
                if (state.phase == SessionPhase.LOCKED) lock.unlock()
            }

            MedusaTheme(theme = state.theme) {
                val snackbar = remember { SnackbarHostState() }
                LaunchedEffect(state.error) {
                    val error = state.error
                    if (error != null) {
                        snackbar.showSnackbar(error)
                        repo.dismissError()
                    }
                }

                Box(Modifier.fillMaxSize()) {
                    when {
                        state.phase == SessionPhase.UNLOCKED && locked -> LockScreen(
                            lock = lock,
                            biometricAvailable = biometricAvailable && lock.biometricEnabled,
                            onBiometric = { promptBiometric { lock.unlock() } },
                        )
                        state.phase == SessionPhase.LOCKED -> AuthScreen(repo, state)
                        state.openPeer != null -> ChatScreen(repo, state, state.openPeer!!)
                        else -> MainScreen(repo, state, lock)
                    }

                    if (call.status != CallStatus.IDLE) {
                        CallScreen(
                            call = call,
                            manager = repo.callManager,
                            displayName = state.displayNames[call.peer]
                                ?: MedusaRepository.formatUserId(call.peer),
                        )
                    }

                    SnackbarHost(
                        hostState = snackbar,
                        modifier = Modifier
                            .align(Alignment.BottomCenter)
                            .navigationBarsPadding(),
                    )
                    if (state.busy) {
                        LinearProgressIndicator(
                            modifier = Modifier
                                .fillMaxWidth()
                                .statusBarsPadding()
                                .align(Alignment.TopCenter),
                        )
                    }
                }

                state.notice?.let { notice ->
                    NoticeDialog(message = notice, onDismiss = { repo.dismissNotice() })
                }
            }
        }
    }

    override fun onStop() {
        super.onStop()
        val app = application as MedusaApp
        if (app.repository.state.value.phase == SessionPhase.UNLOCKED) {
            app.appLock.lock()
        }
    }

    private fun promptBiometric(onSuccess: () -> Unit) {
        val prompt = BiometricPrompt(
            this,
            ContextCompat.getMainExecutor(this),
            object : BiometricPrompt.AuthenticationCallback() {
                override fun onAuthenticationSucceeded(
                    result: BiometricPrompt.AuthenticationResult,
                ) {
                    onSuccess()
                }
            },
        )
        val info = BiometricPrompt.PromptInfo.Builder()
            .setTitle("Desbloquear Medusa")
            .setSubtitle("Usá tu huella digital")
            .setNegativeButtonText("Usar código")
            .setAllowedAuthenticators(
                BiometricManager.Authenticators.BIOMETRIC_STRONG or
                    BiometricManager.Authenticators.BIOMETRIC_WEAK,
            )
            .build()
        prompt.authenticate(info)
    }
}
