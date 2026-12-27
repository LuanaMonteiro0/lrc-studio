"""Scrollable list of lyric lines with pending / current / done states."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core import AppearanceSettings, SyncSession, format_clock
from .theme import repolish
from .widgets import set_label_pixmap

_MARKERS = {"done": "✓", "current": "●", "pending": "○"}
_STATES = ("pending", "current", "done")


class VerseRow(QFrame):
    clicked = Signal(int)

    def __init__(self, index: int, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.index = index
        self.text = text
        self.state = "pending"
        self.time_ms: int | None = None
        self._selected = False
        self._pressed = False

        self.setObjectName("verseRow")
        self.setProperty("state", "pending")
        self.setProperty("selected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(f"Verso {index + 1}: {text}")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(10)
        self._layout = layout

        self._marker = QLabel("○", self)
        self._marker.setObjectName("verseMarker")
        self._marker.setFixedWidth(14)
        self._marker.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        self._marker.setContentsMargins(0, 2, 0, 0)
        layout.addWidget(self._marker, 0, Qt.AlignmentFlag.AlignTop)

        self._time = QLabel("--:--.--", self)
        self._time.setObjectName("verseTime")
        self._time.setFixedWidth(74)
        self._time.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._time.setContentsMargins(0, 1, 0, 0)
        layout.addWidget(self._time, 0, Qt.AlignmentFlag.AlignTop)

        self._text = QLabel(text, self)
        self._text.setObjectName("verseText")
        self._text.setTextFormat(Qt.TextFormat.PlainText)
        self._text.setWordWrap(True)
        self._text.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout.addWidget(self._text, 1)

        # Let clicks anywhere on the row reach the row itself, including labels.
        for child in (self._marker, self._time, self._text):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.apply_metrics(14)

    def apply_metrics(self, font_size: int) -> None:
        """Keep marker/time columns comfortable for the chosen reader font size."""
        size = max(8, int(font_size))
        vertical = max(9, round(size * 0.65))
        self._layout.setContentsMargins(12, vertical, 12, vertical)
        self._layout.setSpacing(max(10, round(size * 0.7)))
        self._marker.setFixedWidth(max(14, size))
        self._time.setFixedWidth(max(74, round(size * 5.2)))
        top_pad = max(1, round(size * 0.10))
        self._marker.setContentsMargins(0, max(2, top_pad), 0, 0)
        self._time.setContentsMargins(0, top_pad, 0, 0)

    def set_state(self, state: str, time_ms: int | None = None) -> None:
        if state not in _STATES:
            raise ValueError(f"Estado de verso inválido: {state}")
        normalized_time = int(time_ms) if (state == "done" and time_ms is not None) else None
        if state == self.state and normalized_time == self.time_ms:
            return

        self.state = state
        self.time_ms = normalized_time

        if state == "done" and normalized_time is not None:
            time_text = format_clock(normalized_time, centiseconds=True)
        else:
            time_text = "--:--.--"

        self._marker.setText(_MARKERS[state])
        self._time.setText(time_text)
        if state == "done":
            self.setToolTip("Clique para selecionar e ajustar o tempo deste verso.")
        else:
            self.setToolTip("")

        self.setProperty("state", state)
        self._marker.setProperty("state", state)
        self._time.setProperty("state", state)
        self._text.setProperty("state", state)
        repolish(self, recursive=True)

    def set_selected(self, selected: bool) -> None:
        selected = bool(selected)
        if selected == self._selected:
            return
        self._selected = selected
        self.setProperty("selected", selected)
        repolish(self, recursive=True)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._pressed
            and self.rect().contains(event.position().toPoint())
        ):
            self._pressed = False
            self.clicked.emit(self.index)
            event.accept()
            return
        self._pressed = False
        super().mouseReleaseEvent(event)


class VerseList(QWidget):
    """Owns the scroll area and rebuilds rows when the lyrics text changes."""

    verseClicked = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rows: list[VerseRow] = []
        self._active_index = -1
        self._selected_index: int | None = None
        self._lines: list[str] = []
        self._reader_font_size = 14

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._stack = QStackedWidget(self)
        self._stack.setObjectName("verseStack")
        outer.addWidget(self._stack)

        # Page 0: list -----------------------------------------------------
        self._scroll = QScrollArea(self)
        self._scroll.setObjectName("verseScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self._content = QWidget()
        self._content.setObjectName("verseListContent")
        self._rows_layout = QVBoxLayout(self._content)
        self._rows_layout.setContentsMargins(2, 2, 4, 4)
        self._rows_layout.setSpacing(4)
        self._rows_layout.addStretch(1)
        self._scroll.setWidget(self._content)
        self._stack.addWidget(self._scroll)

        # Page 1: empty state ---------------------------------------------
        empty_page = QWidget(self)
        empty_page.setObjectName("verseEmptyPage")
        empty_layout = QVBoxLayout(empty_page)
        empty_layout.setContentsMargins(24, 24, 24, 24)
        empty_layout.setSpacing(8)
        empty_layout.addStretch(1)

        icon_holder = QLabel(empty_page)
        icon_holder.setObjectName("emptyIcon")
        icon_holder.setFixedSize(54, 54)
        icon_holder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_label_pixmap(icon_holder, "music", "accent", 24)
        empty_layout.addWidget(icon_holder, 0, Qt.AlignmentFlag.AlignHCenter)

        title = QLabel("A letra ainda está vazia", empty_page)
        title.setObjectName("emptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(title)

        text = QLabel(
            "Digite a letra no campo ao lado.\nCada linha vira um verso para sincronizar.",
            empty_page,
        )
        text.setObjectName("emptyText")
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        text.setWordWrap(True)
        empty_layout.addWidget(text)
        empty_layout.addStretch(1)
        self._empty_page = empty_page
        self._stack.addWidget(empty_page)

        self._show_empty()

    # -- public API --------------------------------------------------------
    def set_lines(self, lines: Sequence[str]) -> None:
        self._lines = [str(line) for line in lines]
        self._rows = []
        self._active_index = -1
        self._selected_index = None

        while self._rows_layout.count():
            item = self._rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

        for index, text in enumerate(self._lines):
            row = VerseRow(index, text, self._content)
            row.apply_metrics(self._reader_font_size)
            row.clicked.connect(lambda value: self.verseClicked.emit(value))
            self._rows.append(row)
            self._rows_layout.addWidget(row)
        self._rows_layout.addStretch(1)

        if self._rows:
            self._stack.setCurrentWidget(self._scroll)
            # Start at the top whenever a new lyric replaces the old one.
            self._scroll.verticalScrollBar().setValue(0)
        else:
            self._show_empty()

    def update_states(self, session: SyncSession | None) -> None:
        times = session.times if session is not None else ()
        complete = session.is_complete if session is not None else False
        next_index = session.next_index if session is not None else -1

        for index, row in enumerate(self._rows):
            if index < len(times):
                row.set_state("done", times[index])
            elif index == next_index and not complete:
                row.set_state("current", None)
            else:
                row.set_state("pending", None)

        self._active_index = next_index if (self._rows and not complete) else -1
        self.reveal_active()

    def reveal_active(self) -> None:
        if 0 <= self._active_index < len(self._rows):
            QTimer.singleShot(0, self._scroll_to_active)

    def rows(self) -> list[VerseRow]:
        return list(self._rows)

    def row_states(self) -> list[str]:
        return [row.state for row in self._rows]

    def active_index(self) -> int:
        return self._active_index

    def selected_index(self) -> int | None:
        return self._selected_index

    def select_index(self, index: int | None) -> None:
        if index is not None and not (0 <= index < len(self._rows)):
            index = None
        self._selected_index = index
        for row_index, row in enumerate(self._rows):
            row.set_selected(row_index == index)

    def showing_empty(self) -> bool:
        return self._stack.currentWidget() is self._empty_page

    def apply_appearance(self, appearance: AppearanceSettings) -> None:
        self._reader_font_size = appearance.reader_font_size
        for row in self._rows:
            row.apply_metrics(self._reader_font_size)

    # -- internals ---------------------------------------------------------
    def _show_empty(self) -> None:
        self._stack.setCurrentWidget(self._empty_page)

    def _scroll_to_active(self) -> None:
        index = self._active_index
        if not (0 <= index < len(self._rows)):
            return
        row = self._rows[index]
        viewport_height = self._scroll.viewport().height()
        if viewport_height <= 0:
            return
        top = row.mapTo(self._content, QPoint(0, 0)).y()
        target = top + row.height() // 2 - viewport_height // 2
        bar = self._scroll.verticalScrollBar()
        target = max(bar.minimum(), min(bar.maximum(), target))
        bar.setValue(target)
