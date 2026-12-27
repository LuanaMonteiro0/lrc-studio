"""Reusable small widgets: buttons, mode switch, seek slider, toast, key caps."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import QEvent, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QWidget,
)

from . import theme
from .icons import icon, pixmap
from .theme import repolish

# Default icon tone for each button variant.
_VARIANT_ICON_TONE = {
    "primary": "primary",
    "secondary": "secondary",
    "ghost": "ghost",
    "round": "round",
    "toastAction": "toastAction",
    "toastClose": "muted",
}


def _apply_button_icon(button: QPushButton, palette: theme.Palette | None = None) -> None:
    name = getattr(button, "_icon_name", None)
    if not name:
        return
    colors = palette or theme.active_palette()
    custom = getattr(button, "_icon_custom_color", None)
    tone = getattr(button, "_icon_tone", "ghost")
    color = custom or theme.tone_color(tone, colors)
    base = int(getattr(button, "_icon_base_size", 16))
    size = max(8, round(base * min(colors.ui_scale, 1.65)))
    button.setIcon(icon(name, color, size))
    button.setIconSize(QSize(size, size))


def set_button_icon(
    button: QPushButton,
    icon_name: str,
    tone: str = "ghost",
    *,
    base_size: int | None = None,
) -> None:
    """Attach an icon that is automatically recoloured/scaled with the theme."""
    button._icon_name = icon_name
    button._icon_tone = tone
    button._icon_custom_color = None
    if base_size is not None:
        button._icon_base_size = base_size
    elif not hasattr(button, "_icon_base_size"):
        button._icon_base_size = 16
    _apply_button_icon(button)


def refresh_icons(root: QWidget, palette: theme.Palette | None = None) -> None:
    colors = palette or theme.active_palette()
    for button in root.findChildren(QPushButton):
        if getattr(button, "_icon_name", None):
            _apply_button_icon(button, colors)


def set_label_pixmap(label: QLabel, name: str, tone: str, size: int) -> None:
    """Attach a small SVG pixmap that follows the active palette."""
    label._pixmap_name = name
    label._pixmap_tone = tone
    label._pixmap_base_size = size
    label.setPixmap(
        pixmap(name, theme.tone_color(tone), size)
    )


def refresh_pixmaps(root: QWidget, palette: theme.Palette | None = None) -> None:
    colors = palette or theme.active_palette()
    for label in root.findChildren(QLabel):
        name = getattr(label, "_pixmap_name", None)
        if not name:
            continue
        tone = getattr(label, "_pixmap_tone", "accent")
        size = int(getattr(label, "_pixmap_base_size", 18))
        label.setPixmap(pixmap(name, theme.tone_color(tone, colors), size))


def make_button(
    text: str = "",
    variant: str = "secondary",
    icon_name: str | None = None,
    *,
    icon_color: str | None = None,
    icon_tone: str | None = None,
    icon_size: int = 16,
    compact: bool = False,
    parent: QWidget | None = None,
) -> QPushButton:
    button = QPushButton(text, parent)
    button.setProperty("variant", variant)
    if compact:
        button.setProperty("compact", True)
    if icon_name:
        tone = icon_tone or _VARIANT_ICON_TONE.get(variant, "ghost")
        button._icon_name = icon_name
        button._icon_tone = tone
        button._icon_custom_color = icon_color
        button._icon_base_size = icon_size
        _apply_button_icon(button)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def make_round_button(
    icon_name: str,
    tooltip: str,
    *,
    icon_size: int = 17,
    parent: QWidget | None = None,
) -> QPushButton:
    button = make_button(
        "",
        "round",
        icon_name,
        icon_size=icon_size,
        parent=parent,
    )
    button.setToolTip(tooltip)
    button.setAccessibleName(tooltip)
    return button


def set_dynamic_property(widget: QWidget, name: str, value: object, *, recursive: bool = True) -> bool:
    """Set a Qt property used by QSS and repolish only when it actually changed."""
    if widget.property(name) == value:
        return False
    widget.setProperty(name, value)
    repolish(widget, recursive=recursive)
    return True


class ModeSwitch(QFrame):
    """Segmented control used to pick the unsynchronized or synchronized mode."""

    modeChanged = Signal(str)

    def __init__(self, options: Sequence[tuple[str, str]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("modeSwitch")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}

        for index, (label, key) in enumerate(options):
            button = QPushButton(label, self)
            button.setObjectName("modeButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setAccessibleName(label)
            button.clicked.connect(lambda _checked=False, k=key: self.modeChanged.emit(k))
            self._group.addButton(button, index)
            layout.addWidget(button)
            self._buttons[key] = button

    def set_mode(self, key: str) -> None:
        button = self._buttons.get(key)
        if button is not None and not button.isChecked():
            button.setChecked(True)

    def mode(self) -> str | None:
        for key, button in self._buttons.items():
            if button.isChecked():
                return key
        return None


class ClickableLabel(QLabel):
    """A plain label that emits ``clicked`` when released with the left mouse button."""

    clicked = Signal()

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class ToggleSwitch(QAbstractButton):
    """Small pill-shaped on/off switch painted by hand (checkable button)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # TabFocus keeps mouse clicks from stealing focus, so the Space shortcut
        # (mark verse) keeps working right after clicking the switch.
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setFixedSize(40, 22)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self._hovered = False

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        width = float(self.width())
        height = float(self.height())
        radius = (height - 1.5) / 2.0
        track = QRectF(0.75, 0.75, width - 1.5, height - 1.5)
        checked = self.isChecked()
        enabled = self.isEnabled()
        colors = theme.active_palette()

        if checked:
            active_color = (
                colors.accent
                if enabled
                else theme.mix_color(colors.accent, colors.surface, 0.55)
            )
            track_color = QColor(active_color)
            border_color = QColor(active_color)
        else:
            off_color = colors.control_hover if self._hovered else colors.control_bg
            track_color = QColor(off_color)
            border_color = QColor(
                theme.mix_color(colors.control_border, colors.accent, 0.28 if self._hovered else 0.0)
            )

        painter.setPen(QPen(border_color, 1.2))
        painter.setBrush(track_color)
        painter.drawRoundedRect(track, radius, radius)

        knob = height - 7.0
        knob_x = width - knob - 3.5 if checked else 3.5
        painter.setPen(Qt.PenStyle.NoPen)
        knob_color = colors.accent_ink if checked else colors.icon_secondary
        painter.setBrush(QColor(knob_color))
        painter.drawEllipse(QRectF(knob_x, 3.5, knob, knob))

        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(theme.mix_color(colors.text, "#FFFFFF", 0.35)), 1.0))
            painter.drawRoundedRect(
                QRectF(1.75, 1.75, width - 3.5, height - 3.5),
                radius - 1.0,
                radius - 1.0,
            )
        painter.end()


