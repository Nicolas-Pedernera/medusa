"""Configuración del cliente.

La dirección del servidor no se muestra en la interfaz (plataforma privada).
Se puede fijar con la variable de entorno SECUREMSG_SERVER o en
``~/.securemsg/config.json`` con la forma ``{"server_url": "https://..."}``.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULT_SERVER = "http://127.0.0.1:8000"


def config_dir() -> Path:
    return Path(os.environ.get("SECUREMSG_HOME", Path.home() / ".securemsg"))


def _packaged_default() -> str:
    """URL incluida en el instalador (archivo opcional junto a este módulo)."""
    resource = Path(__file__).with_name("default_server.txt")
    try:
        for line in resource.read_text("utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                return line.rstrip("/")
    except OSError:
        pass
    return ""


def server_url() -> str:
    from_env = os.environ.get("SECUREMSG_SERVER")
    if from_env:
        return from_env.rstrip("/")

    config_file = config_dir() / "config.json"
    if config_file.exists():
        try:
            data = json.loads(config_file.read_text("utf-8"))
            url = str(data["server_url"]).strip()
            if url:
                return url.rstrip("/")
        except (OSError, ValueError, KeyError, TypeError):
            pass

    packaged = _packaged_default()
    if packaged:
        return packaged
    return DEFAULT_SERVER
