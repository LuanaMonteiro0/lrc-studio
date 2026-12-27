"""Colours, fonts and the global Qt stylesheet."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from ..core import (
    DEFAULT_APPEARANCE,
    AppearanceSettings,
    contrast_ink,
    is_light_color,
    mix_color,
)

# Default palette constants kept for compatibility with modules/tests that import them.
BG = DEFAULT_APPEARANCE.background
SURFACE = DEFAULT_APPEARANCE.surface
SURFACE_ALT = DEFAULT_APPEARANCE.reader_background
FIELD = DEFAULT_APPEARANCE.field
BORDER = DEFAULT_APPEARANCE.border
BORDER_STRONG = mix_color(DEFAULT_APPEARANCE.border, DEFAULT_APPEARANCE.text, 0.16)
TEXT = DEFAULT_APPEARANCE.text
TEXT_SOFT = mix_color(DEFAULT_APPEARANCE.text, DEFAULT_APPEARANCE.muted, 0.35)
MUTED = DEFAULT_APPEARANCE.muted
FAINT = mix_color(DEFAULT_APPEARANCE.muted, DEFAULT_APPEARANCE.background, 0.35)
ACCENT = DEFAULT_APPEARANCE.accent
ACCENT_HOVER = mix_color(DEFAULT_APPEARANCE.accent, "#FFFFFF", 0.18)
ACCENT_PRESSED = mix_color(DEFAULT_APPEARANCE.accent, "#000000", 0.12)
ACCENT_INK = contrast_ink(DEFAULT_APPEARANCE.accent)
MINT = "#5AD8B5"
DANGER = "#FF7B7B"
INFO = "#7DB7FF"

UI_FONT_CANDIDATES = ("Inter", "Segoe UI", "Noto Sans", "DejaVu Sans", "Arial")
MONO_FONT_CANDIDATES = (
    "Cascadia Mono",
    "JetBrains Mono",
    "Consolas",
    "DejaVu Sans Mono",
    "Courier New",
)

_current_appearance = DEFAULT_APPEARANCE
_current_palette: Palette | None = None
_available_font_families: set[str] | None = None
_ui_family_cache: str | None = None
_mono_family_cache: str | None = None


def _pick_font(candidates: tuple[str, ...], available: set[str]) -> str:
    for name in candidates:
        if name in available:
            return name
    return candidates[-1]


def ui_scale(appearance: AppearanceSettings | None = None) -> float:
    settings = appearance or _current_appearance
    return max(0.75, settings.ui_font_size / 13.0)


def round_button_size(appearance: AppearanceSettings | None = None) -> int:
    return max(38, round(38 * ui_scale(appearance)))


def play_button_size(appearance: AppearanceSettings | None = None) -> int:
    return max(54, round(54 * ui_scale(appearance)))


@dataclass(frozen=True)
class Palette:
    appearance: AppearanceSettings
    ui_scale: float
    background: str
    surface: str
    surface_alt: str
    field: str
    border: str
    border_strong: str
    text: str
    text_soft: str
    muted: str
    faint: str
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_ink: str
    success: str
    warning: str
    danger: str
    danger_text: str
    info: str
    hover_bg: str
    selected_bg: str
    selected_border: str
    field_hover: str
    field_focus: str
    field_auto: str
    control_bg: str
    control_hover: str
    control_pressed: str
    control_border: str
    disabled_bg: str
    disabled_border: str
    disabled_text: str
    tooltip_bg: str
    tooltip_border: str
    icon_secondary: str
    editor_background: str
    editor_text: str
    reader_background: str
    reader_pending: str
    reader_current: str
    reader_done: str
    reader_current_bg: str
    reader_selected_bg: str
    reader_accent: str
    reader_done_accent: str
    reader_done_bg: str
    reader_hover_bg: str
    reader_time_pending: str
    reader_empty_bg: str
    reader_empty_border: str
    preview_background: str
    preview_text: str
    preview_selection_bg: str
    preview_border: str
    success_bg: str
    success_border: str
    error_bg: str
    error_border: str
    info_bg: str
    info_border: str
    warning_bg: str
    warning_border: str
    ui_font_px: int
    editor_font_px: int
    reader_font_px: int
    preview_font_px: int


def make_palette(appearance: AppearanceSettings | None = None) -> Palette:
    settings = appearance or DEFAULT_APPEARANCE
    light = is_light_color(settings.background)

    surface_alt = mix_color(settings.surface, settings.background, 0.38)
    border_strong = mix_color(settings.border, settings.text, 0.16)
    border_soft = mix_color(settings.border, settings.background, 0.25)
    text_soft = mix_color(settings.text, settings.muted, 0.35)
    faint = mix_color(settings.muted, settings.background, 0.35)
    accent_hover = mix_color(settings.accent, "#FFFFFF", 0.18)
    accent_pressed = mix_color(settings.accent, "#000000", 0.12)
    accent_ink = contrast_ink(settings.accent)

    success = "#0F766E" if light else "#5AD8B5"
    warning = "#9A5B00" if light else "#FFC27A"
    danger = "#B91C1C" if light else "#FF7B7B"
    danger_text = "#B91C1C" if light else "#FF9A9A"
    info = "#1D4ED8" if light else "#7DB7FF"

    hover_bg = mix_color(settings.surface, settings.text, 0.07)
    selected_bg = mix_color(settings.surface, settings.accent, 0.08)
    selected_border = mix_color(settings.border, settings.accent, 0.40)
    field_hover = mix_color(settings.field, settings.text, 0.06)
    field_focus = mix_color(settings.field, settings.accent, 0.06)
    field_auto = mix_color(settings.field, settings.accent, 0.07)
    control_bg = mix_color(settings.surface, settings.text, 0.07)
    control_hover = mix_color(control_bg, settings.text, 0.07)
    control_pressed = mix_color(control_bg, settings.background, 0.28)
    control_border = mix_color(settings.border, settings.text, 0.10)
    disabled_bg = mix_color(settings.surface, settings.background, 0.35)
    disabled_border = mix_color(settings.border, settings.surface, 0.25)
    disabled_text = mix_color(settings.muted, settings.background, 0.35)
    tooltip_bg = mix_color(settings.surface, settings.accent, 0.08)
    tooltip_border = border_strong
    icon_secondary = mix_color(settings.text, info, 0.18)

    reader_done_bg = mix_color(
        settings.reader_background, settings.reader_done_text, 0.06
    )
    reader_hover_bg = mix_color(
        settings.reader_background, settings.reader_current_text, 0.08
    )
    reader_time_pending = mix_color(
        settings.reader_pending_text, settings.reader_background, 0.35
    )
    reader_empty_bg = mix_color(settings.reader_background, settings.reader_accent, 0.12)
    reader_empty_border = mix_color(
        settings.reader_background, settings.reader_accent, 0.35
    )
    preview_border = mix_color(settings.border, settings.preview_background, 0.30)
    preview_selection_bg = mix_color(
        settings.preview_background, settings.accent, 0.45
    )

    success_bg = mix_color(settings.surface, success, 0.12)
    success_border = mix_color(settings.surface, success, 0.45)
    error_bg = mix_color(settings.surface, danger, 0.14)
    error_border = mix_color(settings.surface, danger, 0.48)
    info_bg = mix_color(settings.surface, info, 0.12)
    info_border = mix_color(settings.surface, info, 0.45)
    warning_bg = mix_color(settings.surface, warning, 0.12)
    warning_border = mix_color(settings.surface, warning, 0.45)

    return Palette(
        appearance=settings,
        ui_scale=ui_scale(settings),
        background=settings.background,
        surface=settings.surface,
        surface_alt=surface_alt,
        field=settings.field,
        border=settings.border,
        border_strong=border_strong,
        text=settings.text,
        text_soft=text_soft,
        muted=settings.muted,
        faint=faint,
        accent=settings.accent,
        accent_hover=accent_hover,
        accent_pressed=accent_pressed,
        accent_ink=accent_ink,
        success=success,
        warning=warning,
        danger=danger,
        danger_text=danger_text,
        info=info,
        hover_bg=hover_bg,
        selected_bg=selected_bg,
        selected_border=selected_border,
        field_hover=field_hover,
        field_focus=field_focus,
        field_auto=field_auto,
        control_bg=control_bg,
        control_hover=control_hover,
        control_pressed=control_pressed,
        control_border=control_border,
        disabled_bg=disabled_bg,
        disabled_border=disabled_border,
        disabled_text=disabled_text,
        tooltip_bg=tooltip_bg,
        tooltip_border=tooltip_border,
        icon_secondary=icon_secondary,
        editor_background=settings.editor_background,
        editor_text=settings.editor_text,
        reader_background=settings.reader_background,
        reader_pending=settings.reader_pending_text,
        reader_current=settings.reader_current_text,
        reader_done=settings.reader_done_text,
        reader_current_bg=settings.reader_current_background,
        reader_selected_bg=settings.reader_selected_background,
        reader_accent=settings.reader_accent,
        reader_done_accent=settings.reader_done_accent,
        reader_done_bg=reader_done_bg,
        reader_hover_bg=reader_hover_bg,
        reader_time_pending=reader_time_pending,
        reader_empty_bg=reader_empty_bg,
        reader_empty_border=reader_empty_border,
        preview_background=settings.preview_background,
        preview_text=settings.preview_text,
        preview_selection_bg=preview_selection_bg,
        preview_border=preview_border,
        success_bg=success_bg,
        success_border=success_border,
        error_bg=error_bg,
        error_border=error_border,
        info_bg=info_bg,
        info_border=info_border,
        warning_bg=warning_bg,
        warning_border=warning_border,
        ui_font_px=settings.ui_font_size,
        editor_font_px=settings.editor_font_size,
        reader_font_px=settings.reader_font_size,
        preview_font_px=settings.preview_font_size,
    )


def active_palette() -> Palette:
    global _current_palette
    if _current_palette is None:
        _current_palette = make_palette(_current_appearance)
    return _current_palette


def active_appearance() -> AppearanceSettings:
    return _current_appearance


def tone_color(tone: str, palette: Palette | None = None) -> str:
    colors = palette or active_palette()
    mapping = {
        "primary": colors.accent_ink,
        "secondary": colors.icon_secondary,
        "ghost": colors.text_soft,
        "round": colors.icon_secondary,
        "toastAction": colors.accent,
        "toastClose": colors.muted,
        "accent": colors.accent,
        "muted": colors.muted,
        "danger": colors.danger,
        "success": colors.success,
        "info": colors.info,
        "disabled": colors.disabled_text,
        "text": colors.text,
    }
    return mapping.get(tone, colors.text_soft)


def _qt_palette(palette: Palette) -> QPalette:
    result = QPalette()
    result.setColor(QPalette.ColorRole.Window, QColor(palette.background))
    result.setColor(QPalette.ColorRole.WindowText, QColor(palette.text))
    result.setColor(QPalette.ColorRole.Base, QColor(palette.field))
    result.setColor(QPalette.ColorRole.AlternateBase, QColor(palette.surface))
    result.setColor(QPalette.ColorRole.Text, QColor(palette.text))
    result.setColor(QPalette.ColorRole.Button, QColor(palette.surface))
    result.setColor(QPalette.ColorRole.ButtonText, QColor(palette.text))
    result.setColor(QPalette.ColorRole.ToolTipBase, QColor(palette.tooltip_bg))
    result.setColor(QPalette.ColorRole.ToolTipText, QColor(palette.text))
    result.setColor(QPalette.ColorRole.PlaceholderText, QColor(palette.muted))
    result.setColor(QPalette.ColorRole.Highlight, QColor(palette.accent))
    result.setColor(QPalette.ColorRole.HighlightedText, QColor(palette.accent_ink))
    result.setColor(QPalette.ColorRole.Link, QColor(palette.accent))
    result.setColor(QPalette.ColorRole.BrightText, QColor("#FFFFFF"))
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
    ):
        result.setColor(QPalette.ColorGroup.Disabled, role, QColor(palette.disabled_text))
    return result


def apply_theme(
    app: QApplication, appearance: AppearanceSettings | None = None
) -> tuple[str, str]:
    """Apply the theme and appearance preferences to the application.

    Returns ``(ui_font, mono_font)``.
    """
    global _current_appearance, _current_palette
    global _available_font_families, _ui_family_cache, _mono_family_cache
    settings = appearance or DEFAULT_APPEARANCE
    _current_appearance = settings
    palette = make_palette(settings)
    _current_palette = palette

    # Avoid rebuilding the whole Fusion style on every live preview tick
    # (for example while dragging a font-size slider in the dialog).
    style = app.style()
    if style is None or style.objectName().lower() != "fusion":
        app.setStyle("Fusion")
    if _available_font_families is None:
        _available_font_families = set(QFontDatabase.families())
        _ui_family_cache = _pick_font(UI_FONT_CANDIDATES, _available_font_families)
        _mono_family_cache = _pick_font(MONO_FONT_CANDIDATES, _available_font_families)
    ui_family = _ui_family_cache or "Arial"
    mono_family = _mono_family_cache or "Courier New"

    font = QFont(ui_family)
    font.setPixelSize(settings.ui_font_size)
    font.setHintingPreference(QFont.HintingPreference.PreferDefaultHinting)
    app.setFont(font)
    app.setPalette(_qt_palette(palette))
    app.setStyleSheet(build_stylesheet(mono_family, settings))
    return ui_family, mono_family


def repolish(widget: QWidget, recursive: bool = False) -> None:
    """Re-evaluate stylesheet rules after a dynamic property changed."""
    targets = [widget]
    if recursive:
        targets.extend(widget.findChildren(QWidget))
    for target in targets:
        style = target.style()
        if style is not None:
            style.unpolish(target)
            style.polish(target)
        target.update()


def build_stylesheet(
    mono_family: str = "Consolas", appearance: AppearanceSettings | None = None
) -> str:
    p = make_palette(appearance or DEFAULT_APPEARANCE)
    scale = p.ui_scale

    def scaled(value: int) -> int:
        return max(8, round(value * scale))

    BG = p.background
    SURFACE = p.surface
    SURFACE_ALT = p.surface_alt
    FIELD = p.field
    BORDER = p.border
    BORDER_STRONG = p.border_strong
    BORDER_SOFT = mix_color(p.border, p.background, 0.25)
    TEXT = p.text
    TEXT_SOFT = p.text_soft
    MUTED = p.muted
    FAINT = p.faint
    ACCENT = p.accent
    ACCENT_HOVER = p.accent_hover
    ACCENT_PRESSED = p.accent_pressed
    ACCENT_INK = p.accent_ink
    SUCCESS = p.success
    WARNING = p.warning
    DANGER = p.danger
    DANGER_TEXT = p.danger_text
    INFO = p.info
    HOVER_BG = p.hover_bg
    SELECTED_BG = p.selected_bg
    SELECTED_BORDER = p.selected_border
    FIELD_HOVER = p.field_hover
    FIELD_FOCUS = p.field_focus
    FIELD_AUTO = p.field_auto
    CONTROL_BG = p.control_bg
    CONTROL_HOVER = p.control_hover
    CONTROL_PRESSED = p.control_pressed
    CONTROL_BORDER = p.control_border
    DISABLED_BG = p.disabled_bg
    DISABLED_BORDER = p.disabled_border
    DISABLED_TEXT = p.disabled_text
    TOOLTIP_BG = p.tooltip_bg
    TOOLTIP_BORDER = p.tooltip_border
    ICON_SECONDARY = p.icon_secondary
    EDITOR_BG = p.editor_background
    EDITOR_TEXT = p.editor_text
    READER_BG = p.reader_background
    READER_PENDING = p.reader_pending
    READER_CURRENT = p.reader_current
    READER_DONE = p.reader_done
    READER_CURRENT_BG = p.reader_current_bg
    READER_SELECTED_BG = p.reader_selected_bg
    READER_ACCENT = p.reader_accent
    READER_DONE_ACCENT = p.reader_done_accent
    READER_DONE_BG = p.reader_done_bg
    READER_HOVER_BG = p.reader_hover_bg
    READER_TIME_PENDING = p.reader_time_pending
    READER_EMPTY_BG = p.reader_empty_bg
    READER_EMPTY_BORDER = p.reader_empty_border
    PREVIEW_BG = p.preview_background
    PREVIEW_TEXT = p.preview_text
    PREVIEW_BORDER = p.preview_border
    PREVIEW_SEL_BG = p.preview_selection_bg
    SUCCESS_BG = p.success_bg
    SUCCESS_BORDER = p.success_border
    ERROR_BG = p.error_bg
    ERROR_BORDER = p.error_border
    INFO_BG = p.info_bg
    INFO_BORDER = p.info_border
    WARNING_BG = p.warning_bg
    WARNING_BORDER = p.warning_border

    UI = p.ui_font_px
    EDITOR = p.editor_font_px
    READER = p.reader_font_px
    READER_TIME = max(10, round(READER * 0.86))
    READER_MARKER = max(10, round(READER * 0.72))
    PREVIEW = p.preview_font_px

    ROUND = round_button_size(p.appearance)
    ROUND_RADIUS = ROUND // 2
    PLAY = play_button_size(p.appearance)
    PLAY_RADIUS = PLAY // 2
    HANDLE = scaled(14)

    return f"""
