"""Descubrimiento de servidores Medusa en la red local, sin internet.

Cada cliente que hospeda un servidor embebido lo anuncia por UDP broadcast y
los demás lo escuchan y se conectan a él automáticamente. No usa DNS ni
servicios externos: solo la red local.
"""
from __future__ import annotations

import json
import socket
import threading
import time

DISCOVERY_PORT = 47823
MAGIC = "medusa-lan-v1"
BROADCAST = "255.255.255.255"

_lock = threading.Lock()
_announcer: threading.Event | None = None
_announced_port: int | None = None


def encode(port: int) -> bytes:
    return json.dumps({"app": MAGIC, "port": int(port)}).encode("utf-8")


def decode(data: bytes) -> int | None:
    try:
        payload = json.loads(data.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict) or payload.get("app") != MAGIC:
        return None
    port = payload.get("port")
    if not isinstance(port, int) or not 0 < port < 65536:
        return None
    return port


def discover(timeout: float = 1.2, port: int = DISCOVERY_PORT) -> str:
    """Escucha anuncios y devuelve ``http://IP:puerto`` del primero que aparezca."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", port))
        sock.settimeout(timeout)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                data, addr = sock.recvfrom(1024)
            except socket.timeout:
                return ""
            found = decode(data)
            if found:
                return f"http://{addr[0]}:{found}"
        return ""
    except OSError:
        return ""
    finally:
        sock.close()


def announce(port: int, interval: float = 2.0, address: str = BROADCAST) -> None:
    """Anuncia este servidor mientras el proceso siga vivo."""
    global _announcer, _announced_port
    with _lock:
        if _announcer is not None and not _announcer.is_set():
            if _announced_port == port:
                return
            _announcer.set()  # cambió el puerto: reiniciar el anuncio
        stop = threading.Event()
        _announcer = stop
        _announced_port = port

    def loop() -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        packet = encode(port)
        try:
            while not stop.is_set():
                try:
                    sock.sendto(packet, (address, DISCOVERY_PORT))
                except OSError:
                    pass
                stop.wait(interval)
        finally:
            sock.close()

    threading.Thread(target=loop, daemon=True, name="medusa-lan-announcer").start()
