"""Appearance preferences: font sizes, colour palette and presets.

This module is pure Python (no Qt imports) so the preferences can be validated,
serialized and tested independently from the user interface.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields, replace

_HEX_COLOR = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

FONT_LIMITS: dict[str, tuple[int, int]] = {
    "ui_font_size": (10, 30),
    "editor_font_size": (10, 44),
    "reader_font_size": (10, 48),
    "preview_font_size": (10, 36),
}

# Colours exposed in the appearance dialog, grouped by where they are used.
UI_COLOR_FIELDS = (
    "background",
    "surface",
    "field",
    "border",
    "text",
    "muted",
    "accent",
)
EDITOR_COLOR_FIELDS = ("editor_background", "editor_text")
READER_COLOR_FIELDS = (
    "reader_background",
    "reader_pending_text",
    "reader_current_text",
    "reader_done_text",
    "reader_current_background",
    "reader_selected_background",
    "reader_accent",
    "reader_done_accent",
)
PREVIEW_COLOR_FIELDS = ("preview_background", "preview_text")
COLOR_FIELDS = (
    *UI_COLOR_FIELDS,
    *EDITOR_COLOR_FIELDS,
    *READER_COLOR_FIELDS,
    *PREVIEW_COLOR_FIELDS,
)


def normalize_hex_color(value: object) -> str | None:
    """Return an uppercase ``#RRGGBB`` colour, or ``None`` when invalid."""
    if not isinstance(value, str):
        return None
    match = _HEX_COLOR.match(value.strip())
    if match is None:
        return None
    digits = match.group(1).upper()
    if len(digits) == 3:
        digits = "".join(char * 2 for char in digits)
    return f"#{digits}"


def _rgb(color: str) -> tuple[int, int, int]:
    normalized = normalize_hex_color(color) or "#000000"
    return (
        int(normalized[1:3], 16),
        int(normalized[3:5], 16),
        int(normalized[5:7], 16),
    )


def mix_color(first: str, second: str, weight: float) -> str:
    """Blend ``first`` toward ``second`` by ``weight`` (0.0 to 1.0)."""
    factor = min(1.0, max(0.0, float(weight)))
    red_a, green_a, blue_a = _rgb(first)
    red_b, green_b, blue_b = _rgb(second)
    channels = (
        round(red_a + (red_b - red_a) * factor),
        round(green_a + (green_b - green_a) * factor),
        round(blue_a + (blue_b - blue_a) * factor),
    )
    return "#" + "".join(f"{max(0, min(255, channel)):02X}" for channel in channels)


def relative_luminance(color: str) -> float:
    """WCAG relative luminance for a hex colour."""

    def linear(channel: int) -> float:
        value = channel / 255.0
        if value <= 0.04045:
            return value / 12.92
        return ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = _rgb(color)
    return (
        0.2126 * linear(red)
        + 0.7152 * linear(green)
        + 0.0722 * linear(blue)
    )


def is_light_color(color: str) -> bool:
    return relative_luminance(color) > 0.48


def contrast_ink(background: str) -> str:
    """Dark or light ink that stays readable on top of ``background``."""
    return "#161008" if is_light_color(background) else "#FFFFFF"


