"""Interfaz de escritorio de Medusa (PySide6)."""
from __future__ import annotations

import base64
import mimetypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path
from typing import Callable

from PySide6.QtCore import (
    QBuffer,
    QEvent,
    QFile,
    QIODevice,
    QObject,
    QRectF,
    QSize,
    Qt,
    QThread,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QFontDatabase,
    QIcon,
    QImage,
    QPainter,
    QPainterPath,
    QPixmap,
)
try:  # QtMultimedia viene en PySide6-Addons
    from PySide6.QtMultimedia import (
        QAudioFormat,
        QAudioOutput,
        QAudioSource,
        QMediaDevices,
        QMediaPlayer,
    )

    MULTIMEDIA_AVAILABLE = True
except ImportError:  # sin Addons: se usan herramientas del sistema
    MULTIMEDIA_AVAILABLE = False
    QAudioFormat = QAudioOutput = QAudioSource = None
    QMediaDevices = QMediaPlayer = None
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
    QRadioButton,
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
from .config import config_dir, server_url
from .ids import InvalidUserID, format_user_id, normalize_user_id
from .icons import icon as vector_icon
from .icons import pixmap as vector_pixmap
from .manager import SessionManager, login_account, register_account
from .vault import Vault, VaultError, default_vault_path
from .prefs import THEME_LABELS, THEMES, DevicePrefs
from .screen_guard import capture_protection, capture_status_text

from string import Template

ASSETS = Path(__file__).with_name("assets")


def app_icon() -> QIcon:
    return QIcon(str(ASSETS / "medusa.png"))


def logo_pixmap(size: int) -> QPixmap:
    pixmap = QPixmap(str(ASSETS / "medusa.png"))
    return pixmap.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def avatar_pixmap(source: str | None, size: int) -> QPixmap:
    """Avatar circular: la foto elegida o la sombra del anónimo por defecto."""
    ratio = 1.0
    app = QApplication.instance()
    if app is not None and app.primaryScreen() is not None:
        ratio = float(app.primaryScreen().devicePixelRatio())
    pixels = max(8, int(round(size * ratio)))

    image = QImage(source) if source else QImage()
    if image.isNull():
        image = QImage(str(ASSETS / "default_avatar.png"))
    image = image.scaled(
        pixels,
        pixels,
        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
        Qt.TransformationMode.SmoothTransformation,
    )
    x = max(0, (image.width() - pixels) // 2)
    y = max(0, (image.height() - pixels) // 2)
    image = image.copy(x, y, pixels, pixels)

    rounded = QImage(pixels, pixels, QImage.Format.Format_ARGB32)
    rounded.fill(Qt.GlobalColor.transparent)
    painter = QPainter(rounded)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    clip = QPainterPath()
    clip.addEllipse(QRectF(0, 0, pixels, pixels))
    painter.setClipPath(clip)
    painter.drawImage(0, 0, image)
    painter.end()

    pixmap = QPixmap.fromImage(rounded)
    pixmap.setDevicePixelRatio(ratio)
    return pixmap


PALETTES = {
    "dark": {
        "bg1": "#08040f",
        "bg2": "#150826",
        "card": "#0e0619",
        "panel": "#0a0413",
        "border": "#251240",
        "border2": "#342054",
        "text": "#efe9fb",
        "muted": "#a99bc7",
        "hint": "#8677a6",
        "accent": "#7c3aed",
        "accent_hover": "#8b5cf6",
        "accent_press": "#5b21b6",
        "accent_text": "#ffffff",
        "input": "#0b0514",
        "input_border": "#2c1a47",
        "selected": "#2a1550",
        "hover": "#180c2b",
        "icon": "#b9a9dc",
        "bubble_mine": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7c3aed, stop:1 #4c1d95)",
        "bubble_other": "#150b25",
        "bubble_other_border": "#2c1a47",
        "text_mine": "#f6f1ff",
        "text_other": "#ece6f7",
        "time_mine": "#d8c5ff",
        "time_other": "#8a7aa9",
        "scroll": "#3a2263",
        "scroll_hover": "#513286",
        "lock": "#7f6ea3",
        "chat": "#06030b",
        "fingerprint": "#8a79ab",
        "unread_bg": "#7c3aed",
        "unread_text": "#ffffff",
        "err": "#fb7185",
        "ok": "#34d399",
        "warn": "#fbbf24",
        "link": "#b79cff",
        "overlay": "rgba(8, 2, 18, 165)",
    },
    "light": {
        "bg1": "#faf8ff",
        "bg2": "#efe9fa",
        "card": "#ffffff",
        "panel": "#ffffff",
        "border": "#e6ddf3",
        "border2": "#d9cdeb",
        "text": "#241a33",
        "muted": "#6f6382",
        "hint": "#8a7ea0",
        "accent": "#7c3aed",
        "accent_hover": "#6d28d9",
        "accent_press": "#5b21b6",
        "accent_text": "#ffffff",
        "input": "#fbf9ff",
        "input_border": "#ddd3ec",
        "selected": "#ede9fe",
        "hover": "#f5f2fb",
        "icon": "#6f6382",
        "bubble_mine": "#ede9fe",
        "bubble_other": "#ffffff",
        "bubble_other_border": "#e6ddf3",
        "text_mine": "#3b0764",
        "text_other": "#241a33",
        "time_mine": "#6d28d9",
        "time_other": "#8a7ea0",
        "scroll": "#d8cdee",
        "scroll_hover": "#b9a5dd",
        "lock": "#8a7ea0",
        "chat": "#f7f3fc",
        "fingerprint": "#8a7ea0",
        "unread_bg": "#7c3aed",
        "unread_text": "#ffffff",
        "err": "#dc2626",
        "ok": "#059669",
        "warn": "#b45309",
        "link": "#7c3aed",
        "overlay": "rgba(250, 248, 255, 190)",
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
    font-family: ${font_family};
    font-size: ${font_size}px;
    color: ${text};
}
QWidget#root, QWidget#settingsRoot {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 ${bg1}, stop:1 ${bg2});
}
QFrame#card {
    background-color: ${card};
    border: 1px solid ${border2};
    border-radius: 20px;
}
QLabel#brand { font-size: 27px; font-weight: 800; letter-spacing: 2px; }
QLabel#subtitle { color: ${muted}; font-size: 12px; letter-spacing: 0.4px; }
QLabel#hint { color: ${hint}; font-size: 11px; }
QLabel#error { color: ${err}; font-size: 12px; }
QLabel#statusOk { color: ${ok}; font-size: 11px; }
QLabel#statusWarn { color: ${warn}; font-size: 11px; }

QLineEdit {
    background-color: ${input};
    border: 1px solid ${input_border};
    border-radius: 10px;
    padding: 10px 13px;
    selection-background-color: ${accent};
    selection-color: ${accent_text};
}
QLineEdit:focus { border: 1px solid ${accent}; }
QLineEdit:disabled { color: ${hint}; }
QLineEdit[readOnly="true"] { color: ${muted}; }

QPushButton {
    border: none;
    border-radius: 10px;
    padding: 10px 16px;
    font-weight: 600;
}
QPushButton#primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 ${accent_press}, stop:1 ${accent});
    color: ${accent_text};
}
QPushButton#primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 ${accent}, stop:1 ${accent_hover});
}
QPushButton#primary:pressed { background: ${accent_press}; }
QPushButton#primary:disabled { background: ${border2}; color: ${muted}; }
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
    border-radius: 8px;
}
QPushButton#icon:hover { background-color: ${hover}; color: ${text}; }
QPushButton#segment {
    background-color: ${input};
    border: 1px solid ${input_border};
    color: ${muted};
    padding: 8px 14px;
    border-radius: 9px;
    font-weight: 600;
}
QPushButton#segment:hover { border-color: ${accent}; color: ${text}; }
QPushButton#segment:checked {
    background-color: ${accent};
    border-color: ${accent};
    color: ${accent_text};
}
QRadioButton { color: ${text}; spacing: 8px; }
QRadioButton::indicator {
    width: 16px; height: 16px; border-radius: 8px;
    border: 1px solid ${input_border}; background: ${input};
}
QRadioButton::indicator:checked { background: ${accent}; border-color: ${accent}; }

