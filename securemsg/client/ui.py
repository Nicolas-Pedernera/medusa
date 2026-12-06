"""Interfaz de escritorio de SecureMsg (PySide6)."""
from __future__ import annotations

import time
from typing import Callable

from PySide6.QtCore import QObject, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .api import WebSocketListener
from .config import server_url
from .ids import InvalidUserID, format_user_id, normalize_user_id
from .manager import SessionManager, login_account, register_account
from .prefs import THEME_LABELS, THEMES, DevicePrefs

from string import Template

PALETTES = {
    "dark": {
        "bg1": "#081120",
        "bg2": "#0e1a30",
        "card": "#0f1a2e",
        "panel": "#0b1626",
        "border": "#1b2a42",
        "border2": "#22314a",
        "text": "#e2e8f0",
        "muted": "#8ba0bd",
        "hint": "#7c8ea9",
        "accent": "#0ea5e9",
        "accent_hover": "#38bdf8",
        "accent_press": "#0284c7",
        "accent_text": "#04121f",
        "input": "#0a1526",
        "input_border": "#23334e",
        "selected": "#14304d",
        "hover": "#10233a",
        "icon": "#93a8c4",
        "bubble_mine": "#0f6fa8",
        "bubble_other": "#16243a",
        "bubble_other_border": "#22314a",
        "text_mine": "#f2f9ff",
        "text_other": "#e2e8f0",
        "time_mine": "#bfe6ff",
        "time_other": "#7f93ac",
        "scroll": "#22344e",
        "scroll_hover": "#2f4767",
        "lock": "#5f7a99",
        "chat": "#081120",
        "fingerprint": "#6f829c",
        "unread_bg": "#0ea5e9",
        "unread_text": "#04121f",
        "err": "#f87171",
        "ok": "#34d399",
        "warn": "#fbbf24",
        "link": "#7dd3fc",
        "overlay": "rgba(4, 10, 20, 150)",
    },
    "light": {
        "bg1": "#f8fafc",
        "bg2": "#eef2f7",
        "card": "#ffffff",
        "panel": "#ffffff",
        "border": "#dfe6ef",
        "border2": "#d7e0ea",
        "text": "#1f2937",
        "muted": "#64748b",
        "hint": "#7a889b",
        "accent": "#0284c7",
        "accent_hover": "#0369a1",
        "accent_press": "#075985",
        "accent_text": "#ffffff",
        "input": "#f8fafc",
        "input_border": "#d7e0ea",
        "selected": "#e0f2fe",
        "hover": "#f1f5f9",
        "icon": "#64748b",
        "bubble_mine": "#dbeafe",
        "bubble_other": "#ffffff",
        "bubble_other_border": "#e2e8f0",
        "text_mine": "#0c2a4a",
        "text_other": "#1f2937",
        "time_mine": "#3b6c9e",
        "time_other": "#8a99ab",
        "scroll": "#cbd5e1",
        "scroll_hover": "#94a3b8",
        "lock": "#7a889b",
        "chat": "#f1f5f9",
        "fingerprint": "#8a99ab",
        "unread_bg": "#0284c7",
        "unread_text": "#ffffff",
        "err": "#dc2626",
        "ok": "#059669",
        "warn": "#b45309",
        "link": "#0284c7",
        "overlay": "rgba(248, 250, 252, 190)",
    },
    "classic": {
        "bg1": "#f2ede3",
        "bg2": "#e7dfd0",
        "card": "#fffdf7",
        "panel": "#f7f1e5",
        "border": "#ddd2bd",
        "border2": "#d3c6ad",
        "text": "#2b2b2b",
        "muted": "#6b5d4a",
        "hint": "#877a66",
        "accent": "#a67c52",
        "accent_hover": "#8c6640",
        "accent_press": "#73512f",
        "accent_text": "#fffaf2",
        "input": "#fffdf7",
        "input_border": "#d3c6ad",
        "selected": "#e7d7bd",
        "hover": "#ece3d2",
        "icon": "#6b5d4a",
        "bubble_mine": "#d9e7c8",
        "bubble_other": "#fffdf7",
        "bubble_other_border": "#ddd2bd",
        "text_mine": "#1f2a19",
        "text_other": "#2b2b2b",
        "time_mine": "#4e6b3d",
        "time_other": "#8a7c68",
        "scroll": "#c8b99e",
        "scroll_hover": "#b3a184",
        "lock": "#877a66",
        "chat": "#efe7d8",
        "fingerprint": "#8a7c68",
        "unread_bg": "#a67c52",
        "unread_text": "#fffaf2",
        "err": "#b91c1c",
        "ok": "#15803d",
        "warn": "#a16207",
        "link": "#8c6640",
        "overlay": "rgba(250, 246, 238, 190)",
    },
}

