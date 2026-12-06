"""Interfaz de escritorio de SecureMsg (PySide6)."""
from __future__ import annotations

import time
from typing import Callable

from PySide6.QtCore import QObject, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .api import WebSocketListener
from .manager import SessionManager, login_account, register_account

STYLE = """
* {
    font-family: 'Inter', 'Segoe UI', 'Noto Sans', 'DejaVu Sans', sans-serif;
    font-size: 13px;
    color: #e2e8f0;
}
QWidget#root {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #081120, stop:1 #0e1a30);
}
QFrame#card {
    background-color: #0f1a2e;
    border: 1px solid #1e2d47;
    border-radius: 18px;
}
QLabel#brand { font-size: 26px; font-weight: 700; }
QLabel#subtitle { color: #8ba0bd; font-size: 12px; }
QLabel#hint { color: #7c8ea9; font-size: 11px; }
QLabel#error { color: #f87171; font-size: 12px; }
QLabel#statusOk { color: #34d399; font-size: 11px; }
QLabel#statusWarn { color: #fbbf24; font-size: 11px; }

QLineEdit {
    background-color: #0a1526;
    border: 1px solid #23334e;
    border-radius: 9px;
    padding: 10px 12px;
    selection-background-color: #0ea5e9;
}
QLineEdit:focus { border: 1px solid #38bdf8; }
QLineEdit:disabled { color: #5b6b82; }

QPushButton {
    border: none;
    border-radius: 9px;
    padding: 10px 16px;
    font-weight: 600;
}
QPushButton#primary {
    background-color: #0ea5e9;
    color: #04121f;
}
QPushButton#primary:hover { background-color: #38bdf8; }
QPushButton#primary:pressed { background-color: #0284c7; }
QPushButton#primary:disabled { background-color: #274057; color: #7f93aa; }
QPushButton#secondary {
    background-color: transparent;
    border: 1px solid #2b3e5c;
    color: #c7d5e8;
}
QPushButton#secondary:hover { background-color: #16243b; border-color: #3b5578; }
QPushButton#secondary:disabled { color: #5b6b82; border-color: #22314a; }
QPushButton#link {
    background: transparent;
    color: #7dd3fc;
    padding: 4px;
    font-weight: 500;
}
QPushButton#link:hover { color: #bae6fd; }
QPushButton#icon {
    background: transparent;
    color: #93a8c4;
    font-size: 16px;
    padding: 2px 8px;
    border-radius: 6px;
}
QPushButton#icon:hover { background-color: #17263d; color: #e2e8f0; }

QFrame#topbar {
    background-color: #0b1626;
    border-bottom: 1px solid #1b2a42;
}
QLabel#appname { font-size: 15px; font-weight: 700; }
QLabel#userchip { color: #9fb3cc; font-size: 12px; }
QLabel#onlineDot { font-size: 14px; }

QWidget#leftPanel { background-color: #0b1626; }
QLabel#sectionTitle {
    color: #7f93ac;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
}
QListWidget {
    background: transparent;
    border: none;
    outline: 0;
}
QListWidget::item {
    border-radius: 10px;
    margin: 2px 6px;
}
QListWidget::item:selected { background-color: #14304d; }
QListWidget::item:hover { background-color: #10233a; }

QLabel#contactName { font-size: 13px; }
QLabel#unread {
    background-color: #0ea5e9;
    color: #04121f;
    border-radius: 9px;
    font-size: 10px;
    font-weight: 700;
    padding: 1px 6px;
}

QWidget#chatPanel { background-color: #081120; }
QFrame#chatHeader {
    background-color: #0b1626;
    border-bottom: 1px solid #1b2a42;
}
QLabel#peerName { font-size: 16px; font-weight: 700; }
QLabel#fingerprint {
    color: #6f829c;
    font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
    font-size: 10px;
}
QLabel#emptyTitle { color: #93a7c0; font-size: 18px; font-weight: 600; }
QLabel#emptyHint { color: #64748b; font-size: 12px; }

QScrollArea#chatScroll { background: transparent; border: none; }
QWidget#chatInner { background: transparent; }

QFrame#bubbleMine {
    background-color: #0f6fa8;
    border-radius: 14px;
}
QFrame#bubbleOther {
    background-color: #16243a;
    border: 1px solid #22314a;
    border-radius: 14px;
}
QLabel#textMine { color: #f2f9ff; font-size: 13px; }
QLabel#textOther { color: #e2e8f0; font-size: 13px; }
QLabel#timeMine {
    color: #bfe6ff;
    font-size: 10px;
}
QLabel#timeOther { color: #7f93ac; font-size: 10px; }

QFrame#composer {
    background-color: #0b1626;
    border-top: 1px solid #1b2a42;
}
QLabel#lockNote { color: #5f7a99; font-size: 11px; }

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #22344e;
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: #2f4767; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""


def _mono() -> QFont:
    font = QFont("JetBrains Mono")
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setPointSize(8)
    return font


class WsBridge(QObject):
    message = Signal(object)
    presence = Signal(object)
    status = Signal(str)


class AuthWorker(QThread):
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, action: Callable[[], SessionManager]):
        super().__init__()
        self._action = action

    def run(self) -> None:
        try:
            manager = self._action()
        except Exception as exc:  # noqa: BLE001 - se muestra al usuario
            self.failed.emit(str(exc))
            return
        self.done.emit(manager)


class SendWorker(QThread):
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, manager: SessionManager, peer: str, text: str):
        super().__init__()
        self._manager = manager
        self._peer = peer
        self._text = text

    def run(self) -> None:
        try:
            message = self._manager.send_message(self._peer, self._text)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
            return
        self.done.emit(message)


# --- login -----------------------------------------------------------------

class LoginWindow(QWidget):
    def __init__(self, on_success: Callable[[SessionManager], None]):
        super().__init__()
        self._on_success = on_success
        self._worker: AuthWorker | None = None
        self.setObjectName("root")
        self.setWindowTitle("SecureMsg — Acceso")
        self.setMinimumSize(460, 600)

        root = QVBoxLayout(self)
        root.setContentsMargins(48, 36, 48, 36)
        root.addStretch()

        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(30, 30, 30, 26)
        card_layout.setSpacing(12)

        brand = QLabel("🔒 SecureMsg")
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        card_layout.addWidget(brand)

        subtitle = QLabel("Mensajería cifrada extremo a extremo")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        card_layout.addWidget(subtitle)
        card_layout.addSpacing(12)

        card_layout.addWidget(self._label("Servidor"))
        self.server_input = QLineEdit("http://127.0.0.1:8000")
        card_layout.addWidget(self.server_input)

        card_layout.addWidget(self._label("Usuario"))
        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("tu_usuario")
        card_layout.addWidget(self.user_input)

        card_layout.addWidget(self._label("Contraseña"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("mínimo 8 caracteres")
        card_layout.addWidget(self.password_input)

        self.status_label = QLabel("")
        self.status_label.setObjectName("error")
        self.status_label.setWordWrap(True)
        card_layout.addWidget(self.status_label)

        self.login_button = QPushButton("Ingresar")
        self.login_button.setObjectName("primary")
        self.login_button.clicked.connect(self._login)
        card_layout.addWidget(self.login_button)

        self.register_button = QPushButton("Crear cuenta en este dispositivo")
        self.register_button.setObjectName("secondary")
        self.register_button.clicked.connect(self._register)
        card_layout.addWidget(self.register_button)

        hint = QLabel(
            "La contraseña protege tus claves en este equipo. Si la perdés, "
            "no se pueden recuperar tus conversaciones."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        card_layout.addSpacing(4)
        card_layout.addWidget(hint)

        root.addWidget(card)
        root.addStretch()

        self.password_input.returnPressed.connect(self._login)

    @staticmethod
    def _label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("sectionTitle")
        return label

    def _set_busy(self, busy: bool, message: str = "") -> None:
        self.login_button.setEnabled(not busy)
        self.register_button.setEnabled(not busy)
        for field in (self.server_input, self.user_input, self.password_input):
            field.setEnabled(not busy)
        if message:
            self.status_label.setObjectName("hint")
            self.status_label.setText(message)
            self.status_label.setStyleSheet("color: #7dd3fc;")
        elif not busy:
            self.status_label.setText("")

    def _validate(self) -> tuple[str, str, str] | None:
        server = self.server_input.text().strip()
        username = self.user_input.text().strip()
        password = self.password_input.text()
        if not server or not username or not password:
            self._error("Completá servidor, usuario y contraseña.")
            return None
        if len(password) < 8:
            self._error("La contraseña debe tener al menos 8 caracteres.")
            return None
        return server, username, password

    def _error(self, message: str) -> None:
        self.status_label.setObjectName("error")
        self.status_label.setStyleSheet("color: #f87171;")
        self.status_label.setText(message)

    def _run(self, action: Callable[[], SessionManager], busy_text: str) -> None:
        self._set_busy(True, busy_text)
        self._worker = AuthWorker(action)
        self._worker.done.connect(self._success)
        self._worker.failed.connect(self._failed)
        self._worker.start()

    def _success(self, manager: SessionManager) -> None:
        self._set_busy(False)
        self._on_success(manager)

    def _failed(self, message: str) -> None:
        self._set_busy(False)
        self._error(message)

    def _login(self) -> None:
        values = self._validate()
        if not values:
            return
        server, username, password = values
        self._run(
            lambda: login_account(server, username, password),
            "Abriendo tu bóveda cifrada…",
        )

    def _register(self) -> None:
        values = self._validate()
        if not values:
            return
        server, username, password = values
        self._run(
            lambda: register_account(server, username, password),
            "Generando claves y registrando la cuenta…",
        )


# --- contactos --------------------------------------------------------------

class ContactItem(QWidget):
    def __init__(self, name: str):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 7, 12, 7)
        layout.setSpacing(8)

        self.dot = QLabel("●")
        self.dot.setFixedWidth(12)
        self.dot.setStyleSheet("color: #475569; font-size: 11px;")
        layout.addWidget(self.dot)

        self.name_label = QLabel(name)
        self.name_label.setObjectName("contactName")
        layout.addWidget(self.name_label, 1)

        self.unread_label = QLabel("")
        self.unread_label.setObjectName("unread")
        self.unread_label.hide()
        layout.addWidget(self.unread_label)

        self.set_online(False)

    def set_online(self, online: bool) -> None:
        color = "#34d399" if online else "#475569"
        self.dot.setStyleSheet(f"color: {color}; font-size: 11px;")

    def set_unread(self, count: int) -> None:
        if count > 0:
            self.unread_label.setText(str(count))
            self.unread_label.show()
        else:
            self.unread_label.hide()


# --- ventana principal ------------------------------------------------------

class MainWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, manager: SessionManager):
        super().__init__()
        self.manager = manager
        self.current_peer: str | None = None
        self.online: set[str] = set()
        self.unread: dict[str, int] = {}
        self._items: dict[str, tuple[QListWidgetItem, ContactItem]] = {}
        self._ws: WebSocketListener | None = None
        self._bridge = WsBridge()
        self._bridge.message.connect(self._on_ws_message)
        self._bridge.presence.connect(self._on_presence)
        self._bridge.status.connect(self._on_ws_status)
        self._send_worker: SendWorker | None = None
        self._closed = False

        self.setWindowTitle("SecureMsg")
        self.resize(1120, 740)
        self.setMinimumSize(900, 600)
        self._build_ui()
        self._start_ws()
        self.refresh_users()

    # --- construcción de UI -------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("root")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_topbar())
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)
        splitter.addWidget(self._build_left())
        splitter.addWidget(self._build_right())
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([300, 820])
        root.addWidget(splitter, 1)

    def _build_topbar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("topbar")
        bar.setFixedHeight(58)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(18, 0, 18, 0)
        layout.setSpacing(10)

        title = QLabel("🔒 SecureMsg")
        title.setObjectName("appname")
        layout.addWidget(title)

        e2ee = QLabel("E2EE")
        e2ee.setStyleSheet(
            "color:#7dd3fc;border:1px solid #1d4e6e;border-radius:8px;"
            "padding:2px 7px;font-size:10px;font-weight:700;"
        )
        layout.addWidget(e2ee)
        layout.addStretch()

        self.ws_status = QLabel("Conectando…")
        self.ws_status.setObjectName("statusWarn")
        layout.addWidget(self.ws_status)

        user = QLabel(f"👤 {self.manager.username}")
        user.setObjectName("userchip")
        user.setToolTip(
            "Tu huella de identidad:\n" + self.manager.self_fingerprint()
        )
        layout.addWidget(user)

        logout = QPushButton("Salir")
        logout.setObjectName("secondary")
        logout.setFixedHeight(30)
        logout.clicked.connect(self._logout)
        layout.addWidget(logout)
        return bar

    def _build_left(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("leftPanel")
        panel.setMinimumWidth(250)
        panel.setMaximumWidth(360)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 14, 8, 10)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setContentsMargins(10, 0, 4, 0)
        title = QLabel("CONTACTOS")
        title.setObjectName("sectionTitle")
        header.addWidget(title)
        header.addStretch()
        refresh = QPushButton("⟳")
        refresh.setObjectName("icon")
        refresh.setToolTip("Actualizar contactos")
        refresh.clicked.connect(self.refresh_users)
        header.addWidget(refresh)
        layout.addLayout(header)

        self.contact_list = QListWidget()
        self.contact_list.setSpacing(1)
        self.contact_list.currentItemChanged.connect(self._on_contact_selected)
        layout.addWidget(self.contact_list, 1)

        note = QLabel("Tus claves privadas nunca salen de este equipo.")
        note.setObjectName("lockNote")
        note.setWordWrap(True)
        note.setContentsMargins(10, 0, 10, 0)
        layout.addWidget(note)
        return panel

    def _build_right(self) -> QWidget:
        self.stack = QStackedWidget()
        self.stack.setObjectName("chatPanel")

        empty = QWidget()
        empty.setObjectName("chatPanel")
        empty_layout = QVBoxLayout(empty)
        empty_layout.addStretch()
        lock = QLabel("🔐")
        lock.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        lock.setStyleSheet("font-size: 46px;")
        empty_layout.addWidget(lock)
        title = QLabel("Elegí un contacto para empezar")
        title.setObjectName("emptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addWidget(title)
        hint = QLabel(
            "Cada mensaje se cifra con una clave nueva (X3DH + Double Ratchet).\n"
            "El servidor solo transporta texto cifrado."
        )
        hint.setObjectName("emptyHint")
        hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addWidget(hint)
        empty_layout.addStretch()
        self.stack.addWidget(empty)

        chat = QWidget()
        chat.setObjectName("chatPanel")
        chat_layout = QVBoxLayout(chat)
        chat_layout.setContentsMargins(0, 0, 0, 0)
        chat_layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("chatHeader")
        header.setFixedHeight(62)
        hlayout = QHBoxLayout(header)
        hlayout.setContentsMargins(18, 6, 18, 6)
        hlayout.setSpacing(12)
        avatar = QLabel("👤")
        avatar.setStyleSheet("font-size: 22px;")
        hlayout.addWidget(avatar)
        info = QVBoxLayout()
        info.setSpacing(1)
        self.peer_name = QLabel("—")
        self.peer_name.setObjectName("peerName")
        info.addWidget(self.peer_name)
        self.peer_fingerprint = QLabel("")
        self.peer_fingerprint.setObjectName("fingerprint")
        self.peer_fingerprint.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        info.addWidget(self.peer_fingerprint)
        hlayout.addLayout(info)
        hlayout.addStretch()
        self.peer_status = QLabel("")
        self.peer_status.setObjectName("statusWarn")
        hlayout.addWidget(self.peer_status)
        chat_layout.addWidget(header)

        self.chat_scroll = QScrollArea()
        self.chat_scroll.setObjectName("chatScroll")
        self.chat_scroll.setWidgetResizable(True)
        inner = QWidget()
        inner.setObjectName("chatInner")
        self.chat_layout = QVBoxLayout(inner)
        self.chat_layout.setContentsMargins(22, 16, 22, 16)
        self.chat_layout.setSpacing(6)
        self.chat_layout.addStretch(1)
        self.chat_scroll.setWidget(inner)
        chat_layout.addWidget(self.chat_scroll, 1)

        composer = QFrame()
        composer.setObjectName("composer")
        composer_layout = QVBoxLayout(composer)
        composer_layout.setContentsMargins(18, 10, 18, 12)
        composer_layout.setSpacing(6)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.message_input = QLineEdit()
        self.message_input.setPlaceholderText("Escribí un mensaje cifrado…")
        self.message_input.returnPressed.connect(self._send)
        row.addWidget(self.message_input, 1)
        self.send_button = QPushButton("Enviar")
        self.send_button.setObjectName("primary")
        self.send_button.setFixedWidth(96)
        self.send_button.clicked.connect(self._send)
        row.addWidget(self.send_button)
        composer_layout.addLayout(row)
        lock_note = QLabel("🔒 Cifrado extremo a extremo · el servidor no puede leer esto")
        lock_note.setObjectName("lockNote")
        composer_layout.addWidget(lock_note)
        chat_layout.addWidget(composer)

        self.stack.addWidget(chat)
        self._set_chat_enabled(False)
        return self.stack

    def _set_chat_enabled(self, enabled: bool) -> None:
        self.message_input.setEnabled(enabled)
        self.send_button.setEnabled(enabled)

    # --- red ---------------------------------------------------------------

    def _start_ws(self) -> None:
        self._ws = WebSocketListener(
            self.manager.api.base_url,
            self.manager.token,
            self._bridge.message.emit,
            self._bridge.status.emit,
        )
        self._ws.start()

    def _on_ws_status(self, status: str) -> None:
        if status == "connected":
            self.ws_status.setText("● En línea")
            self.ws_status.setStyleSheet("color:#34d399;font-size:11px;")
        elif status == "reconnecting":
            self.ws_status.setText("● Reconectando…")
            self.ws_status.setStyleSheet("color:#fbbf24;font-size:11px;")
        else:
            self.ws_status.setText("● Desconectado")
            self.ws_status.setStyleSheet("color:#f87171;font-size:11px;")

    def _on_ws_message(self, item: dict) -> None:
        if item.get("type") != "message":
            return
        try:
            message = self.manager.receive_message(item)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(
                self,
                "Mensaje rechazado",
                f"No se pudo descifrar o verificar un mensaje:\n\n{exc}",
            )
            return
        if message is None:
            return

        peer = message["from"]
        self._ensure_contact(peer)
        if peer == self.current_peer:
            self._add_bubble(message)
        else:
            self.unread[peer] = self.unread.get(peer, 0) + 1
            self._refresh_contact_item(peer)

    def _on_presence(self, payload: dict) -> None:
        user = payload.get("user")
        online = bool(payload.get("online"))
        if not user:
            return
        if online:
            self.online.add(user)
        else:
            self.online.discard(user)
        self._refresh_contact_item(user)
        if user == self.current_peer:
            self._update_peer_status()

    # --- contactos ---------------------------------------------------------

    def refresh_users(self) -> None:
        try:
            users = self.manager.api.list_users(self.manager.token)
        except Exception as exc:  # noqa: BLE001
            self.ws_status.setText("● Sin conexión")
            self.ws_status.setStyleSheet("color:#f87171;font-size:11px;")
            self.ws_status.setToolTip(str(exc))
            return
        self.online = {u["username"] for u in users if u.get("online")}
        names = sorted(u["username"] for u in users)
        for name in names:
            self._ensure_contact(name)
        # Quitar contactos que ya no existen en el servidor.
        for name in list(self._items):
            if name not in names:
                item, _ = self._items.pop(name)
                row = self.contact_list.row(item)
                self.contact_list.takeItem(row)
        if self.current_peer:
            self._select_peer(self.current_peer)

    def _ensure_contact(self, name: str) -> None:
        if name in self._items:
            self._refresh_contact_item(name)
            return
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, name)
        item.setSizeHint(QSize(0, 44))
        widget = ContactItem(name)

        # Insertar en orden alfabético.
        row = 0
        while row < self.contact_list.count():
            existing = self.contact_list.item(row).data(Qt.ItemDataRole.UserRole)
            if existing and existing > name:
                break
            row += 1
        self.contact_list.insertItem(row, item)
        self.contact_list.setItemWidget(item, widget)
        self._items[name] = (item, widget)
        self._refresh_contact_item(name)

    def _refresh_contact_item(self, name: str) -> None:
        entry = self._items.get(name)
        if not entry:
            return
        item, widget = entry
        widget.set_online(name in self.online)
        widget.set_unread(self.unread.get(name, 0))

    def _on_contact_selected(self, current: QListWidgetItem | None, _previous) -> None:
        if current is None:
            return
        name = current.data(Qt.ItemDataRole.UserRole)
        if name:
            self._open_chat(name)

    def _select_peer(self, name: str) -> None:
        entry = self._items.get(name)
        if not entry:
            return
        self.contact_list.setCurrentItem(entry[0])

    def _open_chat(self, peer: str) -> None:
        self.current_peer = peer
        self.unread.pop(peer, None)
        self._refresh_contact_item(peer)
        self.peer_name.setText(peer)
        fingerprint = self.manager.peer_fingerprint(peer)
        self.peer_fingerprint.setText(
            f"Huella: {fingerprint}" if fingerprint else "Huella: se conocerá al intercambiar el primer mensaje"
        )
        self._update_peer_status()
        self.stack.setCurrentIndex(1)
        self._set_chat_enabled(True)
        self._render_messages(peer)
        self.message_input.setFocus()

    def _update_peer_status(self) -> None:
        if not self.current_peer:
            return
        if self.current_peer in self.online:
            self.peer_status.setText("● En línea")
            self.peer_status.setStyleSheet("color:#34d399;font-size:11px;")
        else:
            self.peer_status.setText("● Desconectado")
            self.peer_status.setStyleSheet("color:#64748b;font-size:11px;")

    # --- mensajes ----------------------------------------------------------

    def _clear_chat(self) -> None:
        while self.chat_layout.count() > 1:
            item = self.chat_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _render_messages(self, peer: str) -> None:
        self._clear_chat()
        for message in self.manager.messages(peer):
            self._add_bubble(message)
        self._scroll_bottom()

    def _add_bubble(self, message: dict) -> None:
        mine = bool(message.get("mine"))
        row = QWidget()
        row.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        hl = QHBoxLayout(row)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)

        bubble = QFrame()
        bubble.setObjectName("bubbleMine" if mine else "bubbleOther")
        bubble.setMaximumWidth(560)
        bubble.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        bl = QVBoxLayout(bubble)
        bl.setContentsMargins(13, 8, 13, 6)
        bl.setSpacing(2)

        text = QLabel(message.get("text", ""))
        text.setWordWrap(True)
        text.setObjectName("textMine" if mine else "textOther")
        text.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.LinksAccessibleByMouse
        )
        bl.addWidget(text)

        stamp = QLabel(time.strftime("%H:%M", time.localtime(message.get("ts", time.time()))))
        stamp.setObjectName("timeMine" if mine else "timeOther")
        stamp.setAlignment(Qt.AlignmentFlag.AlignRight)
        bl.addWidget(stamp)

        if mine:
            hl.addStretch(1)
            hl.addWidget(bubble)
        else:
            hl.addWidget(bubble)
            hl.addStretch(1)

        self.chat_layout.insertWidget(self.chat_layout.count() - 1, row)
        QTimer.singleShot(0, self._scroll_bottom)

    def _scroll_bottom(self) -> None:
        bar = self.chat_scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _send(self) -> None:
        if not self.current_peer or self._send_worker is not None:
            return
        text = self.message_input.text().strip()
        if not text:
            return
        self.message_input.clear()
        self.message_input.setEnabled(False)
        self.send_button.setEnabled(False)
        self._send_worker = SendWorker(self.manager, self.current_peer, text)
        self._send_worker.done.connect(self._on_sent)
        self._send_worker.failed.connect(self._on_send_failed)
        self._send_worker.finished.connect(self._on_send_finished)
        self._send_worker.start()

    def _on_sent(self, message: dict) -> None:
        if self.current_peer and message["from"] == self.manager.username:
            self._add_bubble(message)

    def _on_send_failed(self, error: str) -> None:
        QMessageBox.warning(self, "No se pudo enviar", error)

    def _on_send_finished(self) -> None:
        self._send_worker = None
        self.message_input.setEnabled(True)
        self.send_button.setEnabled(True)
        self.message_input.setFocus()

    # --- cierre ------------------------------------------------------------

    def _logout(self) -> None:
        self._shutdown()
        self.logout_requested.emit()

    def _shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._ws is not None:
            self._ws.stop()
            self._ws = None
        if self._send_worker is not None:
            self._send_worker.wait(2000)
        try:
            self.manager.close()
        except Exception:  # noqa: BLE001
            pass

    def closeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        self._shutdown()
        super().closeEvent(event)


# --- controlador -----------------------------------------------------------

class AppController:
    def __init__(self) -> None:
        self.app = QApplication.instance() or QApplication([])
        self.app.setApplicationName("SecureMsg")
        self.app.setStyleSheet(STYLE)
        self.login: LoginWindow | None = None
        self.main: MainWindow | None = None

    def start(self) -> int:
        self.show_login()
        return self.app.exec()

    def show_login(self) -> None:
        self.login = LoginWindow(self._on_login)
        self.login.show()

    def _on_login(self, manager: SessionManager) -> None:
        self.main = MainWindow(manager)
        self.main.logout_requested.connect(self._on_logout)
        self.main.show()
        if self.login is not None:
            self.login.close()
            self.login = None

    def _on_logout(self) -> None:
        if self.main is not None:
            self.main.close()
            self.main = None
        self.show_login()
