"""Handshake X3DH (Extended Triple Diffie-Hellman).

Deriva un secreto compartido entre iniciador y respondedor usando:
    DH1 = DH(IK_A, SPK_B)
    DH2 = DH(EK_A, IK_B)
    DH3 = DH(EK_A, SPK_B)
    DH4 = DH(EK_A, OTPK_B)   (si hay preclave de un solo uso)

    SK  = HKDF( 0xFF*32 || DH1 || DH2 || DH3 || DH4 )

Referencia: "The X3DH Key Agreement Protocol" (Marlinspike / Perrin).
"""
from __future__ import annotations

from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

from .identity import (
    IdentityKeys,
    PreKeyBundle,
    SignedPreKey,
    raw_private_bytes,
    raw_public_bytes,
    x25519_private,
    x25519_public,
)
from .utils import INFO_X3DH, hkdf


def _dh(priv: bytes, pub: bytes) -> bytes:
    return x25519_private(priv).exchange(x25519_public(pub))


def _derive_shared_secret(dh_parts: list[bytes]) -> bytes:
    prefix = b"\xff" * 32
    return hkdf(prefix + b"".join(dh_parts), salt=b"\x00" * 32, info=INFO_X3DH, length=32)


def initiate(identity: IdentityKeys, bundle: PreKeyBundle) -> tuple[bytes, bytes, bytes]:
    """Lado iniciador (Alice).

    Devuelve (secreto_compartido, clave_efimera_privada, clave_efimera_publica).
    """
    bundle.verify()

    ephemeral = X25519PrivateKey.generate()
    ek_priv = raw_private_bytes(ephemeral)
    ek_pub = raw_public_bytes(ephemeral.public_key())

    dh1 = _dh(identity.dh_priv, bundle.spk_pub)
    dh2 = _dh(ek_priv, bundle.identity_dh_pub)
    dh3 = _dh(ek_priv, bundle.spk_pub)

    parts = [dh1, dh2, dh3]
    if bundle.otpk_pub is not None:
        parts.append(_dh(ek_priv, bundle.otpk_pub))

    return _derive_shared_secret(parts), ek_priv, ek_pub


def respond(
    identity: IdentityKeys,
    signed_prekey: SignedPreKey,
    one_time_prekey_priv: bytes | None,
    initiator_identity_dh_pub: bytes,
    initiator_ephemeral_pub: bytes,
) -> bytes:
    """Lado respondedor (Bob). Devuelve el secreto compartido."""
    dh1 = _dh(signed_prekey.priv, initiator_identity_dh_pub)
    dh2 = _dh(identity.dh_priv, initiator_ephemeral_pub)
    dh3 = _dh(signed_prekey.priv, initiator_ephemeral_pub)

    parts = [dh1, dh2, dh3]
    if one_time_prekey_priv is not None:
        parts.append(_dh(one_time_prekey_priv, initiator_ephemeral_pub))

    return _derive_shared_secret(parts)