/* ---------- Base ---------- */
QMainWindow {{
    background-color: {BG};
}}
QWidget#root {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {mix_color(BG, SURFACE, 0.45)}, stop:0.45 {BG}, stop:1 {mix_color(BG, "#000000", 0.28)});
}}
QWidget {{
    color: {TEXT};
}}
QLabel {{
    background: transparent;
}}
QStackedWidget#contentStack, QStackedWidget#verseStack,
QStackedWidget#pageStack, QStackedWidget#libraryPreviewStack {{
    background: transparent;
    border: none;
}}
QToolTip {{
    background-color: {TOOLTIP_BG};
    color: {TEXT};
    border: 1px solid {TOOLTIP_BORDER};
    border-radius: 6px;
    padding: 6px 8px;
    font-size: {scaled(12)}px;
}}
QMenu {{
    background-color: {SURFACE};
    border: 1px solid {BORDER_STRONG};
    border-radius: 8px;
    padding: 6px;
}}
QMenu::item {{
    padding: 7px 14px;
    border-radius: 6px;
    color: {TEXT};
}}
QMenu::item:selected {{
    background-color: {ACCENT};
    color: {ACCENT_INK};
}}

/* ---------- Header ---------- */
QLabel#brandName {{
    font-size: {scaled(22)}px;
    font-weight: 800;
    color: {TEXT};
}}
QLabel#brandTagline {{
    font-size: {scaled(12)}px;
    color: {MUTED};
}}
QFrame#modeSwitch {{
    background-color: {FIELD};
    border: 1px solid {BORDER};
    border-radius: 13px;
}}
QPushButton#modeButton {{
    background-color: transparent;
    border: none;
    border-radius: 9px;
    padding: 8px {scaled(20)}px;
    color: {MUTED};
    font-size: {UI}px;
    font-weight: 600;
}}
QPushButton#modeButton:hover {{
    color: {TEXT};
    background-color: {CONTROL_BG};
}}
QPushButton#modeButton:checked {{
    background-color: {ACCENT};
    color: {ACCENT_INK};
    font-weight: 700;
}}
QPushButton#modeButton:checked:hover {{
    background-color: {ACCENT_HOVER};
}}
QPushButton#modeButton:focus {{
    outline: none;
}}

