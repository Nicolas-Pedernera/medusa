"""Gestión de cuentas, sesiones e historial en el cliente."""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

from ..crypto import (
    IdentityChangedError,
    IdentityKeys,
    OneTimePreKey,
    PreKeyBundle,
    SessionError,
    SignedPreKey,
    decrypt_existing,
    decrypt_first,
    encrypt_first,
    encrypt_next,
    fingerprint,
    validate_envelope,
)
from ..crypto.ratchet import DoubleRatchet
from ..crypto.utils import b64d, b64e
from .api import ApiClient, ApiError
from .vault import Vault, VaultError, default_vault_path

OTPK_BATCH = 50
OTPK_LOW_WATERMARK = 10
MESSAGES_PER_PEER = 2000
SEEN_IDS_LIMIT = 2000


class ManagerError(Exception):
    pass


class SessionManager:
    def __init__(self, vault: Vault, api: ApiClient, token: str):
        self.vault = vault
        self.api = api
        self.token = token
        self._lock = threading.RLock()

        data = vault.data
        self.data = data
        data.setdefault("peers", {})
        data.setdefault("sessions", {})
        data.setdefault("messages", {})
        data.setdefault("seen_ids", [])
        data.setdefault("otpks", [])
        data.setdefault("next_otpk_id", 1)

        self.username: str = data["username"]
        self.identity = IdentityKeys.from_dict(data["identity"])
        self.signed_prekey = SignedPreKey.from_dict(data["signed_prekey"])
        self.otpks: dict[int, OneTimePreKey] = {
            int(o["id"]): OneTimePreKey.from_dict(o) for o in data["otpks"]
        }
        self.sessions: dict[str, DoubleRatchet] = {
            peer: DoubleRatchet.from_dict(state)
            for peer, state in data["sessions"].items()
        }

    # --- identidad ----------------------------------------------------------

    def self_fingerprint(self) -> str:
        return fingerprint(self.identity.dh_pub, self.identity.sign_pub)

    def peer_fingerprint(self, peer: str) -> str:
        info = self.data["peers"].get(peer)
        return info.get("fingerprint", "") if info else ""

    def known_peers(self) -> list[str]:
        return sorted(self.data["peers"])

    # --- helpers internos ---------------------------------------------------

    def _bundle_payload(self) -> dict[str, Any]:
        return {
            "identity_dh": b64e(self.identity.dh_pub),
            "identity_sign": b64e(self.identity.sign_pub),
            "spk_id": self.signed_prekey.id,
            "spk_pub": b64e(self.signed_prekey.pub),
            "spk_sig": b64e(self.signed_prekey.sig),
            "otpks": [o.public_dict() for o in self.otpks.values()],
        }

    def _generate_otpks(self, count: int) -> list[OneTimePreKey]:
        created: list[OneTimePreKey] = []
        for _ in range(count):
            next_id = int(self.data["next_otpk_id"])
            self.data["next_otpk_id"] = next_id + 1
            otpk = OneTimePreKey.generate(next_id)
            self.otpks[otpk.id] = otpk
            created.append(otpk)
        return created

    def refill_if_needed(self, remaining: int | None = None) -> int:
        if remaining is None:
            remaining = self.api.my_prekeys(self.token)
        if remaining >= OTPK_LOW_WATERMARK:
            return 0
        created = self._generate_otpks(OTPK_BATCH)
        self.api.upload_prekeys(self.token, [o.public_dict() for o in created])
        self._persist()
        return len(created)

    def _tofu_check(self, peer: str, identity_dh: bytes, identity_sign: bytes) -> None:
        known = self.data["peers"].get(peer)
        if known:
            if b64d(known["identity_dh"]) != identity_dh or b64d(
                known["identity_sign"]
            ) != identity_sign:
                raise IdentityChangedError(
                    f"la clave de identidad de {peer} cambió. Posible interceptación."
                )
        else:
            self.data["peers"][peer] = {
                "identity_dh": b64e(identity_dh),
                "identity_sign": b64e(identity_sign),
                "fingerprint": fingerprint(identity_dh, identity_sign),
                "first_seen": time.time(),
            }

    def _append_message(self, peer: str, message: dict[str, Any]) -> None:
        log = self.data["messages"].setdefault(peer, [])
        log.append(message)
        if len(log) > MESSAGES_PER_PEER:
            del log[: len(log) - MESSAGES_PER_PEER]

    def _persist(self) -> None:
        while len(self.data["seen_ids"]) > SEEN_IDS_LIMIT:
            del self.data["seen_ids"][0]
        self.data["sessions"] = {
            peer: ratchet.to_dict() for peer, ratchet in self.sessions.items()
        }
        self.data["otpks"] = [
            otpk.to_dict() for otpk in sorted(self.otpks.values(), key=lambda o: o.id)
        ]
        self.data["identity"] = self.identity.to_dict()
        self.data["signed_prekey"] = self.signed_prekey.to_dict()
        self.vault.save()

    # --- conversaciones -----------------------------------------------------

    def messages(self, peer: str) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.data["messages"].get(peer, []))

    def send_message(self, peer: str, text: str) -> dict[str, Any]:
        text = text.strip()
        if not text:
            raise ManagerError("el mensaje está vacío")
        with self._lock:
            remaining: int | None = None
            ratchet = self.sessions.get(peer)
            if ratchet is None:
                bundle_json = self.api.fetch_bundle(self.token, peer)
                bundle = PreKeyBundle.from_json(bundle_json)
                self._tofu_check(
                    peer, bundle.identity_dh_pub, bundle.identity_sign_pub
                )
                envelope, ratchet = encrypt_first(
                    self.username, peer, self.identity, bundle, text
                )
                self.sessions[peer] = ratchet
                remaining = int(bundle_json.get("otpk_remaining", 0))
            else:
                envelope = encrypt_next(self.username, peer, ratchet, text)

            try:
                result = self.api.send(self.token, peer, envelope)
            except Exception:
                # El ratchet ya avanzó: persistimos para no reutilizar claves.
                self._persist()
                raise

            message = {
                "id": result["id"],
                "from": self.username,
                "text": text,
                "ts": result["ts"],
                "mine": True,
            }
            self._append_message(peer, message)
            self._persist()

            if remaining is not None and remaining < OTPK_LOW_WATERMARK:
                try:
                    self.refill_if_needed(remaining)
                except (ApiError, OSError):
                    pass
            return message

    def receive_message(self, item: dict[str, Any]) -> dict[str, Any] | None:
        """Procesa un mensaje recibido por WebSocket. Devuelve el mensaje o None."""
        with self._lock:
            msg_id = item.get("id")
            if msg_id is not None and msg_id in self.data["seen_ids"]:
                return None

            envelope = item["envelope"]
            validate_envelope(envelope)
            peer = envelope["sender"]
            if item.get("from") not in (None, peer):
                raise SessionError("el remitente del sobre no coincide con el servidor")
            if envelope["recipient"] != self.username:
                raise SessionError("el sobre no está dirigido a este usuario")

            ratchet = self.sessions.get(peer)
            plaintext: str | None = None

            if envelope["type"] == "prekey":
                info = envelope["x3dh"]
                self._tofu_check(
                    peer, b64d(info["ik_dh"]), b64d(info["ik_sign"])
                )
                spk_id = int(info["spk_id"])
                opk_id = info.get("opk_id")
                opk = self.otpks.get(int(opk_id)) if opk_id is not None else None

                if ratchet is not None:
                    try:
                        plaintext = decrypt_existing(envelope, ratchet)
                    except Exception:
                        plaintext = None

                if plaintext is None:
                    if spk_id != self.signed_prekey.id:
                        raise SessionError(
                            "el mensaje usa una preclave firmada desconocida"
                        )
                    plaintext, new_ratchet, _ = decrypt_first(
                        envelope, self.identity, self.signed_prekey, opk
                    )
                    self.sessions[peer] = new_ratchet
                    if opk is not None:
                        self.otpks.pop(opk.id, None)
            else:
                if ratchet is None:
                    raise SessionError(
                        f"llegó un mensaje de {peer} sin sesión establecida"
                    )
                plaintext = decrypt_existing(envelope, ratchet)

            message = {
                "id": msg_id if msg_id is not None else f"local-{time.time_ns()}",
                "from": peer,
                "text": plaintext,
                "ts": item.get("ts", time.time()),
                "mine": False,
            }
            if msg_id is not None:
                self.data["seen_ids"].append(msg_id)
            self._append_message(peer, message)
            self._persist()
            return message

    def close(self) -> None:
        try:
            self.api.close()
        finally:
            self._persist()


