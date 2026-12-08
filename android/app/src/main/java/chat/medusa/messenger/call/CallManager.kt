package chat.medusa.messenger.call

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioManager
import androidx.core.content.ContextCompat
import java.util.UUID
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import org.webrtc.Camera2Enumerator
import org.webrtc.CameraVideoCapturer
import org.webrtc.DataChannel
import org.webrtc.DefaultVideoDecoderFactory
import org.webrtc.DefaultVideoEncoderFactory
import org.webrtc.EglBase
import org.webrtc.IceCandidate
import org.webrtc.MediaConstraints
import org.webrtc.MediaStream
import org.webrtc.MediaStreamTrack
import org.webrtc.PeerConnection
import org.webrtc.PeerConnectionFactory
import org.webrtc.RtpReceiver
import org.webrtc.SdpObserver
import org.webrtc.SessionDescription
import org.webrtc.SurfaceTextureHelper
import org.webrtc.SurfaceViewRenderer
import org.webrtc.VideoSource
import org.webrtc.VideoTrack

/**
 * Llamadas y videollamadas 1:1 con WebRTC.
 *
 * La señalización (offer/answer/ICE/hangup) viaja cifrada de extremo a extremo
 * dentro de un sobre normal del chat: el servidor nunca ve que hay una llamada.
 * El audio y el video van directo entre los dispositivos (P2P).
 */