/* ---------- Cards and typography ---------- */
QFrame#card {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 18px;
}}
QLabel#eyebrow {{
    color: {MUTED};
    font-size: {scaled(11)}px;
    font-weight: 700;
}}
QLabel#cardTitle {{
    color: {TEXT};
    font-size: {scaled(16)}px;
    font-weight: 700;
}}
QLabel#fieldLabel {{
    color: {TEXT_SOFT};
    font-size: {scaled(12)}px;
    font-weight: 600;
}}
QLabel#toggleLabel {{
    color: {MUTED};
    font-size: {scaled(12)}px;
    font-weight: 600;
}}
QLabel#toggleLabel:hover {{
    color: {TEXT_SOFT};
}}
QLabel#hint {{
    color: {MUTED};
    font-size: {scaled(12)}px;
}}
QLabel#errorLabel {{
    color: {DANGER};
    font-size: {scaled(12)}px;
    font-weight: 600;
}}
QLabel#counterLabel {{
    color: {MUTED};
    font-size: {scaled(12)}px;
}}
QLabel#fileNameText {{
    color: {ICON_SECONDARY};
    font-family: "{mono_family}";
    font-size: {scaled(12)}px;
    font-weight: 600;
}}
QFrame#fileNamePill {{
    background-color: {CONTROL_BG};
    border: 1px solid {CONTROL_BORDER};
    border-radius: 9px;
}}
QLabel#statsLabel {{
    color: {FAINT};
    font-size: {scaled(12)}px;
}}

