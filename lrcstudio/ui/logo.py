"""The LRC Studio brand mark, painted with QPainter (no bitmap assets needed)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QWidget

# Design grid: 44 x 44 units.
_BAR_HEIGHTS = (11.0, 20.0, 29.0, 18.0, 12.0)
_BAR_WIDTH = 4.2
_BAR_GAP = 3.25
_CENTER_Y = 22.6


def paint_logo(painter: QPainter, target: QRectF) -> None:
    """Paint the logo inside ``target``, scaling the 44-unit design to fit."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    scale = min(target.width(), target.height()) / 44.0
    painter.translate(target.x(), target.y())
    painter.scale(scale, scale)

    shape = QPainterPath()
    shape.addRoundedRect(QRectF(0, 0, 44, 44), 13, 13)

    gradient = QLinearGradient(0, 0, 44, 44)
    gradient.setColorAt(0.0, QColor("#FFC56A"))
    gradient.setColorAt(0.55, QColor("#FFAE4A"))
    gradient.setColorAt(1.0, QColor("#FF7B5C"))
    painter.fillPath(shape, gradient)

    # Soft top highlight for a slightly glossy tile.
    painter.save()
    painter.setClipPath(shape)
    highlight = QLinearGradient(0, 0, 0, 24)
    highlight.setColorAt(0.0, QColor(255, 255, 255, 70))
    highlight.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.fillRect(QRectF(0, 0, 44, 24), highlight)

    ink = QColor("#1B1305")
    total_width = len(_BAR_HEIGHTS) * _BAR_WIDTH + (len(_BAR_HEIGHTS) - 1) * _BAR_GAP
    x = (44.0 - total_width) / 2.0
    for index, height in enumerate(_BAR_HEIGHTS):
        # The tallest bar sits slightly toward the centre; vary alpha for depth.
        ink.setAlpha(235 if index != 1 else 190)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(ink)
        top = _CENTER_Y - height / 2.0
        painter.drawRoundedRect(QRectF(x, top, _BAR_WIDTH, height), _BAR_WIDTH / 2.0, _BAR_WIDTH / 2.0)
        x += _BAR_WIDTH + _BAR_GAP

    # Tiny mint "timestamp" dot in the lower-right corner.
    painter.setPen(QPen(QColor(27, 19, 5, 60), 1.2))
    painter.setBrush(QColor("#7FE9CD"))
    painter.drawEllipse(QPointF(35.2, 35.4), 2.3, 2.3)
    painter.restore()

    # Crisp inner outline.
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(255, 255, 255, 46), 1.0))
    painter.drawPath(shape)
    painter.restore()


class LogoMark(QWidget):
    """Logo shown in the header."""

    def __init__(self, size: int = 44, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAccessibleName("LRC Studio")

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        painter = QPainter(self)
        paint_logo(painter, QRectF(0, 0, self.width(), self.height()))
        painter.end()


def render_logo_pixmap(size: int) -> QPixmap:
    """Render the logo at an exact pixel size (used for icons and assets)."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    paint_logo(painter, QRectF(0, 0, size, size))
    painter.end()
    return pixmap


def make_app_icon() -> QIcon:
    """Multi-resolution window / taskbar icon."""
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        result.addPixmap(render_logo_pixmap(size))
    return result
