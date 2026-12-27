from __future__ import annotations

import json

from lrcstudio.core import (
    APPEARANCE_PRESETS,
    COLOR_FIELDS,
    DEFAULT_APPEARANCE,
    FONT_LIMITS,
    PRESET_LABELS,
    AppearanceSettings,
    contrast_ink,
    is_light_color,
    mix_color,
    normalize_hex_color,
    relative_luminance,
)


def test_appearance_defaults_cover_every_exposed_color():
    data = DEFAULT_APPEARANCE.to_dict()
    for field in COLOR_FIELDS:
        assert normalize_hex_color(data[field]) == data[field]
    for field in FONT_LIMITS:
        low, high = FONT_LIMITS[field]
        assert low <= int(data[field]) <= high


def test_appearance_normalizes_and_clamps_direct_construction():
    settings = AppearanceSettings(
        ui_font_size=999,
        editor_font_size=1,
        reader_font_size="not a number",  # type: ignore[arg-type]
        preview_font_size=22.9,  # type: ignore[arg-type]
        background="#abc",
        surface="not-a-colour",
        accent="#ffb454",
        reader_current_text="#0f0",
    )
    assert settings.ui_font_size == FONT_LIMITS["ui_font_size"][1]
    assert settings.editor_font_size == FONT_LIMITS["editor_font_size"][0]
    assert settings.reader_font_size == DEFAULT_APPEARANCE.reader_font_size
    assert settings.preview_font_size == 22
    assert settings.background == "#AABBCC"
    assert settings.surface == DEFAULT_APPEARANCE.surface
    assert settings.accent == "#FFB454"
    assert settings.reader_current_text == "#00FF00"


def test_appearance_json_round_trip_and_invalid_payloads():
    custom = AppearanceSettings(
        ui_font_size=19,
        editor_font_size=25,
        reader_font_size=31,
        preview_font_size=20,
        background="#000000",
        surface="#101010",
        field="#050505",
        border="#444444",
        text="#FFFFFF",
        muted="#BBBBBB",
        accent="#FFD43B",
        editor_background="#010203",
        editor_text="#FEDCBA",
        reader_background="#111111",
        reader_pending_text="#CCCCCC",
        reader_current_text="#FFFF00",
        reader_done_text="#AAFFAA",
        reader_current_background="#222222",
        reader_selected_background="#123456",
        reader_accent="#FF8800",
        reader_done_accent="#00FFCC",
        preview_background="#040506",
        preview_text="#ABCDEF",
    )
    raw = custom.to_json()
    assert AppearanceSettings.from_json(raw) == custom
    assert json.loads(raw)["reader_font_size"] == 31

    # Missing fields are filled with defaults; wrong types fall back safely.
    partial = AppearanceSettings.from_dict(
        {
            "ui_font_size": "23",
            "reader_font_size": 9999,
            "background": "nope",
            "accent": "77dd88",
            "extra": "ignored",
        }
    )
    assert partial.ui_font_size == 23
    assert partial.reader_font_size == FONT_LIMITS["reader_font_size"][1]
    assert partial.background == DEFAULT_APPEARANCE.background
    assert partial.accent == "#77DD88"
    assert partial.preview_text == DEFAULT_APPEARANCE.preview_text

    assert AppearanceSettings.from_json("") == DEFAULT_APPEARANCE
    assert AppearanceSettings.from_json("{quebrado") == DEFAULT_APPEARANCE
    assert AppearanceSettings.from_json("[1, 2, 3]") == DEFAULT_APPEARANCE
    assert AppearanceSettings.from_json(None) == DEFAULT_APPEARANCE
    assert AppearanceSettings.from_dict(None) == DEFAULT_APPEARANCE


def test_appearance_presets_are_valid_distinct_and_labelled():
    presets = dict(APPEARANCE_PRESETS)
    assert list(presets) == ["default", "large", "high_contrast", "light"]
    assert set(PRESET_LABELS) == set(presets)
    assert len({settings for _, settings in APPEARANCE_PRESETS}) == 4
    for settings in presets.values():
        for field in COLOR_FIELDS:
            assert normalize_hex_color(getattr(settings, field)) is not None
        for field in FONT_LIMITS:
            low, high = FONT_LIMITS[field]
            assert low <= getattr(settings, field) <= high

    large = presets["large"]
    assert large.reader_font_size > DEFAULT_APPEARANCE.reader_font_size
    assert large.editor_font_size > DEFAULT_APPEARANCE.editor_font_size
    assert large.ui_font_size > DEFAULT_APPEARANCE.ui_font_size
    assert is_light_color(presets["light"].background) is True
    assert is_light_color(presets["high_contrast"].background) is False


def test_color_helpers():
    assert normalize_hex_color(None) is None
    assert normalize_hex_color("12345") is None
    assert normalize_hex_color("#12") is None
    assert normalize_hex_color(" #a1b2c3 ") == "#A1B2C3"
    assert normalize_hex_color("#0f8") == "#00FF88"
    assert mix_color("#000000", "#FFFFFF", 0.0) == "#000000"
    assert mix_color("#000000", "#FFFFFF", 1.0) == "#FFFFFF"
    assert mix_color("#000000", "#FFFFFF", 0.5) == "#808080"
    assert relative_luminance("#000000") == 0.0
    assert relative_luminance("#FFFFFF") == 1.0
    assert is_light_color("#FFFFFF") is True
    assert is_light_color("#000000") is False
    assert contrast_ink("#FFB454") == "#161008"
    assert contrast_ink("#101010") == "#FFFFFF"
