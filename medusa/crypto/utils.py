"""Utilidades criptográficas compartidas."""
from __future__ import annotations

import base64
import hashlib
import os

from cryptography.hazmat.primitives import hashes, hmac
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

# Constantes de dominio: evitan reutilizar material de claves entre propósitos.
# Identificadores del protocolo y del formato en disco.
# NO cambiar: las bóvedas y sesiones existentes dejarían de poder abrirse.
INFO_X3DH = b"SecureMsg-X3DH-v1"
INFO_RATCHET = b"SecureMsg-Ratchet-RK-v1"
INFO_VAULT = b"SecureMsg-Vault-v1"


def b64e(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64d(data: str) -> bytes:
    return base64.b64decode(data.encode("ascii"))


def hkdf(ikm: bytes, salt: bytes, info: bytes, length: int = 32) -> bytes:
    """HKDF-SHA256."""
    return HKDF(
        algorithm=hashes.SHA256(),
        length=length,
        salt=salt,
        info=info,
    ).derive(ikm)


def hmac_sha256(key: bytes, data: bytes) -> bytes:
    h = hmac.HMAC(key, hashes.SHA256())
    h.update(data)
    return h.finalize()


def random_bytes(n: int) -> bytes:
    return os.urandom(n)


def fingerprint(*public_keys: bytes) -> str:
    """Huella legible de una identidad (para verificación manual / TOFU)."""
    digest = hashlib.sha256()
    for key in public_keys:
        digest.update(len(key).to_bytes(2, "big"))
        digest.update(key)
    raw = digest.hexdigest()[:32].upper()
    return " ".join(raw[i : i + 4] for i in range(0, len(raw), 4))
