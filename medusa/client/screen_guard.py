"""Mitigaciones contra capturas de pantalla.

Ningún sistema de escritorio permite impedir las capturas de forma confiable:

* **Windows**: se puede excluir la ventana de las APIs de captura con
  ``SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)`` (Windows 10 2004+).
* **macOS**: se puede marcar la ventana como no compartible, pero requiere
  integración con Objective-C (pyobjc).
* **Linux (X11/Wayland)**: no existe una API estándar; cualquier capturador
  con acceso a la sesión gráfica puede fotografiar la ventana. La mitigación
  real es ocultar el contenido cuando la ventana pierde el foco.

Este módulo aplica lo que el sistema permita y devuelve un estado honesto
para poder mostrarlo en la configuración.
"""
from __future__ import annotations

import ctypes
import sys

WDA_NONE = 0x00000000
WDA_MONITOR = 0x00000001
WDA_EXCLUDEFROMCAPTURE = 0x00000011


def capture_protection(window) -> str:
    """Intenta proteger ``window`` contra capturas y devuelve el estado.

    Estados: ``excluded`` (ventana excluida de las capturas), ``monitor``
    (se muestra negro en capturas), ``unsupported`` (el sistema no lo permite).
    """
    if sys.platform == "win32":
        try:
            hwnd = int(window.winId())
            user32 = ctypes.windll.user32
            if user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE):
                return "excluded"
            if user32.SetWindowDisplayAffinity(hwnd, WDA_MONITOR):
                return "monitor"
        except (AttributeError, OSError, ValueError):
            pass
        return "unsupported"
    return "unsupported"


def capture_status_text(status: str) -> str:
    return {
        "excluded": "Las capturas de pantalla de esta ventana están bloqueadas.",
        "monitor": "Esta ventana se ve en negro en las capturas de pantalla.",
        "unsupported": (
            "Este sistema no permite bloquear capturas de pantalla. "
            "Como protección extra, el contenido se oculta cuando la ventana "
            "pierde el foco."
        ),
    }.get(status, "")