QFrame#topbar {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 ${panel}, stop:1 ${card});
    border-bottom: 1px solid ${border};
}
QLabel#appname { font-size: 15px; font-weight: 800; letter-spacing: 1.5px; }
QLabel#userchip { color: ${muted}; font-size: 11px; }
QLabel#badge {
    color: ${link};
    background-color: rgba(139, 92, 246, 0.14);
    border: 1px solid ${border2};
    border-radius: 9px;
    padding: 3px 8px;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 1px;
}
QLabel#onlineDot { font-size: 14px; }

QWidget#leftPanel { background-color: ${panel}; border-right: 1px solid ${border}; }
QLabel#sectionTitle {
    color: ${muted};
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 1.4px;
}
QListWidget {
    background: transparent;
    border: none;
    outline: 0;
}
QListWidget::item {
    border-radius: 12px;
    margin: 3px 8px;
}
QListWidget::item:hover { background-color: ${hover}; }
QListWidget::item:selected { background-color: ${selected}; }

QLabel#contactName { font-size: 13px; font-weight: 700; }
QLabel#contactSub { color: ${hint}; font-size: 10px; }
QLabel#unread {
    background-color: ${unread_bg};
    color: ${unread_text};
    border-radius: 9px;
    font-size: 10px;
    font-weight: 800;
    padding: 1px 7px;
    min-width: 10px;
}

QWidget#chatPanel { background-color: ${chat}; }
QFrame#chatHeader {
    background-color: ${panel};
    border-bottom: 1px solid ${border};
}
QLabel#peerName { font-size: 16px; font-weight: 800; }
QLabel#peerAvatar {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 ${accent_hover}, stop:1 ${accent_press});
    color: #ffffff;
    border-radius: 18px;
    font-weight: 800;
    font-size: 15px;
}
QLabel#fingerprint {
    color: ${fingerprint};
    font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
    font-size: 10px;
}
QLabel#emptyTitle { color: ${muted}; font-size: 18px; font-weight: 700; }
QLabel#emptyHint { color: ${hint}; font-size: 12px; }

QScrollArea { background: transparent; border: none; }
QScrollArea#chatScroll { background: transparent; border: none; }
QWidget#chatInner { background: transparent; }

QFrame#bubbleMine {
    background: ${bubble_mine};
    border-radius: 16px;
    border-bottom-right-radius: 6px;
}
QFrame#bubbleOther {
    background-color: ${bubble_other};
    border: 1px solid ${bubble_other_border};
    border-radius: 16px;
    border-bottom-left-radius: 6px;
}
QLabel#textMine { color: ${text_mine}; font-size: 13px; background: transparent; }
QLabel#textOther { color: ${text_other}; font-size: 13px; background: transparent; }
QLabel#timeMine { color: ${time_mine}; font-size: 10px; background: transparent; }
QLabel#timeOther { color: ${time_other}; font-size: 10px; background: transparent; }
QLabel#tickDelivered { color: ${time_mine}; font-size: 10px; background: transparent; }
QLabel#tickRead { color: #60a5fa; font-size: 10px; font-weight: 700; background: transparent; }

