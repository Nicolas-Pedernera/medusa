"""Servidor embebido en el cliente.

Medusa está pensada para funcionar sin ningún servicio externo: si no hay un
servidor disponible en la dirección configurada, el cliente puede levantar uno
local (API + WebSocket + SQLite) automáticamente.

* Sin internet: todo queda en tu equipo (``~/.medusa/server.db``).
* En red local: arrancá con ``MEDUSA_EMBED_HOST=0.0.0.0`` y tus contactos se
  conectan a ``http://TU-IP:8000``. No hace falta internet, solo la misma red.

Se puede desactivar con ``MEDUSA_EMBED_SERVER=0``.
"""
from __future__ import annotations

import os
import threading
import time
from urllib.parse import urlparse

import httpx
import uvicorn

_lock = threading.Lock()
_thread: threading.Thread | None = None

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def _healthy(url: str, timeout: float = 0.5) -> bool:
    try:
        return (
            httpx.get(url.rstrip("/") + "/api/health", timeout=timeout).status_code
            == 200
        )
    except httpx.HTTPError:
        return False


def ensure_embedded_server(server_url: str, timeout: float = 15.0) -> bool:
    """Levanta un servidor local si no hay uno disponible en ``server_url``.

    Solo actúa si la URL apunta a esta máquina (no pisa servidores remotos).
    Devuelve True si quedó un servidor disponible para usar.
    """
    global _thread
    parsed = urlparse(server_url)
    if parsed.hostname not in LOCAL_HOSTS:
        return False
    if _healthy(server_url):
        return False  # ya hay un servidor escuchando

    port = parsed.port or 8000
    with _lock:
        if _thread is not None and _thread.is_alive():
            return True
        # La base del servidor embebido vive en la carpeta local de datos.
        from ..client.config import config_dir

        os.environ.setdefault("MEDUSA_DB", str(config_dir() / "server.db"))
        from . import app as app_module

        config = uvicorn.Config(
            app_module.app,
            host=os.environ.get("MEDUSA_EMBED_HOST", "127.0.0.1"),
            port=port,
            log_level="warning",
            access_log=False,
            server_header=False,
        )
        server = uvicorn.Server(config)
        _thread = threading.Thread(
            target=server.run, daemon=True, name="medusa-embedded-server"
        )
        _thread.start()

    deadline = time.time() + timeout
    while time.time() < deadline:
        if _healthy(server_url):
            return True
        time.sleep(0.1)
    return False