/* ---------- Inputs ---------- */
QLineEdit {{
    background-color: {FIELD};
    border: 1px solid {mix_color(FIELD, BORDER, 0.55)};
    border-radius: 10px;
    padding: 11px {scaled(13)}px;
    color: {TEXT};
    font-size: {scaled(14)}px;
    selection-background-color: {ACCENT};
    selection-color: {ACCENT_INK};
}}
QLineEdit:hover {{
    border-color: {mix_color(FIELD, TEXT, 0.22)};
}}
QLineEdit:focus {{
    border: 1px solid {ACCENT};
    background-color: {FIELD_FOCUS};
}}
QLineEdit[invalid="true"] {{
    border-color: {DANGER};
}}
QLineEdit[autoTitle="true"],
QLineEdit[autoTitle="true"]:hover,
QLineEdit[autoTitle="true"]:focus {{
    background-color: {FIELD_AUTO};
    border: 1px solid {mix_color(BORDER, ACCENT, 0.35)};
    color: {ICON_SECONDARY};
}}
QPlainTextEdit {{
    background-color: {FIELD};
    border: 1px solid {mix_color(FIELD, BORDER, 0.55)};
    border-radius: 10px;
    padding: 11px {scaled(13)}px;
    color: {TEXT};
    font-size: {scaled(14)}px;
    selection-background-color: {ACCENT};
    selection-color: {ACCENT_INK};
}}
QPlainTextEdit:hover {{
    border-color: {mix_color(FIELD, TEXT, 0.22)};
}}
QPlainTextEdit:focus {{
    border: 1px solid {ACCENT};
    background-color: {FIELD_FOCUS};
}}
QPlainTextEdit[invalid="true"] {{
    border-color: {DANGER};
}}
QPlainTextEdit#lyricsEditor {{
    background-color: {EDITOR_BG};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 11px {scaled(13)}px;
    color: {EDITOR_TEXT};
    font-size: {EDITOR}px;
    selection-background-color: {ACCENT};
    selection-color: {ACCENT_INK};
}}
QPlainTextEdit#lyricsEditor:hover {{
    border-color: {BORDER_STRONG};
}}
QPlainTextEdit#lyricsEditor:focus {{
    border: 1px solid {ACCENT};
    background-color: {EDITOR_BG};
}}
QPlainTextEdit#lyricsEditor[invalid="true"] {{
    border-color: {DANGER};
}}
QPlainTextEdit#codePreview {{
    background-color: {PREVIEW_BG};
    border: 1px solid {PREVIEW_BORDER};
    border-radius: 12px;
    padding: 14px;
    color: {PREVIEW_TEXT};
    font-family: "{mono_family}";
    font-size: {PREVIEW}px;
    selection-background-color: {PREVIEW_SEL_BG};
    selection-color: {PREVIEW_TEXT};
}}
QPlainTextEdit#codePreview:focus {{
    border: 1px solid {mix_color(PREVIEW_BG, ACCENT, 0.55)};
}}

