"""Sobres (envelopes) cifrados listos para enviar por la red.

Un sobre contiene únicamente material cifrado y metadatos mínimos:

    {
      "v": 2,
      "type": "prekey" | "normal",
      "sender": "123456789",
      "recipient": "987654321",
      "header": {"dh": <b64>, "pn": int, "n": int},
      "x3dh": {...} | null,          # solo en el primer mensaje
      "ttl": int | null,             # segundos de autodestrucción
      "nonce": <b64>,
      "ciphertext": <b64>
    }

Los datos asociados (AD) de AES-GCM autentican remitente, destinatario, header,
bloque X3DH y TTL, de modo que el servidor no puede alterarlos sin romper el
descifrado.
"""
from __future__ import annotations

import json

from .identity import (
    IdentityKeys,
    OneTimePreKey,
    PreKeyBundle,
    SignedPreKey,
)
from .ratchet import DoubleRatchet
from .utils import b64d, b64e
from .x3dh import initiate, respond

ENVELOPE_VERSION = 2


class SessionError(Exception):
    """Error al abrir o crear una sesión."""


class IdentityChangedError(SessionError):
    """La clave de identidad del contacto cambió (posible MITM)."""


def _ad_bytes(
    sender: str,
    recipient: str,
    header: dict,
    x3dh: dict | None,
    ttl: int | None,
) -> bytes:
    payload = {
        "v": ENVELOPE_VERSION,
        "sender": sender,
        "recipient": recipient,
        "header": header,
        "x3dh": x3dh,
        "ttl": ttl,
    }
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def _ad_builder(sender: str, recipient: str, x3dh: dict | None, ttl: int | None):
    def build(header: dict) -> bytes:
        return _ad_bytes(sender, recipient, header, x3dh, ttl)

    return build


def _encode_text(plaintext: str | bytes) -> bytes:
    return plaintext.encode("utf-8") if isinstance(plaintext, str) else plaintext


def _make_envelope(
    msg_type: str,
    sender: str,
    recipient: str,
    header: dict,
    x3dh: dict | None,
    nonce: bytes,
    ciphertext: bytes,
    ttl: int | None,
) -> dict:
    return {
        "v": ENVELOPE_VERSION,
        "type": msg_type,
        "sender": sender,
        "recipient": recipient,
        "header": header,
        "x3dh": x3dh,
        "ttl": ttl,
        "nonce": b64e(nonce),
        "ciphertext": b64e(ciphertext),
    }


def encrypt_first(
    sender: str,
    recipient: str,
    identity: IdentityKeys,
    bundle: PreKeyBundle,
    plaintext: str | bytes,
    ttl: int | None = None,
) -> tuple[dict, DoubleRatchet]:
    """Crea una sesión nueva con X3DH y cifra el primer mensaje."""
    if bundle.user_id != recipient:
        raise SessionError("el bundle no corresponde al destinatario")

    shared, _ek_priv, ek_pub = initiate(identity, bundle)
    ratchet = DoubleRatchet.initiator(shared, bundle.spk_pub)

    x3dh_info = {
        "ik_dh": b64e(identity.dh_pub),
        "ik_sign": b64e(identity.sign_pub),
        "ek": b64e(ek_pub),
        "spk_id": bundle.spk_id,
        "opk_id": bundle.otpk_id,
    }
    header, nonce, ciphertext = ratchet.encrypt(
        _encode_text(plaintext), _ad_builder(sender, recipient, x3dh_info, ttl)
    )
    envelope = _make_envelope(
        "prekey", sender, recipient, header, x3dh_info, nonce, ciphertext, ttl
    )
    return envelope, ratchet


def encrypt_next(
    sender: str,
    recipient: str,
    ratchet: DoubleRatchet,
    plaintext: str | bytes,
    ttl: int | None = None,
) -> dict:
    """Cifra un mensaje dentro de una sesión ya establecida."""
    header, nonce, ciphertext = ratchet.encrypt(
        _encode_text(plaintext), _ad_builder(sender, recipient, None, ttl)
    )
    return _make_envelope(
        "normal", sender, recipient, header, None, nonce, ciphertext, ttl
    )


def decrypt_first(
    envelope: dict,
    identity: IdentityKeys,
    signed_prekey: SignedPreKey,
    one_time_prekey: OneTimePreKey | None,
) -> tuple[str, DoubleRatchet, tuple[bytes, bytes]]:
    """Abre un mensaje de tipo ``prekey`` y devuelve la sesión recién creada."""
    x3dh_info = envelope.get("x3dh")
    if not x3dh_info:
        raise SessionError("falta el bloque X3DH en el mensaje inicial")

    if int(x3dh_info["spk_id"]) != signed_prekey.id:
        raise SessionError("la preclave firmada usada ya no está disponible")

    used_opk_id = x3dh_info.get("opk_id")
    if used_opk_id is not None and (
        one_time_prekey is None or one_time_prekey.id != int(used_opk_id)
    ):
        raise SessionError("falta la preclave de un solo uso indicada")

    shared = respond(
        identity=identity,
        signed_prekey=signed_prekey,
        one_time_prekey_priv=one_time_prekey.priv if one_time_prekey else None,
        initiator_identity_dh_pub=b64d(x3dh_info["ik_dh"]),
        initiator_ephemeral_pub=b64d(x3dh_info["ek"]),
    )

    ratchet = DoubleRatchet.responder(shared, signed_prekey.priv, signed_prekey.pub)
    plaintext = decrypt_existing(envelope, ratchet)
    identity_pair = (b64d(x3dh_info["ik_dh"]), b64d(x3dh_info["ik_sign"]))
    return plaintext, ratchet, identity_pair


def decrypt_existing(envelope: dict, ratchet: DoubleRatchet) -> str:
    """Descifra un mensaje usando la sesión existente (muta el ratchet)."""
    ad = _ad_bytes(
        envelope["sender"],
        envelope["recipient"],
        envelope["header"],
        envelope.get("x3dh"),
        envelope.get("ttl"),
    )
    raw = ratchet.decrypt(
        envelope["header"], b64d(envelope["nonce"]), b64d(envelope["ciphertext"]), ad
    )
    return raw.decode("utf-8")


def validate_envelope(envelope: dict) -> None:
    required = {"type", "sender", "recipient", "header", "nonce", "ciphertext"}
    missing = required - set(envelope)
    if missing:
        raise SessionError(f"sobre incompleto: faltan {sorted(missing)}")
    if envelope["type"] not in {"prekey", "normal"}:
        raise SessionError("tipo de sobre inválido")
    if int(envelope.get("v", 0)) != ENVELOPE_VERSION:
        raise SessionError("versión de sobre no soportada")
    if envelope["type"] == "prekey" and not envelope.get("x3dh"):
        raise SessionError("mensaje prekey sin bloque X3DH")
    ttl = envelope.get("ttl")
    if ttl is not None and (
        not isinstance(ttl, int) or isinstance(ttl, bool) or ttl <= 0
    ):
        raise SessionError("TTL de autodestrucción inválido")
