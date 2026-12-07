"""Preferencias del dispositivo (tema, fondo de chat, etc.).

No contienen secretos: se guardan fuera de la bóveda cifrada para poder
aplicarlas antes de iniciar sesión.
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
from pathlib import Path

from .config import config_dir

THEMES = ("dark", "light", "classic")
THEME_LABELS = {
    "dark": "Oscuro",
    "light": "Claro",
    "classic": "Clásico",
}

ALLOWED_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


class DevicePrefs:
    def __init__(self) -> None:
        self.path = config_dir() / "device.json"
        self.data: dict = {
            "theme": "dark",
            "wallpaper": "",
            "font_family": "",
            "font_size": 13,
            "privacy_shield": True,
        }
        try:
            loaded = json.loads(self.path.read_text("utf-8"))
            if isinstance(loaded, dict):
                self.data.update(loaded)
        except (OSError, ValueError):
            pass
        if self.data.get("theme") not in THEMES:
            self.data["theme"] = "dark"
        if not isinstance(self.data.get("wallpaper"), str):
            self.data["wallpaper"] = ""
        if not isinstance(self.data.get("font_family"), str):
            self.data["font_family"] = ""
        if not isinstance(self.data.get("remembered_id"), str):
            self.data["remembered_id"] = ""
        try:
            self.data["font_size"] = int(self.data.get("font_size") or 13)
        except (TypeError, ValueError):
            self.data["font_size"] = 13

    # --- tema ---------------------------------------------------------------

    def theme(self) -> str:
        return str(self.data.get("theme") or "dark")

    def set_theme(self, theme: str) -> None:
        if theme not in THEMES:
            raise ValueError("tema desconocido")
        self.data["theme"] = theme
        self.save()

    # --- tipografía ---------------------------------------------------------

    def font_family(self) -> str:
        return str(self.data.get("font_family") or "")

    def set_font_family(self, family: str) -> None:
        self.data["font_family"] = " ".join((family or "").split())[:80]
        self.save()

    def font_size(self) -> int:
        try:
            return int(self.data.get("font_size") or 13)
        except (TypeError, ValueError):
            return 13

    def set_font_size(self, size: int) -> None:
        self.data["font_size"] = max(9, min(22, int(size)))
        self.save()

    # --- color de acento ----------------------------------------------------

    def accent(self) -> str:
        return str(self.data.get("accent") or "violeta")

    def set_accent(self, accent: str) -> None:
        self.data["accent"] = accent
        self.save()

    # --- ID recordado -------------------------------------------------------

    def remembered_id(self) -> str:
        return str(self.data.get("remembered_id") or "")

    def set_remembered_id(self, user_id: str) -> None:
        self.data["remembered_id"] = (user_id or "").strip()
        self.save()

    # --- privacidad de pantalla ---------------------------------------------

    def privacy_shield(self) -> bool:
        return bool(self.data.get("privacy_shield", True))

    def set_privacy_shield(self, enabled: bool) -> None:
        self.data["privacy_shield"] = bool(enabled)
        self.save()

    # --- fondo de chat ------------------------------------------------------

    def wallpaper(self) -> str:
        path = str(self.data.get("wallpaper") or "")
        if path and not Path(path).exists():
            return ""
        return path

    def set_wallpaper(self, source: str) -> str:
        """Copia una imagen elegida por el usuario a la carpeta de datos."""
        src = Path(source).expanduser()
        if not src.is_file():
            raise ValueError("la imagen no existe")
        if src.suffix.lower() not in ALLOWED_IMAGE_SUFFIXES:
            raise ValueError("formato de imagen no soportado")
        media = config_dir() / "media"
        media.mkdir(parents=True, exist_ok=True)
        name = f"wallpaper-{secrets.token_hex(8)}{src.suffix.lower()}"
        dest = media / name
        shutil.copy2(src, dest)
        os.chmod(dest, 0o600)
        self.data["wallpaper"] = str(dest)
        self.save()
        return str(dest)

    def clear_wallpaper(self) -> None:
        self.data["wallpaper"] = ""
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2), "utf-8"
        )
        os.chmod(tmp, 0o600)
        tmp.replace(self.path)