/* ---------- Buttons ---------- */
QPushButton {{
    background-color: transparent;
    border: none;
    border-radius: 10px;
    padding: 10px {scaled(16)}px;
    color: {TEXT};
    font-size: {UI}px;
    font-weight: 600;
}}
QPushButton[variant="primary"] {{
    background-color: {ACCENT};
    color: {ACCENT_INK};
    font-weight: 700;
    padding: 11px {scaled(18)}px;
}}
QPushButton[variant="primary"]:hover {{
    background-color: {ACCENT_HOVER};
}}
QPushButton[variant="primary"]:pressed {{
    background-color: {ACCENT_PRESSED};
}}
QPushButton[variant="primary"]:disabled {{
    background-color: {DISABLED_BG};
    color: {DISABLED_TEXT};
}}
QPushButton[variant="secondary"] {{
    background-color: {CONTROL_BG};
    border: 1px solid {CONTROL_BORDER};
    color: {ICON_SECONDARY};
    padding: 9px {scaled(14)}px;
}}
QPushButton[variant="secondary"]:hover {{
    background-color: {CONTROL_HOVER};
    border-color: {mix_color(CONTROL_BORDER, ACCENT, 0.30)};
}}
QPushButton[variant="secondary"]:pressed {{
    background-color: {CONTROL_PRESSED};
}}
QPushButton[variant="secondary"]:disabled {{
    background-color: {DISABLED_BG};
    border-color: {DISABLED_BORDER};
    color: {DISABLED_TEXT};
}}
QPushButton[variant="ghost"] {{
    background-color: transparent;
    color: {TEXT_SOFT};
    padding: 8px {scaled(11)}px;
}}
QPushButton[variant="ghost"]:hover {{
    background-color: {HOVER_BG};
    color: {TEXT};
}}
QPushButton[variant="ghost"]:pressed {{
    background-color: {CONTROL_PRESSED};
}}
QPushButton[variant="ghost"]:disabled {{
    color: {DISABLED_TEXT};
}}
QPushButton[compact="true"] {{
    padding: 6px {scaled(9)}px;
    font-size: {scaled(12)}px;
}}
QPushButton[variant="round"] {{
    background-color: {CONTROL_BG};
    border: 1px solid {CONTROL_BORDER};
    border-radius: {ROUND_RADIUS}px;
    padding: 0;
    min-width: {ROUND}px;
    max-width: {ROUND}px;
    min-height: {ROUND}px;
    max-height: {ROUND}px;
}}
QPushButton[variant="round"]:hover {{
    background-color: {CONTROL_HOVER};
    border-color: {mix_color(CONTROL_BORDER, ACCENT, 0.30)};
}}
QPushButton[variant="round"]:pressed {{
    background-color: {CONTROL_PRESSED};
}}
QPushButton[variant="round"]:disabled {{
    background-color: {DISABLED_BG};
    border-color: {DISABLED_BORDER};
}}
QPushButton#playButton {{
    background-color: {ACCENT};
    border: none;
    border-radius: {PLAY_RADIUS}px;
    padding: 0;
    min-width: {PLAY}px;
    max-width: {PLAY}px;
    min-height: {PLAY}px;
    max-height: {PLAY}px;
}}
QPushButton#playButton:hover {{
    background-color: {ACCENT_HOVER};
}}
QPushButton#playButton:pressed {{
    background-color: {ACCENT_PRESSED};
}}
QPushButton#playButton:disabled {{
    background-color: {DISABLED_BG};
}}
QPushButton#markButton {{
    font-size: {scaled(14)}px;
    padding: 0 {scaled(18)}px;
}}
QPushButton[variant="toastAction"] {{
    background-color: transparent;
    color: {ACCENT};
    font-weight: 700;
    padding: 4px 6px;
}}
QPushButton[variant="toastAction"]:hover {{
    color: {ACCENT_HOVER};
    background-color: {mix_color(SURFACE, ACCENT, 0.12)};
}}
QPushButton[variant="toastClose"] {{
    background-color: transparent;
    padding: 4px;
    border-radius: 6px;
}}
QPushButton[variant="toastClose"]:hover {{
    background-color: {mix_color(SURFACE, TEXT, 0.10)};
}}

/* ---------- Audio card ---------- */
QFrame#audioCard {{
    background-color: {SURFACE_ALT};
    border: 1px dashed {mix_color(BORDER, TEXT, 0.12)};
    border-radius: 13px;
}}
QFrame#audioCard[state="loaded"] {{
    border: 1px solid {BORDER_STRONG};
    background-color: {mix_color(SURFACE_ALT, TEXT, 0.04)};
}}
QFrame#audioCard[state="error"] {{
    border: 1px solid {ERROR_BORDER};
    background-color: {ERROR_BG};
}}
QFrame#audioCard[dragging="true"] {{
    border: 1px solid {ACCENT};
    background-color: {mix_color(SURFACE, ACCENT, 0.10)};
}}
QLabel#audioIcon {{
    background-color: {mix_color(SURFACE, ACCENT, 0.12)};
    border-radius: 20px;
}}
QLabel#audioName {{
    color: {TEXT};
    font-size: {scaled(13)}px;
    font-weight: 600;
}}
QLabel#audioMeta {{
    color: {MUTED};
    font-size: {scaled(12)}px;
}}
QFrame#audioCard[state="error"] QLabel#audioMeta {{
    color: {DANGER_TEXT};
}}

