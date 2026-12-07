"""Smoke test de la GUI (offscreen). No requiere pantalla."""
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
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from medusa.client.manager import register_account  # noqa: E402
from medusa.client.ui import MainWindow, STYLE, build_style, palette_for  # noqa: E402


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
    raise RuntimeError("el servidor no arrancó")


def _pump(app: QApplication, predicate, timeout: float = 12.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.processEvents()
        if predicate():
            return
        time.sleep(0.02)
    raise AssertionError("se agotó el tiempo esperando la condición")


def test_gui_smoke(tmp_path: Path) -> None:
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["MEDUSA_DB"] = str(tmp_path / "server.db")
    env["MEDUSA_PORT"] = str(port)
    proc = subprocess.Popen(
        [sys.executable, "run_server.py"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    alice = bob = None
    previous_home = os.environ.get("MEDUSA_HOME")
    os.environ["MEDUSA_HOME"] = str(tmp_path / "home")
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    window = None
    try:
        _wait_server(base)
        alice = register_account(base, "clave-alicia-123", tmp_path / "a.vault.json")
        bob = register_account(base, "clave-bruno-123", tmp_path / "b.vault.json")
        alice.add_contact(bob.user_id)
        bob.add_contact(alice.user_id)

        window = MainWindow(alice)
        window.show()
        app.processEvents()

        assert window.contact_list.count() == 1
        window._select_peer(bob.user_id)
        app.processEvents()
        assert window.current_peer == bob.user_id
        assert window.stack.currentIndex() == 1

        # Bruno envía; la ventana de Alicia lo recibe y descifra.
        bob.send_message(alice.user_id, "hola alicia, soy bruno")
        _pump(
            app,
            lambda: any(
                m["text"] == "hola alicia, soy bruno" and not m["mine"]
                for m in alice.messages(bob.user_id)
            ),
        )
        assert window.chat_layout.count() >= 2  # burbuja + stretch

        # Alicia responde desde la interfaz.
        window.message_input.setText("hola bruno, te leo fuerte y claro")
        window._send()
        _pump(
            app,
            lambda: any(
                m["text"] == "hola bruno, te leo fuerte y claro" and m["mine"]
                for m in alice.messages(bob.user_id)
            ),
        )
        _pump(app, lambda: window.chat_layout.count() >= 3)

        # Perfil, apariencia y autodestrucción.
        alice.set_nickname("Alicia")
        window._refresh_identity_label()
        assert "Alicia" in window.id_label.text()
        alice.set_auto_destruct(True, 30)
        window._update_destruct_label()
        assert "30" in window.destruct_label.text()
        assert palette_for("light")["bg1"] in build_style("light").lower()
        assert palette_for("classic")["bg1"] in build_style("classic").lower()
        # El acento elegido se aplica y se adapta a cada tema.
        assert palette_for("dark", "azul") != palette_for("dark", "violeta")
        assert palette_for("light", "azul")["accent"] != palette_for("dark", "azul")["accent"]
        assert palette_for("classic", "verde") != palette_for("dark", "verde")
        print("GUI OK: contactos por ID, recepción, envío y ajustes funcionando")
    finally:
        if window is not None:
            window.close()
        for manager in (alice, bob):
            if manager:
                manager.close()
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        if previous_home is None:
            os.environ.pop("MEDUSA_HOME", None)
        else:
            os.environ["MEDUSA_HOME"] = previous_home


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmpdir:
        test_gui_smoke(Path(tmpdir))
    print("Smoke test GUI: OK")
