"""Test de integración: servidor real + dos clientes + WebSocket.

Se ejecuta sin GUI. Levanta el servidor en un puerto temporal, registra dos
usuarios, intercambia mensajes y comprueba que el servidor solo guarda ciphertext.
"""
from __future__ import annotations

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

from securemsg.client.api import ApiClient, ApiError, WebSocketListener  # noqa: E402
from securemsg.client.manager import (  # noqa: E402
    login_account,
    register_account,
)
from securemsg.client.vault import Vault, VaultError  # noqa: E402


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
    env["SECUREMSG_DB"] = str(db)
    env["SECUREMSG_PORT"] = str(port)
    proc = subprocess.Popen(
        [sys.executable, "run_server.py"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    listeners: list[WebSocketListener] = []
    alice = bob = None
    try:
        _wait_server(base)

        alice = register_account(base, "alicia", "clave-alicia-123", tmp_path / "alice.vault.json")
        bob = register_account(base, "bruno", "clave-bruno-123", tmp_path / "bob.vault.json")
        assert alice.self_fingerprint() != bob.self_fingerprint()

        # Alicia envía mientras Bruno está offline: queda en cola.
        sent = alice.send_message("bruno", "hola bruno, esto es secreto")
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
        assert decrypted["from"] == "alicia"
        assert item["envelope"]["type"] == "prekey"

        # Bruno responde: el sobre ya es de sesión establecida.
        alice_q: "queue.Queue[dict]" = queue.Queue()
        alice_ws = WebSocketListener(
            base, alice.token, alice_q.put, lambda status: None
        )
        alice_ws.start()
        listeners.append(alice_ws)
        time.sleep(0.5)

        bob.send_message("alicia", "recibido, todo cifrado")
        item2 = _wait_message(alice_q)
        decrypted2 = alice.receive_message(item2)
        assert decrypted2 is not None
        assert decrypted2["text"] == "recibido, todo cifrado"
        assert item2["envelope"]["type"] == "normal"

        # El servidor no debe contener el texto plano en ningún lado.
        blob = db.read_bytes()
        assert b"esto es secreto" not in blob
        assert b"todo cifrado" not in blob

        # El servidor rechaza sobres con remitente falsificado.
        try:
            forged = dict(item["envelope"])
            forged["sender"] = "bruno"
            alice.api.send(alice.token, "bruno", forged)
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


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        test_vault_roundtrip(tmp)
        print("OK  test_vault_roundtrip")
        test_end_to_end(tmp)
        print("OK  test_end_to_end")
    print("\nIntegración completa: OK")
