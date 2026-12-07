"""Configuración del cliente.

La dirección del servidor no se muestra en la interfaz (plataforma privada).
Se puede fijar con la variable de entorno MEDUSA_SERVER o en
``~/.medusa/config.json`` con la forma ``{"server_url": "https://..."}``.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULT_SERVER = "http://127.0.0.1:8000"


def _migrate_legacy_home(target: Path) -> None:
    """Renombra la carpeta de datos antigua (~/.obscura o ~/.securemsg) una vez."""
    if target.exists():
        return
    for name in (".obscura", ".securemsg"):
        legacy = Path.home() / name
        if not legacy.exists():
            continue
        try:
            legacy.rename(target)
            return
        except OSError:
            pass


def config_dir() -> Path:
    override = os.environ.get("MEDUSA_HOME")
    if override:
        return Path(override)
    target = Path.home() / ".medusa"
    _migrate_legacy_home(target)
    return target


def attachments_dir() -> Path:
    """Carpeta local para adjuntos ya descifrados (solo en este equipo)."""
    path = config_dir() / "media" / "attachments"
    path.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
        os.chmod(path, 0o700)
    except OSError:
        pass
    return path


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
    from_env = os.environ.get("MEDUSA_SERVER")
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
