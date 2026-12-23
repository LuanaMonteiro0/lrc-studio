"""LRC formatting and validation — no GUI imports, easy to test."""

from __future__ import annotations

import re
from collections.abc import Sequence

from .lyrics import split_lyrics, title_for_tag

_META_KEY_RE = re.compile(r"^[A-Za-z][A-Za-z0-9#_-]*$")


def format_clock(ms: int, centiseconds: bool = True) -> str:
    """Format milliseconds as ``mm:ss.cc`` (or ``mm:ss`` without centiseconds)."""
    ms = int(ms)
    if ms < 0:
        raise ValueError("O tempo não pode ser negativo.")
    if centiseconds:
        total_cs = ms // 10
        minutes, rest = divmod(total_cs, 6000)
        seconds, cs = divmod(rest, 100)
        return f"{minutes:02d}:{seconds:02d}.{cs:02d}"
    total_s = ms // 1000
    minutes, seconds = divmod(total_s, 60)
    return f"{minutes:02d}:{seconds:02d}"


def format_timestamp(ms: int) -> str:
    """Return an LRC timestamp such as ``[01:02.34]``.

    Milliseconds are truncated (not rounded) to centiseconds, so a mark made at
    59.999 s becomes ``[00:59.99]`` and never produces an invalid ``.100``.
    """
    return f"[{format_clock(ms, centiseconds=True)}]"


def format_length(ms: int) -> str:
    """Return the value used by the ``[length:mm:ss]`` tag."""
    return format_clock(ms, centiseconds=False)


def _validated_title(title: str) -> str:
    tag_title = title_for_tag(title)
    if not tag_title:
        raise ValueError("O título da música é obrigatório.")
    return tag_title


def _metadata_lines(metadata: Sequence[tuple[str, str]] | None) -> list[str]:
    """Format preserved metadata tags, skipping reserved ti/length entries."""
    result: list[str] = []
    for key, value in metadata or ():
        clean_key = str(key).strip()
        if not _META_KEY_RE.fullmatch(clean_key):
            continue
        if clean_key.lower() in ("ti", "length"):
            continue
        clean_value = " ".join(str(value).replace("\r", " ").replace("\n", " ").split())
        result.append(f"[{clean_key}:{clean_value}]")
    return result


def build_unsynced(
    title: str,
    lyrics: str,
    *,
    metadata: Sequence[tuple[str, str]] | None = None,
) -> str:
    """Build an unsynchronized LRC: title tag followed by plain lyric lines."""
    tag_title = _validated_title(title)
    lines = split_lyrics(lyrics)
    if not lines:
        raise ValueError("A letra da música é obrigatória.")
    header = [f"[ti:{tag_title}]", *_metadata_lines(metadata)]
    return "\n".join([*header, *lines]) + "\n"


def build_synced(
    title: str,
    lines: Sequence[str],
    timestamps_ms: Sequence[int],
    duration_ms: int | None = None,
    *,
    metadata: Sequence[tuple[str, str]] | None = None,
) -> str:
    """Build a synchronized LRC with one timestamp per lyric line.

    Raises ValueError when the title or lines are missing, when the number of
    timestamps differs from the number of lines, or when timestamps go backwards.
    The optional audio duration is written as ``[length:mm:ss]``.
    """
    tag_title = _validated_title(title)

    clean_lines: list[str] = []
    for line in lines:
        text = str(line).strip()
        if not text:
            raise ValueError("A letra contém uma linha vazia.")
        clean_lines.append(text)
    if not clean_lines:
        raise ValueError("A letra da música é obrigatória.")

    if len(timestamps_ms) != len(clean_lines):
        raise ValueError("Cada verso precisa ter exatamente um tempo marcado.")

    header = [f"[ti:{tag_title}]", *_metadata_lines(metadata)]
    if duration_ms is not None:
        duration_ms = int(duration_ms)
        if duration_ms < 0:
            raise ValueError("A duração do áudio não pode ser negativa.")
        if duration_ms > 0:
            header.append(f"[length:{format_length(duration_ms)}]")

    body: list[str] = []
    previous = -1
    for line, raw_ms in zip(clean_lines, timestamps_ms):
        if raw_ms is None:
            raise ValueError("Todos os versos precisam estar marcados.")
        ms = int(raw_ms)
        if ms < 0:
            raise ValueError("Os tempos marcados não podem ser negativos.")
        if ms < previous:
            raise ValueError("Os tempos marcados precisam estar em ordem crescente.")
        previous = ms
        body.append(f"{format_timestamp(ms)}{line}")

    return "\n".join(header + body) + "\n"