/* ---------- Player box ---------- */
QFrame#playerBox {{
    background-color: {SURFACE_ALT};
    border: 1px solid {BORDER_SOFT};
    border-radius: 14px;
}}
QLabel#currentTime {{
    color: {ACCENT};
    font-family: "{mono_family}";
    font-size: {scaled(13)}px;
    font-weight: 700;
}}
QLabel#totalTime {{
    color: {MUTED};
    font-family: "{mono_family}";
    font-size: {scaled(13)}px;
}}
QLabel#statusPill {{
    background-color: {CONTROL_BG};
    border: 1px solid {CONTROL_BORDER};
    border-radius: 11px;
    padding: 4px 10px;
    color: {MUTED};
    font-size: {scaled(11)}px;
    font-weight: 700;
}}
QLabel#statusPill[state="playing"] {{
    background-color: {WARNING_BG};
    border-color: {WARNING_BORDER};
    color: {ACCENT};
}}
QLabel#statusPill[state="paused"] {{
    background-color: {CONTROL_BG};
    border-color: {mix_color(CONTROL_BORDER, TEXT, 0.08)};
    color: {TEXT_SOFT};
}}
QLabel#statusPill[state="error"] {{
    background-color: {ERROR_BG};
    border-color: {ERROR_BORDER};
    color: {DANGER_TEXT};
}}
QLabel#speedLabel {{
    color: {MUTED};
    font-size: {scaled(11)}px;
    font-weight: 600;
}}
QComboBox#speedCombo {{
    background-color: {CONTROL_BG};
    border: 1px solid {CONTROL_BORDER};
    border-radius: 8px;
    padding: 6px {scaled(26)}px 6px {scaled(10)}px;
    color: {ICON_SECONDARY};
    font-size: {scaled(12)}px;
    font-weight: 700;
}}
QComboBox#speedCombo:hover {{
    border-color: {mix_color(CONTROL_BORDER, ACCENT, 0.30)};
    background-color: {CONTROL_HOVER};
}}
QComboBox#speedCombo:disabled {{
    color: {DISABLED_TEXT};
    background-color: {DISABLED_BG};
    border-color: {DISABLED_BORDER};
}}
QComboBox#speedCombo::drop-down {{
    border: none;
    width: {scaled(22)}px;
}}
QComboBox#speedCombo QAbstractItemView {{
    background-color: {mix_color(CONTROL_BG, FIELD, 0.35)};
    border: 1px solid {CONTROL_BORDER};
    color: {TEXT};
    selection-background-color: {ACCENT};
    selection-color: {ACCENT_INK};
    outline: none;
    padding: 4px;
}}

/* ---------- Sliders ---------- */
QSlider#seekSlider {{
    min-height: 22px;
}}
QSlider#seekSlider::groove:horizontal {{
    height: 5px;
    background-color: {mix_color(FIELD, TEXT, 0.18)};
    border-radius: 2px;
}}
QSlider#seekSlider::sub-page:horizontal {{
    background-color: {ACCENT};
    border-radius: 2px;
}}
QSlider#seekSlider::add-page:horizontal {{
    background-color: {mix_color(FIELD, TEXT, 0.18)};
    border-radius: 2px;
}}
QSlider#seekSlider::handle:horizontal {{
    width: {HANDLE}px;
    height: {HANDLE}px;
    margin: -{max(1, (HANDLE - 5) // 2)}px 0;
    border-radius: {HANDLE // 2}px;
    background-color: {mix_color("#FFFFFF", ACCENT, 0.08)};
    border: 2px solid {ACCENT};
}}
QSlider#seekSlider::handle:horizontal:hover {{
    background-color: #FFFFFF;
}}
QSlider#seekSlider::sub-page:horizontal:disabled {{
    background-color: {DISABLED_BORDER};
}}
QSlider#seekSlider::handle:horizontal:disabled {{
    background-color: {DISABLED_BORDER};
    border-color: {DISABLED_BORDER};
}}

/* ---------- Progress ---------- */
QProgressBar#syncProgress {{
    background-color: {mix_color(FIELD, TEXT, 0.15)};
    border: none;
    border-radius: 3px;
    min-height: 6px;
    max-height: 6px;
    text-align: center;
    color: transparent;
}}
QProgressBar#syncProgress::chunk {{
    background-color: {ACCENT};
    border-radius: 3px;
}}

