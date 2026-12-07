"""Iconos vectoriales dibujados con QPainter.

Sin emojis ni dependencias externas: trazos finos, extremos redondeados y un
único color, para que la interfaz se vea igual en cualquier sistema.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

VIEWBOX = 24.0

NAMES = (
    "attach",
    "clock",
    "copy",
    "file",
    "lock",
    "mic",
    "pause",
    "play",
    "send",
    "settings",
    "stop",
    "video",
)


def _pen(painter: QPainter, color: str, width: float = 1.7) -> None:
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)


def _fill(painter: QPainter, color: str) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(color))


def _draw(name: str, painter: QPainter, color: str) -> None:
    _pen(painter, color)

    if name == "copy":
        painter.drawRoundedRect(QRectF(8, 8, 12, 12), 2.5, 2.5)
        painter.drawRoundedRect(QRectF(4, 4, 12, 12), 2.5, 2.5)

    elif name == "settings":
        for y in (6, 12, 18):
            painter.drawLine(QPointF(4, y), QPointF(20, y))
        _fill(painter, color)
        painter.drawEllipse(QPointF(9, 6), 1.9, 1.9)
        painter.drawEllipse(QPointF(15, 12), 1.9, 1.9)
        painter.drawEllipse(QPointF(8, 18), 1.9, 1.9)

    elif name == "attach":
        path = QPainterPath(QPointF(20.5, 10.5))
        path.lineTo(11.5, 19.5)
        path.cubicTo(9.4, 21.6, 6.0, 21.6, 3.9, 19.5)
        path.cubicTo(1.8, 17.4, 1.8, 14.0, 3.9, 11.9)
        path.lineTo(12.7, 3.1)
        path.cubicTo(14.1, 1.7, 16.4, 1.7, 17.8, 3.1)
        path.cubicTo(19.2, 4.5, 19.2, 6.8, 17.8, 8.2)
        path.lineTo(9.2, 16.8)
        path.cubicTo(8.5, 17.5, 7.4, 17.5, 6.7, 16.8)
        path.cubicTo(6.0, 16.1, 6.0, 15.0, 6.7, 14.3)
        path.lineTo(14.6, 6.4)
        painter.drawPath(path)

    elif name == "mic":
        painter.drawRoundedRect(QRectF(9, 3, 6, 11), 3, 3)
        arc = QRectF(5, 4, 14, 14)
        path = QPainterPath()
        path.arcMoveTo(arc, 180)
        path.arcTo(arc, 180, 180)
        painter.drawPath(path)
        painter.drawLine(QPointF(12, 18), QPointF(12, 21))
        painter.drawLine(QPointF(8.5, 21), QPointF(15.5, 21))

    elif name == "stop":
        _fill(painter, color)
        painter.drawRoundedRect(QRectF(6, 6, 12, 12), 2.5, 2.5)

    elif name == "play":
        _fill(painter, color)
        path = QPainterPath(QPointF(7.5, 4.5))
        path.lineTo(19.5, 12)
        path.lineTo(7.5, 19.5)
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "pause":
        _fill(painter, color)
        painter.drawRoundedRect(QRectF(6.5, 5, 4, 14), 1.5, 1.5)
        painter.drawRoundedRect(QRectF(13.5, 5, 4, 14), 1.5, 1.5)

    elif name == "video":
        painter.drawRoundedRect(QRectF(3, 5.5, 18, 13), 3, 3)
        _fill(painter, color)
        path = QPainterPath(QPointF(10.5, 9))
        path.lineTo(16, 12)
        path.lineTo(10.5, 15)
        path.closeSubpath()
        painter.drawPath(path)

    elif name == "file":
        path = QPainterPath(QPointF(13.5, 3))
        path.lineTo(6.5, 3)
        path.quadTo(5, 3, 5, 4.5)
        path.lineTo(5, 19.5)
        path.quadTo(5, 21, 6.5, 21)
        path.lineTo(17.5, 21)
        path.quadTo(19, 21, 19, 19.5)
        path.lineTo(19, 8.5)
        path.closeSubpath()
        painter.drawPath(path)
        fold = QPainterPath(QPointF(13.5, 3))
        fold.lineTo(13.5, 8.5)
        fold.lineTo(19, 8.5)
        painter.drawPath(fold)

    elif name == "lock":
        painter.drawRoundedRect(QRectF(5, 10.5, 14, 9.5), 2.5, 2.5)
        shackle = QPainterPath(QPointF(8, 10.5))
        shackle.lineTo(8, 8)
        shackle.cubicTo(8, 5.8, 9.8, 4, 12, 4)
        shackle.cubicTo(14.2, 4, 16, 5.8, 16, 8)
        shackle.lineTo(16, 10.5)
        painter.drawPath(shackle)
        _fill(painter, color)
        painter.drawEllipse(QPointF(12, 15.2), 1.3, 1.3)

    elif name == "clock":
        painter.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        painter.drawLine(QPointF(12, 7), QPointF(12, 12))
        painter.drawLine(QPointF(12, 12), QPointF(15.5, 14))

    elif name == "send":
        painter.drawLine(QPointF(21, 3), QPointF(10.5, 13.5))
        path = QPainterPath(QPointF(21, 3))
        path.lineTo(14.5, 21)
        path.lineTo(10.5, 13.5)
        path.lineTo(3, 9.5)
        path.closeSubpath()
        painter.drawPath(path)

    else:  # desconocido: punto
        _fill(painter, color)
        painter.drawEllipse(QPointF(12, 12), 1.5, 1.5)


def _device_ratio() -> float:
    app = QGuiApplication.instance()
    screen = app.primaryScreen() if app is not None else None
    return float(screen.devicePixelRatio()) if screen is not None else 1.0


def pixmap(
    name: str, color: str, size: int = 18, device_ratio: float | None = None
) -> QPixmap:
    ratio = _device_ratio() if device_ratio is None else device_ratio
    pixels = max(8, int(round(size * ratio)))
    result = QPixmap(pixels, pixels)
    result.setDevicePixelRatio(ratio)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(pixels / VIEWBOX, pixels / VIEWBOX)
    _draw(name, painter, color)
    painter.end()
    return result


def icon(name: str, color: str, size: int = 18) -> QIcon:
    return QIcon(pixmap(name, color, size))
