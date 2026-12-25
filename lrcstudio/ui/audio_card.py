"""The audio picker card shown in synchronized mode."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..core import format_clock
from .audio import audio_format_label, format_file_size
from .icons import pixmap
from .theme import ACCENT, DANGER
from .widgets import ElidedLabel, make_button, set_dynamic_property


class AudioCard(QFrame):
    chooseRequested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("audioCard")
        self.setProperty("state", "empty")
        self.setProperty("dragging", False)
        self.setAccessibleName("Arquivo de áudio")

        self._path = ""
        self._size = 0
        self._duration_ms = 0

        layout = QHBoxLayout(self)
        layout.setContentsMargins(13, 11, 11, 11)
        layout.setSpacing(11)

        self._icon = QLabel(self)
        self._icon.setObjectName("audioIcon")
        self._icon.setFixedSize(40, 40)
        self._icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignVCenter)

        text_column = QVBoxLayout()
        text_column.setContentsMargins(0, 0, 0, 0)
        text_column.setSpacing(1)
        self._name = ElidedLabel("Nenhum áudio selecionado", parent=self)
        self._name.setObjectName("audioName")
        self._meta = QLabel("Arraste para cá · MP3, FLAC, M4A, MP4…", self)
        self._meta.setObjectName("audioMeta")
        self._meta.setWordWrap(True)
        text_column.addWidget(self._name)
        text_column.addWidget(self._meta)
        layout.addLayout(text_column, 1)

        self._choose = make_button("Escolher", "secondary", "folder", icon_size=15, parent=self)
        self._choose.setToolTip("Escolher um arquivo de áudio ou vídeo com áudio (MP3, FLAC, WAV, OGG, M4A, MP4…)")
        self._choose.setAccessibleName("Escolher arquivo de áudio")
        self._choose.clicked.connect(self.chooseRequested.emit)
        layout.addWidget(self._choose, 0, Qt.AlignmentFlag.AlignVCenter)

        self._render_empty()

    # -- state helpers -----------------------------------------------------
    def state(self) -> str:
        return str(self.property("state") or "empty")

    def path(self) -> str:
        return self._path

    def choose_button(self):
        return self._choose

    def _render_empty(self) -> None:
        self._path = ""
        self._size = 0
        self._duration_ms = 0
        set_dynamic_property(self, "state", "empty")
        set_dynamic_property(self, "dragging", False)
        self._icon.setPixmap(pixmap("music", ACCENT, 19))
        self._name.set_full_text("Nenhum áudio selecionado")
        self._meta.setText("Arraste para cá · MP3, FLAC, M4A, MP4…")
        self._choose.setText("Escolher")

    def set_empty(self) -> None:
        self._render_empty()

    def set_file(self, path: str, size_bytes: int, duration_ms: int = 0) -> None:
        source = Path(path)
        self._path = str(source)
        self._size = max(0, int(size_bytes))
        self._duration_ms = max(0, int(duration_ms))
        set_dynamic_property(self, "state", "loaded")
        set_dynamic_property(self, "dragging", False)
        self._icon.setPixmap(pixmap("music", ACCENT, 19))
        self._name.set_full_text(source.name)
        self._meta.setText(self._describe_meta())
        self._choose.setText("Trocar")

    def set_duration(self, duration_ms: int) -> None:
        self._duration_ms = max(0, int(duration_ms))
        if self._path and self.state() == "loaded":
            self._meta.setText(self._describe_meta())

    def set_error(self, message: str = "Não foi possível abrir este áudio.") -> None:
        set_dynamic_property(self, "state", "error")
        self._icon.setPixmap(pixmap("alert", DANGER, 19))
        self._meta.setText(message)

    def set_dragging(self, active: bool) -> None:
        set_dynamic_property(self, "dragging", bool(active))

    def _describe_meta(self) -> str:
        parts = [audio_format_label(self._path), format_file_size(self._size)]
        if self._duration_ms > 0:
            parts.append(format_clock(self._duration_ms, centiseconds=False))
        return "  ·  ".join(parts)