/* ---------- Verse list (leitor de letras) ---------- */
QScrollArea#verseScroll {{
    background: transparent;
    border: none;
}}
QScrollArea#verseScroll > QWidget {{
    background: transparent;
}}
QScrollArea#verseScroll > QWidget > QWidget {{
    background: transparent;
}}
QWidget#verseListContent {{
    background-color: {READER_BG};
    border-radius: 12px;
}}
QWidget#verseEmptyPage {{
    background-color: {READER_BG};
    border-radius: 12px;
}}
QWidget#verseEmptyPage QLabel#emptyTitle {{
    color: {READER_PENDING};
}}
QWidget#verseEmptyPage QLabel#emptyText {{
    color: {READER_PENDING};
}}
QLabel#emptyIcon {{
    background-color: {READER_EMPTY_BG};
    border: 1px solid {READER_EMPTY_BORDER};
    border-radius: 27px;
}}
QFrame#verseRow {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
}}
QFrame#verseRow[state="done"] {{
    background-color: {READER_DONE_BG};
}}
QFrame#verseRow[state="current"] {{
    background-color: {READER_CURRENT_BG};
    border: 1px solid {mix_color(READER_CURRENT_BG, READER_ACCENT, 0.42)};
}}
QFrame#verseRow:hover {{
    background-color: {READER_HOVER_BG};
}}
QFrame#verseRow[selected="true"] {{
    background-color: {READER_SELECTED_BG};
    border: 1px solid {READER_ACCENT};
}}
QFrame#verseRow[selected="true"] QLabel#verseMarker,
QFrame#verseRow[selected="true"] QLabel#verseTime {{
    color: {READER_ACCENT};
}}
QFrame#verseRow[selected="true"] QLabel#verseText {{
    color: {READER_CURRENT};
    font-weight: 600;
}}
QLabel#verseMarker {{
    color: {READER_PENDING};
    font-size: {READER_MARKER}px;
    font-weight: 700;
}}
QFrame#verseRow[state="done"] QLabel#verseMarker {{
    color: {READER_DONE_ACCENT};
}}
QFrame#verseRow[state="current"] QLabel#verseMarker {{
    color: {READER_ACCENT};
}}
QLabel#verseTime {{
    color: {READER_TIME_PENDING};
    font-family: "{mono_family}";
    font-size: {READER_TIME}px;
    font-weight: 600;
}}
QFrame#verseRow[state="done"] QLabel#verseTime {{
    color: {READER_DONE_ACCENT};
}}
QFrame#verseRow[state="current"] QLabel#verseTime {{
    color: {READER_ACCENT};
}}
QLabel#verseText {{
    color: {READER_PENDING};
    font-size: {READER}px;
}}
QFrame#verseRow[state="done"] QLabel#verseText {{
    color: {READER_DONE};
}}
QFrame#verseRow[state="current"] QLabel#verseText {{
    color: {READER_CURRENT};
    font-weight: 600;
}}
QLabel#emptyTitle {{
    color: {TEXT_SOFT};
    font-size: {scaled(14)}px;
    font-weight: 600;
}}
QLabel#emptyText {{
    color: {MUTED};
    font-size: {scaled(12)}px;
}}
QLabel#syncHint {{
    color: {MUTED};
    font-size: {scaled(12)}px;
}}
QLabel#syncHint[tone="warning"] {{
    color: {WARNING};
    font-weight: 600;
}}
QLabel#syncHint[tone="danger"] {{
    color: {DANGER_TEXT};
    font-weight: 600;
}}
QLabel#syncHint[tone="success"] {{
    color: {SUCCESS};
    font-weight: 600;
}}
QLabel#keyCap {{
    background-color: {CONTROL_BG};
    border: 1px solid {CONTROL_BORDER};
    border-bottom: 2px solid {CONTROL_BORDER};
    border-radius: 5px;
    padding: 2px 7px;
    color: {TEXT_SOFT};
    font-family: "{mono_family}";
    font-size: {scaled(10)}px;
    font-weight: 700;
}}
QLabel#keyText {{
    color: {MUTED};
    font-size: {scaled(11)}px;
}}

/* ---------- Library ---------- */
QWidget#studioPage, QWidget#libraryPage, QWidget#libraryPreviewDetail,
QWidget#libraryEmptyPage, QWidget#libraryNoResultsPage {{
    background: transparent;
    border: none;
}}
QLineEdit#librarySearch {{
    padding: 9px {scaled(12)}px;
    font-size: {scaled(13)}px;
}}
QLineEdit#libraryTags {{
    padding: 8px {scaled(11)}px;
    font-size: {scaled(13)}px;
}}
QComboBox#libraryCombo {{
    background-color: {CONTROL_BG};
    border: 1px solid {CONTROL_BORDER};
    border-radius: 9px;
    padding: 7px {scaled(26)}px 7px {scaled(11)}px;
    color: {ICON_SECONDARY};
    font-size: {scaled(12)}px;
    font-weight: 600;
}}
QComboBox#libraryCombo:hover {{
    border-color: {mix_color(CONTROL_BORDER, ACCENT, 0.30)};
    background-color: {CONTROL_HOVER};
}}
QComboBox#libraryCombo:focus {{
    border-color: {ACCENT};
}}
QComboBox#libraryCombo::drop-down {{
    border: none;
    width: {scaled(22)}px;
}}
QComboBox#libraryCombo QAbstractItemView {{
    background-color: {mix_color(CONTROL_BG, FIELD, 0.35)};
    border: 1px solid {CONTROL_BORDER};
    color: {TEXT};
    selection-background-color: {ACCENT};
    selection-color: {ACCENT_INK};
    outline: none;
    padding: 4px;
}}
QScrollArea#libraryScroll {{
    background: transparent;
    border: none;
}}
QScrollArea#libraryScroll > QWidget > QWidget {{
    background: transparent;
}}
QWidget#libraryListContent {{
    background: transparent;
}}
QFrame#libraryRow {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 12px;
}}
QFrame#libraryRow:hover {{
    background-color: {HOVER_BG};
}}
QFrame#libraryRow[selected="true"] {{
    background-color: {SELECTED_BG};
    border: 1px solid {SELECTED_BORDER};
}}
QLabel#libraryRowIcon {{
    background-color: {mix_color(SURFACE, ACCENT, 0.12)};
    border-radius: 16px;
}}
QLabel#libraryRowTitle {{
    color: {TEXT};
    font-size: {scaled(13)}px;
    font-weight: 600;
}}
QLabel#libraryRowMeta {{
    color: {MUTED};
    font-size: {scaled(11)}px;
}}
QLabel#libraryRowTags {{
    color: {mix_color(ACCENT, TEXT, 0.15)};
    font-size: {scaled(11)}px;
    font-weight: 600;
}}
QLabel#libraryBadge {{
    border-radius: 9px;
    padding: 3px 8px;
    font-size: {scaled(10)}px;
    font-weight: 700;
}}
QLabel#libraryBadge[kind="synced"] {{
    background-color: {SUCCESS_BG};
    border: 1px solid {SUCCESS_BORDER};
    color: {SUCCESS};
}}
QLabel#libraryBadge[kind="unsynced"] {{
    background-color: {CONTROL_BG};
    border: 1px solid {CONTROL_BORDER};
    color: {MUTED};
}}
QFrame#libraryMeta {{
    background-color: {SURFACE_ALT};
    border: 1px solid {BORDER_SOFT};
    border-radius: 12px;
}}
QLabel#libraryMetaLabel {{
    color: {FAINT};
    font-size: {scaled(11)}px;
    font-weight: 600;
}}
QLabel#libraryMetaValue {{
    color: {TEXT_SOFT};
    font-size: {scaled(12)}px;
}}
QLabel#libraryPreviewTitle {{
    color: {TEXT};
    font-size: {scaled(18)}px;
    font-weight: 700;
}}