@dataclass(frozen=True)
class AppearanceSettings:
    """All visual preferences persisted by the application."""

    # Font sizes in CSS pixels.
    ui_font_size: int = 13
    editor_font_size: int = 14
    reader_font_size: int = 14
    preview_font_size: int = 13

    # Interface and menus.
    background: str = "#090E19"
    surface: str = "#111A2B"
    field: str = "#0B1220"
    border: str = "#1F2E46"
    text: str = "#F5F1E8"
    muted: str = "#8A99B3"
    accent: str = "#FFB454"

    # Lyric editor.
    editor_background: str = "#0B1220"
    editor_text: str = "#F5F1E8"

    # Lyric reader (verse list).
    reader_background: str = "#0B1322"
    reader_pending_text: str = "#8A99B3"
    reader_current_text: str = "#F5F1E8"
    reader_done_text: str = "#C9D2E3"
    reader_current_background: str = "#1A2438"
    reader_selected_background: str = "#1B2A44"
    reader_accent: str = "#FFB454"
    reader_done_accent: str = "#5AD8B5"

    # LRC file preview.
    preview_background: str = "#0A111F"
    preview_text: str = "#DCE5F5"

    def __post_init__(self) -> None:
        # Direct construction is normalized/clamped too, so every consumer can
        # trust that sizes are within limits and colours are uppercase #RRGGBB.
        for field in fields(self):
            name = field.name
            value = getattr(self, name)
            if name in FONT_LIMITS:
                low, high = FONT_LIMITS[name]
                try:
                    clean: object = max(low, min(high, int(value)))
                except (TypeError, ValueError):
                    clean = int(field.default)
            elif name in COLOR_FIELDS:
                clean = normalize_hex_color(value) or str(field.default)
            else:
                continue
            if clean != value:
                object.__setattr__(self, name, clean)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True)

    @classmethod
    def from_dict(cls, data: object) -> AppearanceSettings:
        defaults = cls()
        if not isinstance(data, Mapping):
            return defaults

        values: dict[str, object] = {}
        for field in fields(cls):
            name = field.name
            default = getattr(defaults, name)
            if name not in data:
                values[name] = default
                continue
            raw = data[name]
            if name in FONT_LIMITS:
                low, high = FONT_LIMITS[name]
                try:
                    number = int(raw)  # type: ignore[arg-type]
                except (TypeError, ValueError):
                    number = int(default)
                values[name] = max(low, min(high, number))
            elif name in COLOR_FIELDS:
                values[name] = normalize_hex_color(raw) or default
            else:
                values[name] = default
        return cls(**values)  # type: ignore[arg-type]

    @classmethod
    def from_json(cls, raw: object) -> AppearanceSettings:
        if not isinstance(raw, str) or not raw.strip():
            return cls()
        try:
            data = json.loads(raw)
        except (TypeError, ValueError, json.JSONDecodeError):
            return cls()
        return cls.from_dict(data)


_DEFAULT_APPEARANCE = AppearanceSettings()

# Named presets shown at the top of the appearance dialog.
_LARGE_TEXT = replace(
    _DEFAULT_APPEARANCE,
    ui_font_size=20,
    editor_font_size=26,
    reader_font_size=32,
    preview_font_size=21,
)

_HIGH_CONTRAST = replace(
    _DEFAULT_APPEARANCE,
    background="#000000",
    surface="#101010",
    field="#000000",
    border="#6B7280",
    text="#FFFFFF",
    muted="#D1D5DB",
    accent="#FFD43B",
    editor_background="#000000",
    editor_text="#FFFFFF",
    reader_background="#000000",
    reader_pending_text="#E5E7EB",
    reader_current_text="#FFFFFF",
    reader_done_text="#B7F7D8",
    reader_current_background="#2B2500",
    reader_selected_background="#173A63",
    reader_accent="#FFD43B",
    reader_done_accent="#5EEAD4",
    preview_background="#000000",
    preview_text="#FFFFFF",
)

_LIGHT_THEME = replace(
    _DEFAULT_APPEARANCE,
    background="#EEF2F8",
    surface="#FFFFFF",
    field="#F7F9FC",
    border="#C3CEDD",
    text="#172033",
    muted="#5B6B84",
    accent="#B45309",
    editor_background="#FFFFFF",
    editor_text="#172033",
    reader_background="#F3F6FB",
    reader_pending_text="#5B6B84",
    reader_current_text="#111827",
    reader_done_text="#334155",
    reader_current_background="#FFF3D6",
    reader_selected_background="#E0EAFF",
    reader_accent="#B45309",
    reader_done_accent="#0F766E",
    preview_background="#F7F9FC",
    preview_text="#1F2937",
)

APPEARANCE_PRESETS: tuple[tuple[str, AppearanceSettings], ...] = (
    ("default", _DEFAULT_APPEARANCE),
    ("large", _LARGE_TEXT),
    ("high_contrast", _HIGH_CONTRAST),
    ("light", _LIGHT_THEME),
)

PRESET_LABELS: dict[str, str] = {
    "default": "Padrão escuro",
    "large": "Letras grandes (4K)",
    "high_contrast": "Alto contraste",
    "light": "Tema claro",
}

DEFAULT_APPEARANCE = _DEFAULT_APPEARANCE
