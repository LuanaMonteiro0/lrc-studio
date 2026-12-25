"""Local .lrc library: parsing, metadata and JSON persistence.

This module has no Qt imports so it can be tested directly. The UI layer is
responsible for showing the entries and deciding where to persist ``to_json()``.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

# Common audio extensions used to guess the base audio of an external .lrc.
DEFAULT_AUDIO_EXTENSIONS: tuple[str, ...] = (
    ".mp3",
    ".flac",
    ".wav",
    ".ogg",
    ".m4a",
    ".mp4",
    ".aac",
    ".opus",
    ".wma",
)

MAX_TAGS = 12
MAX_TAG_LENGTH = 30

# ``[mm:ss.xx]``, ``[mm:ss.xxx]`` and ``[mm:ss:xx]`` are all accepted.
_TIMESTAMP_RE = re.compile(r"^\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
# Metadata tags such as ``[ti:Title]``, ``[ar:Artist]`` or ``[length:03:12]``.
_META_RE = re.compile(r"^\[([A-Za-z][A-Za-z0-9#_-]*):(.*)\]$")


@dataclass
class ParsedLrc:
    """Result of parsing the text of a .lrc file."""

    title: str
    synced: bool
    verses: int
    length: str
    lyric_lines: list[str]
    content: str


@dataclass(frozen=True)
class LrcInfo:
    """Read-only view of a .lrc file used by the library screen."""

    path: str
    title: str
    synced: bool
    verses: int
    length: str
    content: str

    @property
    def filename(self) -> str:
        return Path(self.path).name


@dataclass(frozen=True)
class LrcDocument:
    """Editable view of an existing .lrc file.

    ``line_times`` is aligned with ``lines`` and holds ``None`` for lines that
    have no timestamp yet. Multiple timestamps on the same source line become
    repeated lyric lines, one per timestamp, so every mark survives a roundtrip.
    Extra metadata tags (artist, album, offset, ...) are preserved separately.
    """

    title: str
    lines: tuple[str, ...]
    line_times: tuple[int | None, ...]
    synced: bool
    length_ms: int | None
    metadata: tuple[tuple[str, str], ...]


def _fraction_to_ms(fraction: str | None) -> int:
    if not fraction:
        return 0
    return int(fraction.ljust(3, "0")[:3])


def _timestamp_ms(match: re.Match[str]) -> int:
    minutes = int(match.group(1))
    seconds = int(match.group(2))
    return (minutes * 60 + seconds) * 1000 + _fraction_to_ms(match.group(3))


def _length_to_ms(value: str) -> int | None:
    match = re.fullmatch(r"(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?", value.strip())
    if match is None:
        return None
    minutes = int(match.group(1))
    seconds = int(match.group(2))
    if seconds >= 60:
        return None
    return (minutes * 60 + seconds) * 1000 + _fraction_to_ms(match.group(3))


def parse_lrc_document(content: str) -> LrcDocument:
    """Parse an existing .lrc into editable lines, timestamps and metadata.

    Unlike :func:`parse_lrc`, this keeps each line's timestamp so the Studio can
    load an already synchronized file without losing its existing marks.
    """
    text = content.replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")
    title = ""
    length_ms: int | None = None
    synced = False
    lines: list[str] = []
    line_times: list[int | None] = []
    metadata: list[tuple[str, str]] = []

    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            continue

        if _TIMESTAMP_RE.match(line) is not None:
            synced = True
            stamps: list[int] = []
            rest = line
            while True:
                match = _TIMESTAMP_RE.match(rest)
                if match is None:
                    break
                stamps.append(_timestamp_ms(match))
                rest = rest[match.end():]
            lyric = rest.strip()
            if lyric:
                for stamp in stamps:
                    lines.append(lyric)
                    line_times.append(stamp)
            continue

        meta = _META_RE.match(line)
        if meta is not None:
            key = meta.group(1)
            value = meta.group(2).strip()
            lowered = key.lower()
            if lowered == "ti":
                if not title:
                    title = value
            elif lowered == "length":
                if length_ms is None:
                    length_ms = _length_to_ms(value)
            else:
                metadata.append((key, value))
            continue

        lines.append(line)
        line_times.append(None)

    return LrcDocument(
        title=title,
        lines=tuple(lines),
        line_times=tuple(line_times),
        synced=synced,
        length_ms=length_ms,
        metadata=tuple(metadata),
    )


def read_lrc_text(path: str | os.PathLike[str]) -> str:
    """Read a .lrc file as text, accepting UTF-8 (with or without BOM) and CP1252.

    Raises OSError when the file cannot be read.
    """
    data = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def parse_lrc(content: str) -> ParsedLrc:
    """Extract metadata and lyric lines from the contents of a .lrc file."""
    text = content.replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")
    title = ""
    length = ""
    synced = False
    lyric_lines: list[str] = []

    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            continue

        if _TIMESTAMP_RE.match(line) is not None:
            synced = True
            rest = line
            while True:
                match = _TIMESTAMP_RE.match(rest)
                if match is None:
                    break
                rest = rest[match.end():]
            rest = rest.strip()
            if rest:
                lyric_lines.append(rest)
            continue

        meta = _META_RE.match(line)
        if meta is not None:
            key = meta.group(1).lower()
            value = meta.group(2).strip()
            if key == "ti" and not title:
                title = value
            elif key == "length" and not length:
                length = value
            continue

        lyric_lines.append(line)

    return ParsedLrc(
        title=title,
        synced=synced,
        verses=len(lyric_lines),
        length=length,
        lyric_lines=lyric_lines,
        content=text,
    )


def inspect_lrc(path: str | os.PathLike[str]) -> LrcInfo:
    """Read and parse a .lrc file. Raises OSError if it cannot be read."""
    source = Path(path)
    content = read_lrc_text(source)
    parsed = parse_lrc(content)
    return LrcInfo(
        path=str(source),
        title=parsed.title or source.stem,
        synced=parsed.synced,
        verses=parsed.verses,
        length=parsed.length,
        content=content,
    )


def guess_audio_name(
    lrc_path: str | os.PathLike[str],
    extensions: Iterable[str] = DEFAULT_AUDIO_EXTENSIONS,
) -> str:
    """Find an audio file next to the .lrc with the same base name.

    Returns just the file name (not the full path), or ``""`` when none is found.
    """
    source = Path(lrc_path)
    folder = source.parent
    wanted = source.stem.casefold()
    normalized_ext = {
        (ext if ext.startswith(".") else "." + ext).lower() for ext in extensions
    }
    try:
        candidates = list(folder.iterdir())
    except OSError:
        return ""
    matches = [
        item
        for item in candidates
        if item.is_file()
        and item.suffix.lower() in normalized_ext
        and item.stem.casefold() == wanted
    ]
    if not matches:
        return ""
    # Prefer an exact-case match, then a stable alphabetical order.
    matches.sort(key=lambda item: (item.stem != source.stem, item.name.casefold()))
    return matches[0].name


def normalize_tags(tags: Iterable[str]) -> list[str]:
    """Clean, deduplicate (case-insensitively) and cap a list of tags."""
    result: list[str] = []
    seen: set[str] = set()
    for raw in tags:
        value = re.sub(r"\s+", " ", str(raw).replace("\ufeff", "").strip())
        value = value.lstrip("#").strip()
        if not value:
            continue
        if len(value) > MAX_TAG_LENGTH:
            value = value[:MAX_TAG_LENGTH].rstrip()
        if not value:
            continue
        key = value.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(value)
        if len(result) >= MAX_TAGS:
            break
    return result


def parse_tags(text: str) -> list[str]:
    """Turn the comma-separated text typed by the user into clean tags."""
    return normalize_tags(str(text).replace("\n", ",").split(","))


def format_tags(tags: Iterable[str]) -> str:
    """Format tags for the editable tag field."""
    return ", ".join(normalize_tags(tags))


def _clean_audio_name(name: str | None) -> str:
    if not name:
        return ""
    raw = str(name).strip()
    if not raw:
        return ""
    return Path(raw.replace("\\", "/")).name.strip()


def _clean_audio_path(path: str | None) -> str:
    if not path:
        return ""
    raw = str(path).strip()
    if not raw:
        return ""
    return os.path.normpath(os.path.abspath(raw))


@dataclass
class LibraryEntry:
    """A .lrc path remembered by the library, plus user metadata."""

    path: str
    audio_name: str = ""
    audio_path: str = ""
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "path": self.path,
            "audio_name": self.audio_name,
            "audio_path": self.audio_path,
            "tags": list(self.tags),
        }

    @classmethod
    def from_dict(cls, data: object) -> LibraryEntry | None:
        if not isinstance(data, dict):
            return None
        raw_path = data.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            return None
        audio = data.get("audio_name", "")
        audio_path = data.get("audio_path", "")
        raw_tags = data.get("tags", [])
        tags = (
            normalize_tags(str(tag) for tag in raw_tags)
            if isinstance(raw_tags, list)
            else []
        )
        return cls(
            path=os.path.abspath(raw_path),
            audio_name=_clean_audio_name(audio if isinstance(audio, str) else ""),
            audio_path=_clean_audio_path(audio_path if isinstance(audio_path, str) else ""),
            tags=tags,
        )


class Library:
    """Ordered collection of .lrc entries, persisted as a small JSON document."""

    def __init__(self, entries: Iterable[LibraryEntry] | None = None) -> None:
        self._entries: dict[str, LibraryEntry] = {}
        for entry in entries or ():
            self._put(entry)

    @staticmethod
    def _key(path: str) -> str:
        return os.path.normcase(os.path.normpath(os.path.abspath(str(path))))

    @staticmethod
    def _clean_path(path: str) -> str:
        return os.path.normpath(os.path.abspath(str(path)))

    def _put(self, entry: LibraryEntry) -> None:
        entry.path = self._clean_path(entry.path)
        self._entries[self._key(entry.path)] = entry

    def __len__(self) -> int:
        return len(self._entries)

    def __contains__(self, path: object) -> bool:
        if not isinstance(path, (str, os.PathLike)):
            return False
        return self._key(str(path)) in self._entries

    def entries(self) -> list[LibraryEntry]:
        return list(self._entries.values())

    def get(self, path: str | os.PathLike[str]) -> LibraryEntry | None:
        return self._entries.get(self._key(str(path)))

    def add(
        self,
        path: str | os.PathLike[str],
        *,
        audio_name: str | None = None,
        audio_path: str | None = None,
        tags: Iterable[str] | None = None,
    ) -> bool:
        """Add ``path`` or update an existing entry. Returns True when it is new.

        ``audio_name=None`` and ``audio_path=None`` preserve the stored values;
        passing a string (including ``""``) replaces them. ``tags=None``
        preserves the stored tags.
        """
        cleaned = self._clean_path(str(path))
        key = self._key(cleaned)
        existing = self._entries.get(key)
        if existing is not None:
            existing.path = cleaned
            if audio_name is not None:
                existing.audio_name = _clean_audio_name(audio_name)
            if audio_path is not None:
                existing.audio_path = _clean_audio_path(audio_path)
            if tags is not None:
                existing.tags = normalize_tags(tags)
            return False

        entry = LibraryEntry(
            path=cleaned,
            audio_name=_clean_audio_name(audio_name) if audio_name is not None else "",
            audio_path=_clean_audio_path(audio_path) if audio_path is not None else "",
            tags=normalize_tags(tags or ()),
        )
        self._entries[key] = entry
        return True

    def remove(self, path: str | os.PathLike[str]) -> bool:
        return self._entries.pop(self._key(str(path)), None) is not None

    def set_tags(self, path: str | os.PathLike[str], tags: Iterable[str]) -> bool:
        entry = self.get(path)
        if entry is None:
            return False
        entry.tags = normalize_tags(tags)
        return True

    def set_audio_name(self, path: str | os.PathLike[str], audio_name: str) -> bool:
        entry = self.get(path)
        if entry is None:
            return False
        entry.audio_name = _clean_audio_name(audio_name)
        return True

    def set_audio_path(self, path: str | os.PathLike[str], audio_path: str) -> bool:
        entry = self.get(path)
        if entry is None:
            return False
        entry.audio_path = _clean_audio_path(audio_path)
        return True

    def prune_missing(self) -> list[str]:
        """Remove entries whose file no longer exists. Returns the removed paths."""
        removed: list[str] = []
        for key, entry in list(self._entries.items()):
            if not os.path.isfile(entry.path):
                removed.append(entry.path)
                del self._entries[key]
        return removed

    def all_tags(self) -> list[str]:
        """Unique tags across all entries, sorted for the filter combo box."""
        seen: dict[str, str] = {}
        for entry in self._entries.values():
            for tag in entry.tags:
                seen.setdefault(tag.casefold(), tag)
        return sorted(seen.values(), key=str.casefold)

    def to_json(self) -> str:
        payload = {
            "version": 1,
            "entries": [entry.to_dict() for entry in self._entries.values()],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, raw: str | None) -> Library:
        """Load a library from JSON. Invalid or empty input yields an empty library."""
        if not raw or not str(raw).strip():
            return cls()
        try:
            data = json.loads(str(raw))
        except (TypeError, ValueError):
            return cls()
        if isinstance(data, dict):
            raw_entries = data.get("entries", [])
        elif isinstance(data, list):
            raw_entries = data
        else:
            return cls()
        if not isinstance(raw_entries, list):
            return cls()
        entries: list[LibraryEntry] = []
        for item in raw_entries:
            entry = LibraryEntry.from_dict(item)
            if entry is not None:
                entries.append(entry)
        return cls(entries)