class SeekSlider(QSlider):
    """A seek bar that jumps straight to the clicked position and supports dragging.

    ``seekRequested`` is only emitted on release, so dragging does not flood the
    media player with seeks. While the user is dragging, ``is_dragging`` is True
    and the window ignores incoming playback positions.
    """

    seekRequested = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setObjectName("seekSlider")
        self.setRange(0, 0)
        self.setSingleStep(100)
        self.setPageStep(5000)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._dragging = False

    @property
    def is_dragging(self) -> bool:
        return self._dragging

    def _set_from_x(self, x: float) -> None:
        if self.maximum() <= self.minimum():
            return
        ratio = min(max(x / max(1, self.width()), 0.0), 1.0)
        value = round(self.minimum() + ratio * (self.maximum() - self.minimum()))
        self.setValue(int(value))

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.isEnabled()
            and self.maximum() > self.minimum()
        ):
            self._dragging = True
            self._set_from_x(event.position().x())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragging:
            self._set_from_x(event.position().x())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._set_from_x(event.position().x())
            self._dragging = False
            event.accept()
            self.seekRequested.emit(self.value())
            return
        super().mouseReleaseEvent(event)


class ElidedLabel(QLabel):
    """Single-line label that elides long text in the middle instead of stretching."""

    def __init__(
        self,
        text: str = "",
        mode: Qt.TextElideMode = Qt.TextElideMode.ElideMiddle,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._full_text = text
        self._mode = mode
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(24)
        self._refresh()

    def full_text(self) -> str:
        return self._full_text

    def set_full_text(self, text: str) -> None:
        self._full_text = text
        self.setToolTip(text)
        self._refresh()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self) -> None:
        width = self.width()
        if width <= 0:
            self.setText(self._full_text)
        else:
            self.setText(self.fontMetrics().elidedText(self._full_text, self._mode, width))


class KeyCap(QLabel):
    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setObjectName("keyCap")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)


