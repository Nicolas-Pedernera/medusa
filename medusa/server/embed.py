"""Servidor embebido en el cliente.

Medusa está pensada para funcionar sin ningún servicio externo: si no hay un
servidor disponible en la dirección configurada, el cliente puede levantar uno
local (API + WebSocket + SQLite) automáticamente.

* Sin internet: todo queda en tu equipo (``~/.medusa/server.db``).
* En red local: el servidor se anuncia por UDP y los demás clientes Medusa de
  la misma red lo encuentran solos. No hace falta internet ni configurar nada.

Se puede desactivar con ``MEDUSA_EMBED_SERVER=0``; el descubrimiento
automático, con ``MEDUSA_LAN_DISCOVERY=0`` (en ese caso escucha solo en
127.0.0.1 salvo que se fije ``MEDUSA_EMBED_HOST``).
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


def ensure_embedded_server(server_url: str, timeout: float = 15.0) -> str:
    """Asegura un servidor Medusa y devuelve la URL que hay que usar.

    Solo actúa si la URL apunta a esta máquina (no pisa servidores remotos).
    Si no hay nada escuchando, primero busca otro Medusa anunciado en la red
    local; si no encuentra, levanta uno embebido y lo anuncia.
    """
    global _thread
    parsed = urlparse(server_url)
    if parsed.hostname not in LOCAL_HOSTS:
        return server_url
    if _healthy(server_url):
        return server_url  # ya hay un servidor escuchando

    discovery = os.environ.get("MEDUSA_LAN_DISCOVERY", "1") != "0"
    if discovery:
        from ..client.lan import discover

        found = discover()
        if found:
            return found

    port = parsed.port or 8000
    with _lock:
        if _thread is not None and _thread.is_alive():
            return server_url
        # La base del servidor embebido vive en la carpeta local de datos.
        from ..client.config import config_dir

        os.environ.setdefault("MEDUSA_DB", str(config_dir() / "server.db"))
        from . import app as app_module

        host = os.environ.get("MEDUSA_EMBED_HOST")
        if host is None:
            host = "0.0.0.0" if discovery else "127.0.0.1"
        config = uvicorn.Config(
            app_module.app,
            host=host,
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
        if discovery:
            from ..client.lan import announce

            announce(port)

    deadline = time.time() + timeout
    while time.time() < deadline:
        if _healthy(server_url):
            return server_url
        time.sleep(0.1)
    return server_url
