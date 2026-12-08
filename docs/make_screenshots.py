"""Genera capturas reales de la app (offscreen) para el README."""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import httpx
from PySide6.QtWidgets import QApplication

from medusa.client.manager import register_account
from medusa.client.prefs import DevicePrefs
from medusa.client.ui import (
    LoginWindow,
    MainWindow,
    STYLE,
    SettingsDialog,
)

OUT = ROOT / "docs" / "assets" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_server(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if httpx.get(url + "/api/health", timeout=1.0).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise RuntimeError("el servidor no arrancó")


def pump(app: QApplication, predicate, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError("se agotó el tiempo")


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="medusa-shots-"))
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["MEDUSA_DB"] = str(tmp / "server.db")
    env["MEDUSA_PORT"] = str(port)
    proc = subprocess.Popen(
        [sys.executable, "run_server.py"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    os.environ["MEDUSA_HOME"] = str(tmp / "home")
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    alice = bob = carla = None
    try:
        wait_server(base)
        alice = register_account(base, "clave-alicia-123", tmp / "a.vault.json")
        bob = register_account(base, "clave-bruno-123", tmp / "b.vault.json")
        carla = register_account(base, "clave-carla-123", tmp / "c.vault.json")
        alice.set_nickname("Alicia")
        bob.set_nickname("Bruno")
        carla.set_nickname("Carla")
        for peer in (bob, carla):
            alice.add_contact(peer.user_id)
            peer.add_contact(alice.user_id)

        # Login.
        login = LoginWindow(lambda m: None, DevicePrefs())
        login.resize(430, 640)
        login.show()
        app.processEvents()
        login.grab().save(str(OUT / "login.png"))
        login.close()

        # Chat principal (la ventana escucha el WebSocket).
        window = MainWindow(alice)
        window.resize(1220, 780)
        window.show()
        app.processEvents()
        window._select_peer(bob.user_id)
        window._on_presence({"user": bob.user_id, "online": True})
        app.processEvents()

        # Conversación de ejemplo.
        conversation = [
            (bob, "Hola Alicia, ¿cómo vamos con el proyecto?"),
            (alice, "Todo listo: el servidor ya está público 🎉"),
            (bob, "¡Genial! ¿Y funciona sin internet?"),
            (alice, "Sí: cuando no hay internet, la app levanta su propio servidor y los demás equipos de la misma red se conectan solos, sin configurar nada. Los mensajes viajan cifrados de punta a punta."),
            (bob, "¿Y desde otro país?"),
            (alice, "También. El servidor de la comunidad está en línea y cualquiera se conecta solo al instalar la app."),
            (bob, "Perfecto, la pruebo y te digo 🙌"),
        ]
        for sender, text in conversation:
            app.processEvents()
            if sender is alice:
                window.message_input.setText(text)
                window._send()
                pump(app, lambda: any(m["text"] == text and m["mine"] for m in alice.messages(bob.user_id)))
            else:
                before = window.chat_layout.count()
                sender.send_message(alice.user_id, text)
                pump(app, lambda: window.chat_layout.count() > before)
            app.processEvents()

        # Carla escribe mientras Alicia está en el chat de Bruno: badge sin leer.
        window._on_presence({"user": carla.user_id, "online": True})
        carla.send_message(alice.user_id, "Alicia, ¿me pasás el instalador?")
        pump(app, lambda: window.unread.get(carla.user_id) == 1)
        app.processEvents()

        window.grab().save(str(OUT / "chat.png"))

        # Ajustes.
        dialog = SettingsDialog(alice, DevicePrefs(), lambda: None)
        dialog.resize(660, 580)
        dialog.show()
        app.processEvents()
        dialog.grab().save(str(OUT / "ajustes.png"))
        dialog.close()
        window.close()
        print("capturas guardadas en", OUT)
    finally:
        for manager in (alice, bob, carla):
            if manager:
                manager.close()
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
