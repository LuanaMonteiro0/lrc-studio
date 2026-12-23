"""Colours, fonts and the global Qt stylesheet."""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication, QWidget

# Palette -------------------------------------------------------------------
BG = "#090E19"
SURFACE = "#111A2B"
SURFACE_ALT = "#0B1322"
FIELD = "#0B1220"
BORDER = "#1F2E46"
BORDER_STRONG = "#2B3E5D"
TEXT = "#F5F1E8"
TEXT_SOFT = "#C9D2E3"
MUTED = "#8A99B3"
FAINT = "#5F6F8C"
ACCENT = "#FFB454"
ACCENT_HOVER = "#FFC372"
ACCENT_PRESSED = "#E39A3B"
ACCENT_INK = "#1B1305"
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


def _pick_font(candidates: tuple[str, ...], available: set[str]) -> str:
    for name in candidates:
        if name in available:
            return name
    return candidates[-1]


def _dark_palette() -> QPalette:
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(BG))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Base, QColor(FIELD))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#1B2940"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(FAINT))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(ACCENT_INK))
    palette.setColor(QPalette.ColorRole.Link, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.BrightText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor(FAINT))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(FAINT))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(FAINT))
    return palette


def apply_theme(app: QApplication) -> tuple[str, str]:
    """Apply the dark theme to the application. Returns (ui_font, mono_font)."""
    app.setStyle("Fusion")
    available = set(QFontDatabase.families())
    ui_family = _pick_font(UI_FONT_CANDIDATES, available)
    mono_family = _pick_font(MONO_FONT_CANDIDATES, available)

    font = QFont(ui_family)
    font.setPointSizeF(10)
    font.setHintingPreference(QFont.HintingPreference.PreferDefaultHinting)
    app.setFont(font)
    app.setPalette(_dark_palette())
    app.setStyleSheet(build_stylesheet(mono_family))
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


