"""Text helpers: lyric lines, safe file names and LRC metadata values."""

from __future__ import annotations

import re

# Characters Windows does not allow in a file name (plus ASCII control chars).
_INVALID_FILENAME = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f]')
_WINDOWS_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
MAX_FILENAME_BASE = 100


def split_lyrics(text: str) -> list[str]:
    """Return the non-empty lyric lines, trimmed, in their original order.

    Accepts LF, CRLF and lone CR line endings. A leading UTF-8 BOM is ignored.
    Whitespace-only lines are dropped because they cannot carry a timestamp.
    """
    cleaned = text.replace("\ufeff", "")
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    lines: list[str] = []
    for raw in cleaned.split("\n"):
        line = raw.strip()
        if line:
            lines.append(line)
    return lines


def title_for_tag(title: str) -> str:
    """Make a title safe to place inside an LRC ``[ti:...]`` tag."""
    value = title.replace("\ufeff", "")
    value = re.sub(r"\s+", " ", value).strip()
    # A closing bracket would end the tag early in most LRC parsers.
    return value.replace("]", ")")


def safe_filename_base(title: str, fallback: str = "sem-titulo") -> str:
    """Turn a song title into a file-name stem that is valid on Windows.

    Accents and other Unicode letters are preserved. Invalid characters become
    spaces, repeated spaces collapse, and trailing dots/spaces are removed
    (Windows silently strips those). Reserved device names get a prefix.
    """
    value = title.replace("\ufeff", "")
    value = _INVALID_FILENAME.sub(" ", value)
    value = re.sub(r"\s+", " ", value).strip().strip(". ")

    if len(value) > MAX_FILENAME_BASE:
        value = value[:MAX_FILENAME_BASE].rstrip(". ")

    if not value:
        value = fallback

    stem = value.split(".", 1)[0].strip().upper()
    if stem in _WINDOWS_RESERVED:
        value = "_" + value

    return value


def filename_for_title(title: str) -> str:
    """Suggested .lrc file name for a title."""
    return safe_filename_base(title) + ".lrc"


def ensure_lrc_extension(path: str) -> str:
    """Append ``.lrc`` unless the path already ends with it (case-insensitive)."""
    if path.lower().endswith(".lrc"):
        return path
    return path + ".lrc"
