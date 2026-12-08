package chat.medusa.messenger.crypto

/**
 * Handshake X3DH (Extended Triple Diffie-Hellman).
 *
 *     DH1 = DH(IK_A, SPK_B)
 *     DH2 = DH(EK_A, IK_B)
 *     DH3 = DH(EK_A, SPK_B)
 *     DH4 = DH(EK_A, OTPK_B)   (si hay preclave de un solo uso)
 *
 *     SK  = HKDF( 0xFF*32 || DH1 || DH2 || DH3 || DH4 )
 */
object X3dh {
    data class InitiateResult(
        val sharedSecret: ByteArray,
        val ephemeralPriv: ByteArray,
        val ephemeralPub: ByteArray,
    )

    private fun deriveSharedSecret(dhParts: List<ByteArray>): ByteArray {
        val prefix = ByteArray(32) { 0xFF.toByte() }
        val ikm = prefix + dhParts.reduce { acc, part -> acc + part }
        return CryptoUtils.hkdf(
            ikm = ikm,
            salt = ByteArray(32),
            info = CryptoUtils.INFO_X3DH,
            length = 32,
        )
    }

    /** Lado iniciador (Alice). */
    fun initiate(identity: IdentityKeys, bundle: PreKeyBundle): InitiateResult {
        bundle.verify()
        val ephemeral = generateX25519()
        val dh1 = x25519Agreement(identity.dhPriv, bundle.spkPub)
        val dh2 = x25519Agreement(ephemeral.priv, bundle.identityDhPub)
        val dh3 = x25519Agreement(ephemeral.priv, bundle.spkPub)
        val parts = mutableListOf(dh1, dh2, dh3)
        bundle.otpkPub?.let { parts += x25519Agreement(ephemeral.priv, it) }
        return InitiateResult(deriveSharedSecret(parts), ephemeral.priv, ephemeral.pub)
    }

    /** Lado respondedor (Bob). */
    fun respond(
        identity: IdentityKeys,
        signedPreKey: SignedPreKey,
        oneTimePrekeyPriv: ByteArray?,
        initiatorIdentityDhPub: ByteArray,
        initiatorEphemeralPub: ByteArray,
    ): ByteArray {
        val dh1 = x25519Agreement(signedPreKey.priv, initiatorIdentityDhPub)
        val dh2 = x25519Agreement(identity.dhPriv, initiatorEphemeralPub)
        val dh3 = x25519Agreement(signedPreKey.priv, initiatorEphemeralPub)
        val parts = mutableListOf(dh1, dh2, dh3)
        if (oneTimePrekeyPriv != null) {
            parts += x25519Agreement(oneTimePrekeyPriv, initiatorEphemeralPub)
        }
        return deriveSharedSecret(parts)
    }
}
