"""Full appearance and accessibility settings dialog."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..core import (
    APPEARANCE_PRESETS,
    DEFAULT_APPEARANCE,
    EDITOR_COLOR_FIELDS,
    FONT_LIMITS,
    PRESET_LABELS,
    PREVIEW_COLOR_FIELDS,
    UI_COLOR_FIELDS,
    AppearanceSettings,
    mix_color,
    normalize_hex_color,
)
from .widgets import make_button

COLOR_LABELS: dict[str, str] = {
    # Interface and menus
    "background": "Fundo da janela",
    "surface": "Fundo de cartões e abas",
    "field": "Fundo de campos e menus suspensos",
    "border": "Bordas e divisórias",
    "text": "Texto principal e menus",
    "muted": "Texto secundário",
    "accent": "Cor de destaque (botões, foco e seleção)",
    # Editor
    "editor_background": "Fundo do editor",
    "editor_text": "Cor da letra da música",
    # Leitor
    "reader_background": "Fundo do leitor",
    "reader_pending_text": "Letra ainda não marcada",
    "reader_current_text": "Letra do verso atual",
    "reader_done_text": "Letra já marcada",
    "reader_current_background": "Fundo do verso atual",
    "reader_selected_background": "Fundo do verso selecionado",
    "reader_accent": "Destaque do verso atual e seleção",
    "reader_done_accent": "Destaque dos versos marcados (tempo e ✓)",
    # Preview
    "preview_background": "Fundo da prévia",
    "preview_text": "Cor do texto da prévia",
}


class ColorButton(QPushButton):
    """Button showing a colour swatch and its hex value; opens QColorDialog."""

    colorChanged = Signal(str)

    def __init__(self, color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("colorButton")
        self.setProperty("variant", "secondary")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumWidth(168)
        self._color = normalize_hex_color(color) or "#000000"
        self._refresh()
        self.clicked.connect(self._choose_color)

    def color(self) -> str:
        return self._color

    def set_color(self, color: str, *, emit: bool = False) -> None:
        normalized = normalize_hex_color(color)
        if normalized is None or normalized == self._color:
            return
        self._color = normalized
        self._refresh()
        if emit:
            self.colorChanged.emit(normalized)

    def _refresh(self) -> None:
        swatch = QPixmap(18, 18)
        swatch.fill(Qt.GlobalColor.transparent)
        painter = QPainter(swatch)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor("#7A8496"), 1))
        painter.setBrush(QColor(self._color))
        painter.drawRoundedRect(1, 1, 16, 16, 4, 4)
        painter.end()
        self.setIcon(QIcon(swatch))
        self.setIconSize(QSize(18, 18))
        self.setText(self._color)
        self.setToolTip(f"Cor atual: {self._color}. Clique para escolher outra.")
        self.setAccessibleName(f"Escolher cor {self._color}")

    def _choose_color(self) -> None:
        chosen = QColorDialog.getColor(QColor(self._color), self, "Escolher cor")
        if chosen.isValid():
            self.set_color(chosen.name().upper(), emit=True)


class AppearanceDialog(QDialog):
    """Tabs with presets, font sizes and colour pickers with live preview."""

    previewRequested = Signal(object)

    def __init__(
        self, appearance: AppearanceSettings | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("appearanceDialog")
        self.setWindowTitle("Aparência e acessibilidade")
        self.setModal(True)
        self.setMinimumSize(760, 580)
        self._resize_for_screen()

        self._appearance = appearance or DEFAULT_APPEARANCE
        self._updating = False
        self._spins: dict[str, QSpinBox] = {}
        self._sliders: dict[str, QSlider] = {}
        self._color_buttons: dict[str, ColorButton] = {}
        self._reader_preview_rows: list[dict[str, object]] = []

        self._build_ui()
        self._set_appearance(self._appearance, emit=False)

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def _resize_for_screen(self) -> None:
        """Use more space on 4K/large monitors while staying usable on laptops."""
        screen = QApplication.primaryScreen()
        if screen is None:
            self.resize(940, 750)
            return
        available = screen.availableGeometry()
        if available.width() <= 1000 or available.height() <= 700:
            self.resize(940, 750)
            return
        target_width = min(
            1500,
            max(940, int(available.width() * 0.62)),
            max(760, available.width() - 40),
        )
        target_height = min(
            1060,
            max(750, int(available.height() * 0.70)),
            max(580, available.height() - 60),
        )
        self.resize(target_width, target_height)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        title = QLabel("Aparência e acessibilidade", self)
        title.setObjectName("settingsTitle")
        root.addWidget(title)
        subtitle = QLabel(
            "Ajuste tamanhos de fonte e cores para deixar o LRC Studio confortável "
            "em qualquer monitor, inclusive 4K. As mudanças aparecem na hora.",
            self,
        )
        subtitle.setObjectName("settingsSubtitle")
        subtitle.setWordWrap(True)
        root.addWidget(subtitle)

        self._tabs = QTabWidget(self)
        self._tabs.setObjectName("appearanceTabs")
        self._tabs.addTab(self._build_general_tab(), "Geral")
        self._tabs.addTab(self._build_editor_tab(), "Editor de letras")
        self._tabs.addTab(self._build_reader_tab(), "Leitor de letras")
        self._tabs.addTab(self._build_preview_tab(), "Prévia .lrc")
        self._tabs.setAccessibleName("Categorias de aparência")
        root.addWidget(self._tabs, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(8)
        self._restore_btn = make_button(
            "Restaurar padrão", "ghost", "restart", icon_size=13, compact=True, parent=self
        )
        self._restore_btn.setToolTip("Voltar às cores e aos tamanhos originais do LRC Studio")
        self._restore_btn.clicked.connect(self._restore_defaults)
        footer.addWidget(self._restore_btn)
        footer.addStretch(1)

        self._cancel_btn = make_button("Cancelar", "secondary", parent=self)
        self._cancel_btn.setToolTip("Descartar as alterações desta janela")
        self._cancel_btn.clicked.connect(self.reject)
        footer.addWidget(self._cancel_btn)

        self._apply_btn = make_button("Aplicar", "primary", parent=self)
        self._apply_btn.setToolTip("Salvar e aplicar as preferências de aparência")
        self._apply_btn.setDefault(True)
        self._apply_btn.clicked.connect(self.accept)
        footer.addWidget(self._apply_btn)
        root.addLayout(footer)

    def _new_tab(self) -> tuple[QScrollArea, QVBoxLayout]:
        scroll = QScrollArea(self._tabs)
        scroll.setObjectName("appearanceScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        content = QWidget()
        content.setObjectName("appearanceTabContent")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        scroll.setWidget(content)
        return scroll, layout

    @staticmethod
    def _section_title(text: str, parent: QWidget | None = None) -> QLabel:
        label = QLabel(text, parent)
        label.setObjectName("settingsSectionTitle")
        return label

    @staticmethod
    def _description(text: str, parent: QWidget | None = None) -> QLabel:
        label = QLabel(text, parent)
        label.setObjectName("settingsDescription")
        label.setWordWrap(True)
        return label

    def _build_general_tab(self) -> QWidget:
        scroll, layout = self._new_tab()

        layout.addWidget(self._section_title("Presets de aparência", scroll))
        layout.addWidget(
            self._description(
                "Comece por um preset e ajuste os detalhes nas outras abas.",
                scroll,
            )
        )

        preset_grid = QGridLayout()
        preset_grid.setContentsMargins(0, 2, 0, 2)
        preset_grid.setHorizontalSpacing(8)
        preset_grid.setVerticalSpacing(8)
        for index, (key, _preset) in enumerate(APPEARANCE_PRESETS):
            button = make_button(
                PRESET_LABELS[key], "secondary", parent=scroll
            )
            button.clicked.connect(
                lambda _checked=False, preset_key=key: self._apply_preset(preset_key)
            )
            preset_grid.addWidget(button, index // 2, index % 2)
        for column in range(2):
            preset_grid.setColumnStretch(column, 1)
        layout.addLayout(preset_grid)

        layout.addSpacing(8)
        layout.addWidget(self._section_title("Interface e menus", scroll))
        layout.addWidget(
            self._description(
                "Vale para o cabeçalho, botões, menus, cartões, campos e listas.",
                scroll,
            )
        )
        layout.addLayout(
            self._build_size_control(
                "ui_font_size", "Tamanho da fonte da interface e menus", scroll
            )
        )
        layout.addSpacing(4)
        for field in UI_COLOR_FIELDS:
            layout.addLayout(self._build_color_control(field, scroll))
        layout.addStretch(1)
        return scroll

    def _build_editor_tab(self) -> QWidget:
        scroll, layout = self._new_tab()
        layout.addWidget(self._section_title("Editor de letras", scroll))
        layout.addWidget(
            self._description(
                "Campo onde a letra da música é digitada ou colada.",
                scroll,
            )
        )
        layout.addLayout(
            self._build_size_control(
                "editor_font_size", "Tamanho da fonte do editor", scroll
            )
        )
        layout.addSpacing(4)
        for field in EDITOR_COLOR_FIELDS:
            layout.addLayout(self._build_color_control(field, scroll))
        layout.addSpacing(8)
        layout.addWidget(self._section_title("Prévia do editor", scroll))
        self._editor_sample = QPlainTextEdit(scroll)
        self._editor_sample.setObjectName("appearanceSample")
        self._editor_sample.setReadOnly(True)
        self._editor_sample.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._editor_sample.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._editor_sample.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._editor_sample.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._editor_sample.setFixedHeight(112)
        self._editor_sample.setPlainText(
            "Quando a noite cai\nE a canção começa a tocar\nCada palavra encontra o seu lugar"
        )
        layout.addWidget(self._editor_sample)
        layout.addStretch(1)
        return scroll

    def _build_reader_tab(self) -> QWidget:
        scroll, layout = self._new_tab()
        layout.addWidget(self._section_title("Leitor de letras", scroll))
        layout.addWidget(
            self._description(
                "Tamanho e cores dos versos exibidos no Estúdio de sincronização, "
                "incluindo verso atual, versos já marcados e seleção.",
                scroll,
            )
        )
        layout.addLayout(
            self._build_size_control(
                "reader_font_size", "Tamanho da fonte do leitor de versos", scroll
            )
        )

        layout.addSpacing(4)
        layout.addWidget(self._section_title("Texto dos versos", scroll))
        for field in ("reader_pending_text", "reader_current_text", "reader_done_text"):
            layout.addLayout(self._build_color_control(field, scroll))

        layout.addSpacing(4)
        layout.addWidget(self._section_title("Fundos do leitor", scroll))
        for field in (
            "reader_background",
            "reader_current_background",
            "reader_selected_background",
        ):
            layout.addLayout(self._build_color_control(field, scroll))

        layout.addSpacing(4)
        layout.addWidget(self._section_title("Destaques e seleção", scroll))
        for field in ("reader_accent", "reader_done_accent"):
            layout.addLayout(self._build_color_control(field, scroll))

        layout.addSpacing(8)
        layout.addWidget(self._section_title("Prévia do leitor", scroll))

        self._reader_preview_box = QFrame(scroll)
        self._reader_preview_box.setObjectName("appearancePreviewBox")
        preview_layout = QVBoxLayout(self._reader_preview_box)
        preview_layout.setContentsMargins(10, 10, 10, 10)
        preview_layout.setSpacing(6)

        samples = (
            ("done", "✓", "00:12.34", "Quando a noite cai sobre a cidade"),
            ("current", "●", "00:18.90", "E a canção começa a tocar"),
            ("pending", "○", "--:--.--", "Verso ainda por marcar"),
            ("selected", "✓", "00:25.10", "Verso selecionado para ajustar o tempo"),
        )
        for state, marker, time_text, lyric in samples:
            row = QFrame(self._reader_preview_box)
            row.setObjectName("appearancePreviewRow")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(12, 8, 12, 8)
            row_layout.setSpacing(10)
            marker_label = QLabel(marker, row)
            marker_label.setAlignment(
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop
            )
            time_label = QLabel(time_text, row)
            time_label.setAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
            )
            lyric_label = QLabel(lyric, row)
            lyric_label.setWordWrap(True)
            lyric_label.setSizePolicy(
                QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
            )
            row_layout.addWidget(marker_label, 0, Qt.AlignmentFlag.AlignTop)
            row_layout.addWidget(time_label, 0, Qt.AlignmentFlag.AlignTop)
            row_layout.addWidget(lyric_label, 1)
            preview_layout.addWidget(row)
            self._reader_preview_rows.append(
                {
                    "state": state,
                    "frame": row,
                    "marker": marker_label,
                    "time": time_label,
                    "text": lyric_label,
                    "layout": row_layout,
                }
            )
        layout.addWidget(self._reader_preview_box)
        layout.addStretch(1)
        return scroll

    def _build_preview_tab(self) -> QWidget:
        scroll, layout = self._new_tab()
        layout.addWidget(self._section_title("Prévia do arquivo .lrc", scroll))
        layout.addWidget(
            self._description(
                "Área monoespaçada que mostra o conteúdo do arquivo no Estúdio e na Biblioteca.",
                scroll,
            )
        )
        layout.addLayout(
            self._build_size_control(
                "preview_font_size", "Tamanho da fonte da prévia", scroll
            )
        )
        layout.addSpacing(4)
        for field in PREVIEW_COLOR_FIELDS:
            layout.addLayout(self._build_color_control(field, scroll))
        layout.addSpacing(8)
        layout.addWidget(self._section_title("Prévia do arquivo", scroll))
        self._preview_sample = QPlainTextEdit(scroll)
        self._preview_sample.setObjectName("appearanceSample")
        self._preview_sample.setReadOnly(True)
        self._preview_sample.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._preview_sample.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._preview_sample.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._preview_sample.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._preview_sample.setFixedHeight(126)
        self._preview_sample.setPlainText(
            "[ti:Exemplo de música]\n"
            "[ar:Nome do artista]\n"
            "[00:12.34]Quando a noite cai\n"
            "[00:18.90]E a canção começa a tocar"
        )
        layout.addWidget(self._preview_sample)
        layout.addStretch(1)
        return scroll

    def _build_size_control(
        self, field: str, label_text: str, parent: QWidget
    ) -> QHBoxLayout:
        low, high = FONT_LIMITS[field]
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)

        label = QLabel(label_text, parent)
        label.setObjectName("colorName")
        label.setWordWrap(True)
        row.addWidget(label, 2)

        slider = QSlider(Qt.Orientation.Horizontal, parent)
        slider.setObjectName("appearanceSlider")
        slider.setRange(low, high)
        slider.setPageStep(max(1, (high - low) // 10))
        slider.setMinimumWidth(130)
        slider.setAccessibleName(label_text)
        row.addWidget(slider, 1)

        spin = QSpinBox(parent)
        spin.setRange(low, high)
        spin.setSuffix(" px")
        spin.setAlignment(Qt.AlignmentFlag.AlignRight)
        spin.setMinimumWidth(104)
        spin.setAccessibleName(label_text)
        row.addWidget(spin, 0)

        slider.valueChanged.connect(
            lambda value, name=field: self._on_size_changed(name, int(value))
        )
        spin.valueChanged.connect(
            lambda value, name=field: self._on_size_changed(name, int(value))
        )
        self._sliders[field] = slider
        self._spins[field] = spin
        return row

    def _build_color_control(self, field: str, parent: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        label = QLabel(COLOR_LABELS[field], parent)
        label.setObjectName("colorName")
        label.setWordWrap(True)
        row.addWidget(label, 1)

        button = ColorButton(getattr(self._appearance, field), parent)
        button.setAccessibleName(COLOR_LABELS[field])
        button.colorChanged.connect(
            lambda color, name=field: self._on_color_changed(name, color)
        )
        row.addWidget(button, 0)
        self._color_buttons[field] = button
        return row

    # ------------------------------------------------------------------
    # State and live preview
    # ------------------------------------------------------------------
    def appearance(self) -> AppearanceSettings:
        return self._appearance

    def set_appearance(self, appearance: AppearanceSettings) -> None:
        self._set_appearance(appearance, emit=False)

    def _set_appearance(
        self, appearance: AppearanceSettings, *, emit: bool
    ) -> None:
        self._updating = True
        self._appearance = appearance
        try:
            for field, spin in self._spins.items():
                value = int(getattr(appearance, field))
                spin.blockSignals(True)
                spin.setValue(value)
                spin.blockSignals(False)
                slider = self._sliders[field]
                slider.blockSignals(True)
                slider.setValue(value)
                slider.blockSignals(False)
            for field, button in self._color_buttons.items():
                button.set_color(str(getattr(appearance, field)), emit=False)
        finally:
            self._updating = False
        self._refresh_previews()
        if emit:
            self.previewRequested.emit(appearance)

    def _on_size_changed(self, field: str, value: int) -> None:
        if self._updating:
            return
        low, high = FONT_LIMITS[field]
        clamped = max(low, min(high, int(value)))
        if getattr(self._appearance, field) == clamped:
            return
        self._appearance = replace(self._appearance, **{field: clamped})
        self._updating = True
        try:
            spin = self._spins[field]
            slider = self._sliders[field]
            spin.blockSignals(True)
            spin.setValue(clamped)
            spin.blockSignals(False)
            slider.blockSignals(True)
            slider.setValue(clamped)
            slider.blockSignals(False)
        finally:
            self._updating = False
        self._refresh_previews()
        self.previewRequested.emit(self._appearance)

    def _on_color_changed(self, field: str, color: str) -> None:
        if self._updating:
            return
        normalized = normalize_hex_color(color)
        if normalized is None or getattr(self._appearance, field) == normalized:
            return
        self._appearance = replace(self._appearance, **{field: normalized})
        self._refresh_previews()
        self.previewRequested.emit(self._appearance)

    def _apply_preset(self, key: str) -> None:
        preset = dict(APPEARANCE_PRESETS).get(key)
        if preset is None:
            return
        self._set_appearance(preset, emit=True)

    def _restore_defaults(self) -> None:
        self._set_appearance(DEFAULT_APPEARANCE, emit=True)

    def _refresh_previews(self) -> None:
        appearance = self._appearance

        # Editor preview -------------------------------------------------
        editor_border = mix_color(
            appearance.editor_background, appearance.editor_text, 0.25
        )
        self._editor_sample.setStyleSheet(
            f"QPlainTextEdit#appearanceSample {{"
            f" background-color: {appearance.editor_background};"
            f" color: {appearance.editor_text};"
            f" border: 1px solid {editor_border};"
            f" font-size: {appearance.editor_font_size}px;"
            f" }}"
        )

        # LRC preview ----------------------------------------------------
        preview_border = mix_color(
            appearance.preview_background, appearance.preview_text, 0.25
        )
        self._preview_sample.setStyleSheet(
            f"QPlainTextEdit#appearanceSample {{"
            f" background-color: {appearance.preview_background};"
            f" color: {appearance.preview_text};"
            f" border: 1px solid {preview_border};"
            f" font-family: Consolas, 'DejaVu Sans Mono', monospace;"
            f" font-size: {appearance.preview_font_size}px;"
            f" }}"
        )

        # Reader preview -------------------------------------------------
        size = int(appearance.reader_font_size)
        time_size = max(10, round(size * 0.86))
        marker_size = max(10, round(size * 0.72))
        reader_border = mix_color(
            appearance.reader_background, appearance.reader_current_text, 0.18
        )
        self._reader_preview_box.setStyleSheet(
            f"QFrame#appearancePreviewBox {{"
            f" background-color: {appearance.reader_background};"
            f" border: 1px solid {reader_border};"
            f" border-radius: 12px;"
            f" }}"
        )
        time_width = max(74, round(size * 5.2))
        marker_width = max(14, size)
        vertical = max(6, round(size * 0.45))
        for entry in self._reader_preview_rows:
            state = str(entry["state"])
            frame: QFrame = entry["frame"]  # type: ignore[assignment]
            marker: QLabel = entry["marker"]  # type: ignore[assignment]
            time_label: QLabel = entry["time"]  # type: ignore[assignment]
            lyric: QLabel = entry["text"]  # type: ignore[assignment]
            row_layout: QHBoxLayout = entry["layout"]  # type: ignore[assignment]
            row_layout.setContentsMargins(12, vertical, 12, vertical)

            if state == "done":
                background = mix_color(
                    appearance.reader_background, appearance.reader_done_text, 0.06
                )
                border = "transparent"
                text_color = appearance.reader_done_text
                accent = appearance.reader_done_accent
                weight = 400
            elif state == "current":
                background = appearance.reader_current_background
                border = mix_color(background, appearance.reader_accent, 0.42)
                text_color = appearance.reader_current_text
                accent = appearance.reader_accent
                weight = 600
            elif state == "selected":
                background = appearance.reader_selected_background
                border = appearance.reader_accent
                text_color = appearance.reader_current_text
                accent = appearance.reader_accent
                weight = 600
            else:
                background = "transparent"
                border = "transparent"
                text_color = appearance.reader_pending_text
                accent = mix_color(
                    appearance.reader_pending_text, appearance.reader_background, 0.35
                )
                weight = 400

            frame.setStyleSheet(
                f"QFrame#appearancePreviewRow {{"
                f" background-color: {background};"
                f" border: 1px solid {border};"
                f" border-radius: 8px;"
                f" }}"
            )
            marker.setFixedWidth(marker_width)
            marker.setContentsMargins(0, max(1, round(size * 0.10)), 0, 0)
            marker.setStyleSheet(
                f"color: {accent}; font-size: {marker_size}px;"
                f" font-weight: 700; background: transparent;"
            )
            time_label.setFixedWidth(time_width)
            time_label.setContentsMargins(0, max(1, round(size * 0.08)), 0, 0)
            pending_time = mix_color(
                appearance.reader_pending_text, appearance.reader_background, 0.35
            )
            time_color = pending_time if state == "pending" else accent
            time_label.setStyleSheet(
                f"color: {time_color}; font-family: Consolas, monospace;"
                f" font-size: {time_size}px; font-weight: 600;"
                f" background: transparent;"
            )
            lyric.setStyleSheet(
                f"color: {text_color}; font-size: {size}px;"
                f" font-weight: {weight}; background: transparent;"
            )
