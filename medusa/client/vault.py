"""Bóveda local cifrada con contraseña.

El archivo en disco contiene TODA la información sensible del cliente (claves
privadas, estados de sesión, historial) cifrada con AES-256-GCM. La clave se
deriva de la contraseña con scrypt; sin ella el archivo es opaco.
"""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from ..crypto.utils import b64d, b64e
from .config import config_dir

VAULT_VERSION = 1
KDF_N = 2**14
KDF_R = 8
KDF_P = 1
# Formato de bóveda v1 (heredado): no cambiar o las bóvedas existentes no abren.
AAD = b"SecureMsg-Vault-v1"


class VaultError(Exception):
    pass


def default_vault_path(user_id: str) -> Path:
    return config_dir() / "vaults" / f"{user_id}.vault.json"


def _derive_key(password: str, salt: bytes, n: int = KDF_N, r: int = KDF_R, p: int = KDF_P) -> bytes:
    return Scrypt(salt=salt, length=32, n=n, r=r, p=p).derive(password.encode("utf-8"))


class Vault:
    def __init__(self, path: Path, key: bytes, salt: bytes, data: dict[str, Any]):
        self.path = Path(path)
        self._key = key
        self._salt = salt
        self.data = data

    @classmethod
    def create(cls, path: Path, password: str, data: dict[str, Any]) -> "Vault":
        salt = secrets.token_bytes(16)
        key = _derive_key(password, salt)
        vault = cls(path, key, salt, data)
        vault._write()
        return vault

    @classmethod
    def load(cls, path: Path, password: str) -> "Vault":
        path = Path(path)
        if not path.exists():
            raise VaultError(
                "no hay claves locales en este dispositivo para ese usuario"
            )
        try:
            raw = json.loads(path.read_text("utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise VaultError("la bóveda está corrupta") from exc

        kdf = raw["kdf"]
        salt = b64d(kdf["salt"])
        key = _derive_key(password, salt, kdf["n"], kdf["r"], kdf["p"])
        try:
            plaintext = AESGCM(key).decrypt(
                b64d(raw["nonce"]), b64d(raw["ciphertext"]), AAD
            )
        except Exception as exc:
            raise VaultError("contraseña incorrecta o bóveda dañada") from exc

        return cls(path, key, salt, json.loads(plaintext.decode("utf-8")))

    def save(self) -> None:
        self._write()

    def _write(self) -> None:
        nonce = secrets.token_bytes(12)
        plaintext = json.dumps(self.data, separators=(",", ":")).encode("utf-8")
        ciphertext = AESGCM(self._key).encrypt(nonce, plaintext, AAD)
        payload = {
            "version": VAULT_VERSION,
            "kdf": {
                "salt": b64e(self._salt),
                "n": KDF_N,
                "r": KDF_R,
                "p": KDF_P,
            },
            "nonce": b64e(nonce),
            "ciphertext": b64e(ciphertext),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload), "utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, self.path)