QFrame#composer {
    background-color: ${panel};
    border-top: 1px solid ${border};
}
QLabel#lockNote { color: ${lock}; font-size: 11px; }

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 3px;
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
QTabBar { background: transparent; }
QTabWidget { background: transparent; }
QWidget#settingsPage { background: transparent; }
QTabWidget::pane {
    border: 1px solid ${border};
    border-radius: 14px;
    background-color: ${card};
    top: -1px;
    padding: 6px;
}
QTabBar::tab {
    background: transparent;
    color: ${muted};
    padding: 9px 18px;
    margin-right: 6px;
    border-radius: 9px;
    font-weight: 600;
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
    border-radius: 9px;
    padding: 8px 11px;
}
QComboBox:hover { border-color: ${accent}; }
QComboBox QAbstractItemView {
    background-color: ${card};
    border: 1px solid ${border};
    selection-background-color: ${selected};
    selection-color: ${text};
}
QSpinBox {
    background-color: ${input};
    border: 1px solid ${input_border};
    border-radius: 9px;
    padding: 6px 10px;
    color: ${text};
}
QSpinBox:focus { border-color: ${accent}; }
QSpinBox::up-button, QSpinBox::down-button {
    width: 18px;
    border: none;
    background: transparent;
}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background-color: ${hover};
    border-radius: 4px;
}
QSlider::groove:horizontal {
    height: 5px; background: ${input_border}; border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 ${accent_press}, stop:1 ${accent_hover});
    border-radius: 2px;
}
QSlider::handle:horizontal {
    width: 16px; height: 16px; margin: -6px 0;
    border-radius: 8px; background: ${accent_hover};
}
QMenu {
    background-color: ${card};
    border: 1px solid ${border2};
    border-radius: 12px;
    padding: 7px;
}
QMenu::item { padding: 8px 24px 8px 14px; border-radius: 8px; }
QMenu::item:selected { background-color: ${accent}; color: ${accent_text}; }
QMenu::separator { height: 1px; background: ${border}; margin: 6px 10px; }
QToolTip {
    background-color: ${card};
    color: ${text};
    border: 1px solid ${border2};
    border-radius: 6px;
    padding: 6px;
}
QGroupBox {
    border: 1px solid ${border};
    border-radius: 12px;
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


DEFAULT_FONT = "Inter"
# Fuentes preferidas para la interfaz; se muestran las 5 primeras instaladas.
UI_FONTS = (
    "Inter",
    "Segoe UI",
    "Roboto",
    "Noto Sans",
    "Ubuntu",
    "Cantarell",
    "DejaVu Sans",
)

# Colores de acento elegibles. El texto se ajusta para mantener contraste.
ACCENTS = {
    "azul": {
        "base": "#2563eb", "hover": "#3b82f6", "press": "#1d4ed8", "text": "#ffffff",
    },
    "verde": {
        "base": "#059669", "hover": "#10b981", "press": "#047857", "text": "#ffffff",
    },
    "rojo": {
        "base": "#dc2626", "hover": "#ef4444", "press": "#b91c1c", "text": "#ffffff",
    },
    "amarillo": {
        "base": "#d97706", "hover": "#f59e0b", "press": "#b45309", "text": "#1f1300",
    },
    "violeta": {
        "base": "#7c3aed", "hover": "#8b5cf6", "press": "#5b21b6", "text": "#ffffff",
    },
}
ACCENT_LABELS = {
    "azul": "Azul",
    "verde": "Verde",
    "rojo": "Rojo",
    "amarillo": "Amarillo",
    "violeta": "Violeta",
}


def _blend(base: str, color: str, amount: float) -> str:
    """Mezcla dos colores (amount 0 = base, 1 = color)."""
    first, second = QColor(base), QColor(color)
    return QColor(
        round(first.red() + (second.red() - first.red()) * amount),
        round(first.green() + (second.green() - first.green()) * amount),
        round(first.blue() + (second.blue() - first.blue()) * amount),
    ).name()


def palette_for(theme: str = "dark", accent: str = "violeta") -> dict[str, str]:
    """Paleta final del tema con el color de acento elegido.

    El acento se adapta a cada tema: más luminoso sobre negro, más profundo
    sobre blanco y ligeramente cálido sobre el papel del tema clásico.
    """
    values = dict(PALETTES.get(theme, PALETTES["dark"]))
    tone = ACCENTS.get(accent, ACCENTS["violeta"])
    base, hover, press = tone["base"], tone["hover"], tone["press"]
    if theme == "light":
        base = _blend(base, "#000000", 0.12)
        hover = _blend(hover, "#000000", 0.08)
        press = _blend(press, "#000000", 0.15)
    elif theme == "classic":
        base = _blend(base, values["bg1"], 0.12)
        hover = _blend(hover, values["bg1"], 0.08)
        press = _blend(press, values["bg1"], 0.16)
    else:
        base = _blend(base, "#ffffff", 0.05)
        hover = _blend(hover, "#ffffff", 0.05)

    # Teñir fondos y bordes con el acento: así el cambio de color se nota en
    # toda la interfaz y no solo en los botones.
    tint = {"dark": 0.12, "light": 0.06, "classic": 0.08}.get(theme, 0.12)
    for key, factor in (
        ("bg1", 1.0),
        ("bg2", 1.7),
        ("card", 0.8),
        ("panel", 0.9),
        ("chat", 1.1),
        ("input", 0.7),
        ("border", 2.2),
        ("border2", 1.9),
        ("input_border", 1.9),
    ):
        if key in values:
            values[key] = _blend(values[key], base, min(0.4, tint * factor))
    values.update(
        {
            "accent": base,
            "accent_hover": hover,
            "accent_press": press,
            "accent_text": tone["text"],
            "selected": _blend(values["panel"], base, 0.32),
            "hover": _blend(values["panel"], base, 0.12),
            "unread_bg": base,
            "unread_text": tone["text"],
            "link": hover,
            "text_mine": tone["text"],
            "time_mine": _blend(hover, tone["text"], 0.75),
            "bubble_mine": (
                "qlineargradient(x1:0, y1:0, x2:1, y2:1, "
                f"stop:0 {hover}, stop:1 {press})"
            ),
        }
    )
    return values


def build_style(
    theme: str = "dark",
    font_family: str = "",
    font_size: int = 13,
    accent: str = "violeta",
) -> str:
    values = palette_for(theme, accent)
    family = (font_family or DEFAULT_FONT).replace("'", "").replace('"', "")
    values["font_family"] = (
        f"'{family}', 'Segoe UI', 'Noto Sans', 'DejaVu Sans', sans-serif"
    )
    values["font_size"] = max(9, min(22, int(font_size or 13)))
    return _STYLE_TEMPLATE.substitute(values)


# Compatibilidad con versiones anteriores / tests.
STYLE = build_style("dark")


def _mono() -> QFont:
    font = QFont("JetBrains Mono")
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setPointSize(8)
    return font


def _format_duration(seconds: float) -> str:
    total = max(0, int(round(float(seconds or 0))))
    return f"{total // 60}:{total % 60:02d}"


def _message(
    parent,
    title: str,
    text: str,
    buttons: QMessageBox.StandardButton = QMessageBox.StandardButton.Ok,
) -> QMessageBox.StandardButton:
    """Cuadro de diálogo sobrio: sin iconos decorativos ni en los botones."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.NoIcon)
    box.setWindowTitle(title)
    box.setText(text)
    box.setStandardButtons(buttons)
    for button in box.buttons():
        button.setIcon(QIcon())
    return box.exec()


def _ask_text(
    parent, title: str, label: str, text: str = "", password: bool = False
) -> tuple[str, bool]:
    """QInputDialog sin iconos en OK/Cancelar."""
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setLabelText(label)
    dialog.setTextValue(text)
    if password:
        dialog.setTextEchoMode(QLineEdit.EchoMode.Password)
    for button in dialog.findChildren(QPushButton):
        button.setIcon(QIcon())
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    return dialog.textValue(), accepted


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

    def __init__(
        self,
        manager: SessionManager,
        peer: str,
        text: str,
        attachment: dict | None = None,
    ):
        super().__init__()
        self._manager = manager
        self._peer = peer
        self._text = text
        self._attachment = attachment

    def run(self) -> None:
        try:
            message = self._manager.send_message(
                self._peer, self._text, self._attachment
            )
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
            return
        self.done.emit(message)


class ClickableLabel(QLabel):
    clicked = Signal()

    def mousePressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


# --- login -----------------------------------------------------------------

class LoginWindow(QWidget):
    def __init__(
        self,
        on_success: Callable[[SessionManager], None],
        prefs: DevicePrefs | None = None,
    ):
        super().__init__()
        self._on_success = on_success
        self.prefs = prefs or DevicePrefs()
        self._worker: AuthWorker | None = None
        self._mode = "login"
        self.setObjectName("root")
        self.setWindowTitle("Medusa — Acceso")
        self.setWindowIcon(app_icon())
        self.setMinimumSize(420, 520)
        capture_protection(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)

        # El contenido se desplaza si la ventana es baja: nada queda recortado.
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        holder = QWidget()
        holder_layout = QVBoxLayout(holder)
        holder_layout.setContentsMargins(0, 12, 0, 12)
        holder_layout.addStretch()

        card = QFrame()
        card.setObjectName("card")
        card.setMaximumWidth(430)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(30, 28, 30, 26)
        card_layout.setSpacing(12)

        logo = QLabel()
        logo.setPixmap(logo_pixmap(112))
        logo.setFixedSize(112, 112)
        logo.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        card_layout.addWidget(logo, 0, Qt.AlignmentFlag.AlignHCenter)

        brand = QLabel("Medusa")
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
        self.user_input.setPlaceholderText("123 456 7890")
        self.user_input.setMaxLength(13)
        self.user_input.textChanged.connect(self._format_id_field)
        card_layout.addWidget(self.user_input)
        remembered = self.prefs.remembered_id()
        if remembered:
            self.user_input.setText(remembered)
        id_hint = QLabel("Es el número que compartís con tus contactos.")
        id_hint.setObjectName("hint")
        card_layout.addWidget(id_hint)

        card_layout.addWidget(self._label("Contraseña"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("mínimo 8 caracteres")
        card_layout.addWidget(self.password_input)

        self.remember_check = QCheckBox("Recordar mi ID en este equipo")
        self.remember_check.setChecked(bool(remembered))
        self.remember_check.setToolTip(
            "Guarda solo tu número de usuario. La contraseña nunca se guarda."
        )
        self.remember_check.toggled.connect(self._on_remember_toggled)
        card_layout.addWidget(self.remember_check)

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
            "Para crear una cuenta solo elegís una contraseña: el servidor te "
            "asigna un ID nuevo de 10 dígitos. La contraseña protege tus claves "
            "en este equipo y no se puede recuperar."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        card_layout.addSpacing(4)
        card_layout.addWidget(hint)

        holder_layout.addWidget(card, 0, Qt.AlignmentFlag.AlignHCenter)
        holder_layout.addStretch()
        scroll.setWidget(holder)
        root.addWidget(scroll)

        self.password_input.returnPressed.connect(self._login)

    @staticmethod
    def _label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("sectionTitle")
        return label

    def _format_id_field(self, text: str) -> None:
        digits = "".join(ch for ch in text if ch.isdigit())[:10]
        parts = (digits[:3], digits[3:6], digits[6:])
        formatted = " ".join(part for part in parts if part)
        if formatted != text:
            self.user_input.blockSignals(True)
            self.user_input.setText(formatted)
            self.user_input.setCursorPosition(len(formatted))
            self.user_input.blockSignals(False)

    def _on_remember_toggled(self, checked: bool) -> None:
        if not checked:
            self.prefs.set_remembered_id("")

    def _set_busy(self, busy: bool, message: str = "") -> None:
        self.login_button.setEnabled(not busy)
        self.register_button.setEnabled(not busy)
        for field in (self.user_input, self.password_input):
            field.setEnabled(not busy)
        if message:
            self.status_label.setObjectName("hint")
            self.status_label.setText(message)
            self.status_label.setStyleSheet("color: #b79cff;")
        elif not busy:
            self.status_label.setText("")

    def _error(self, message: str) -> None:
        self.status_label.setObjectName("error")
        self.status_label.setStyleSheet("color: #fb7185;")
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
        self.prefs.set_remembered_id(
            manager.user_id if self.remember_check.isChecked() else ""
        )
        if manager.offline:
            _message(
                self,
                "Sin conexión",
                "No se pudo contactar al servidor.\n\n"
                "Abrimos tu bóveda local en modo solo lectura: podés ver tus "
                "chats, pero no enviar mensajes hasta reconectarte.",
            )
        if self._mode == "register":
            display = format_user_id(manager.user_id)
            QApplication.clipboard().setText(manager.user_id)
            _message(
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
        layout.setContentsMargins(10, 5, 12, 5)
        layout.setSpacing(10)

        self.avatar = QLabel("")
        self.avatar.setFixedSize(34, 34)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.avatar)

        info = QVBoxLayout()
        info.setSpacing(1)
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

        self._online = False
        self._accent = ("#8b5cf6", "#4c1d95")
        self._avatar_source = ""
        self.set_labels(name, sub)
        self.set_online(False)

    def set_labels(self, name: str, sub: str) -> None:
        self.name_label.setText(name)
        self.sub_label.setText(sub)
        self.sub_label.setVisible(bool(sub))

    def set_avatar(self, source: str) -> None:
        self._avatar_source = source
        self._paint_avatar()

    def set_accent(self, hover: str, press: str) -> None:
        self._accent = (hover, press)
        self._paint_avatar()

    def set_online(self, online: bool) -> None:
        self._online = online
        self._paint_avatar()

    def _paint_avatar(self) -> None:
        ring = "#34d399" if self._online else "transparent"
        self.avatar.setStyleSheet(
            "QLabel {"
            f"border: 2px solid {ring};"
            "border-radius: 17px;"
            "}"
        )
        self.avatar.setPixmap(avatar_pixmap(self._avatar_source, 30))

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

RECORD_MAX_SECONDS = 120

# Alternativas cuando QtMultimedia no está disponible (Linux).
RECORD_COMMAND: list[str] | None = None
PLAY_COMMAND: list[str] | None = None
if sys.platform.startswith("linux"):
    if shutil.which("arecord"):
        RECORD_COMMAND = [
            "arecord", "-q", "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "wav",
        ]
    elif shutil.which("pw-record"):
        RECORD_COMMAND = [
            "pw-record", "--rate", "16000", "--channels", "1", "--format", "s16",
        ]
    if shutil.which("ffplay"):
        PLAY_COMMAND = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]
    elif shutil.which("aplay"):
        PLAY_COMMAND = ["aplay", "-q"]


class SettingsDialog(QDialog):
    def __init__(
        self,
        manager: SessionManager,
        prefs: DevicePrefs,
        on_apply: Callable[[], None],
        capture_status: str = "unsupported",
        on_preview_theme: Callable[[str, str], None] | None = None,
    ):
        super().__init__()
        self.manager = manager
        self.prefs = prefs
        self._on_apply = on_apply
        self._capture_status = capture_status
        self._on_preview_theme = on_preview_theme
        self._wallpaper_pending: str | None = None
        self._avatar_pending: tuple[str, str] | None = None
        self._avatar_cleared = False

        self.setObjectName("settingsRoot")
        self.setWindowTitle("Ajustes")
        self.setWindowIcon(app_icon())
        self.setMinimumSize(560, 480)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(14)

        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(logo_pixmap(30))
        title_row.addWidget(logo)
        title = QLabel("Ajustes")
        title.setObjectName("brand")
        title.setStyleSheet("font-size: 22px;")
        title_row.addWidget(title)
        title_row.addStretch()
        layout.addLayout(title_row)

        tabs = QTabWidget()
        tabs.addTab(self._profile_tab(), "Perfil")
        tabs.addTab(self._chat_tab(), "Chats")
        tabs.addTab(self._appearance_tab(), "Apariencia")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
        )
        scroll.viewport().setAutoFillBackground(False)
        scroll.viewport().setStyleSheet("background: transparent;")
        scroll.setWidget(tabs)
        layout.addWidget(scroll, 1)

        footer = QLabel("Medusa · plataforma privada")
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
        save_button.setIcon(QIcon())
        cancel_button = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel_button.setText("Cancelar")
        cancel_button.setObjectName("secondary")
        cancel_button.setIcon(QIcon())
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # --- pestañas -----------------------------------------------------------

    def _profile_tab(self) -> QWidget:
        tab = QWidget()
        tab.setObjectName("settingsPage")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 18, 16, 16)
        layout.setSpacing(10)

        layout.addWidget(self._section("Foto de perfil"))
        avatar_row = QHBoxLayout()
        avatar_row.setSpacing(14)
        self.avatar_preview = QLabel()
        self.avatar_preview.setFixedSize(72, 72)
        current_avatar = self.manager.avatar()
        self.avatar_preview.setPixmap(
            avatar_pixmap(
                current_avatar.get("path") if current_avatar else None, 72
            )
        )
        avatar_row.addWidget(self.avatar_preview)
        avatar_buttons = QVBoxLayout()
        avatar_buttons.setSpacing(6)
        choose_avatar = QPushButton("Elegir imagen…")
        choose_avatar.setObjectName("secondary")
        choose_avatar.clicked.connect(self._choose_avatar)
        avatar_buttons.addWidget(choose_avatar)
        remove_avatar = QPushButton("Quitar foto")
        remove_avatar.setObjectName("secondary")
        remove_avatar.clicked.connect(self._clear_avatar)
        avatar_buttons.addWidget(remove_avatar)
        avatar_row.addLayout(avatar_buttons)
        avatar_row.addStretch()
        layout.addLayout(avatar_row)
        layout.addWidget(
            self._hint(
                "Tu foto viaja cifrada a tus contactos junto con tus mensajes."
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

        layout.addSpacing(10)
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
        layout.addWidget(self._section("Bóveda (mover la cuenta entre dispositivos)"))
        vault_row = QHBoxLayout()
        export_vault = QPushButton("Exportar copia…")
        export_vault.setObjectName("secondary")
        export_vault.clicked.connect(self._export_vault)
        vault_row.addWidget(export_vault)
        import_vault = QPushButton("Importar bóveda…")
        import_vault.setObjectName("secondary")
        import_vault.clicked.connect(self._import_vault)
        vault_row.addWidget(import_vault)
        vault_row.addStretch()
        layout.addLayout(vault_row)
        layout.addWidget(
            self._hint(
                "Sirve para abrir la misma cuenta en la web o en otro equipo. "
                "Usá una sola app a la vez: las sesiones no se sincronizan solas."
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
        tab.setObjectName("settingsPage")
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

        layout.addSpacing(10)
        layout.addWidget(self._section("Privacidad"))
        self.online_check = QCheckBox(
            "Mostrar mi estado en línea a mis contactos"
        )
        self.online_check.setChecked(self.manager.show_online())
        layout.addWidget(self.online_check)
        self.delivery_check = QCheckBox("Confirmar entrega de mensajes (✓)")
        self.delivery_check.setChecked(self.manager.delivery_receipts())
        layout.addWidget(self.delivery_check)
        self.read_check = QCheckBox("Confirmar lectura de mensajes (✓✓)")
        self.read_check.setChecked(self.manager.read_receipts())
        layout.addWidget(self.read_check)
        layout.addWidget(
            self._hint(
                "Si desactivás las confirmaciones, tus contactos no verán ✓ ni "
                "✓✓ en los mensajes que te envían. El estado en línea oculto te "
                "muestra como desconectado aunque estés usando la app."
            )
        )

        layout.addSpacing(10)
        layout.addWidget(self._section("Privacidad de pantalla"))
        self.shield_check = QCheckBox(
            "Ocultar los mensajes cuando la ventana pierde el foco"
        )
        self.shield_check.setChecked(self.prefs.privacy_shield())
        layout.addWidget(self.shield_check)
        capture = QLabel(capture_status_text(self._capture_status))
        capture.setObjectName("hint")
        capture.setWordWrap(True)
        layout.addWidget(capture)
        layout.addStretch()
        return tab

    def _appearance_tab(self) -> QWidget:
        tab = QWidget()
        tab.setObjectName("settingsPage")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 18, 16, 16)
        layout.setSpacing(10)

        layout.addWidget(self._section("Tema"))
        theme_row = QHBoxLayout()
        theme_row.setSpacing(6)
        self.theme_buttons: dict[str, QPushButton] = {}
        for theme in THEMES:
            button = QPushButton(THEME_LABELS[theme])
            button.setObjectName("segment")
            button.setCheckable(True)
            button.setChecked(self.prefs.theme() == theme)
            button.clicked.connect(
                lambda _checked=False, value=theme: self._select_theme(value)
            )
            theme_row.addWidget(button)
            self.theme_buttons[theme] = button
        theme_row.addStretch()
        layout.addLayout(theme_row)

        layout.addSpacing(10)
        layout.addWidget(self._section("Color de acento"))
        accent_row = QHBoxLayout()
        accent_row.setSpacing(8)
        self.accent_buttons: dict[str, QPushButton] = {}
        text_color = palette_for(self.prefs.theme(), self.prefs.accent())["text"]
        for name, tone in ACCENTS.items():
            swatch = QPushButton()
            swatch.setObjectName("swatch")
            swatch.setCheckable(True)
            swatch.setFixedSize(32, 32)
            swatch.setToolTip(ACCENT_LABELS[name])
            swatch.setChecked(name == self.prefs.accent())
            swatch.setStyleSheet(
                "QPushButton#swatch {"
                f"background-color: {tone['base']};"
                "border-radius: 16px;"
                "border: 2px solid transparent;"
                "}"
                "QPushButton#swatch:hover {"
                "border: 2px solid rgba(255, 255, 255, 0.45);"
                "}"
                "QPushButton#swatch:checked {"
                f"border: 3px solid {text_color};"
                "}"
            )
            swatch.clicked.connect(
                lambda _checked=False, value=name: self._select_accent(value)
            )
            accent_row.addWidget(swatch)
            self.accent_buttons[name] = swatch
        accent_row.addStretch()
        layout.addLayout(accent_row)
        layout.addWidget(
            self._hint("El color se adapta automáticamente al tema elegido.")
        )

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

        layout.addWidget(self._hint(
            "La imagen se copia a la carpeta local de Medusa y solo se usa "
            "en este equipo."
        ))

        layout.addSpacing(10)
        layout.addWidget(self._section("Tipografía"))
        available = set(QFontDatabase.families())
        families = [family for family in UI_FONTS if family in available][:5]
        if not families:
            families = [DEFAULT_FONT]
        current = self.prefs.font_family()
        self.font_buttons: dict[str, QRadioButton] = {}
        for family in families:
            radio = QRadioButton(family)
            radio.setFont(QFont(family))
            radio.setChecked(
                family == current or (not current and family == families[0])
            )
            self.font_buttons[family] = radio
            layout.addWidget(radio)
        layout.addWidget(self._hint(
            "Se aplica a toda la interfaz en este equipo."
        ))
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

    def _select_theme(self, theme: str) -> None:
        for name, button in self.theme_buttons.items():
            button.setChecked(name == theme)
        self._preview(theme, self._selected_accent())

    def _select_accent(self, accent: str) -> None:
        for name, button in self.accent_buttons.items():
            button.setChecked(name == accent)
        self._preview(self._selected_theme(), accent)

    def _preview(self, theme: str, accent: str) -> None:
        if self._on_preview_theme is not None:
            self._on_preview_theme(theme, accent)

    def _selected_accent(self) -> str:
        for name, button in self.accent_buttons.items():
            if button.isChecked():
                return name
        return "violeta"

    def _selected_theme(self) -> str:
        for name, button in self.theme_buttons.items():
            if button.isChecked():
                return name
        return "dark"

    def _selected_font(self) -> str:
        for family, button in self.font_buttons.items():
            if button.isChecked():
                return family
        return ""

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

    # --- foto de perfil -----------------------------------------------------

    def _export_vault(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar bóveda",
            f"medusa-{self.manager.user_id}.vault.json",
            "Bóveda de Medusa (*.json)",
        )
        if not path:
            return
        try:
            shutil.copyfile(self.manager.vault.path, path)
        except OSError as exc:
            _message(self, "No se pudo exportar", str(exc))
            return
        _message(
            self,
            "Bóveda exportada",
            "Guardá el archivo en un lugar seguro: tiene tus claves cifradas "
            "con tu contraseña. Podés importarlo en la web o en otro equipo.",
        )

    def _import_vault(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Importar bóveda", "", "Bóveda de Medusa (*.json)"
        )
        if not path:
            return
        password, ok = _ask_text(
            self,
            "Contraseña de la bóveda",
            "Contraseña de la cuenta importada:",
            password=True,
        )
        if not ok or not password:
            return
        try:
            imported = Vault.load(Path(path), password)
        except VaultError as exc:
            _message(self, "No se pudo importar", str(exc))
            return
        user_id = str(imported.data.get("user_id") or "")
        if not user_id:
            _message(self, "No se pudo importar", "La bóveda no tiene un ID de usuario.")
            return
        if user_id != self.manager.user_id:
            answer = _message(
                self,
                "¿Reemplazar la bóveda?",
                "La bóveda importada es de la cuenta "
                f"{format_user_id(user_id)} y la actual es "
                f"{format_user_id(self.manager.user_id)}.\n\n"
                "Si continuás, la cuenta actual de este equipo se reemplaza.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        target = default_vault_path(user_id)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        except OSError as exc:
            _message(self, "No se pudo importar", str(exc))
            return
        _message(
            self,
            "Bóveda importada",
            "Cerrá y volvé a abrir Medusa, y entrá con el ID "
            f"{format_user_id(user_id)} y la contraseña de esa bóveda.",
        )

    def _choose_avatar(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Elegir foto de perfil",
            "",
            "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if not path:
            return
        image = QImage(path)
        if image.isNull():
            _message(self, "Imagen inválida", "No se pudo leer la imagen.")
            return
        side = min(image.width(), image.height())
        image = image.copy(
            (image.width() - side) // 2,
            (image.height() - side) // 2,
            side,
            side,
        )
        image = image.scaled(
            256,
            256,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        folder = config_dir() / "media" / "avatars"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"perfil-{time.time_ns()}.png"
        if not image.save(str(target), "PNG"):
            _message(self, "No se pudo guardar", "No se pudo guardar la imagen.")
            return
        thumb = image.scaled(
            96,
            96,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        thumb.save(buffer, "JPEG", 80)
        self._avatar_pending = (
            str(target),
            base64.b64encode(bytes(buffer.data())).decode("ascii"),
        )
        self._avatar_cleared = False
        self.avatar_preview.setPixmap(avatar_pixmap(str(target), 72))

    def _clear_avatar(self) -> None:
        self._avatar_pending = None
        self._avatar_cleared = True
        self.avatar_preview.setPixmap(avatar_pixmap(None, 72))

    # --- guardado -----------------------------------------------------------

    def _save(self) -> None:
        try:
            self.manager.set_nickname(self.nick_input.text())
            value, _label = DESTRUCT_DURATIONS[self.time_slider.value()]
            self.manager.set_auto_destruct(
                self.destruct_check.isChecked(), value
            )
            self.prefs.set_theme(self._selected_theme())
            self.prefs.set_accent(self._selected_accent())
            self.prefs.set_font_family(self._selected_font())
            self.prefs.set_privacy_shield(self.shield_check.isChecked())
            self.manager.set_show_online(self.online_check.isChecked())
            self.manager.set_receipts(
                self.delivery_check.isChecked(), self.read_check.isChecked()
            )
            if self._avatar_pending is not None:
                self.manager.set_avatar(*self._avatar_pending)
            elif self._avatar_cleared:
                self.manager.clear_avatar()
            if self._wallpaper_pending is not None:
                if self._wallpaper_pending:
                    self.prefs.set_wallpaper(self._wallpaper_pending)
                else:
                    self.prefs.clear_wallpaper()
        except Exception as exc:  # noqa: BLE001
            _message(self, "No se pudo guardar", str(exc))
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

        # Grabación de audio, reproducción y escudo de privacidad.
        self._recorder = None
        self._record_file = None
        self._record_proc = None
        self._record_path = ""
        self._record_format = None
        self._record_started = 0.0
        self._record_timer = QTimer(self)
        self._record_timer.setInterval(250)
        self._record_timer.timeout.connect(self._tick_recording)
        self._player = None
        self._audio_out = None
        self._player_proc = None
        self._playing_path = ""
        self._play_buttons = {}
        self._shield_on = False
        self._temp_media = []
        self._ws_state = "connecting"

        self.setWindowTitle("Medusa")
        self.setWindowIcon(app_icon())
        self.resize(1120, 740)
        self.setMinimumSize(900, 600)
        self._build_ui()
        self._capture_status = capture_protection(self)
        self._apply_appearance()
        if self.manager.offline:
            self.ws_status.setText("● Sin conexión · solo lectura")
            self.ws_status.setStyleSheet("color:#f87171;font-size:11px;")
        else:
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

        logo = QLabel()
        logo.setPixmap(logo_pixmap(34))
        layout.addWidget(logo)

        title = QLabel("Medusa")
        title.setObjectName("appname")
        layout.addWidget(title)

        e2ee = QLabel("E2EE")
        e2ee.setObjectName("badge")
        e2ee.setToolTip(
            "Cifrado extremo a extremo: los mensajes se cifran en tu equipo y "
            "solo vos y tu contacto pueden leerlos."
        )
        layout.addWidget(e2ee)
        layout.addStretch()

        self.ws_status = QLabel("Conectando…")
        self.ws_status.setObjectName("statusWarn")
        layout.addWidget(self.ws_status)

        self.id_label = QLabel("")
        self.id_label.setObjectName("userchip")
        self.id_label.setToolTip(
            "Tu ID para compartir.\nHuella de identidad:\n"
            + self.manager.self_fingerprint()
        )
        layout.addWidget(self.id_label)
        self._refresh_identity_label()

        self.copy_button = QPushButton()
        self.copy_button.setObjectName("icon")
        self.copy_button.setIcon(self._icon("copy"))
        self.copy_button.setToolTip("Copiar mi ID")
        self.copy_button.clicked.connect(self._copy_id)
        layout.addWidget(self.copy_button)

        self.settings_button = QPushButton()
        self.settings_button.setObjectName("icon")
        self.settings_button.setIcon(self._icon("settings"))
        self.settings_button.setToolTip("Ajustes")
        self.settings_button.clicked.connect(self._open_settings)
        layout.addWidget(self.settings_button)

        logout = QPushButton("Salir")
        logout.setObjectName("secondary")
        logout.setFixedHeight(30)
        logout.clicked.connect(self._logout)
        layout.addWidget(logout)
        return bar

    def _refresh_identity_label(self) -> None:
        nickname = self.manager.nickname()
        ident = f"ID  {format_user_id(self.manager.user_id)}"
        self.id_label.setText(f"{nickname}\n{ident}" if nickname else ident)

    def _copy_id(self) -> None:
        QApplication.clipboard().setText(self.manager.user_id)
        original = self.id_label.text()
        self.id_label.setText(original + "   ✓")
        QTimer.singleShot(1400, self._refresh_identity_label)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(
            self.manager,
            self.prefs,
            self._apply_appearance,
            self._capture_status,
            self._preview_theme,
        )
        dialog.exec()
        # Si se canceló, vuelve al tema guardado; si se guardó, lo aplica.
        self._apply_appearance()

    def _preview_theme(self, theme: str, accent: str) -> None:
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(
                build_style(
                    theme,
                    self.prefs.font_family(),
                    self.prefs.font_size(),
                    accent,
                )
            )
        palette = palette_for(theme, accent)
        overlay = QColor(palette["bg1"])
        overlay.setAlpha({"dark": 165, "light": 190, "classic": 190}.get(theme, 165))
        self.chat_inner.set_wallpaper(self.prefs.wallpaper(), overlay)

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
        lock = QLabel()
        lock.setPixmap(logo_pixmap(96))
        lock.setAlignment(Qt.AlignmentFlag.AlignHCenter)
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
        avatar = QLabel("")
        avatar.setObjectName("peerAvatar")
        avatar.setFixedSize(36, 36)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.peer_avatar = avatar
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
        self.attach_button = QPushButton()
        self.attach_button.setObjectName("icon")
        self.attach_button.setIcon(self._icon("attach"))
        self.attach_button.setToolTip("Compartir imagen o video")
        self.attach_button.clicked.connect(self._attach_file)
        row.addWidget(self.attach_button)
        self.mic_button = QPushButton()
        self.mic_button.setObjectName("icon")
        self.mic_button.setIcon(self._icon("mic"))
        self.mic_button.setToolTip("Grabar un audio")
        self.mic_button.clicked.connect(self._toggle_recording)
        row.addWidget(self.mic_button)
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
        lock_icon = QLabel()
        lock_icon.setPixmap(self._icon_pixmap("lock", 14))
        footer.addWidget(lock_icon)
        lock_note = QLabel("Cifrado extremo a extremo · el servidor no puede leer esto")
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
        self.attach_button.setEnabled(enabled)
        self.mic_button.setEnabled(enabled)

    # --- iconos -------------------------------------------------------------

    def _icon(self, name: str, size: int = 18) -> QIcon:
        color = PALETTES.get(self.prefs.theme(), PALETTES["dark"])["icon"]
        return vector_icon(name, color, size)

    def _icon_pixmap(self, name: str, size: int = 18) -> QPixmap:
        color = PALETTES.get(self.prefs.theme(), PALETTES["dark"])["icon"]
        return vector_pixmap(name, color, size)

    def _refresh_icons(self) -> None:
        self.copy_button.setIcon(self._icon("copy"))
        self.settings_button.setIcon(self._icon("settings"))
        self.attach_button.setIcon(self._icon("attach"))
        if self._recorder is None and self._record_proc is None:
            self.mic_button.setIcon(self._icon("mic"))
        if self.current_peer:
            self._render_messages(self.current_peer)

    # --- apariencia y autodestrucción --------------------------------------

    def _apply_appearance(self) -> None:
        theme = self.prefs.theme()
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(
                build_style(
                    theme,
                    self.prefs.font_family(),
                    self.prefs.font_size(),
                    self.prefs.accent(),
                )
            )
        palette = palette_for(theme, self.prefs.accent())
        overlay = QColor(palette["bg1"])
        overlay.setAlpha({"dark": 165, "light": 190, "classic": 190}.get(theme, 165))
        self.chat_inner.set_wallpaper(self.prefs.wallpaper(), overlay)
        self._refresh_identity_label()
        self._update_destruct_label()
        self._refresh_presence_label()
        self._refresh_icons()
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
        self.destruct_label.setText(f"Autodestrucción: {label}")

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
            invisible=not self.manager.show_online(),
        )
        self._ws.start()

    def _on_ws_status(self, status: str) -> None:
        self._ws_state = status
        self._refresh_presence_label()

    def _refresh_presence_label(self) -> None:
        if self.manager.offline:
            self.ws_status.setText("● Sin conexión · solo lectura")
            self.ws_status.setStyleSheet("color:#f87171;font-size:11px;")
            return
        if not self.manager.show_online():
            self.ws_status.setText("● Invisible")
            self.ws_status.setStyleSheet("color:#8a7ea9;font-size:11px;")
            return
        if self._ws_state == "connected":
            self.ws_status.setText("● En línea")
            self.ws_status.setStyleSheet("color:#34d399;font-size:11px;")
        elif self._ws_state == "reconnecting":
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
            _message(
                self,
                "Mensaje rechazado",
                f"No se pudo descifrar o verificar un mensaje:\n\n{exc}",
            )
            return
        if message is None:
            return
        if message.get("receipt"):
            if message.get("from") == self.current_peer:
                self._render_messages(self.current_peer)
            return

        peer = message["from"]
        self._ensure_contact(peer)
        if peer == self.current_peer:
            self._update_peer_header()
            self._add_bubble(message)
            self.manager.mark_read(peer)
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
        text, ok = _ask_text(
            self,
            "Agregar contacto",
            "Ingresá el ID de 10 dígitos que te compartieron:",
        )
        if not ok:
            return
        try:
            user_id = normalize_user_id(text)
        except InvalidUserID as exc:
            _message(self, "ID inválido", str(exc))
            return
        try:
            self.manager.add_contact(user_id)
        except Exception as exc:  # noqa: BLE001
            _message(self, "No se pudo agregar", str(exc))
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
            text, ok = _ask_text(
                self,
                "Apodo del contacto",
                "Apodo (vacío para usar el nombre que comparte):",
                current,
            )
            if ok:
                self.manager.set_alias(user_id, text)
                self._refresh_contact_item(user_id)
                self._update_peer_header()
        elif chosen is copy_action:
            QApplication.clipboard().setText(user_id)
        elif chosen is delete_action:
            answer = _message(
                self,
                "Eliminar contacto",
                f"¿Eliminar a {format_user_id(user_id)} de tus contactos?\n"
                "El historial local se conserva.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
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
        widget.set_avatar(self.manager.peer_avatar(name))
        palette = palette_for(self.prefs.theme(), self.prefs.accent())
        widget.set_accent(palette["accent_hover"], palette["accent_press"])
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
        self._set_chat_enabled(not self.manager.offline)
        self._render_messages(peer)
        self.manager.mark_read(peer)
        self.message_input.setFocus()

    def _update_peer_header(self) -> None:
        peer = self.current_peer
        if not peer:
            return
        display = self.manager.display_name(peer) or format_user_id(peer)
        self.peer_name.setText(display)
        self.peer_avatar.setText((display.strip()[:1] or "?").upper())
        self.peer_avatar.setPixmap(avatar_pixmap(self.manager.peer_avatar(peer), 36))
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
            self.peer_status.setStyleSheet("color:#8a7ea9;font-size:11px;")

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
        if self._shield_on:
            return
        mine = bool(message.get("mine"))
        row = QWidget()
        row.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        hl = QHBoxLayout(row)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)

        bubble = QFrame()
        bubble.setObjectName("bubbleMine" if mine else "bubbleOther")
        text_content = message.get("text", "")
        # Todas las burbujas ocupan el ancho disponible: el texto no se corta.
        bubble.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        bl = QVBoxLayout(bubble)
        bl.setContentsMargins(13, 8, 13, 6)
        bl.setSpacing(4)

        media = message.get("media")
        if isinstance(media, dict):
            widget = self._media_widget(media, mine)
            if widget is not None:
                bl.addWidget(widget)

        if text_content:
            text = QLabel(text_content)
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
        stamp_row = QWidget()
        stamp_row.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        stamp_layout = QHBoxLayout(stamp_row)
        stamp_layout.setContentsMargins(0, 0, 0, 0)
        stamp_layout.setSpacing(4)
        stamp_layout.addStretch(1)
        stamp = QLabel(stamp_text)
        stamp.setObjectName("timeMine" if mine else "timeOther")
        stamp_layout.addWidget(stamp)
        if mine and isinstance(message.get("id"), int):
            if message.get("read"):
                tick = QLabel("✓✓")
                tick.setObjectName("tickRead")
                tick.setToolTip("Leído")
                stamp_layout.addWidget(tick)
            elif message.get("delivered"):
                tick = QLabel("✓")
                tick.setObjectName("tickDelivered")
                tick.setToolTip("Entregado")
                stamp_layout.addWidget(tick)
        if message.get("expires_at"):
            stamp.setToolTip("Este mensaje se autodestruye")
            clock = QLabel()
            clock.setPixmap(self._icon_pixmap("clock", 11))
            clock.setToolTip("Este mensaje se autodestruye")
            stamp_layout.addWidget(clock)
        bl.addWidget(stamp_row)

        hl.addWidget(bubble)

        self.chat_layout.insertWidget(self.chat_layout.count() - 1, row)
        QTimer.singleShot(0, self._scroll_bottom)

    def _scroll_bottom(self) -> None:
        bar = self.chat_scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    # --- adjuntos y audio ---------------------------------------------------

    def _media_widget(self, media: dict, mine: bool) -> QWidget | None:
        path = str(media.get("path") or "")
        kind = str(media.get("kind") or "file")
        name = str(media.get("name") or (Path(path).name if path else "adjunto"))
        if not path or not Path(path).exists():
            return None

        if kind == "image":
            pixmap = QPixmap(path)
            if pixmap.isNull():
                return None
            if pixmap.width() > 320:
                pixmap = pixmap.scaledToWidth(
                    320, Qt.TransformationMode.SmoothTransformation
                )
            label = ClickableLabel()
            label.setPixmap(pixmap)
            label.setCursor(Qt.CursorShape.PointingHandCursor)
            label.setToolTip("Abrir imagen")
            label.clicked.connect(
                lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(path))
            )
            return label

        box = QWidget()
        box.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        line = QHBoxLayout(box)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(8)

        icon = QLabel()
        icon.setObjectName("mediaIcon")
        icon.setPixmap(
            self._icon_pixmap(
                {"video": "video", "audio": "mic"}.get(kind, "file"), 20
            )
        )
        icon.setStyleSheet("background: transparent;")
        line.addWidget(icon)

        info = QVBoxLayout()
        info.setSpacing(0)
        name_label = QLabel(name)
        name_label.setStyleSheet("font-weight: 600; background: transparent;")
        name_label.setMaximumWidth(220)
        name_label.setToolTip(name)
        info.addWidget(name_label)
        if kind == "audio":
            detail = (
                f"Audio · {_format_duration(media.get('duration'))}"
                if media.get("duration")
                else "Audio"
            )
        else:
            detail = "Video" if kind == "video" else "Archivo"
        sub = QLabel(detail)
        sub.setObjectName("timeMine" if mine else "timeOther")
        info.addWidget(sub)
        line.addLayout(info, 1)

        if kind == "audio":
            action = QPushButton()
            action.setObjectName("icon")
            action.setIcon(self._icon("play"))
            action.setToolTip("Reproducir audio")
            action.clicked.connect(lambda: self._play_audio(path, action))
        else:
            action = QPushButton("Abrir")
            action.setObjectName("secondary")
            action.setToolTip("Abrir con la aplicación del sistema")
            action.clicked.connect(
                lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(path))
            )
        line.addWidget(action)
        return box

    def _play_audio(self, path: str, button: QPushButton) -> None:
        if not MULTIMEDIA_AVAILABLE:
            self._play_audio_cmd(path, button)
            return
        if self._player is None:
            self._player = QMediaPlayer(self)
            self._audio_out = QAudioOutput(self)
            self._player.setAudioOutput(self._audio_out)
        if self._playing_path == path:
            self._player.stop()
            button.setIcon(self._icon("play"))
            self._playing_path = ""
            return
        self._player.stop()
        for btn in self._play_buttons.values():
            btn.setIcon(self._icon("play"))
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.play()
        button.setIcon(self._icon("pause"))
        self._playing_path = path
        self._play_buttons[path] = button

    def _play_audio_cmd(self, path: str, button: QPushButton) -> None:
        if self._player_proc is not None and self._playing_path == path:
            self._player_proc.terminate()
            self._player_proc = None
            button.setIcon(self._icon("play"))
            self._playing_path = ""
            return
        if not PLAY_COMMAND:
            _message(
                self,
                "Reproducción no disponible",
                "Instalá PySide6-Addons (QtMultimedia) o ffplay/aplay para "
                "reproducir audio.",
            )
            return
        if self._player_proc is not None:
            self._player_proc.terminate()
        for btn in self._play_buttons.values():
            btn.setIcon(self._icon("play"))
        self._player_proc = subprocess.Popen(
            [*PLAY_COMMAND, path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        button.setIcon(self._icon("pause"))
        self._playing_path = path
        self._play_buttons[path] = button

    def _attach_file(self) -> None:
        if not self.current_peer:
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Compartir imagen o video",
            "",
            "Imágenes y videos (*.png *.jpg *.jpeg *.webp *.gif *.bmp "
            "*.mp4 *.webm *.mov *.mkv *.avi)",
        )
        if not path:
            return
        suffix = Path(path).suffix.lower()
        kind = (
            "image"
            if suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
            else "video"
        )
        mime = mimetypes.guess_type(path)[0] or f"{kind}/octet-stream"
        self._start_send(
            self.message_input.text(),
            {"path": path, "kind": kind, "name": Path(path).name, "mime": mime},
        )

    def _toggle_recording(self) -> None:
        if self._recorder is not None:
            self._stop_recording()
        else:
            self._start_recording()

    def _start_recording(self) -> None:
        if not self.current_peer or self._send_worker is not None:
            return
        if not MULTIMEDIA_AVAILABLE:
            self._start_recording_cmd()
            return
        device = QMediaDevices.defaultAudioInput()
        if device.isNull():
            _message(
                self, "Sin micrófono", "No se encontró un micrófono disponible."
            )
            return
        fmt = QAudioFormat()
        fmt.setSampleRate(16000)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if not device.isFormatSupported(fmt):
            fmt.setSampleRate(44100)
        if not device.isFormatSupported(fmt):
            _message(
                self,
                "Micrófono incompatible",
                "El micrófono no admite un formato de grabación soportado.",
            )
            return
        fd, self._record_path = tempfile.mkstemp(
            prefix="medusa-rec-", suffix=".pcm"
        )
        os.close(fd)
        self._record_file = QFile(self._record_path)
        if not self._record_file.open(QIODevice.OpenModeFlag.WriteOnly):
            _message(
                self, "No se pudo grabar", "No se pudo abrir el archivo temporal."
            )
            self._record_file = None
            return
        self._record_format = fmt
        self._recorder = QAudioSource(device, fmt)
        self._recorder.start(self._record_file)
        self._record_started = time.time()
        self._record_timer.start()
        self.mic_button.setIcon(self._icon("stop"))
        self.mic_button.setToolTip("Detener y enviar el audio")

    def _tick_recording(self) -> None:
        elapsed = time.time() - self._record_started
        self.mic_button.setText(f"{int(elapsed)}s")
        if elapsed >= RECORD_MAX_SECONDS:
            self._stop_recording()

    def _stop_recording(self) -> None:
        if self._recorder is None and self._record_proc is None:
            return
        self._record_timer.stop()
        self.mic_button.setText("")
        self.mic_button.setIcon(self._icon("mic"))
        self.mic_button.setToolTip("Grabar un audio")
        if self._record_proc is not None:
            self._stop_recording_cmd()
            return
        self._recorder.stop()
        self._recorder = None
        if self._record_file is not None:
            self._record_file.close()
            self._record_file = None

        path = self._record_path
        self._record_path = ""
        fmt = self._record_format
        self._record_format = None
        try:
            pcm = Path(path).read_bytes()
        except OSError:
            pcm = b""
        Path(path).unlink(missing_ok=True)
        if fmt is None or not pcm:
            return
        seconds = len(pcm) / max(1, fmt.bytesPerFrame() * fmt.sampleRate())
        if seconds < 0.5:
            return

        wav_path = str(
            Path(tempfile.gettempdir())
            / f"medusa-audio-{time.time_ns()}.wav"
        )
        with wave.open(wav_path, "wb") as out:
            out.setnchannels(fmt.channelCount())
            out.setsampwidth(2)
            out.setframerate(fmt.sampleRate())
            out.writeframes(pcm)
        self._temp_media.append(wav_path)
        self._start_send(
            "",
            {
                "path": wav_path,
                "kind": "audio",
                "name": f"audio-{time.strftime('%Y%m%d-%H%M%S')}.wav",
                "mime": "audio/wav",
                "duration": seconds,
            },
        )

    def _start_recording_cmd(self) -> None:
        if not RECORD_COMMAND:
            _message(
                self,
                "Grabación no disponible",
                "Instalá PySide6-Addons (QtMultimedia) o una herramienta de "
                "audio del sistema (arecord, pw-record) para grabar.",
            )
            return
        wav_path = str(
            Path(tempfile.gettempdir()) / f"medusa-rec-{time.time_ns()}.wav"
        )
        try:
            self._record_proc = subprocess.Popen(
                [*RECORD_COMMAND, wav_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            _message(self, "No se pudo grabar", str(exc))
            return
        self._record_path = wav_path
        self._record_started = time.time()
        self._record_timer.start()
        self.mic_button.setIcon(self._icon("stop"))
        self.mic_button.setToolTip("Detener y enviar el audio")

    def _stop_recording_cmd(self) -> None:
        proc = self._record_proc
        self._record_proc = None
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        path = self._record_path
        self._record_path = ""
        try:
            with wave.open(path, "rb") as source:
                rate = source.getframerate()
                seconds = source.getnframes() / max(1, rate)
        except (OSError, wave.Error):
            Path(path).unlink(missing_ok=True)
            return
        if seconds < 0.5:
            Path(path).unlink(missing_ok=True)
            return
        self._temp_media.append(path)
        self._start_send(
            "",
            {
                "path": path,
                "kind": "audio",
                "name": f"audio-{time.strftime('%Y%m%d-%H%M%S')}.wav",
                "mime": "audio/wav",
                "duration": seconds,
            },
        )

    # --- escudo de privacidad ----------------------------------------------

    def changeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        if (
            event.type() == QEvent.Type.ActivationChange
            and self.prefs.privacy_shield()
        ):
            self._set_privacy_shield(not self.isActiveWindow())
        super().changeEvent(event)

    def _set_privacy_shield(self, hidden: bool) -> None:
        if hidden == self._shield_on:
            return
        self._shield_on = hidden
        if hidden:
            self._clear_chat()
        elif self.current_peer:
            self._render_messages(self.current_peer)

    def _send(self) -> None:
        text = self.message_input.text().strip()
        if not text:
            return
        self._start_send(text)

    def _start_send(self, text: str, attachment: dict | None = None) -> None:
        if not self.current_peer or self._send_worker is not None:
            return
        if not text.strip() and attachment is None:
            return
        self.message_input.clear()
        self.message_input.setEnabled(False)
        self.send_button.setEnabled(False)
        self.attach_button.setEnabled(False)
        self.mic_button.setEnabled(False)
        self._send_worker = SendWorker(
            self.manager, self.current_peer, text, attachment
        )
        self._send_worker.done.connect(self._on_sent)
        self._send_worker.failed.connect(self._on_send_failed)
        self._send_worker.finished.connect(self._on_send_finished)
        self._send_worker.start()

    def _on_sent(self, message: dict) -> None:
        if self.current_peer and message["from"] == self.manager.user_id:
            self._add_bubble(message)

    def _on_send_failed(self, error: str) -> None:
        _message(self, "No se pudo enviar", error)

    def _on_send_finished(self) -> None:
        self._send_worker = None
        enabled = self.current_peer is not None
        self.message_input.setEnabled(enabled)
        self.send_button.setEnabled(enabled)
        self.attach_button.setEnabled(enabled)
        self.mic_button.setEnabled(enabled)
        self.message_input.setFocus()
        for path in self._temp_media:
            Path(path).unlink(missing_ok=True)
        self._temp_media.clear()

    # --- cierre ------------------------------------------------------------

    def _logout(self) -> None:
        self._shutdown()
        self.logout_requested.emit()

    def _shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._record_timer.stop()
        if self._record_proc is not None:
            self._record_proc.terminate()
            self._record_proc = None
        if self._recorder is not None:
            self._recorder.stop()
            self._recorder = None
        if self._player_proc is not None:
            self._player_proc.terminate()
            self._player_proc = None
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
        self.app.setApplicationName("Medusa")
        self.app.setApplicationDisplayName("Medusa")
        self.app.setWindowIcon(app_icon())
        self.prefs = DevicePrefs()
        self.app.setStyleSheet(
            build_style(
                self.prefs.theme(),
                self.prefs.font_family(),
                self.prefs.font_size(),
                self.prefs.accent(),
            )
        )
        self.login: LoginWindow | None = None
        self.main: MainWindow | None = None
        self._ensure_backend()

    def _ensure_backend(self) -> None:
        """Sin servidor externo, levanta uno local para que la app funcione sola."""
        if os.environ.get("MEDUSA_EMBED_SERVER", "1") == "0":
            return
        try:
            from ..server.embed import ensure_embedded_server

            resolved = ensure_embedded_server(server_url())
            # Si apareció otro Medusa en la red local, usamos su servidor.
            if resolved and resolved != server_url() and not os.environ.get("MEDUSA_SERVER"):
                os.environ["MEDUSA_SERVER"] = resolved
        except Exception:  # noqa: BLE001 - sin servidor: modo solo lectura
            pass

    def start(self) -> int:
        self.show_login()
        return self.app.exec()

    def show_login(self) -> None:
        self.login = LoginWindow(self._on_login, self.prefs)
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