_STYLE_TEMPLATE = Template(
    """
* {
    font-family: 'Inter', 'Segoe UI', 'Noto Sans', 'DejaVu Sans', sans-serif;
    font-size: 13px;
    color: ${text};
}
QWidget#root, QWidget#settingsRoot {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 ${bg1}, stop:1 ${bg2});
}
QFrame#card {
    background-color: ${card};
    border: 1px solid ${border};
    border-radius: 18px;
}
QLabel#brand { font-size: 26px; font-weight: 700; }
QLabel#subtitle { color: ${muted}; font-size: 12px; }
QLabel#hint { color: ${hint}; font-size: 11px; }
QLabel#error { color: ${err}; font-size: 12px; }
QLabel#statusOk { color: ${ok}; font-size: 11px; }
QLabel#statusWarn { color: ${warn}; font-size: 11px; }

QLineEdit {
    background-color: ${input};
    border: 1px solid ${input_border};
    border-radius: 9px;
    padding: 10px 12px;
    selection-background-color: ${accent};
    selection-color: ${accent_text};
}
QLineEdit:focus { border: 1px solid ${accent_hover}; }
QLineEdit:disabled { color: ${hint}; }
QLineEdit[readOnly="true"] { color: ${muted}; }

QPushButton {
    border: none;
    border-radius: 9px;
    padding: 10px 16px;
    font-weight: 600;
}
QPushButton#primary {
    background-color: ${accent};
    color: ${accent_text};
}
QPushButton#primary:hover { background-color: ${accent_hover}; }
QPushButton#primary:pressed { background-color: ${accent_press}; }
QPushButton#primary:disabled { background-color: ${border2}; color: ${muted}; }
QPushButton#secondary {
    background-color: transparent;
    border: 1px solid ${border2};
    color: ${text};
}
QPushButton#secondary:hover { background-color: ${hover}; border-color: ${accent}; }
QPushButton#secondary:disabled { color: ${hint}; border-color: ${border}; }
QPushButton#link {
    background: transparent;
    color: ${link};
    padding: 4px;
    font-weight: 500;
}
QPushButton#link:hover { color: ${accent_hover}; }
QPushButton#icon {
    background: transparent;
    color: ${icon};
    font-size: 16px;
    padding: 2px 8px;
    border-radius: 6px;
}
QPushButton#icon:hover { background-color: ${hover}; color: ${text}; }

QFrame#topbar {
    background-color: ${panel};
    border-bottom: 1px solid ${border};
}
QLabel#appname { font-size: 15px; font-weight: 700; }
QLabel#userchip { color: ${muted}; font-size: 12px; }
QLabel#badge {
    color: ${link};
    border: 1px solid ${border2};
    border-radius: 8px;
    padding: 2px 7px;
    font-size: 10px;
    font-weight: 700;
}
QLabel#onlineDot { font-size: 14px; }

QWidget#leftPanel { background-color: ${panel}; }
QLabel#sectionTitle {
    color: ${muted};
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
QListWidget::item:selected { background-color: ${selected}; }
QListWidget::item:hover { background-color: ${hover}; }

QLabel#contactName { font-size: 13px; font-weight: 600; }
QLabel#contactSub { color: ${hint}; font-size: 10px; }
QLabel#unread {
    background-color: ${unread_bg};
    color: ${unread_text};
    border-radius: 9px;
    font-size: 10px;
    font-weight: 700;
    padding: 1px 6px;
}

QWidget#chatPanel { background-color: ${chat}; }
QFrame#chatHeader {
    background-color: ${panel};
    border-bottom: 1px solid ${border};
}
QLabel#peerName { font-size: 16px; font-weight: 700; }
QLabel#fingerprint {
    color: ${fingerprint};
    font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
    font-size: 10px;
}
QLabel#emptyTitle { color: ${muted}; font-size: 18px; font-weight: 600; }
QLabel#emptyHint { color: ${hint}; font-size: 12px; }

QScrollArea#chatScroll { background: transparent; border: none; }
QWidget#chatInner { background: transparent; }

QFrame#bubbleMine {
    background-color: ${bubble_mine};
    border-radius: 14px;
}
QFrame#bubbleOther {
    background-color: ${bubble_other};
    border: 1px solid ${bubble_other_border};
    border-radius: 14px;
}
QLabel#textMine { color: ${text_mine}; font-size: 13px; }
QLabel#textOther { color: ${text_other}; font-size: 13px; }
QLabel#timeMine { color: ${time_mine}; font-size: 10px; }
QLabel#timeOther { color: ${time_other}; font-size: 10px; }

QFrame#composer {
    background-color: ${panel};
    border-top: 1px solid ${border};
}
QLabel#lockNote { color: ${lock}; font-size: 11px; }

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: ${scroll};
    border-radius: 4px;
    min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: ${scroll_hover}; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

QDialog { background-color: ${card}; }
QTabWidget::pane {
    border: 1px solid ${border};
    border-radius: 10px;
    background-color: ${card};
    top: -1px;
}
QTabBar::tab {
    background: transparent;
    color: ${muted};
    padding: 8px 16px;
    margin-right: 4px;
    border-radius: 7px;
}
QTabBar::tab:selected { background-color: ${selected}; color: ${text}; }
QTabBar::tab:hover { color: ${text}; }
QCheckBox { color: ${text}; spacing: 8px; }
QCheckBox::indicator {
    width: 18px; height: 18px; border-radius: 5px;
    border: 1px solid ${input_border}; background: ${input};
}
QCheckBox::indicator:checked { background: ${accent}; border-color: ${accent}; }
QComboBox {
    background-color: ${input};
    border: 1px solid ${input_border};
    border-radius: 8px;
    padding: 8px 10px;
}
QComboBox QAbstractItemView {
    background-color: ${card};
    border: 1px solid ${border};
    selection-background-color: ${selected};
    selection-color: ${text};
}
QSlider::groove:horizontal {
    height: 4px; background: ${input_border}; border-radius: 2px;
}
QSlider::sub-page:horizontal { background: ${accent}; border-radius: 2px; }
QSlider::handle:horizontal {
    width: 16px; height: 16px; margin: -6px 0;
    border-radius: 8px; background: ${accent};
}
QMenu {
    background-color: ${card};
    border: 1px solid ${border};
    border-radius: 8px;
    padding: 6px;
}
QMenu::item { padding: 7px 22px 7px 12px; border-radius: 6px; }
QMenu::item:selected { background-color: ${selected}; }
QToolTip {
    background-color: ${card};
    color: ${text};
    border: 1px solid ${border};
    padding: 5px;
}
QGroupBox {
    border: 1px solid ${border};
    border-radius: 10px;
    margin-top: 12px;
    padding: 14px 12px 12px 12px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
    color: ${muted};
}
"""
)


