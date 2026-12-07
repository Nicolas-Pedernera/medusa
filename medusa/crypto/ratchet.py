"""Double Ratchet (Signal).

Combina un ratchet Diffie-Hellman (X25519) con un ratchet simétrico (HMAC-SHA256)
para derivar una clave distinta por mensaje, aportar forward secrecy y tolerar
mensajes fuera de orden o perdidos.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .identity import (
    raw_private_bytes,
    raw_public_bytes,
    x25519_private,
    x25519_public,
)
from .utils import INFO_RATCHET, b64d, b64e, hkdf, hmac_sha256

MAX_SKIP = 1000
MAX_SKIPPED_TOTAL = 2000


class RatchetError(Exception):
    """Error de estado del ratchet."""


class TooManySkipped(RatchetError):
    """Se intentaron saltar demasiados mensajes."""


def _dh(priv: bytes, pub: bytes) -> bytes:
    return x25519_private(priv).exchange(x25519_public(pub))


def _kdf_rk(root_key: bytes, dh_output: bytes) -> tuple[bytes, bytes]:
    out = hkdf(dh_output, salt=root_key, info=INFO_RATCHET, length=64)
    return out[:32], out[32:]


def _kdf_ck(chain_key: bytes) -> tuple[bytes, bytes]:
    message_key = hmac_sha256(chain_key, b"\x01")
    next_chain_key = hmac_sha256(chain_key, b"\x02")
    return message_key, next_chain_key


@dataclass
class DoubleRatchet:
    root_key: bytes
    dh_self_priv: bytes
    dh_self_pub: bytes
    dh_remote_pub: bytes | None
    ck_send: bytes | None
    ck_recv: bytes | None
    n_send: int = 0
    n_recv: int = 0
    pn: int = 0
    skipped: dict[str, bytes] = field(default_factory=dict)

    # --- construcción -------------------------------------------------------

    @classmethod
    def initiator(cls, shared_secret: bytes, remote_ratchet_pub: bytes) -> "DoubleRatchet":
        """Inicia el ratchet (Alice) apoyándose en la SPK de Bob."""
        dh_self = X25519PrivateKey.generate()
        priv = raw_private_bytes(dh_self)
        pub = raw_public_bytes(dh_self.public_key())
        root, ck_send = _kdf_rk(shared_secret, _dh(priv, remote_ratchet_pub))
        return cls(
            root_key=root,
            dh_self_priv=priv,
            dh_self_pub=pub,
            dh_remote_pub=remote_ratchet_pub,
            ck_send=ck_send,
            ck_recv=None,
        )

    @classmethod
    def responder(
        cls, shared_secret: bytes, own_ratchet_priv: bytes, own_ratchet_pub: bytes
    ) -> "DoubleRatchet":
        """Lado de Bob: su ratchet inicial es la propia preclave firmada."""
        return cls(
            root_key=shared_secret,
            dh_self_priv=own_ratchet_priv,
            dh_self_pub=own_ratchet_pub,
            dh_remote_pub=None,
            ck_send=None,
            ck_recv=None,
        )

    # --- cifrado / descifrado ----------------------------------------------

    def encrypt(self, plaintext: bytes, ad) -> tuple[dict, bytes, bytes]:
        """Cifra un mensaje.

        ``ad`` puede ser bytes fijos o un callable que recibe el header y devuelve
        los datos asociados (necesario para autenticar el propio header).
        """
        if self.ck_send is None:
            raise RatchetError("no hay cadena de envío disponible")
        message_key, self.ck_send = _kdf_ck(self.ck_send)
        header = {"dh": b64e(self.dh_self_pub), "pn": self.pn, "n": self.n_send}
        ad_bytes = ad(header) if callable(ad) else ad
        nonce = os.urandom(12)
        ciphertext = AESGCM(message_key).encrypt(nonce, plaintext, ad_bytes)
        self.n_send += 1
        return header, nonce, ciphertext

    def decrypt(
        self, header: dict, nonce: bytes, ciphertext: bytes, ad: bytes
    ) -> bytes:
        snapshot = self.to_dict()
        try:
            message_key = self._take_message_key(header)
            return AESGCM(message_key).decrypt(nonce, ciphertext, ad)
        except (InvalidTag, RatchetError, ValueError):
            self._restore(snapshot)
            raise

    def _take_message_key(self, header: dict) -> bytes:
        dh = header["dh"]
        n = int(header["n"])
        skipped_key = f"{dh}:{n}"
        if skipped_key in self.skipped:
            return self.skipped.pop(skipped_key)

        remote_pub = b64d(dh)
        if self.dh_remote_pub != remote_pub:
            self._skip_message_keys(int(header["pn"]))
            self._dh_ratchet(remote_pub)

        self._skip_message_keys(n)
        if self.ck_recv is None:
            raise RatchetError("no hay cadena de recepción disponible")
        message_key, self.ck_recv = _kdf_ck(self.ck_recv)
        self.n_recv += 1
        return message_key

    def _skip_message_keys(self, until: int) -> None:
        if self.ck_recv is None:
            if until == 0:
                return
            raise RatchetError("cadena de recepción inexistente")
        if until - self.n_recv > MAX_SKIP:
            raise TooManySkipped(f"demasiados mensajes salteados ({until - self.n_recv})")
        while self.n_recv < until:
            message_key, self.ck_recv = _kdf_ck(self.ck_recv)
            key = f"{b64e(self.dh_remote_pub) if self.dh_remote_pub else ''}:{self.n_recv}"
            self.skipped[key] = message_key
            self.n_recv += 1
        while len(self.skipped) > MAX_SKIPPED_TOTAL:
            self.skipped.pop(next(iter(self.skipped)))

    def _dh_ratchet(self, remote_pub: bytes) -> None:
        self.pn = self.n_send
        self.n_send = 0
        self.n_recv = 0
        self.dh_remote_pub = remote_pub

        self.root_key, self.ck_recv = _kdf_rk(self.root_key, _dh(self.dh_self_priv, remote_pub))

        new_dh = X25519PrivateKey.generate()
        self.dh_self_priv = raw_private_bytes(new_dh)
        self.dh_self_pub = raw_public_bytes(new_dh.public_key())

        self.root_key, self.ck_send = _kdf_rk(
            self.root_key, _dh(self.dh_self_priv, remote_pub)
        )

    # --- serialización ------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "root_key": b64e(self.root_key),
            "dh_self_priv": b64e(self.dh_self_priv),
            "dh_self_pub": b64e(self.dh_self_pub),
            "dh_remote_pub": b64e(self.dh_remote_pub) if self.dh_remote_pub else None,
            "ck_send": b64e(self.ck_send) if self.ck_send else None,
            "ck_recv": b64e(self.ck_recv) if self.ck_recv else None,
            "n_send": self.n_send,
            "n_recv": self.n_recv,
            "pn": self.pn,
            "skipped": {k: b64e(v) for k, v in self.skipped.items()},
        }

    @classmethod
    def from_dict(cls, data: dict) -> "DoubleRatchet":
        return cls(
            root_key=b64d(data["root_key"]),
            dh_self_priv=b64d(data["dh_self_priv"]),
            dh_self_pub=b64d(data["dh_self_pub"]),
            dh_remote_pub=b64d(data["dh_remote_pub"]) if data["dh_remote_pub"] else None,
            ck_send=b64d(data["ck_send"]) if data["ck_send"] else None,
            ck_recv=b64d(data["ck_recv"]) if data["ck_recv"] else None,
            n_send=int(data.get("n_send", 0)),
            n_recv=int(data.get("n_recv", 0)),
            pn=int(data.get("pn", 0)),
            skipped={k: b64d(v) for k, v in data.get("skipped", {}).items()},
        )

    def _restore(self, snapshot: dict) -> None:
        restored = DoubleRatchet.from_dict(snapshot)
        self.root_key = restored.root_key
        self.dh_self_priv = restored.dh_self_priv
        self.dh_self_pub = restored.dh_self_pub
        self.dh_remote_pub = restored.dh_remote_pub
        self.ck_send = restored.ck_send
        self.ck_recv = restored.ck_recv
        self.n_send = restored.n_send
        self.n_recv = restored.n_recv
        self.pn = restored.pn
        self.skipped = restored.skipped
