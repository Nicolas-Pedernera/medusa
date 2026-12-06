"""Identidades, preclaves firmadas y bundles públicos.

Cada usuario tiene:
  * una clave de identidad X25519 (para Diffie-Hellman),
  * una clave de identidad Ed25519 (para firmar preclaves),
  * una preclave firmada (SPK) con la que arranca el ratchet,
  * un lote de preclaves de un solo uso (OTPK) para el handshake X3DH.
"""
from __future__ import annotations

from dataclasses import dataclass

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
    X25519PublicKey,
)

from .utils import b64d, b64e


class InvalidPreKeySignature(Exception):
    """La firma de una preclave no es válida."""


def raw_private_bytes(key) -> bytes:
    return key.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )


def raw_public_bytes(key) -> bytes:
    return key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )


def x25519_private(priv: bytes) -> X25519PrivateKey:
    return X25519PrivateKey.from_private_bytes(priv)


def x25519_public(pub: bytes) -> X25519PublicKey:
    return X25519PublicKey.from_public_bytes(pub)


def ed25519_private(priv: bytes) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(priv)


def ed25519_public(pub: bytes) -> Ed25519PublicKey:
    return Ed25519PublicKey.from_public_bytes(pub)


def spk_signing_data(username: str, spk_id: int, spk_pub: bytes) -> bytes:
    """Datos que se firman para autenticar una preclave firmada."""
    return (
        b"SecureMsg-SPK-v1|"
        + username.encode("utf-8")
        + b"|"
        + str(spk_id).encode("ascii")
        + b"|"
        + spk_pub
    )


@dataclass
class IdentityKeys:
    dh_priv: bytes
    dh_pub: bytes
    sign_priv: bytes
    sign_pub: bytes

    @classmethod
    def generate(cls) -> "IdentityKeys":
        dh = X25519PrivateKey.generate()
        sign = Ed25519PrivateKey.generate()
        return cls(
            dh_priv=raw_private_bytes(dh),
            dh_pub=raw_public_bytes(dh.public_key()),
            sign_priv=raw_private_bytes(sign),
            sign_pub=raw_public_bytes(sign.public_key()),
        )

    def to_dict(self) -> dict:
        return {
            "dh_priv": b64e(self.dh_priv),
            "dh_pub": b64e(self.dh_pub),
            "sign_priv": b64e(self.sign_priv),
            "sign_pub": b64e(self.sign_pub),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "IdentityKeys":
        return cls(
            dh_priv=b64d(data["dh_priv"]),
            dh_pub=b64d(data["dh_pub"]),
            sign_priv=b64d(data["sign_priv"]),
            sign_pub=b64d(data["sign_pub"]),
        )


@dataclass
class SignedPreKey:
    id: int
    priv: bytes
    pub: bytes
    sig: bytes

    @classmethod
    def generate(cls, identity: IdentityKeys, username: str, spk_id: int) -> "SignedPreKey":
        priv = X25519PrivateKey.generate()
        priv_bytes = raw_private_bytes(priv)
        pub_bytes = raw_public_bytes(priv.public_key())
        sig = ed25519_private(identity.sign_priv).sign(
            spk_signing_data(username, spk_id, pub_bytes)
        )
        return cls(id=spk_id, priv=priv_bytes, pub=pub_bytes, sig=sig)

    def verify(self, username: str, identity_sign_pub: bytes) -> None:
        try:
            ed25519_public(identity_sign_pub).verify(
                self.sig, spk_signing_data(username, self.id, self.pub)
            )
        except InvalidSignature as exc:
            raise InvalidPreKeySignature("firma de preclave inválida") from exc

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "priv": b64e(self.priv),
            "pub": b64e(self.pub),
            "sig": b64e(self.sig),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SignedPreKey":
        return cls(
            id=int(data["id"]),
            priv=b64d(data["priv"]),
            pub=b64d(data["pub"]),
            sig=b64d(data["sig"]),
        )


@dataclass
class OneTimePreKey:
    id: int
    priv: bytes
    pub: bytes

    @classmethod
    def generate(cls, otpk_id: int) -> "OneTimePreKey":
        priv = X25519PrivateKey.generate()
        return cls(
            id=otpk_id,
            priv=raw_private_bytes(priv),
            pub=raw_public_bytes(priv.public_key()),
        )

    def to_dict(self) -> dict:
        return {"id": self.id, "priv": b64e(self.priv), "pub": b64e(self.pub)}

    @classmethod
    def from_dict(cls, data: dict) -> "OneTimePreKey":
        return cls(id=int(data["id"]), priv=b64d(data["priv"]), pub=b64d(data["pub"]))

    def public_dict(self) -> dict:
        return {"id": self.id, "pub": b64e(self.pub)}


@dataclass
class PreKeyBundle:
    """Bundle público que un cliente descarga para iniciar una conversación."""

    username: str
    identity_dh_pub: bytes
    identity_sign_pub: bytes
    spk_id: int
    spk_pub: bytes
    spk_sig: bytes
    otpk_id: int | None = None
    otpk_pub: bytes | None = None

    def verify(self) -> None:
        try:
            ed25519_public(self.identity_sign_pub).verify(
                self.spk_sig, spk_signing_data(self.username, self.spk_id, self.spk_pub)
            )
        except InvalidSignature as exc:
            raise InvalidPreKeySignature("firma de preclave inválida") from exc

    @classmethod
    def from_json(cls, data: dict) -> "PreKeyBundle":
        otpk = data.get("otpk")
        return cls(
            username=data["username"],
            identity_dh_pub=b64d(data["identity_dh"]),
            identity_sign_pub=b64d(data["identity_sign"]),
            spk_id=int(data["spk_id"]),
            spk_pub=b64d(data["spk_pub"]),
            spk_sig=b64d(data["spk_sig"]),
            otpk_id=int(otpk["id"]) if otpk else None,
            otpk_pub=b64d(otpk["pub"]) if otpk else None,
        )


def identity_public_json(identity: IdentityKeys) -> dict:
    return {"identity_dh": b64e(identity.dh_pub), "identity_sign": b64e(identity.sign_pub)}