/* ---------- Appearance dialog ---------- */
QDialog#appearanceDialog {{
    background-color: {BG};
}}
QTabWidget#appearanceTabs::pane {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 14px;
    top: -1px;
}}
QTabWidget#appearanceTabs QTabBar::tab {{
    background-color: transparent;
    color: {MUTED};
    border: 1px solid transparent;
    border-bottom: none;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
    padding: 9px {scaled(16)}px;
    margin-right: 4px;
    font-size: {UI}px;
    font-weight: 600;
}}
QTabWidget#appearanceTabs QTabBar::tab:selected {{
    background-color: {SURFACE};
    color: {TEXT};
    border-color: {BORDER};
}}
QTabWidget#appearanceTabs QTabBar::tab:hover:!selected {{
    color: {TEXT};
    background-color: {HOVER_BG};
}}
QScrollArea#appearanceScroll {{
    background: transparent;
    border: none;
}}
QScrollArea#appearanceScroll > QWidget {{
    background: transparent;
}}
QScrollArea#appearanceScroll > QWidget > QWidget {{
    background: transparent;
}}
QWidget#appearanceTabContent {{
    background: transparent;
}}
QLabel#settingsTitle {{
    color: {TEXT};
    font-size: {scaled(21)}px;
    font-weight: 800;
}}
QLabel#settingsSubtitle {{
    color: {MUTED};
    font-size: {scaled(12)}px;
}}
QLabel#settingsSectionTitle {{
    color: {TEXT};
    font-size: {scaled(15)}px;
    font-weight: 700;
}}
QLabel#settingsDescription {{
    color: {MUTED};
    font-size: {scaled(12)}px;
}}
QLabel#colorName {{
    color: {TEXT_SOFT};
    font-size: {UI}px;
    font-weight: 600;
}}
QSpinBox {{
    background-color: {FIELD};
    border: 1px solid {CONTROL_BORDER};
    border-radius: 8px;
    padding: 6px 8px;
    color: {TEXT};
    font-size: {UI}px;
    font-weight: 600;
    selection-background-color: {ACCENT};
    selection-color: {ACCENT_INK};
}}
QSpinBox:hover {{
    border-color: {mix_color(CONTROL_BORDER, TEXT, 0.16)};
}}
QSpinBox:focus {{
    border-color: {ACCENT};
}}
QSpinBox::up-button, QSpinBox::down-button {{
    width: {scaled(20)}px;
    background-color: {CONTROL_BG};
    border: none;
}}
QSlider#appearanceSlider {{
    min-height: 22px;
}}
QSlider#appearanceSlider::groove:horizontal {{
    height: 5px;
    background-color: {mix_color(FIELD, TEXT, 0.18)};
    border-radius: 2px;
}}
QSlider#appearanceSlider::sub-page:horizontal {{
    background-color: {ACCENT};
    border-radius: 2px;
}}
QSlider#appearanceSlider::add-page:horizontal {{
    background-color: {mix_color(FIELD, TEXT, 0.18)};
    border-radius: 2px;
}}
QSlider#appearanceSlider::handle:horizontal {{
    width: {HANDLE}px;
    height: {HANDLE}px;
    margin: -{max(1, (HANDLE - 5) // 2)}px 0;
    border-radius: {HANDLE // 2}px;
    background-color: {mix_color("#FFFFFF", ACCENT, 0.08)};
    border: 2px solid {ACCENT};
}}
QPushButton#colorButton {{
    text-align: left;
    padding: 8px 12px;
    min-width: 150px;
}}
QFrame#appearancePreviewBox {{
    background-color: {SURFACE_ALT};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QPlainTextEdit#appearanceSample {{
    border-radius: 10px;
    padding: 10px 12px;
}}

/* ---------- Scrollbars ---------- */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px 0 2px 2px;
}}
QScrollBar::handle:vertical {{
    background: {mix_color(FIELD, TEXT, 0.20)};
    min-height: 32px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical:hover {{
    background: {mix_color(FIELD, TEXT, 0.34)};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px 0 0 2px;
}}
QScrollBar::handle:horizontal {{
    background: {mix_color(FIELD, TEXT, 0.20)};
    min-width: 32px;
    border-radius: 4px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {mix_color(FIELD, TEXT, 0.34)};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}

/* ---------- Toast ---------- */
QFrame#toast {{
    background-color: {CONTROL_BG};
    border: 1px solid {CONTROL_BORDER};
    border-radius: 12px;
}}
QFrame#toast[kind="success"] {{
    background-color: {SUCCESS_BG};
    border-color: {SUCCESS_BORDER};
}}
QFrame#toast[kind="error"] {{
    background-color: {ERROR_BG};
    border-color: {ERROR_BORDER};
}}
QFrame#toast[kind="info"] {{
    background-color: {INFO_BG};
    border-color: {INFO_BORDER};
}}
QLabel#toastText {{
    color: {TEXT};
    font-size: {UI}px;
    font-weight: 600;
}}
"""