class CallManager(
    private val context: Context,
    private val sendSignal: (peer: String, signal: JsonObject) -> Unit,
) {
    companion object {
        // STUN público para descubrir la IP externa. Para producción conviene
        // self-hostear coturn y cambiarlo (evita depender de Google).
        private const val ICE_SERVER = "stun:stun.l.google.com:19302"
    }

    private val _state = MutableStateFlow(CallUiState())
    val state: StateFlow<CallUiState> = _state.asStateFlow()

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private val eglBase: EglBase = EglBase.create()
    private val audioManager = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager

    private var factory: PeerConnectionFactory? = null
    private var peerConnection: PeerConnection? = null
    private var audioTrack: org.webrtc.AudioTrack? = null
    private var videoTrack: VideoTrack? = null
    private var videoSource: VideoSource? = null
    private var videoCapturer: CameraVideoCapturer? = null
    private var surfaceTextureHelper: SurfaceTextureHelper? = null
    private var remoteVideoTrack: VideoTrack? = null
    private var localRenderer: SurfaceViewRenderer? = null
    private var remoteRenderer: SurfaceViewRenderer? = null
    private val pendingCandidates = mutableListOf<IceCandidate>()
    private var remoteDescriptionSet = false
    private var pendingOfferSdp: String? = null
    private var timeoutJob: Job? = null

    fun eglContext(): EglBase.Context = eglBase.eglBaseContext

    fun startCall(peer: String, video: Boolean) {
        if (_state.value.status != CallStatus.IDLE) return
        if (!hasPermissions(video)) {
            showTransientError("Faltan permisos de micrófono o cámara.")
            return
        }
        val callId = UUID.randomUUID().toString()
        _state.value = CallUiState(
            status = CallStatus.OUTGOING,
            peer = peer,
            video = video,
            callId = callId,
        )
        enterCommunicationMode(video)
        ensureFactory()
        createPeerConnection(peer, video)

        peerConnection?.createOffer(object : SdpObserverAdapter() {
            override fun onCreateSuccess(desc: SessionDescription?) {
                if (desc == null) return
                peerConnection?.setLocalDescription(SdpObserverAdapter(), desc)
                sendSignal(
                    peer,
                    CallSignal("offer", callId, video, sdp = desc.description).toJson(),
                )
            }

            override fun onCreateFailure(error: String?) {
                finish("No se pudo iniciar la llamada")
            }
        }, mediaConstraints(video))
        startTimeout()
    }

    fun onSignal(peer: String, data: JsonObject) {
        val signal = CallSignal.fromJson(data) ?: return
        val current = _state.value
        when (signal.type) {
            "offer" -> {
                if (current.status != CallStatus.IDLE) {
                    sendSignal(
                        peer,
                        CallSignal("busy", signal.callId, signal.video).toJson(),
                    )
                    return
                }
                pendingOfferSdp = signal.sdp
                _state.value = CallUiState(
                    status = CallStatus.INCOMING,
                    peer = peer,
                    video = signal.video,
                    callId = signal.callId,
                )
                startTimeout()
            }

            "answer" -> {
                if (current.status != CallStatus.OUTGOING || signal.callId != current.callId) return
                timeoutJob?.cancel()
                _state.value = current.copy(status = CallStatus.CONNECTING)
                val sdp = signal.sdp ?: return
                peerConnection?.setRemoteDescription(
                    SdpObserverAdapter(),
                    SessionDescription(SessionDescription.Type.ANSWER, sdp),
                )
                remoteDescriptionSet = true
                flushCandidates()
            }

            "ice" -> {
                val candidate = signal.candidate ?: return
                val ice = IceCandidate(signal.sdpMid ?: "", signal.sdpMLineIndex ?: 0, candidate)
                if (remoteDescriptionSet) {
                    peerConnection?.addIceCandidate(ice)
                } else {
                    pendingCandidates.add(ice)
                }
            }

            "hangup" -> if (signal.callId == current.callId) finish("Llamada finalizada")

            "reject" -> if (signal.callId == current.callId) finish("Llamada rechazada")

            "busy" -> if (signal.callId == current.callId) finish("El contacto está en otra llamada")
        }
    }

    fun accept() {
        val current = _state.value
        if (current.status != CallStatus.INCOMING) return
        val sdp = pendingOfferSdp ?: return
        if (!hasPermissions(current.video)) {
            finish("Faltan permisos de micrófono o cámara.")
            return
        }
        enterCommunicationMode(current.video)
        ensureFactory()
        createPeerConnection(current.peer, current.video)
        peerConnection?.setRemoteDescription(
            SdpObserverAdapter(),
            SessionDescription(SessionDescription.Type.OFFER, sdp),
        )
        remoteDescriptionSet = true
        flushCandidates()
        _state.value = current.copy(status = CallStatus.CONNECTING)

        peerConnection?.createAnswer(object : SdpObserverAdapter() {
            override fun onCreateSuccess(desc: SessionDescription?) {
                if (desc == null) return
                peerConnection?.setLocalDescription(SdpObserverAdapter(), desc)
                sendSignal(
                    current.peer,
                    CallSignal("answer", current.callId, current.video, sdp = desc.description)
                        .toJson(),
                )
            }

            override fun onCreateFailure(error: String?) {
                finish("No se pudo contestar")
            }
        }, mediaConstraints(current.video))
    }

    fun reject() {
        val current = _state.value
        if (current.status != CallStatus.INCOMING) return
        sendSignal(current.peer, CallSignal("reject", current.callId, current.video).toJson())
        finish()
    }

    fun hangup() {
        val current = _state.value
        if (current.status == CallStatus.IDLE || current.status == CallStatus.ENDED) return
        sendSignal(current.peer, CallSignal("hangup", current.callId, current.video).toJson())
        finish()
    }

    fun toggleMute() {
        val muted = !_state.value.muted
        audioTrack?.setEnabled(!muted)
        _state.value = _state.value.copy(muted = muted)
    }

    fun toggleCamera() {
        val enabled = !_state.value.cameraEnabled
        videoTrack?.setEnabled(enabled)
        _state.value = _state.value.copy(cameraEnabled = enabled)
    }

    // --- video -------------------------------------------------------------

    fun attachLocalRenderer(renderer: SurfaceViewRenderer) {
        localRenderer = renderer
        videoTrack?.addSink(renderer)
    }

    fun detachLocalRenderer(renderer: SurfaceViewRenderer) {
        videoTrack?.removeSink(renderer)
        if (localRenderer === renderer) localRenderer = null
    }

    fun attachRemoteRenderer(renderer: SurfaceViewRenderer) {
        remoteRenderer = renderer
        remoteVideoTrack?.addSink(renderer)
    }

    fun detachRemoteRenderer(renderer: SurfaceViewRenderer) {
        remoteVideoTrack?.removeSink(renderer)
        if (remoteRenderer === renderer) remoteRenderer = null
    }

    // --- interno -----------------------------------------------------------

    private fun ensureFactory() {
        if (factory != null) return
        PeerConnectionFactory.initialize(
            PeerConnectionFactory.InitializationOptions.builder(context)
                .createInitializationOptions(),
        )
        factory = PeerConnectionFactory.builder()
            .setVideoEncoderFactory(
                DefaultVideoEncoderFactory(eglBase.eglBaseContext, true, true),
            )
            .setVideoDecoderFactory(DefaultVideoDecoderFactory(eglBase.eglBaseContext))
            .createPeerConnectionFactory()
    }

    private fun createPeerConnection(peer: String, video: Boolean) {
        val config = PeerConnection.RTCConfiguration(
            listOf(PeerConnection.IceServer.builder(ICE_SERVER).createIceServer()),
        ).apply {
            sdpSemantics = PeerConnection.SdpSemantics.UNIFIED_PLAN
            iceTransportsType = PeerConnection.IceTransportsType.ALL
        }

        peerConnection = factory?.createPeerConnection(
            config,
            object : PeerConnection.Observer {
                override fun onSignalingChange(state: PeerConnection.SignalingState?) = Unit

                override fun onIceConnectionChange(state: PeerConnection.IceConnectionState?) {
                    if (state == PeerConnection.IceConnectionState.FAILED) {
                        finish("Se perdió la conexión")
                    }
                }

                override fun onIceConnectionReceivingChange(receiving: Boolean) = Unit

                override fun onIceGatheringChange(state: PeerConnection.IceGatheringState?) = Unit

                override fun onIceCandidate(candidate: IceCandidate?) {
                    if (candidate == null) return
                    sendSignal(
                        peer,
                        CallSignal(
                            type = "ice",
                            callId = _state.value.callId,
                            candidate = candidate.sdp,
                            sdpMid = candidate.sdpMid,
                            sdpMLineIndex = candidate.sdpMLineIndex,
                        ).toJson(),
                    )
                }

                override fun onIceCandidatesRemoved(candidates: Array<out IceCandidate>?) = Unit

                override fun onAddStream(stream: MediaStream?) = Unit

                override fun onRemoveStream(stream: MediaStream?) = Unit

                override fun onDataChannel(channel: DataChannel?) = Unit

                override fun onRenegotiationNeeded() = Unit

                override fun onAddTrack(receiver: RtpReceiver?, streams: Array<out MediaStream>?) {
                    handleRemoteTrack(receiver?.track())
                }

                override fun onConnectionChange(state: PeerConnection.PeerConnectionState?) {
                    when (state) {
                        PeerConnection.PeerConnectionState.CONNECTED -> {
                            timeoutJob?.cancel()
                            if (_state.value.status != CallStatus.ENDED) {
                                _state.value = _state.value.copy(status = CallStatus.ACTIVE)
                            }
                        }
                        PeerConnection.PeerConnectionState.FAILED -> finish("Se perdió la conexión")
                        else -> Unit
                    }
                }
            },
        )

        audioTrack = factory?.createAudioTrack(
            "audio0",
            factory?.createAudioSource(MediaConstraints()),
        )
        audioTrack?.let { peerConnection?.addTrack(it) }

        if (video) startVideoCapture()
    }

    private fun handleRemoteTrack(track: MediaStreamTrack?) {
        val video = track as? VideoTrack ?: return
        remoteVideoTrack = video
        remoteRenderer?.let { video.addSink(it) }
    }

    private fun startVideoCapture() {
        if (videoCapturer != null) return
        val enumerator = Camera2Enumerator(context)
        val device = enumerator.deviceNames.firstOrNull { enumerator.isFrontFacing(it) }
            ?: enumerator.deviceNames.firstOrNull()
            ?: return
        val capturer = enumerator.createCapturer(device, null) ?: return
        videoCapturer = capturer

        val helper = SurfaceTextureHelper.create("CaptureThread", eglBase.eglBaseContext)
        surfaceTextureHelper = helper
        val source = factory?.createVideoSource(capturer.isScreencast) ?: return
        videoSource = source
        capturer.initialize(helper, context, source.capturerObserver)
        try {
            capturer.startCapture(1280, 720, 30)
        } catch (_: InterruptedException) {
            return
        }
        val track = factory?.createVideoTrack("video0", source) ?: return
        videoTrack = track
        peerConnection?.addTrack(track)
        localRenderer?.let { track.addSink(it) }
    }

    private fun flushCandidates() {
        pendingCandidates.forEach { peerConnection?.addIceCandidate(it) }
        pendingCandidates.clear()
    }

    private fun mediaConstraints(video: Boolean): MediaConstraints =
        MediaConstraints().apply {
            mandatory.add(MediaConstraints.KeyValuePair("OfferToReceiveAudio", "true"))
            mandatory.add(MediaConstraints.KeyValuePair("OfferToReceiveVideo", video.toString()))
        }

    private fun hasPermissions(video: Boolean): Boolean {
        val mic = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.RECORD_AUDIO,
        ) == PackageManager.PERMISSION_GRANTED
        val camera = !video || ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.CAMERA,
        ) == PackageManager.PERMISSION_GRANTED
        return mic && camera
    }

    private fun enterCommunicationMode(video: Boolean) {
        audioManager.mode = AudioManager.MODE_IN_COMMUNICATION
        audioManager.isSpeakerphoneOn = video
    }

    private fun restoreAudio() {
        audioManager.mode = AudioManager.MODE_NORMAL
        audioManager.isSpeakerphoneOn = false
    }

    private fun startTimeout() {
        timeoutJob?.cancel()
        timeoutJob = scope.launch {
            delay(45_000)
            val current = _state.value
            if (current.status == CallStatus.OUTGOING || current.status == CallStatus.CONNECTING) {
                sendSignal(current.peer, CallSignal("hangup", current.callId).toJson())
                finish("Sin respuesta")
            } else if (current.status == CallStatus.INCOMING) {
                finish("Llamada perdida")
            }
        }
    }

    private fun showTransientError(message: String) {
        _state.value = CallUiState(error = message)
        scope.launch {
            delay(3000)
            if (_state.value.status == CallStatus.IDLE) _state.value = CallUiState()
        }
    }

    private fun finish(reason: String? = null) {
        val current = _state.value
        if (current.status == CallStatus.IDLE) return
        timeoutJob?.cancel()
        timeoutJob = null
        cleanupMedia()
        restoreAudio()
        _state.value = current.copy(status = CallStatus.ENDED, error = reason)
        scope.launch {
            delay(1800)
            if (_state.value.status == CallStatus.ENDED) _state.value = CallUiState()
        }
    }

    private fun cleanupMedia() {
        try {
            videoCapturer?.stopCapture()
        } catch (_: InterruptedException) {
            // se ignora al cerrar
        }
        videoCapturer?.dispose()
        videoCapturer = null
        surfaceTextureHelper?.dispose()
        surfaceTextureHelper = null
        videoTrack?.dispose()
        videoTrack = null
        videoSource?.dispose()
        videoSource = null
        audioTrack?.dispose()
        audioTrack = null
        remoteVideoTrack = null
        peerConnection?.close()
        peerConnection?.dispose()
        peerConnection = null
        pendingCandidates.clear()
        remoteDescriptionSet = false
        pendingOfferSdp = null
    }
}

private open class SdpObserverAdapter : SdpObserver {
    override fun onCreateSuccess(desc: SessionDescription?) = Unit
    override fun onSetSuccess() = Unit
    override fun onCreateFailure(error: String?) = Unit
    override fun onSetFailure(error: String?) = Unit
}
