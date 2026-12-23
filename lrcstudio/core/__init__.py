"""Pure-Python LRC core: no Qt imports live here."""

from .files import save_lrc
from .library import (
    DEFAULT_AUDIO_EXTENSIONS,
    Library,
    LibraryEntry,
    LrcDocument,
    LrcInfo,
    ParsedLrc,
    format_tags,
    guess_audio_name,
    inspect_lrc,
    normalize_tags,
    parse_lrc,
    parse_lrc_document,
    parse_tags,
    read_lrc_text,
)
from .lrc import build_synced, build_unsynced, format_clock, format_length, format_timestamp
from .lyrics import (
    ensure_lrc_extension,
    filename_for_title,
    safe_filename_base,
    split_lyrics,
    title_for_tag,
)
from .sync import InvalidTimeOrderError, SyncError, SyncSession

__all__ = [
    "DEFAULT_AUDIO_EXTENSIONS",
    "InvalidTimeOrderError",
    "Library",
    "LibraryEntry",
    "LrcDocument",
    "LrcInfo",
    "ParsedLrc",
    "SyncError",
    "SyncSession",
    "build_synced",
    "build_unsynced",
    "ensure_lrc_extension",
    "filename_for_title",
    "format_clock",
    "format_length",
    "format_tags",
    "format_timestamp",
    "guess_audio_name",
    "inspect_lrc",
    "normalize_tags",
    "parse_lrc",
    "parse_lrc_document",
    "parse_tags",
    "read_lrc_text",
    "safe_filename_base",
    "save_lrc",
    "split_lyrics",
    "title_for_tag",
]