def build_style(theme: str = "dark") -> str:
    return _STYLE_TEMPLATE.substitute(PALETTES.get(theme, PALETTES["dark"]))


# Compatibilidad con versiones anteriores / tests.
STYLE = build_style("dark")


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
        self._mode = "login"
        self.setObjectName("root")
        self.setWindowTitle("SecureMsg — Acceso")
        self.setMinimumSize(460, 620)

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

        subtitle = QLabel("Plataforma privada · acceso con ID")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        card_layout.addWidget(subtitle)
        card_layout.addSpacing(12)

        card_layout.addWidget(self._label("ID de usuario"))
        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("123 456 789")
        self.user_input.setMaxLength(11)
        self.user_input.textChanged.connect(self._format_id_field)
        card_layout.addWidget(self.user_input)
        id_hint = QLabel("Es el número que compartís con tus contactos.")
        id_hint.setObjectName("hint")
        card_layout.addWidget(id_hint)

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

        self.register_button = QPushButton("Crear cuenta nueva")
        self.register_button.setObjectName("secondary")
        self.register_button.clicked.connect(self._register)
        card_layout.addWidget(self.register_button)

        hint = QLabel(
            "Al crear una cuenta se te asigna un ID nuevo. La contraseña protege "
            "tus claves en este equipo y no se puede recuperar."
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

    def _format_id_field(self, text: str) -> None:
        digits = "".join(ch for ch in text if ch.isdigit())[:9]
        formatted = " ".join(digits[i : i + 3] for i in range(0, len(digits), 3))
        if formatted != text:
            self.user_input.blockSignals(True)
            self.user_input.setText(formatted)
            self.user_input.setCursorPosition(len(formatted))
            self.user_input.blockSignals(False)

    def _set_busy(self, busy: bool, message: str = "") -> None:
        self.login_button.setEnabled(not busy)
        self.register_button.setEnabled(not busy)
        for field in (self.user_input, self.password_input):
            field.setEnabled(not busy)
        if message:
            self.status_label.setObjectName("hint")
            self.status_label.setText(message)
            self.status_label.setStyleSheet("color: #7dd3fc;")
        elif not busy:
            self.status_label.setText("")

    def _error(self, message: str) -> None:
        self.status_label.setObjectName("error")
        self.status_label.setStyleSheet("color: #f87171;")
        self.status_label.setText(message)

    def _password(self) -> str | None:
        password = self.password_input.text()
        if len(password) < 8:
            self._error("La contraseña debe tener al menos 8 caracteres.")
            return None
        return password

    def _run(self, action: Callable[[], SessionManager], busy_text: str, mode: str) -> None:
        self._mode = mode
        self._set_busy(True, busy_text)
        self._worker = AuthWorker(action)
        self._worker.done.connect(self._success)
        self._worker.failed.connect(self._failed)
        self._worker.start()

    def _success(self, manager: SessionManager) -> None:
        self._set_busy(False)
        if self._mode == "register":
            display = format_user_id(manager.user_id)
            QApplication.clipboard().setText(manager.user_id)
            QMessageBox.information(
                self,
                "Cuenta creada",
                f"Tu ID es:\n\n{display}\n\n"
                "Ya lo copiamos al portapapeles. Guardalo: lo necesitás para "
                "entrar y para que tus contactos te agreguen.\n\n"
                "Recordá que la contraseña no se puede recuperar.",
            )
        self._on_success(manager)

    def _failed(self, message: str) -> None:
        self._set_busy(False)
        self._error(message)

    def _login(self) -> None:
        try:
            user_id = normalize_user_id(self.user_input.text())
        except InvalidUserID as exc:
            self._error(str(exc))
            return
        password = self._password()
        if password is None:
            return
        server = server_url()
        self._run(
            lambda: login_account(server, user_id, password),
            "Abriendo tu bóveda cifrada…",
            "login",
        )

    def _register(self) -> None:
        password = self._password()
        if password is None:
            return
        server = server_url()
        self._run(
            lambda: register_account(server, password),
            "Generando claves y creando tu cuenta…",
            "register",
        )


# --- contactos --------------------------------------------------------------

class ContactItem(QWidget):
    def __init__(self, name: str, sub: str = ""):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(8)

        self.dot = QLabel("●")
        self.dot.setFixedWidth(12)
        self.dot.setStyleSheet("color: #475569; font-size: 11px;")
        layout.addWidget(self.dot)

        info = QVBoxLayout()
        info.setSpacing(0)
        self.name_label = QLabel(name)
        self.name_label.setObjectName("contactName")
        info.addWidget(self.name_label)
        self.sub_label = QLabel(sub)
        self.sub_label.setObjectName("contactSub")
        info.addWidget(self.sub_label)
        layout.addLayout(info, 1)

        self.unread_label = QLabel("")
        self.unread_label.setObjectName("unread")
        self.unread_label.hide()
        layout.addWidget(self.unread_label)

        self.set_labels(name, sub)
        self.set_online(False)

    def set_labels(self, name: str, sub: str) -> None:
        self.name_label.setText(name)
        self.sub_label.setText(sub)
        self.sub_label.setVisible(bool(sub))

    def set_online(self, online: bool) -> None:
        color = "#34d399" if online else "#475569"
        self.dot.setStyleSheet(f"color: {color}; font-size: 11px;")

    def set_unread(self, count: int) -> None:
        if count > 0:
            self.unread_label.setText(str(count))
            self.unread_label.show()
        else:
            self.unread_label.hide()


class WallpaperWidget(QWidget):
    """Contenedor del chat que dibuja una imagen de fondo ajustada."""

    def __init__(self) -> None:
        super().__init__()
        self._pixmap = QPixmap()
        self._overlay = QColor(4, 10, 20, 150)

    def set_wallpaper(self, path: str, overlay: QColor) -> None:
        self._pixmap = QPixmap(path) if path else QPixmap()
        self._overlay = overlay
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (API Qt)
        super().paintEvent(event)
        if self._pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        scaled = self._pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)
        painter.fillRect(self.rect(), self._overlay)
        painter.end()


