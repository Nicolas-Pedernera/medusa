"""Gestión de cuentas, sesiones e historial en el cliente."""
from __future__ import annotations

import hashlib
import json
import os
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
from .config import attachments_dir
from .vault import Vault, VaultError, default_vault_path

OTPK_BATCH = 50
OTPK_LOW_WATERMARK = 10
MESSAGES_PER_PEER = 2000
SEEN_IDS_LIMIT = 2000
# El servidor acepta sobres de hasta 24 MB; el base64 ocupa ~4/3.
MAX_ATTACHMENT_BYTES = 12 * 1024 * 1024
MEDIA_KINDS = ("image", "video", "audio", "file")


class ManagerError(Exception):
    pass


class SessionManager:
    def __init__(
        self, vault: Vault, api: ApiClient, token: str, offline: bool = False
    ):
        self.vault = vault
        self.api = api
        self.token = token
        self.offline = offline
        self._lock = threading.RLock()
        # Sincronización automática de la bóveda (copia cifrada en el servidor).
        self._vault_version = int(vault.data.get("vault_version", 0))
        self._sync_lock = threading.Lock()
        self._sync_dirty = False
        self._sync_running = False
        self.sync_warning = ""

        data = vault.data
        self.data = data
        data.setdefault("peers", {})
        data.setdefault("sessions", {})
        data.setdefault("messages", {})
        data.setdefault("seen_ids", [])
        data.setdefault("otpks", [])
        data.setdefault("next_otpk_id", 1)
        data.setdefault("contacts", [])
        data.setdefault("nickname", "")
        data.setdefault("aliases", {})
        data.setdefault("peer_names", {})
        data.setdefault("avatar", None)
        data.setdefault("peer_avatars", {})
        data.setdefault(
            "settings",
            {"auto_destruct": False, "auto_destruct_seconds": 60},
        )
        data["settings"].setdefault("show_online", True)
        data["settings"].setdefault("delivery_receipts", True)
        data["settings"].setdefault("read_receipts", True)

        self.user_id: str = data.get("user_id") or data["username"]
        data["user_id"] = self.user_id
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

    def contacts(self) -> list[str]:
        return sorted(self.data["contacts"])

    def add_contact(self, user_id: str) -> None:
        with self._lock:
            if user_id == self.user_id:
                raise ManagerError("no podés agregarte a vos mismo")
            if user_id in self.data["contacts"]:
                return
            if not self.api.user_exists(self.token, user_id):
                raise ManagerError("ese ID no existe en la plataforma")
            self.data["contacts"].append(user_id)
            self._persist()

    def remove_contact(self, user_id: str) -> None:
        with self._lock:
            if user_id in self.data["contacts"]:
                self.data["contacts"].remove(user_id)
                self._persist()

    def _add_contact_local(self, user_id: str) -> None:
        if user_id != self.user_id and user_id not in self.data["contacts"]:
            self.data["contacts"].append(user_id)

    # --- perfil y preferencias ---------------------------------------------

    def nickname(self) -> str:
        return str(self.data.get("nickname") or "")

    def set_nickname(self, nickname: str) -> None:
        clean = " ".join(nickname.split())[:32]
        with self._lock:
            self.data["nickname"] = clean
            self._persist()

    def alias(self, peer: str) -> str:
        return str(self.data["aliases"].get(peer) or "")

    def peer_nickname(self, peer: str) -> str:
        return str(self.data["peer_names"].get(peer) or "")

    def display_name(self, peer: str) -> str:
        return self.alias(peer) or self.peer_nickname(peer)

    def avatar(self) -> dict[str, Any] | None:
        avatar = self.data.get("avatar")
        return avatar if isinstance(avatar, dict) else None

    def set_avatar(self, path: str, thumb: str) -> None:
        """Guarda la foto de perfil y su miniatura cifrable."""
        with self._lock:
            self.data["avatar"] = {"path": str(path), "thumb": str(thumb)}
            self._persist()

    def clear_avatar(self) -> None:
        with self._lock:
            self.data["avatar"] = None
            self._persist()

    def peer_avatar(self, peer: str) -> str:
        return str(self.data["peer_avatars"].get(peer) or "")

    def set_alias(self, peer: str, alias: str) -> None:
        with self._lock:
            alias = alias.strip()[:32]
            if alias:
                self.data["aliases"][peer] = alias
            else:
                self.data["aliases"].pop(peer, None)
            self._persist()

    def auto_destruct(self) -> tuple[bool, int]:
        settings = self.data["settings"]
        return bool(settings.get("auto_destruct")), int(
            settings.get("auto_destruct_seconds", 60)
        )

    def set_auto_destruct(self, enabled: bool, seconds: int) -> None:
        if seconds <= 0:
            raise ManagerError("el tiempo de autodestrucción debe ser positivo")
        with self._lock:
            self.data["settings"]["auto_destruct"] = bool(enabled)
            self.data["settings"]["auto_destruct_seconds"] = int(seconds)
            self._persist()

    def show_online(self) -> bool:
        return bool(self.data["settings"].get("show_online", True))

    def set_show_online(self, visible: bool) -> None:
        """Muestra u oculta tu estado en línea (invisible) a tus contactos."""
        with self._lock:
            self.data["settings"]["show_online"] = bool(visible)
            self._persist()
        if self.offline:
            return
        try:
            self.api.set_presence(self.token, visible)
        except ApiError:
            pass

    def delivery_receipts(self) -> bool:
        return bool(self.data["settings"].get("delivery_receipts", True))

    def read_receipts(self) -> bool:
        return bool(self.data["settings"].get("read_receipts", True))

    def set_receipts(self, delivery: bool, read: bool) -> None:
        with self._lock:
            self.data["settings"]["delivery_receipts"] = bool(delivery)
            self.data["settings"]["read_receipts"] = bool(read)
            self._persist()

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
            self._add_contact_local(peer)

    def _append_message(self, peer: str, message: dict[str, Any]) -> None:
        log = self.data["messages"].setdefault(peer, [])
        log.append(message)
        if len(log) > MESSAGES_PER_PEER:
            removed = log[: len(log) - MESSAGES_PER_PEER]
            for old in removed:
                self._drop_media(old)
            del log[: len(log) - MESSAGES_PER_PEER]

    # --- adjuntos -----------------------------------------------------------

    @staticmethod
    def _store_media(raw: bytes, name: str) -> str:
        """Guarda el adjunto descifrado en disco (0600) y devuelve su ruta.

        Se deduplica por hash: el mismo archivo no se guarda dos veces.
        """
        digest = hashlib.sha256(raw).hexdigest()
        suffix = Path(name).suffix.lower()
        if not suffix or len(suffix) > 10 or not suffix[1:].isalnum():
            suffix = ""
        path = attachments_dir() / f"{digest}{suffix}"
        if not path.exists():
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_bytes(raw)
            os.chmod(tmp, 0o600)
            tmp.replace(path)
        return str(path)

    @staticmethod
    def _drop_media(message: dict[str, Any]) -> None:
        media = message.get("media")
        path = media.get("path") if isinstance(media, dict) else None
        if not path:
            return
        try:
            Path(path).unlink(missing_ok=True)
        except OSError:
            pass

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
        self.data["vault_version"] = self._vault_version
        self.vault.save()
        self._schedule_vault_sync()

    # --- sincronización de la bóveda ----------------------------------------

    def _schedule_vault_sync(self) -> None:
        """Sube la bóveda cifrada al servidor sin bloquear la interfaz."""
        if self.offline or not self.token:
            return
        with self._sync_lock:
            self._sync_dirty = True
            if self._sync_running:
                return
            self._sync_running = True
        threading.Thread(
            target=self._vault_sync_loop, name="medusa-vault-sync", daemon=True
        ).start()

    def _vault_sync_loop(self) -> None:
        while True:
            with self._sync_lock:
                if not self._sync_dirty:
                    self._sync_running = False
                    return
                self._sync_dirty = False
            time.sleep(1.0)  # agrupa varios cambios seguidos
            try:
                blob = self.vault.path.read_text("utf-8")
            except OSError:
                continue
            try:
                version = self.api.upload_vault(self.token, self._vault_version, blob)
            except ApiError as exc:
                if exc.status in (401, 409):
                    self.sync_warning = (
                        "Otra app modificó esta cuenta. Volvé a iniciar sesión."
                        if exc.status == 409
                        else "La sesión del servidor expiró."
                    )
                    with self._sync_lock:
                        self._sync_running = False
                    return
                continue  # error de red: se reintenta con el próximo cambio
            except Exception:
                continue
            self._vault_version = version
            self.data["vault_version"] = version
            try:
                self.vault.save()
            except OSError:
                pass

    # --- conversaciones -----------------------------------------------------

    def messages(self, peer: str) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.data["messages"].get(peer, []))

    def send_message(
        self,
        peer: str,
        text: str,
        attachment: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Envía texto y/o un adjunto (imagen, video, audio) cifrado E2E.

        ``attachment`` acepta ``path`` (archivo local), ``kind``, ``name``,
        ``mime`` y ``duration`` opcional. El archivo viaja cifrado dentro del
        sobre; el servidor nunca ve su contenido.
        """
        text = text.strip()
        if self.offline:
            raise ManagerError(
                "sin conexión al servidor: no se puede enviar (modo solo lectura)"
            )
        media_payload: dict[str, Any] | None = None
        local_media: dict[str, Any] | None = None
        if attachment:
            source = Path(str(attachment.get("path") or "")).expanduser()
            if not source.is_file():
                raise ManagerError("el archivo adjunto no existe")
            raw = source.read_bytes()
            if not raw:
                raise ManagerError("el archivo adjunto está vacío")
            if len(raw) > MAX_ATTACHMENT_BYTES:
                limit = MAX_ATTACHMENT_BYTES // (1024 * 1024)
                raise ManagerError(
                    f"el adjunto supera el máximo de {limit} MB"
                )
            kind = str(attachment.get("kind") or "file")
            if kind not in MEDIA_KINDS:
                kind = "file"
            name = str(attachment.get("name") or source.name)
            mime = str(attachment.get("mime") or "application/octet-stream")
            duration = attachment.get("duration")
            media_payload = {
                "kind": kind,
                "name": name,
                "mime": mime,
                "duration": duration,
                "data": b64e(raw),
            }
            local_media = {
                "kind": kind,
                "name": name,
                "mime": mime,
                "duration": duration,
                "path": self._store_media(raw, name),
            }
        if not text and media_payload is None:
            raise ManagerError("el mensaje está vacío")

        with self._lock:
            auto_destruct, destruct_seconds = self.auto_destruct()
            ttl = destruct_seconds if auto_destruct else None
            body: dict[str, Any] = {"text": text, "nick": self.nickname()}
            avatar = self.avatar()
            if avatar and avatar.get("thumb"):
                body["avatar"] = avatar["thumb"]
            if media_payload is not None:
                body["media"] = media_payload
            payload = json.dumps(body, ensure_ascii=False)
            remaining: int | None = None
            ratchet = self.sessions.get(peer)
            if ratchet is None:
                bundle_json = self.api.fetch_bundle(self.token, peer)
                bundle = PreKeyBundle.from_json(bundle_json)
                self._tofu_check(
                    peer, bundle.identity_dh_pub, bundle.identity_sign_pub
                )
                envelope, ratchet = encrypt_first(
                    self.user_id, peer, self.identity, bundle, payload, ttl
                )
                self.sessions[peer] = ratchet
                remaining = int(bundle_json.get("otpk_remaining", 0))
            else:
                envelope = encrypt_next(self.user_id, peer, ratchet, payload, ttl)

            try:
                result = self.api.send(self.token, peer, envelope)
            except Exception:
                # El ratchet ya avanzó: persistimos para no reutilizar claves.
                self._persist()
                raise

            message = {
                "id": result["id"],
                "from": self.user_id,
                "text": text,
                "ts": result["ts"],
                "mine": True,
                "expires_at": result["ts"] + ttl if ttl else None,
            }
            if local_media is not None:
                message["kind"] = local_media["kind"]
                message["media"] = local_media
            self._append_message(peer, message)
            self._persist()

            if remaining is not None and remaining < OTPK_LOW_WATERMARK:
                try:
                    self.refill_if_needed(remaining)
                except (ApiError, OSError):
                    pass
            return message

    def send_receipt(self, peer: str, ids: list[int], read: bool) -> None:
        """Avisa al contacto que sus mensajes llegaron (o se leyeron)."""
        if not ids:
            return
        with self._lock:
            ratchet = self.sessions.get(peer)
            if ratchet is None:
                return
            body = {
                "nick": self.nickname(),
                "receipt": {"ids": ids, "read": bool(read)},
            }
            payload = json.dumps(body, ensure_ascii=False)
            envelope = encrypt_next(self.user_id, peer, ratchet, payload, None)
            try:
                self.api.send(self.token, peer, envelope)
            finally:
                # El ratchet avanzó aunque falle el envío.
                self._persist()

    def mark_read(self, peer: str) -> None:
        """Marca como leídos los mensajes recibidos y avisa al contacto."""
        if not self.read_receipts():
            return
        with self._lock:
            ids: list[int] = []
            for message in self.data["messages"].get(peer, []):
                if (
                    not message.get("mine")
                    and not message.get("read_acked")
                    and isinstance(message.get("id"), int)
                ):
                    message["read_acked"] = True
                    ids.append(message["id"])
            if not ids:
                return
            self._persist()
        try:
            self.send_receipt(peer, ids, read=True)
        except (ApiError, OSError):
            pass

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
            if envelope["recipient"] != self.user_id:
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

            received_ts = item.get("ts", time.time())
            ttl = envelope.get("ttl")
            text = plaintext or ""
            try:
                parsed = json.loads(plaintext or "")
            except (ValueError, TypeError):
                parsed = None
            if isinstance(parsed, dict) and isinstance(parsed.get("receipt"), dict):
                info = parsed["receipt"]
                ids = {
                    int(value)
                    for value in info.get("ids", [])
                    if str(value).isdigit()
                }
                is_read = bool(info.get("read"))
                for message in self.data["messages"].get(peer, []):
                    if message.get("mine") and message.get("id") in ids:
                        message["delivered"] = True
                        if is_read:
                            message["read"] = True
                if msg_id is not None:
                    self.data["seen_ids"].append(msg_id)
                self._persist()
                return {
                    "receipt": True,
                    "from": peer,
                    "ids": sorted(ids),
                    "read": is_read,
                }
            if isinstance(parsed, dict) and isinstance(parsed.get("text"), str):
                text = parsed["text"]
                remote_nick = " ".join(
                    str(parsed.get("nick") or "").split()
                )[:32]
                if remote_nick:
                    self.data["peer_names"][peer] = remote_nick
            if isinstance(parsed, dict) and isinstance(parsed.get("avatar"), str):
                try:
                    avatar_raw = b64d(parsed["avatar"])
                except Exception:  # noqa: BLE001 - miniatura corrupta: se ignora
                    avatar_raw = b""
                if avatar_raw:
                    stored = self._store_media(avatar_raw, f"avatar-{peer}.jpg")
                    if self.data["peer_avatars"].get(peer) != stored:
                        self.data["peer_avatars"][peer] = stored
            media: dict[str, Any] | None = None
            if isinstance(parsed, dict) and isinstance(parsed.get("media"), dict):
                info = parsed["media"]
                try:
                    raw = b64d(str(info.get("data") or ""))
                except Exception:  # noqa: BLE001 - adjunto corrupto: se ignora
                    raw = b""
                if raw:
                    name = str(info.get("name") or "adjunto")
                    kind = str(info.get("kind") or "file")
                    media = {
                        "kind": kind if kind in MEDIA_KINDS else "file",
                        "name": name,
                        "mime": str(info.get("mime") or ""),
                        "duration": info.get("duration"),
                        "path": self._store_media(raw, name),
                    }
            message = {
                "id": msg_id if msg_id is not None else f"local-{time.time_ns()}",
                "from": peer,
                "text": text,
                "ts": received_ts,
                "mine": False,
                "expires_at": received_ts + ttl if ttl else None,
            }
            if media is not None:
                message["kind"] = media["kind"]
                message["media"] = media
            if msg_id is not None:
                self.data["seen_ids"].append(msg_id)
            self._append_message(peer, message)
            self._persist()
            if self.delivery_receipts() and isinstance(msg_id, int):
                try:
                    self.send_receipt(peer, [msg_id], read=False)
                except (ApiError, OSError):
                    pass
            return message

    def purge_expired(self, now: float | None = None) -> set[str]:
        """Borra localmente los mensajes cuya cuenta regresiva terminó."""
        now = time.time() if now is None else now
        changed: set[str] = set()
        with self._lock:
            for peer, log in self.data["messages"].items():
                kept = []
                for m in log:
                    if m.get("expires_at") and m["expires_at"] <= now:
                        self._drop_media(m)
                    else:
                        kept.append(m)
                if len(kept) != len(log):
                    self.data["messages"][peer] = kept
                    changed.add(peer)
            if changed:
                self._persist()
        return changed

    def close(self) -> None:
        try:
            self.api.close()
        finally:
            self._persist()


# --- creación / apertura de cuentas ----------------------------------------

def register_account(
    server_url: str,
    password: str,
    vault_path: Path | None = None,
) -> SessionManager:
    """Crea una cuenta nueva. El servidor asigna un ID numérico único."""
    api = ApiClient(server_url)
    identity = IdentityKeys.generate()
    spk = SignedPreKey.generate(identity, 1)
    otpks = [OneTimePreKey.generate(i) for i in range(1, OTPK_BATCH + 1)]

    bundle = {
        "identity_dh": b64e(identity.dh_pub),
        "identity_sign": b64e(identity.sign_pub),
        "spk_id": spk.id,
        "spk_pub": b64e(spk.pub),
        "spk_sig": b64e(spk.sig),
        "otpks": [o.public_dict() for o in otpks],
    }

    try:
        response = api.register(password, bundle)
    except Exception:
        api.close()
        raise

    user_id = response["user_id"]
    data = {
        "version": 1,
        "user_id": user_id,
        "server_url": api.base_url,
        "identity": identity.to_dict(),
        "signed_prekey": spk.to_dict(),
        "otpks": [o.to_dict() for o in otpks],
        "next_otpk_id": OTPK_BATCH + 1,
        "peers": {},
        "sessions": {},
        "messages": {},
        "contacts": [],
        "seen_ids": [],
        "created_at": time.time(),
    }

    path = vault_path or default_vault_path(user_id)
    vault = Vault.create(path, password, data)
    manager = SessionManager(vault, api, response["token"])
    try:
        version = api.upload_vault(manager.token, 0, path.read_text("utf-8"))
        manager._vault_version = version
        manager.data["vault_version"] = version
        vault.save()
    except (ApiError, OSError):
        pass  # se reintenta solo con el próximo cambio
    return manager


def _sync_vault_from_server(
    api: ApiClient, token: str, path: Path, password: str
) -> Vault:
    """Baja la bóveda cifrada más nueva del servidor (o sube la local si es más nueva)."""
    remote = api.fetch_vault(token)
    if remote is None:
        return Vault.load(path, password)

    remote_version = int(remote["version"])
    local: Vault | None = None
    if path.exists():
        try:
            local = Vault.load(path, password)
        except VaultError:
            local = None
    local_version = int(local.data.get("vault_version", 0)) if local else 0

    if local is not None and local_version > remote_version:
        # La copia local es más nueva: se publica sobre la remota.
        new_version = api.upload_vault(
            token, remote_version, path.read_text("utf-8")
        )
        local.data["vault_version"] = new_version
        local.save()
        return local

    if local is None or remote_version > local_version:
        tmp = path.with_name(path.name + ".remote")
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(remote["blob"], "utf-8")
        try:
            vault = Vault.load(tmp, password)
        except VaultError as exc:
            tmp.unlink(missing_ok=True)
            raise ManagerError(
                "la bóveda sincronizada no se pudo abrir con esa contraseña"
            ) from exc
        vault.data["vault_version"] = remote_version
        vault.path = path
        vault.save()
        tmp.unlink(missing_ok=True)
        return vault

    return local


def login_account(
    server_url: str,
    user_id: str,
    password: str,
    vault_path: Path | None = None,
) -> SessionManager:
    path = vault_path or default_vault_path(user_id)
    api = ApiClient(server_url)
    try:
        response = api.login(user_id, password)
    except ApiError as exc:
        if exc.status != 0:
            api.close()
            raise
        # Servidor inaccesible: se abre la bóveda local en modo solo lectura.
        if path.exists():
            vault = Vault.load(path, password)
            return SessionManager(vault, api, "", offline=True)
        api.close()
        raise
    except Exception:
        api.close()
        raise
    try:
        vault = _sync_vault_from_server(api, response["token"], path, password)
    except Exception:
        api.close()
        raise
    manager = SessionManager(vault, api, response["token"])
    try:
        manager.refill_if_needed()
    except (ApiError, OSError):
        pass
    return manager