def build_stylesheet(mono_family: str = "Consolas") -> str:
    return f"""
/* ---------- Base ---------- */
QMainWindow {{
    background-color: {BG};
}}
QWidget#root {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #0D1424, stop:0.45 {BG}, stop:1 #070B14);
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
    background-color: #1B2940;
    color: {TEXT};
    border: 1px solid #33486A;
    border-radius: 6px;
    padding: 6px 8px;
}}

/* ---------- Header ---------- */
QLabel#brandName {{
    font-size: 22px;
    font-weight: 800;
    color: {TEXT};
}}
QLabel#brandTagline {{
    font-size: 12px;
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
    padding: 8px 20px;
    color: {MUTED};
    font-size: 13px;
    font-weight: 600;
}}
QPushButton#modeButton:hover {{
    color: {TEXT};
    background-color: #162238;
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
    font-size: 11px;
    font-weight: 700;
}}
QLabel#cardTitle {{
    color: {TEXT};
    font-size: 16px;
    font-weight: 700;
}}
QLabel#fieldLabel {{
    color: {TEXT_SOFT};
    font-size: 12px;
    font-weight: 600;
}}
QLabel#toggleLabel {{
    color: {MUTED};
    font-size: 12px;
    font-weight: 600;
}}
QLabel#toggleLabel:hover {{
    color: {TEXT_SOFT};
}}
QLabel#hint {{
    color: {MUTED};
    font-size: 12px;
}}
QLabel#errorLabel {{
    color: {DANGER};
    font-size: 12px;
    font-weight: 600;
}}
QLabel#counterLabel {{
    color: {MUTED};
    font-size: 12px;
}}
QLabel#fileNameText {{
    color: #E4ECFA;
    font-family: "{mono_family}";
    font-size: 12px;
    font-weight: 600;
}}
QFrame#fileNamePill {{
    background-color: #17243A;
    border: 1px solid #2A3E5E;
    border-radius: 9px;
}}
QLabel#statsLabel {{
    color: {FAINT};
    font-size: 12px;
}}

/* ---------- Inputs ---------- */
QLineEdit {{
    background-color: {FIELD};
    border: 1px solid #24344E;
    border-radius: 10px;
    padding: 11px 13px;
    color: {TEXT};
    font-size: 14px;
    selection-background-color: {ACCENT};
    selection-color: {ACCENT_INK};
}}
QLineEdit:hover {{
    border-color: #33486A;
}}
QLineEdit:focus {{
    border: 1px solid {ACCENT};
    background-color: #0C1526;
}}
QLineEdit[invalid="true"] {{
    border-color: {DANGER};
}}
QLineEdit[autoTitle="true"],
QLineEdit[autoTitle="true"]:hover,
QLineEdit[autoTitle="true"]:focus {{
    background-color: #0C1628;
    border: 1px solid #2E466B;
    color: #E4ECFA;
}}
QPlainTextEdit {{
    background-color: {FIELD};
    border: 1px solid #24344E;
    border-radius: 10px;
    padding: 11px 13px;
    color: {TEXT};
    font-size: 14px;
    selection-background-color: {ACCENT};
    selection-color: {ACCENT_INK};
}}
QPlainTextEdit:hover {{
    border-color: #33486A;
}}
QPlainTextEdit:focus {{
    border: 1px solid {ACCENT};
    background-color: #0C1526;
}}
QPlainTextEdit[invalid="true"] {{
    border-color: {DANGER};
}}
QPlainTextEdit#codePreview {{
    background-color: #0A111F;
    border: 1px solid #1B2A41;
    border-radius: 12px;
    padding: 14px;
    color: #DCE5F5;
    font-family: "{mono_family}";
    font-size: 13px;
    selection-background-color: #2A4268;
    selection-color: #FFFFFF;
}}
QPlainTextEdit#codePreview:focus {{
    border: 1px solid #2E466B;
}}

/* ---------- Buttons ---------- */
QPushButton {{
    background-color: transparent;
    border: none;
    border-radius: 10px;
    padding: 10px 16px;
    color: {TEXT};
    font-size: 13px;
    font-weight: 600;
}}
QPushButton[variant="primary"] {{
    background-color: {ACCENT};
    color: {ACCENT_INK};
    font-weight: 700;
    padding: 11px 18px;
}}
QPushButton[variant="primary"]:hover {{
    background-color: {ACCENT_HOVER};
}}
QPushButton[variant="primary"]:pressed {{
    background-color: {ACCENT_PRESSED};
}}
QPushButton[variant="primary"]:disabled {{
    background-color: #3A3225;
    color: #847968;
}}
QPushButton[variant="secondary"] {{
    background-color: #192740;
    border: 1px solid {BORDER_STRONG};
    color: #E4ECFA;
    padding: 9px 14px;
}}
QPushButton[variant="secondary"]:hover {{
    background-color: #223453;
    border-color: #3A537D;
}}
QPushButton[variant="secondary"]:pressed {{
    background-color: #142136;
}}
QPushButton[variant="secondary"]:disabled {{
    background-color: #101827;
    border-color: #1B2940;
    color: #586987;
}}
QPushButton[variant="ghost"] {{
    background-color: transparent;
    color: {TEXT_SOFT};
    padding: 8px 11px;
}}
QPushButton[variant="ghost"]:hover {{
    background-color: #19263D;
    color: {TEXT};
}}
QPushButton[variant="ghost"]:pressed {{
    background-color: #101A2D;
}}
QPushButton[variant="ghost"]:disabled {{
    color: #4D5D79;
}}
QPushButton[compact="true"] {{
    padding: 6px 9px;
    font-size: 12px;
}}
QPushButton[variant="round"] {{
    background-color: #17253B;
    border: 1px solid #263A59;
    border-radius: 19px;
    padding: 0;
    min-width: 38px;
    max-width: 38px;
    min-height: 38px;
    max-height: 38px;
}}
QPushButton[variant="round"]:hover {{
    background-color: #20324F;
    border-color: #36527D;
}}
QPushButton[variant="round"]:pressed {{
    background-color: #132036;
}}
QPushButton[variant="round"]:disabled {{
    background-color: #10192A;
    border-color: #1A2840;
}}
QPushButton#playButton {{
    background-color: {ACCENT};
    border: none;
    border-radius: 27px;
    padding: 0;
    min-width: 54px;
    max-width: 54px;
    min-height: 54px;
    max-height: 54px;
}}
QPushButton#playButton:hover {{
    background-color: {ACCENT_HOVER};
}}
QPushButton#playButton:pressed {{
    background-color: {ACCENT_PRESSED};
}}
QPushButton#playButton:disabled {{
    background-color: #2A2D39;
}}
QPushButton#markButton {{
    font-size: 14px;
    padding: 0 18px;
}}
QPushButton[variant="toastAction"] {{
    background-color: transparent;
    color: {ACCENT};
    font-weight: 700;
    padding: 4px 6px;
}}
QPushButton[variant="toastAction"]:hover {{
    color: {ACCENT_HOVER};
    background-color: rgba(255, 180, 84, 0.12);
}}
QPushButton[variant="toastClose"] {{
    background-color: transparent;
    padding: 4px;
    border-radius: 6px;
}}
QPushButton[variant="toastClose"]:hover {{
    background-color: rgba(255, 255, 255, 0.08);
}}

/* ---------- Audio card ---------- */
QFrame#audioCard {{
    background-color: {SURFACE_ALT};
    border: 1px dashed #2D4162;
    border-radius: 13px;
}}
QFrame#audioCard[state="loaded"] {{
    border: 1px solid {BORDER_STRONG};
    background-color: #0D1627;
}}
QFrame#audioCard[state="error"] {{
    border: 1px solid #6A2D36;
    background-color: #1A1119;
}}
QFrame#audioCard[dragging="true"] {{
    border: 1px solid {ACCENT};
    background-color: #1A2133;
}}
QLabel#audioIcon {{
    background-color: #1B2B46;
    border-radius: 20px;
}}
QLabel#audioName {{
    color: {TEXT};
    font-size: 13px;
    font-weight: 600;
}}
QLabel#audioMeta {{
    color: {MUTED};
    font-size: 12px;
}}
QFrame#audioCard[state="error"] QLabel#audioMeta {{
    color: #E8A1A1;
}}

/* ---------- Player box ---------- */
QFrame#playerBox {{
    background-color: {SURFACE_ALT};
    border: 1px solid #1C2C45;
    border-radius: 14px;
}}
QLabel#currentTime {{
    color: {ACCENT};
    font-family: "{mono_family}";
    font-size: 13px;
    font-weight: 700;
}}
QLabel#totalTime {{
    color: {MUTED};
    font-family: "{mono_family}";
    font-size: 13px;
}}
QLabel#statusPill {{
    background-color: #172338;
    border: 1px solid #273A58;
    border-radius: 11px;
    padding: 4px 10px;
    color: {MUTED};
    font-size: 11px;
    font-weight: 700;
}}
QLabel#statusPill[state="playing"] {{
    background-color: #2B2213;
    border-color: #5A4523;
    color: {ACCENT};
}}
QLabel#statusPill[state="paused"] {{
    background-color: #172338;
    border-color: #2C405F;
    color: {TEXT_SOFT};
}}
QLabel#statusPill[state="error"] {{
    background-color: #2B151A;
    border-color: #6A2D36;
    color: #FF9A9A;
}}
QLabel#speedLabel {{
    color: {MUTED};
    font-size: 11px;
    font-weight: 600;
}}
QComboBox#speedCombo {{
    background-color: #16233A;
    border: 1px solid #263A59;
    border-radius: 8px;
    padding: 6px 26px 6px 10px;
    color: #DCE5F5;
    font-size: 12px;
    font-weight: 700;
}}
QComboBox#speedCombo:hover {{
    border-color: #3A537D;
    background-color: #1B2B45;
}}
QComboBox#speedCombo:disabled {{
    color: #586987;
    background-color: #101827;
    border-color: #1B2940;
}}
QComboBox#speedCombo::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox#speedCombo QAbstractItemView {{
    background-color: #142036;
    border: 1px solid #2D4162;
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
    background-color: #22324B;
    border-radius: 2px;
}}
QSlider#seekSlider::sub-page:horizontal {{
    background-color: {ACCENT};
    border-radius: 2px;
}}
QSlider#seekSlider::add-page:horizontal {{
    background-color: #22324B;
    border-radius: 2px;
}}
QSlider#seekSlider::handle:horizontal {{
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
    background-color: #FFF4E0;
    border: 2px solid {ACCENT};
}}
QSlider#seekSlider::handle:horizontal:hover {{
    background-color: #FFFFFF;
}}
QSlider#seekSlider::sub-page:horizontal:disabled {{
    background-color: #33435F;
}}
QSlider#seekSlider::handle:horizontal:disabled {{
    background-color: #3B4B67;
    border-color: #3B4B67;
}}

/* ---------- Progress ---------- */
QProgressBar#syncProgress {{
    background-color: #1A2940;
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

/* ---------- Verse list ---------- */
QScrollArea#verseScroll {{
    background: transparent;
    border: none;
}}
QScrollArea#verseScroll > QWidget > QWidget {{
    background: transparent;
}}
QWidget#verseListContent {{
    background: transparent;
}}
QWidget#verseEmptyPage {{
    background: transparent;
}}
QLabel#emptyIcon {{
    background-color: #15233A;
    border: 1px solid #223553;
    border-radius: 27px;
}}
QFrame#verseRow {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
}}
QFrame#verseRow[state="done"] {{
    background-color: #0E1727;
}}
QFrame#verseRow[state="current"] {{
    background-color: #1A2438;
    border: 1px solid #5A4A2D;
}}
QFrame#verseRow:hover {{
    background-color: #142136;
}}
QFrame#verseRow[selected="true"] {{
    background-color: #1B2A44;
    border: 1px solid {ACCENT};
}}
QFrame#verseRow[selected="true"] QLabel#verseMarker,
QFrame#verseRow[selected="true"] QLabel#verseTime {{
    color: {ACCENT};
}}
QLabel#verseMarker {{
    color: #42536F;
    font-size: 10px;
    font-weight: 700;
}}
QFrame#verseRow[state="done"] QLabel#verseMarker {{
    color: {MINT};
}}
QFrame#verseRow[state="current"] QLabel#verseMarker {{
    color: {ACCENT};
}}
QLabel#verseTime {{
    color: {FAINT};
    font-family: "{mono_family}";
    font-size: 12px;
    font-weight: 600;
}}
QFrame#verseRow[state="done"] QLabel#verseTime {{
    color: {MINT};
}}
QFrame#verseRow[state="current"] QLabel#verseTime {{
    color: {ACCENT};
}}
QLabel#verseText {{
    color: {MUTED};
    font-size: 14px;
}}
QFrame#verseRow[state="done"] QLabel#verseText {{
    color: {TEXT_SOFT};
}}
QFrame#verseRow[state="current"] QLabel#verseText {{
    color: {TEXT};
    font-weight: 600;
}}
QLabel#emptyTitle {{
    color: {TEXT_SOFT};
    font-size: 14px;
    font-weight: 600;
}}
QLabel#emptyText {{
    color: {MUTED};
    font-size: 12px;
}}
QLabel#syncHint {{
    color: {MUTED};
    font-size: 12px;
}}
QLabel#syncHint[tone="warning"] {{
    color: #FFC27A;
    font-weight: 600;
}}
QLabel#syncHint[tone="danger"] {{
    color: #FF9A9A;
    font-weight: 600;
}}
QLabel#syncHint[tone="success"] {{
    color: {MINT};
    font-weight: 600;
}}
QLabel#keyCap {{
    background-color: #17243A;
    border: 1px solid #2A3E5E;
    border-bottom: 2px solid #2A3E5E;
    border-radius: 5px;
    padding: 2px 7px;
    color: #C4D0E4;
    font-family: "{mono_family}";
    font-size: 10px;
    font-weight: 700;
}}
QLabel#keyText {{
    color: {MUTED};
    font-size: 11px;
}}

/* ---------- Library ---------- */
QWidget#studioPage, QWidget#libraryPage, QWidget#libraryPreviewDetail,
QWidget#libraryEmptyPage, QWidget#libraryNoResultsPage {{
    background: transparent;
    border: none;
}}
QLineEdit#librarySearch {{
    padding: 9px 12px;
    font-size: 13px;
}}
QLineEdit#libraryTags {{
    padding: 8px 11px;
    font-size: 13px;
}}
QComboBox#libraryCombo {{
    background-color: #16233A;
    border: 1px solid #263A59;
    border-radius: 9px;
    padding: 7px 26px 7px 11px;
    color: #DCE5F5;
    font-size: 12px;
    font-weight: 600;
}}
QComboBox#libraryCombo:hover {{
    border-color: #3A537D;
    background-color: #1B2B45;
}}
QComboBox#libraryCombo:focus {{
    border-color: {ACCENT};
}}
QComboBox#libraryCombo::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox#libraryCombo QAbstractItemView {{
    background-color: #142036;
    border: 1px solid #2D4162;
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
    background-color: #142136;
}}
QFrame#libraryRow[selected="true"] {{
    background-color: #1A2438;
    border: 1px solid #5A4A2D;
}}
QLabel#libraryRowIcon {{
    background-color: #1B2B46;
    border-radius: 16px;
}}
QLabel#libraryRowTitle {{
    color: {TEXT};
    font-size: 13px;
    font-weight: 600;
}}
QLabel#libraryRowMeta {{
    color: {MUTED};
    font-size: 11px;
}}
QLabel#libraryRowTags {{
    color: #E8B86D;
    font-size: 11px;
    font-weight: 600;
}}
QLabel#libraryBadge {{
    border-radius: 9px;
    padding: 3px 8px;
    font-size: 10px;
    font-weight: 700;
}}
QLabel#libraryBadge[kind="synced"] {{
    background-color: #10251F;
    border: 1px solid #2C6B5A;
    color: {MINT};
}}
QLabel#libraryBadge[kind="unsynced"] {{
    background-color: #172338;
    border: 1px solid #273A58;
    color: {MUTED};
}}
QFrame#libraryMeta {{
    background-color: {SURFACE_ALT};
    border: 1px solid #1C2C45;
    border-radius: 12px;
}}
QLabel#libraryMetaLabel {{
    color: {FAINT};
    font-size: 11px;
    font-weight: 600;
}}
QLabel#libraryMetaValue {{
    color: {TEXT_SOFT};
    font-size: 12px;
}}
QLabel#libraryPreviewTitle {{
    color: {TEXT};
    font-size: 18px;
    font-weight: 700;
}}

/* ---------- Scrollbars ---------- */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px 0 2px 2px;
}}
QScrollBar::handle:vertical {{
    background: #2A3D5C;
    min-height: 32px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical:hover {{
    background: #3B537A;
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
    background: #2A3D5C;
    min-width: 32px;
    border-radius: 4px;
}}
QScrollBar::handle:horizontal:hover {{
    background: #3B537A;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}

/* ---------- Toast ---------- */
QFrame#toast {{
    background-color: #17253B;
    border: 1px solid #30476B;
    border-radius: 12px;
}}
QFrame#toast[kind="success"] {{
    background-color: #10251F;
    border-color: #2C6B5A;
}}
QFrame#toast[kind="error"] {{
    background-color: #2A161C;
    border-color: #7A323D;
}}
QFrame#toast[kind="info"] {{
    background-color: #15243D;
    border-color: #34517D;
}}
QLabel#toastText {{
    color: {TEXT};
    font-size: 13px;
    font-weight: 600;
}}
"""