# --- ajustes ----------------------------------------------------------------

DESTRUCT_DURATIONS = [
    (5, "5 segundos"),
    (15, "15 segundos"),
    (30, "30 segundos"),
    (60, "1 minuto"),
    (300, "5 minutos"),
    (900, "15 minutos"),
    (1800, "30 minutos"),
    (3600, "1 hora"),
    (21600, "6 horas"),
    (86400, "24 horas"),
    (604800, "7 días"),
]


class SettingsDialog(QDialog):
    def __init__(
        self,
        manager: SessionManager,
        prefs: DevicePrefs,
        on_apply: Callable[[], None],
    ):
        super().__init__()
        self.manager = manager
        self.prefs = prefs
        self._on_apply = on_apply
        self._wallpaper_pending: str | None = None

        self.setObjectName("settingsRoot")
        self.setWindowTitle("Ajustes")
        self.setMinimumSize(560, 480)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(14)

        title = QLabel("Ajustes")
        title.setObjectName("brand")
        title.setStyleSheet("font-size: 22px;")
        layout.addWidget(title)

        tabs = QTabWidget()
        tabs.addTab(self._profile_tab(), "Perfil")
        tabs.addTab(self._chat_tab(), "Chats")
        tabs.addTab(self._appearance_tab(), "Apariencia")
        layout.addWidget(tabs, 1)

        footer = QLabel("SecureMsg · plataforma privada")
        footer.setObjectName("hint")
        footer.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(footer)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        save_button = buttons.button(QDialogButtonBox.StandardButton.Save)
        save_button.setText("Guardar")
        save_button.setObjectName("primary")
        cancel_button = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel_button.setText("Cancelar")
        cancel_button.setObjectName("secondary")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # --- pestañas -----------------------------------------------------------

    def _profile_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 18, 16, 16)
        layout.setSpacing(10)

        layout.addWidget(self._section("Número de usuario (no se puede cambiar)"))
        id_row = QHBoxLayout()
        id_field = QLineEdit(format_user_id(self.manager.user_id))
        id_field.setReadOnly(True)
        id_row.addWidget(id_field, 1)
        copy = QPushButton("Copiar")
        copy.setObjectName("secondary")
        copy.clicked.connect(
            lambda: QApplication.clipboard().setText(self.manager.user_id)
        )
        id_row.addWidget(copy)
        layout.addLayout(id_row)
        layout.addWidget(
            self._hint(
                "Compartí este número solo con personas de confianza. Es tu "
                "identidad en la plataforma y no cambia nunca."
            )
        )

        layout.addSpacing(10)
        layout.addWidget(self._section("Apodo"))
        self.nick_input = QLineEdit(self.manager.nickname())
        self.nick_input.setMaxLength(32)
        self.nick_input.setPlaceholderText("Ej.: Nico")
        layout.addWidget(self.nick_input)
        layout.addWidget(
            self._hint(
                "El apodo viaja cifrado dentro de tus mensajes. Tus contactos lo "
                "verán la próxima vez que les escribas; tu ID sigue siendo el mismo."
            )
        )
        layout.addStretch()

        fingerprint = QLabel(f"Huella de este dispositivo:\n{self.manager.self_fingerprint()}")
        fingerprint.setObjectName("fingerprint")
        fingerprint.setWordWrap(True)
        layout.addWidget(fingerprint)
        return tab

    def _chat_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 18, 16, 16)
        layout.setSpacing(10)

        layout.addWidget(self._section("Autodestrucción"))
        enabled, seconds = self.manager.auto_destruct()
        self.destruct_check = QCheckBox(
            "Borrar automáticamente los mensajes después de un tiempo"
        )
        self.destruct_check.setChecked(enabled)
        layout.addWidget(self.destruct_check)

        current = 0
        for index, (value, _label) in enumerate(DESTRUCT_DURATIONS):
            if value <= seconds:
                current = index
        self.time_slider = QSlider(Qt.Orientation.Horizontal)
        self.time_slider.setRange(0, len(DESTRUCT_DURATIONS) - 1)
        self.time_slider.setValue(current)
        self.time_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.time_slider.setTickInterval(1)
        layout.addWidget(self.time_slider)

        self.time_label = QLabel("")
        self.time_label.setObjectName("statusWarn")
        layout.addWidget(self.time_label)
        self.time_slider.valueChanged.connect(self._update_time_label)
        self.time_slider.valueChanged.connect(self._sync_destruct_state)
        self.destruct_check.toggled.connect(self._sync_destruct_state)
        self._update_time_label()
        self._sync_destruct_state()

        layout.addWidget(
            self._hint(
                "El temporizador se aplica a los mensajes nuevos y borra la copia "
                "local de ambos lados. La otra persona siempre puede hacer una "
                "captura de pantalla antes de que se borre."
            )
        )
        layout.addStretch()
        return tab

    def _appearance_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 18, 16, 16)
        layout.setSpacing(10)

        layout.addWidget(self._section("Tema"))
        self.theme_combo = QComboBox()
        for theme in THEMES:
            self.theme_combo.addItem(THEME_LABELS[theme], theme)
        index = self.theme_combo.findData(self.prefs.theme())
        self.theme_combo.setCurrentIndex(index if index >= 0 else 0)
        layout.addWidget(self.theme_combo)

        layout.addSpacing(10)
        layout.addWidget(self._section("Fondo del chat"))
        self.wallpaper_label = QLabel()
        self.wallpaper_label.setObjectName("hint")
        self.wallpaper_label.setWordWrap(True)
        layout.addWidget(self.wallpaper_label)
        self._refresh_wallpaper_label()

        row = QHBoxLayout()
        choose = QPushButton("Elegir imagen…")
        choose.setObjectName("secondary")
        choose.clicked.connect(self._choose_wallpaper)
        row.addWidget(choose)
        remove = QPushButton("Quitar fondo")
        remove.setObjectName("secondary")
        remove.clicked.connect(self._clear_wallpaper)
        row.addWidget(remove)
        row.addStretch()
        layout.addLayout(row)

        layout.addWidget(
            self._hint(
                "La imagen se copia a la carpeta local de SecureMsg y solo se usa "
                "en este equipo."
            )
        )
        layout.addStretch()
        return tab

    # --- utilidades de UI ---------------------------------------------------

    @staticmethod
    def _section(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("sectionTitle")
        return label

    @staticmethod
    def _hint(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("hint")
        label.setWordWrap(True)
        return label

    def _update_time_label(self) -> None:
        _value, label = DESTRUCT_DURATIONS[self.time_slider.value()]
        self.time_label.setText(f"Tiempo: {label}")

    def _sync_destruct_state(self) -> None:
        self.time_slider.setEnabled(self.destruct_check.isChecked())
        self.time_label.setEnabled(self.destruct_check.isChecked())

    def _refresh_wallpaper_label(self) -> None:
        if self._wallpaper_pending is not None:
            if self._wallpaper_pending:
                self.wallpaper_label.setText(
                    "Fondo seleccionado: "
                    + self._wallpaper_pending.rsplit("/", 1)[-1]
                )
            else:
                self.wallpaper_label.setText("Sin fondo personalizado.")
            return
        current = self.prefs.wallpaper()
        self.wallpaper_label.setText(
            "Fondo actual: " + current.rsplit("/", 1)[-1]
            if current
            else "Sin fondo personalizado."
        )

    def _choose_wallpaper(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Elegir imagen de fondo",
            "",
            "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if path:
            self._wallpaper_pending = path
            self._refresh_wallpaper_label()

    def _clear_wallpaper(self) -> None:
        self._wallpaper_pending = ""
        self._refresh_wallpaper_label()

    # --- guardado -----------------------------------------------------------

    def _save(self) -> None:
        try:
            self.manager.set_nickname(self.nick_input.text())
            value, _label = DESTRUCT_DURATIONS[self.time_slider.value()]
            self.manager.set_auto_destruct(
                self.destruct_check.isChecked(), value
            )
            self.prefs.set_theme(self.theme_combo.currentData())
            if self._wallpaper_pending is not None:
                if self._wallpaper_pending:
                    self.prefs.set_wallpaper(self._wallpaper_pending)
                else:
                    self.prefs.clear_wallpaper()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "No se pudo guardar", str(exc))
            return
        self._on_apply()
        self.accept()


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
        self.prefs = DevicePrefs()

        self.setWindowTitle("SecureMsg")
        self.resize(1120, 740)
        self.setMinimumSize(900, 600)
        self._build_ui()
        self._apply_appearance()
        self._start_ws()
        self.manager.purge_expired()
        self.load_contacts()

        self._purge_timer = QTimer(self)
        self._purge_timer.setInterval(1000)
        self._purge_timer.timeout.connect(self._purge_expired)
        self._purge_timer.start()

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
        e2ee.setObjectName("badge")
        layout.addWidget(e2ee)
        layout.addStretch()

        self.ws_status = QLabel("Conectando…")
        self.ws_status.setObjectName("statusWarn")
        layout.addWidget(self.ws_status)

        self.avatar_label = QLabel("👤")
        self.avatar_label.setFixedWidth(22)
        self.avatar_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.avatar_label.setStyleSheet("font-size: 16px;")
        layout.addWidget(self.avatar_label)

        self.id_label = QLabel("")
        self.id_label.setObjectName("userchip")
        self.id_label.setToolTip(
            "Tu ID para compartir.\nHuella de identidad:\n"
            + self.manager.self_fingerprint()
        )
        layout.addWidget(self.id_label)
        self._refresh_identity_label()

        copy_id = QPushButton("⧉")
        copy_id.setObjectName("icon")
        copy_id.setToolTip("Copiar mi ID")
        copy_id.clicked.connect(self._copy_id)
        layout.addWidget(copy_id)

        settings = QPushButton("⚙")
        settings.setObjectName("icon")
        settings.setToolTip("Ajustes")
        settings.clicked.connect(self._open_settings)
        layout.addWidget(settings)

        logout = QPushButton("Salir")
        logout.setObjectName("secondary")
        logout.setFixedHeight(30)
        logout.clicked.connect(self._logout)
        layout.addWidget(logout)
        return bar

    def _refresh_identity_label(self) -> None:
        nickname = self.manager.nickname()
        ident = f"ID  {format_user_id(self.manager.user_id)}"
        self.id_label.setText(f"{nickname}  ·  {ident}" if nickname else ident)
        if nickname:
            self.avatar_label.setText(nickname[0].upper())
        else:
            self.avatar_label.setText("👤")

    def _copy_id(self) -> None:
        QApplication.clipboard().setText(self.manager.user_id)
        original = self.id_label.text()
        self.id_label.setText(original + "   ✓")
        QTimer.singleShot(1400, self._refresh_identity_label)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self.manager, self.prefs, self._apply_appearance)
        dialog.exec()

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
        add = QPushButton("+")
        add.setObjectName("icon")
        add.setToolTip("Agregar contacto por ID")
        add.clicked.connect(self._add_contact_dialog)
        header.addWidget(add)
        layout.addLayout(header)

        self.contact_list = QListWidget()
        self.contact_list.setSpacing(1)
        self.contact_list.currentItemChanged.connect(self._on_contact_selected)
        self.contact_list.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.contact_list.customContextMenuRequested.connect(self._contact_menu)
        layout.addWidget(self.contact_list, 1)

        note = QLabel("Compartí tu ID solo con personas de confianza.")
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
            "Agregá un contacto con su ID para empezar a chatear."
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
        self.chat_inner = WallpaperWidget()
        self.chat_inner.setObjectName("chatInner")
        self.chat_layout = QVBoxLayout(self.chat_inner)
        self.chat_layout.setContentsMargins(22, 16, 22, 16)
        self.chat_layout.setSpacing(6)
        self.chat_layout.addStretch(1)
        self.chat_scroll.setWidget(self.chat_inner)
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
        footer = QHBoxLayout()
        lock_note = QLabel("🔒 Cifrado extremo a extremo · el servidor no puede leer esto")
        lock_note.setObjectName("lockNote")
        footer.addWidget(lock_note)
        footer.addStretch()
        self.destruct_label = QLabel("")
        self.destruct_label.setObjectName("statusWarn")
        footer.addWidget(self.destruct_label)
        composer_layout.addLayout(footer)
        chat_layout.addWidget(composer)

        self.stack.addWidget(chat)
        self._set_chat_enabled(False)
        return self.stack

    def _set_chat_enabled(self, enabled: bool) -> None:
        self.message_input.setEnabled(enabled)
        self.send_button.setEnabled(enabled)

    # --- apariencia y autodestrucción --------------------------------------

    def _apply_appearance(self) -> None:
        theme = self.prefs.theme()
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(build_style(theme))
        overlays = {
            "dark": QColor(4, 10, 20, 150),
            "light": QColor(248, 250, 252, 190),
            "classic": QColor(250, 246, 238, 190),
        }
        self.chat_inner.set_wallpaper(
            self.prefs.wallpaper(), overlays.get(theme, overlays["dark"])
        )
        self._refresh_identity_label()
        self._update_destruct_label()
        for peer in list(self._items):
            self._refresh_contact_item(peer)
        self._update_peer_header()

    def _update_destruct_label(self) -> None:
        enabled, seconds = self.manager.auto_destruct()
        if not enabled:
            self.destruct_label.setText("")
            return
        label = next(
            (text for value, text in DESTRUCT_DURATIONS if value == seconds),
            f"{seconds} s",
        )
        self.destruct_label.setText(f"⏱ Autodestrucción: {label}")

    def _purge_expired(self) -> None:
        changed = self.manager.purge_expired()
        if not changed:
            return
        if self.current_peer in changed:
            self._render_messages(self.current_peer)
        for peer in changed:
            self._refresh_contact_item(peer)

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
            self._update_peer_header()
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

    def load_contacts(self) -> None:
        names = self.manager.contacts()
        for name in names:
            self._ensure_contact(name)
        # Quitar de la lista los contactos eliminados.
        for name in list(self._items):
            if name not in names:
                item, _ = self._items.pop(name)
                row = self.contact_list.row(item)
                self.contact_list.takeItem(row)
        if self.current_peer:
            self._select_peer(self.current_peer)

    def _add_contact_dialog(self) -> None:
        text, ok = QInputDialog.getText(
            self,
            "Agregar contacto",
            "Ingresá el ID de 9 dígitos que te compartieron:",
        )
        if not ok:
            return
        try:
            user_id = normalize_user_id(text)
        except InvalidUserID as exc:
            QMessageBox.warning(self, "ID inválido", str(exc))
            return
        try:
            self.manager.add_contact(user_id)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "No se pudo agregar", str(exc))
            return
        self.load_contacts()
        self._select_peer(user_id)

    def _contact_menu(self, position) -> None:
        item = self.contact_list.itemAt(position)
        if item is None:
            return
        user_id = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        alias_action = menu.addAction("Cambiar apodo…")
        copy_action = menu.addAction("Copiar ID")
        menu.addSeparator()
        delete_action = menu.addAction("Eliminar contacto")
        chosen = menu.exec(self.contact_list.mapToGlobal(position))
        if chosen is alias_action:
            current = self.manager.alias(user_id)
            text, ok = QInputDialog.getText(
                self,
                "Apodo del contacto",
                "Apodo (vacío para usar el nombre que comparte):",
                text=current,
            )
            if ok:
                self.manager.set_alias(user_id, text)
                self._refresh_contact_item(user_id)
                self._update_peer_header()
        elif chosen is copy_action:
            QApplication.clipboard().setText(user_id)
        elif chosen is delete_action:
            answer = QMessageBox.question(
                self,
                "Eliminar contacto",
                f"¿Eliminar a {format_user_id(user_id)} de tus contactos?\n"
                "El historial local se conserva.",
            )
            if answer == QMessageBox.StandardButton.Yes:
                self.manager.remove_contact(user_id)
                if self.current_peer == user_id:
                    self.current_peer = None
                    self.stack.setCurrentIndex(0)
                    self._set_chat_enabled(False)
                self.load_contacts()

    def _ensure_contact(self, name: str) -> None:
        if name in self._items:
            self._refresh_contact_item(name)
            return
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, name)
        item.setSizeHint(QSize(0, 48))
        widget = ContactItem(*self._contact_labels(name))

        # Insertar en orden numérico.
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

    def _contact_labels(self, peer: str) -> tuple[str, str]:
        display = self.manager.display_name(peer)
        ident = format_user_id(peer)
        if display and display != ident:
            return display, ident
        return ident, ""

    def _refresh_contact_item(self, name: str) -> None:
        entry = self._items.get(name)
        if not entry:
            return
        item, widget = entry
        widget.set_labels(*self._contact_labels(name))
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
        self._update_peer_header()
        self._update_peer_status()
        self.stack.setCurrentIndex(1)
        self._set_chat_enabled(True)
        self._render_messages(peer)
        self.message_input.setFocus()

    def _update_peer_header(self) -> None:
        peer = self.current_peer
        if not peer:
            return
        display = self.manager.display_name(peer) or format_user_id(peer)
        self.peer_name.setText(display)
        fingerprint = self.manager.peer_fingerprint(peer)
        ident = format_user_id(peer)
        if fingerprint:
            self.peer_fingerprint.setText(f"ID {ident}  ·  Huella: {fingerprint}")
        else:
            self.peer_fingerprint.setText(
                f"ID {ident}  ·  Huella: se conocerá al intercambiar el primer mensaje"
            )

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

        stamp_text = time.strftime(
            "%H:%M", time.localtime(message.get("ts", time.time()))
        )
        if message.get("expires_at"):
            stamp_text += "   ⏱"
        stamp = QLabel(stamp_text)
        stamp.setObjectName("timeMine" if mine else "timeOther")
        stamp.setAlignment(Qt.AlignmentFlag.AlignRight)
        if message.get("expires_at"):
            stamp.setToolTip("Este mensaje se autodestruye")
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
        if self.current_peer and message["from"] == self.manager.user_id:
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
        self.prefs = DevicePrefs()
        self.app.setStyleSheet(build_style(self.prefs.theme()))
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
