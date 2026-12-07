"""Test de integración: servidor real + dos clientes + WebSocket.

Se ejecuta sin GUI. Levanta el servidor en un puerto temporal, registra dos
usuarios, intercambia mensajes y comprueba que el servidor solo guarda ciphertext.
"""
from __future__ import annotations

import base64
import os
import queue
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medusa.client.api import ApiClient, ApiError, WebSocketListener  # noqa: E402
from medusa.client.manager import (  # noqa: E402
    login_account,
    register_account,
)
from medusa.client.vault import Vault, VaultError  # noqa: E402


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_server(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if httpx.get(url + "/api/health", timeout=1.0).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise RuntimeError("el servidor no arrancó a tiempo")


def _wait_message(q: "queue.Queue[dict]", timeout: float = 10.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            item = q.get(timeout=max(0.05, deadline - time.time()))
        except queue.Empty:
            break
        if item.get("type") == "message":
            return item
    raise AssertionError("no llegó ningún mensaje por WebSocket")


def test_vault_roundtrip(tmp_path: Path):
    path = tmp_path / "v.vault.json"
    vault = Vault.create(path, "contraseña-segura", {"hola": "mundo"})
    assert vault.data == {"hola": "mundo"}
    assert path.read_text().find("mundo") == -1  # no está en claro

    loaded = Vault.load(path, "contraseña-segura")
    assert loaded.data == {"hola": "mundo"}
    loaded.data["x"] = 1
    loaded.save()
    assert Vault.load(path, "contraseña-segura").data["x"] == 1

    try:
        Vault.load(path, "incorrecta")
    except VaultError:
        pass
    else:
        raise AssertionError("se abrió la bóveda con contraseña incorrecta")


def test_end_to_end(tmp_path: Path):
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    db = tmp_path / "server.db"
    env = os.environ.copy()
    env["MEDUSA_DB"] = str(db)
    env["MEDUSA_PORT"] = str(port)
    proc = subprocess.Popen(
        [sys.executable, "run_server.py"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    listeners: list[WebSocketListener] = []
    previous_home = os.environ.get("MEDUSA_HOME")
    os.environ["MEDUSA_HOME"] = str(tmp_path / "home")
    alice = bob = None
    try:
        _wait_server(base)

        alice = register_account(base, "clave-alicia-123", tmp_path / "alice.vault.json")
        bob = register_account(base, "clave-bruno-123", tmp_path / "bob.vault.json")
        alice.set_receipts(False, False)
        bob.set_receipts(False, False)
        assert alice.self_fingerprint() != bob.self_fingerprint()
        assert len(alice.user_id) == 10 and alice.user_id.isdigit()
        assert alice.user_id != bob.user_id
        alice.add_contact(bob.user_id)
        bob.add_contact(alice.user_id)
        assert bob.user_id in alice.contacts()

        # Un ID inexistente no se puede agregar.
        try:
            alice.add_contact("0000000000")
        except Exception:
            pass
        else:
            raise AssertionError("se agregó un contacto inexistente")

        # Alicia envía mientras Bruno está offline: queda en cola.
        sent = alice.send_message(bob.user_id, "hola bruno, esto es secreto")
        assert sent["mine"] is True

        bob_q: "queue.Queue[dict]" = queue.Queue()
        bob_ws = WebSocketListener(
            base, bob.token, bob_q.put, lambda status: None
        )
        bob_ws.start()
        listeners.append(bob_ws)

        item = _wait_message(bob_q)  # llega desde la cola offline
        decrypted = bob.receive_message(item)
        assert decrypted is not None
        assert decrypted["text"] == "hola bruno, esto es secreto"
        assert decrypted["from"] == alice.user_id
        assert item["envelope"]["type"] == "prekey"

        # Bruno responde: el sobre ya es de sesión establecida.
        alice_q: "queue.Queue[dict]" = queue.Queue()
        alice_ws = WebSocketListener(
            base, alice.token, alice_q.put, lambda status: None
        )
        alice_ws.start()
        listeners.append(alice_ws)
        time.sleep(0.5)

        bob.send_message(alice.user_id, "recibido, todo cifrado")
        item2 = _wait_message(alice_q)
        decrypted2 = alice.receive_message(item2)
        assert decrypted2 is not None
        assert decrypted2["text"] == "recibido, todo cifrado"
        assert item2["envelope"]["type"] == "normal"

        # El apodo viaja cifrado y el contacto lo ve.
        alice.set_nickname("Alicia")
        alice.send_message(bob.user_id, "mi apodo nuevo")
        item3 = _wait_message(bob_q)
        decrypted3 = bob.receive_message(item3)
        assert decrypted3 is not None
        assert decrypted3["text"] == "mi apodo nuevo"
        assert bob.display_name(alice.user_id) == "Alicia"

        # Autodestrucción: el TTL se autentica y el mensaje se purga localmente.
        bob.set_auto_destruct(True, 60)
        bob.send_message(alice.user_id, "mensaje efímero")
        item4 = _wait_message(alice_q)
        decrypted4 = alice.receive_message(item4)
        assert decrypted4 is not None
        assert decrypted4["text"] == "mensaje efímero"
        assert item4["envelope"]["ttl"] == 60
        assert decrypted4["expires_at"] is not None
        alice.purge_expired(now=decrypted4["expires_at"] + 1)
        assert not any(
            m["text"] == "mensaje efímero" for m in alice.messages(bob.user_id)
        )

        # Adjuntos cifrados: una imagen viaja E2E y se guarda ya descifrada.
        foto = tmp_path / "foto.png"
        foto_bytes = b"\x89PNG\r\n\x1a\n" + os.urandom(2048)
        foto.write_bytes(foto_bytes)
        alice.send_message(
            bob.user_id,
            "mirá esta foto",
            {
                "path": str(foto),
                "kind": "image",
                "name": "foto.png",
                "mime": "image/png",
            },
        )
        item5 = _wait_message(bob_q)
        decrypted5 = bob.receive_message(item5)
        assert decrypted5 is not None
        assert decrypted5["kind"] == "image"
        saved = Path(decrypted5["media"]["path"])
        assert saved.read_bytes() == foto_bytes
        assert saved.stat().st_mode & 0o777 == 0o600

        # La foto de perfil viaja cifrada y el contacto la guarda.
        alice.set_avatar(
            str(tmp_path / "foto.png"),
            base64.b64encode(b"miniatura-avatar").decode(),
        )
        alice.send_message(bob.user_id, "mi nueva foto")
        item7 = _wait_message(bob_q)
        decrypted7 = bob.receive_message(item7)
        assert decrypted7 is not None
        assert Path(bob.peer_avatar(alice.user_id)).read_bytes() == b"miniatura-avatar"

        # Confirmaciones de entrega (✓) y lectura (✓✓).
        bob.set_receipts(True, True)
        alice.set_receipts(True, True)
        alice.send_message(bob.user_id, "¿llegó este?")
        item6 = _wait_message(bob_q)
        decrypted6 = bob.receive_message(item6)
        assert decrypted6 is not None
        receipt = alice.receive_message(_wait_message(alice_q))
        assert receipt is not None and receipt.get("receipt") is True
        assert receipt["read"] is False
        sent6 = next(
            m for m in alice.messages(bob.user_id) if m["text"] == "¿llegó este?"
        )
        assert sent6.get("delivered") is True
        bob.mark_read(alice.user_id)
        read_marker = alice.receive_message(_wait_message(alice_q))
        assert read_marker is not None and read_marker["read"] is True
        sent6 = next(
            m for m in alice.messages(bob.user_id) if m["text"] == "¿llegó este?"
        )
        assert sent6.get("read") is True

        # El servidor no debe contener el texto plano en ningún lado.
        blob = db.read_bytes()
        assert b"esto es secreto" not in blob
        assert b"todo cifrado" not in blob
        assert b"mensaje ef" not in blob
        assert foto_bytes not in blob
        assert base64.b64encode(foto_bytes) not in blob

        # Sin servidor accesible se abre la bóveda local en modo solo lectura.
        vault_copy = tmp_path / "alice-copy.vault.json"
        vault_copy.write_bytes((tmp_path / "alice.vault.json").read_bytes())
        offline = login_account(
            f"http://127.0.0.1:{_free_port()}",
            alice.user_id,
            "clave-alicia-123",
            vault_copy,
        )
        try:
            assert offline.offline is True
            assert offline.messages(bob.user_id)  # el historial local está disponible
            try:
                offline.send_message(bob.user_id, "no debería salir")
            except Exception:
                pass
            else:
                raise AssertionError("se permitió enviar sin conexión")
        finally:
            offline.close()

        # El servidor rechaza sobres con remitente falsificado.
        try:
            forged = dict(item["envelope"])
            forged["sender"] = bob.user_id
            alice.api.send(alice.token, bob.user_id, forged)
        except ApiError:
            pass
        else:
            raise AssertionError("el servidor aceptó un remitente falsificado")
    finally:
        for listener in listeners:
            listener.stop()
        for manager in (alice, bob):
            if manager:
                manager.close()
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        if previous_home is None:
            os.environ.pop("MEDUSA_HOME", None)
        else:
            os.environ["MEDUSA_HOME"] = previous_home


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        test_vault_roundtrip(tmp)
        print("OK  test_vault_roundtrip")
        test_end_to_end(tmp)
        print("OK  test_end_to_end")
    print("\nIntegración completa: OK")