def make_key_hint(key: str, text: str, parent: QWidget | None = None) -> QWidget:
    holder = QWidget(parent)
    layout = QHBoxLayout(holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(5)
    layout.addWidget(KeyCap(key, holder))
    label = QLabel(text, holder)
    label.setObjectName("keyText")
    layout.addWidget(label)
    return holder


class Toast(QFrame):
    """Floating feedback message shown at the bottom of the window."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("toast")
        self.setProperty("kind", "info")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(13, 9, 9, 9)
        layout.setSpacing(10)

        self._icon = QLabel(self)
        self._icon.setFixedSize(18, 18)
        self._icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignVCenter)

        self._label = QLabel(self)
        self._label.setObjectName("toastText")
        self._label.setWordWrap(True)
        self._label.setTextFormat(Qt.TextFormat.PlainText)
        self._label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        layout.addWidget(self._label, 1, Qt.AlignmentFlag.AlignVCenter)

        self._action = make_button("", "toastAction", parent=self)
        self._action.setVisible(False)
        self._action.clicked.connect(self._run_action)
        layout.addWidget(self._action, 0, Qt.AlignmentFlag.AlignVCenter)

        self._close = make_button("", "toastClose", "x", icon_tone="muted", icon_size=12, parent=self)
        self._close.setFixedSize(26, 26)
        self._close.setIconSize(QSize(12, 12))
        self._close.setToolTip("Fechar aviso")
        self._close.clicked.connect(self.hide)
        layout.addWidget(self._close, 0, Qt.AlignmentFlag.AlignVCenter)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self._action_callback: Callable[[], None] | None = None
        self.hide()

    # -- API used by the window and tests ----------------------------------
    def message_text(self) -> str:
        return self._label.text()

    def kind(self) -> str:
        return str(self.property("kind") or "info")

    def show_message(
        self,
        message: str,
        kind: str = "info",
        *,
        action_label: str | None = None,
        action: Callable[[], None] | None = None,
        timeout_ms: int = 6000,
    ) -> None:
        colors = theme.active_palette()
        styles = {
            "success": ("check", colors.success),
            "error": ("alert", colors.danger_text),
            "info": ("info", colors.info),
        }
        icon_name, color = styles.get(kind, styles["info"])
        self._icon.setPixmap(pixmap(icon_name, color, 18))
        self._label.setText(message)

        self.setProperty("kind", kind)
        repolish(self, recursive=True)

        self._action_callback = action
        if action_label and action is not None:
            self._action.setText(action_label)
            self._action.setVisible(True)
        else:
            self._action.setVisible(False)

        # Size the message ourselves: QLabel's word-wrap sizeHint tends to pick
        # a very narrow width and break short toasts into three lines.
        parent = self.parentWidget()
        max_width = 760
        if parent is not None:
            max_width = max(320, min(760, parent.width() - 64))
        self.setMaximumWidth(max_width)

        self._label.ensurePolished()
        self._action.ensurePolished()
        # margins (13 + 9) + icon (18) + close (26) + two base spacings (20)
        reserved = 86
        if self._action.isVisible():
            reserved += self._action.sizeHint().width() + 10
        label_max_width = max(120, max_width - reserved)

        metrics = self._label.fontMetrics()
        desired_width = min(label_max_width, metrics.horizontalAdvance(message) + 2)
        label_width = max(40, desired_width)
        bounds = metrics.boundingRect(
            QRect(0, 0, label_width, 10000),
            int(Qt.TextFlag.TextWordWrap),
            message,
        )
        label_height = max(metrics.height(), bounds.height()) + 2
        self._label.setFixedSize(label_width, label_height)

        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()

        self._timer.stop()
        if timeout_ms > 0:
            self._timer.start(timeout_ms)

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        width = min(self.width(), max(0, parent.width() - 24))
        x = (parent.width() - width) // 2
        y = parent.height() - self.height() - 22
        self.move(max(12, x), max(12, y))

    def _run_action(self) -> None:
        callback = self._action_callback
        self.hide()
        if callback is not None:
            callback()

    def hideEvent(self, event) -> None:  # noqa: N802
        self._timer.stop()
        super().hideEvent(event)

    def event(self, event: QEvent) -> bool:
        # Needed so a click on the toast does not fall through to widgets behind it.
        if event.type() == QEvent.Type.MouseButtonPress:
            event.accept()
            return True
        return super().event(event)