# --- creación / apertura de cuentas ----------------------------------------

def register_account(
    server_url: str,
    username: str,
    password: str,
    vault_path: Path | None = None,
) -> SessionManager:
    api = ApiClient(server_url)
    identity = IdentityKeys.generate()
    spk = SignedPreKey.generate(identity, username, 1)
    otpks = [OneTimePreKey.generate(i) for i in range(1, OTPK_BATCH + 1)]

    data = {
        "version": 1,
        "username": username,
        "server_url": api.base_url,
        "identity": identity.to_dict(),
        "signed_prekey": spk.to_dict(),
        "otpks": [o.to_dict() for o in otpks],
        "next_otpk_id": OTPK_BATCH + 1,
        "peers": {},
        "sessions": {},
        "messages": {},
        "seen_ids": [],
        "created_at": time.time(),
    }
    bundle = {
        "identity_dh": b64e(identity.dh_pub),
        "identity_sign": b64e(identity.sign_pub),
        "spk_id": spk.id,
        "spk_pub": b64e(spk.pub),
        "spk_sig": b64e(spk.sig),
        "otpks": [o.public_dict() for o in otpks],
    }

    try:
        response = api.register(username, password, bundle)
    except Exception:
        api.close()
        raise

    path = vault_path or default_vault_path(username)
    vault = Vault.create(path, password, data)
    return SessionManager(vault, api, response["token"])


def login_account(
    server_url: str,
    username: str,
    password: str,
    vault_path: Path | None = None,
) -> SessionManager:
    path = vault_path or default_vault_path(username)
    vault = Vault.load(path, password)
    api = ApiClient(server_url)
    try:
        response = api.login(username, password)
    except Exception:
        api.close()
        raise
    manager = SessionManager(vault, api, response["token"])
    try:
        manager.refill_if_needed()
    except (ApiError, OSError):
        pass
    return manager
