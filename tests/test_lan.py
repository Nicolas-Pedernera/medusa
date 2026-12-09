"""Descubrimiento en la red local (sin internet)."""
from __future__ import annotations

import os
import queue
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

from medusa.client import lan
from medusa.client.api import WebSocketListener
from medusa.client.manager import register_account

ROOT = Path(__file__).resolve().parent.parent


def _free_udp_port() -> int:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]
    finally:
        sock.close()


def _free_tcp_port() -> int:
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


def test_encode_decode():
    assert lan.decode(lan.encode(8000)) == 8000


def test_decode_rechaza_paquetes_invalidos():
    assert lan.decode(b"no es json") is None
    assert lan.decode(b'{"app": "otra", "port": 8000}') is None
    assert lan.decode(b'{"app": "medusa-lan-v1", "port": 0}') is None
    assert lan.decode(b'{"app": "medusa-lan-v1", "port": "8000"}') is None


def test_discover_sin_anuncios_devuelve_vacio():
    assert lan.discover(timeout=0.2, port=_free_udp_port()) == ""


def test_discover_encuentra_el_anuncio():
    lan.announce(8000, interval=0.05, address="127.0.0.1")
    assert lan.discover(timeout=2.0) == "http://127.0.0.1:8000"


def test_dos_usuarios_chatean_por_lan(tmp_path: Path, monkeypatch):
    """Servidor en la red local + descubrimiento + mensaje E2E entre dos usuarios."""
    port = _free_tcp_port()
    local = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["MEDUSA_DB"] = str(tmp_path / "server.db")
    env["MEDUSA_PORT"] = str(port)
    env["MEDUSA_HOST"] = "0.0.0.0"  # el servidor tiene que escuchar en la LAN
    proc = subprocess.Popen(
        [sys.executable, "run_server.py"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    monkeypatch.setenv("MEDUSA_HOME", str(tmp_path / "home"))
    listener = None
    try:
        _wait_server(local)
        lan.announce(port, interval=0.05, address="127.0.0.1")

        # Puede haber otros Medusa anunciándose: esperamos al de este test.
        url = ""
        deadline = time.time() + 8
        while time.time() < deadline and not url:
            found = lan.discover(timeout=0.5)
            if found.endswith(f":{port}"):
                url = found
        assert url, "no se descubrió el servidor de la prueba en la LAN"

        alice = register_account(url, "clave-alicia-123", tmp_path / "alice.vault.json")
        bob = register_account(url, "clave-bruno-123", tmp_path / "bob.vault.json")
        alice.add_contact(bob.user_id)
        bob.add_contact(alice.user_id)

        bob_q: "queue.Queue[dict]" = queue.Queue()
        listener = WebSocketListener(url, bob.token, bob_q.put, lambda status: None)
        listener.start()

        alice.send_message(bob.user_id, "hola por LAN sin internet")
        item = _wait_message(bob_q)
        message = bob.receive_message(item)
        assert message is not None
        assert message["text"] == "hola por LAN sin internet"
        assert message["from"] == alice.user_id
    finally:
        if listener is not None:
            listener.stop()
        proc.terminate()
        proc.wait(timeout=10)
