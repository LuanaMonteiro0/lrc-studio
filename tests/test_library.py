from __future__ import annotations

from pathlib import Path

import pytest

from lrcstudio.core import (
    Library,
    LibraryEntry,
    format_tags,
    guess_audio_name,
    inspect_lrc,
    normalize_tags,
    parse_lrc,
    parse_lrc_document,
    parse_tags,
    read_lrc_text,
)


# ---------------------------------------------------------------------------
# Parsing .lrc files
# ---------------------------------------------------------------------------
def test_parse_unsynced_file():
    parsed = parse_lrc("[ti:Evidências]\nQuando eu digo\nÉ porque eu te amo\n")
    assert parsed.title == "Evidências"
    assert parsed.synced is False
    assert parsed.verses == 2
    assert parsed.lyric_lines == ["Quando eu digo", "É porque eu te amo"]
    assert parsed.length == ""


def test_parse_synced_file_with_tags_and_multiple_timestamps():
    content = (
        "[ti:Minha Canção]\n"
        "[ar:Artista]\n"
        "[length:03:12]\n"
        "[00:01.50]Primeira linha\n"
        "[00:04.00][00:10.25]Refrão repetido\n"
        "[00:12.999]Última linha\n"
    )
    parsed = parse_lrc(content)
    assert parsed.title == "Minha Canção"
    assert parsed.synced is True
    assert parsed.length == "03:12"
    assert parsed.verses == 3
    assert parsed.lyric_lines == ["Primeira linha", "Refrão repetido", "Última linha"]


def test_parse_handles_bom_crlf_and_metadata_only():
    parsed = parse_lrc("\ufeff[ti:Título]\r\n[ar:Alguém]\r\n[00:01.00]Oi\r\n")
    assert parsed.title == "Título"
    assert parsed.synced is True
    assert parsed.verses == 1

    empty = parse_lrc("[ti:Só metadados]\n")
    assert empty.synced is False
    assert empty.verses == 0


def test_parse_lrc_document_keeps_existing_marks_metadata_and_repeated_lines():
    content = (
        "[ti:Minha Canção]\n"
        "[ar:Artista]\n"
        "[length:03:12]\n"
        "[00:01.50]Primeira linha\n"
        "[00:04.00][00:10.25]Refrão repetido\n"
        "[00:12.999]Última linha\n"
    )
    document = parse_lrc_document(content)
    assert document.title == "Minha Canção"
    assert document.synced is True
    assert document.lines == (
        "Primeira linha",
        "Refrão repetido",
        "Refrão repetido",
        "Última linha",
    )
    assert document.line_times == (1500, 4000, 10250, 12999)
    assert document.length_ms == 192_000
    assert document.metadata == (("ar", "Artista"),)


def test_parse_lrc_document_unsynced_and_crlf_bom():
    document = parse_lrc_document(
        "\ufeff[ti:Simples]\r\n[ar:Alguém]\r\nPrimeira linha\r\nSegunda linha\r\n"
    )
    assert document.title == "Simples"
    assert document.synced is False
    assert document.lines == ("Primeira linha", "Segunda linha")
    assert document.line_times == (None, None)
    assert document.length_ms is None
    assert document.metadata == (("ar", "Alguém"),)

    empty = parse_lrc_document("[ti:Só metadados]\n[length:01:02]\n")
    assert empty.lines == ()
    assert empty.line_times == ()
    assert empty.synced is False
    assert empty.length_ms == 62_000


def test_inspect_lrc_reads_file_and_falls_back_to_file_stem(tmp_path):
    path = tmp_path / "Sem Tag.lrc"
    path.write_text("[00:01.00]Oi\n", encoding="utf-8")
    info = inspect_lrc(path)
    assert info.title == "Sem Tag"
    assert info.synced is True
    assert info.verses == 1
    assert info.filename == "Sem Tag.lrc"
    assert info.path == str(path)

    missing = tmp_path / "sumiu.lrc"
    with pytest.raises(OSError):
        inspect_lrc(missing)


def test_read_lrc_text_accepts_utf8_bom_and_cp1252(tmp_path):
    utf8 = tmp_path / "utf8.lrc"
    utf8.write_bytes("\ufeff[ti:Coração]\n".encode("utf-8"))
    assert read_lrc_text(utf8) == "[ti:Coração]\n"

    legacy = tmp_path / "legacy.lrc"
    legacy.write_bytes("[ti:Coração]\n".encode("cp1252"))
    assert read_lrc_text(legacy) == "[ti:Coração]\n"


# ---------------------------------------------------------------------------
# Audio guessing
# ---------------------------------------------------------------------------
def test_guess_audio_name_finds_sibling_with_same_stem(tmp_path):
    lrc = tmp_path / "Evidências.lrc"
    lrc.write_text("[00:01.00]Oi\n", encoding="utf-8")
    assert guess_audio_name(lrc) == ""

    audio = tmp_path / "Evidências.mp3"
    audio.write_bytes(b"audio")
    (tmp_path / "Evidências.txt").write_text("não é áudio", encoding="utf-8")
    assert guess_audio_name(lrc, (".mp3", ".flac")) == "Evidências.mp3"

    # Case-insensitive stem match and extension filter work.
    other = tmp_path / "outra.lrc"
    other.write_text("[00:01.00]Oi\n", encoding="utf-8")
    flac = tmp_path / "OUTRA.FLAC"
    flac.write_bytes(b"audio")
    assert guess_audio_name(other, (".mp3",)) == ""
    assert guess_audio_name(other, (".mp3", ".flac")) == "OUTRA.FLAC"

    # Non-existent folder returns empty without raising.
    assert guess_audio_name(tmp_path / "nada" / "x.lrc") == ""


def test_guess_audio_prefers_exact_stem_case(tmp_path):
    lrc = tmp_path / "Song.lrc"
    lrc.write_text("x", encoding="utf-8")
    (tmp_path / "song.wav").write_bytes(b"a")
    (tmp_path / "Song.mp3").write_bytes(b"b")
    assert guess_audio_name(lrc, (".mp3", ".wav")) == "Song.mp3"


def test_guess_audio_name_finds_mp4_with_audio_track(tmp_path):
    lrc = tmp_path / "Clipe.lrc"
    lrc.write_text("[00:01.00]Oi\n", encoding="utf-8")
    (tmp_path / "Clipe.MP4").write_bytes(b"fake mp4")
    assert guess_audio_name(lrc) == "Clipe.MP4"


# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------
def test_tag_normalization_parsing_and_formatting():
    assert normalize_tags(["  #Forró ", "forró", "", "90s", "90S", "  rock   nacional "]) == [
        "Forró",
        "90s",
        "rock nacional",
    ]
    assert parse_tags("forró, 90s, , #favorita, forró") == ["forró", "90s", "favorita"]
    assert parse_tags("") == []
    assert format_tags(["a", "B", "a"]) == "a, B"
    assert len(normalize_tags([f"t{i}" for i in range(30)])) == 12
    long_tag = "x" * 60
    assert len(normalize_tags([long_tag])[0]) == 30


# ---------------------------------------------------------------------------
# Library model and JSON persistence
# ---------------------------------------------------------------------------
def test_library_add_update_remove_and_duplicates(tmp_path):
    library = Library()
    first = tmp_path / "a.lrc"
    first.write_text("x", encoding="utf-8")

    assert library.add(first, audio_name="Pasta/musica.mp3", tags=["forró"]) is True
    assert len(library) == 1
    assert first in library

    entry = library.get(str(first))
    assert entry is not None
    assert entry.audio_name == "musica.mp3"
    assert entry.path == str(first.resolve()) or entry.path == str(first)
    assert entry.tags == ["forró"]

    # Adding the same path (even with different casing separators) updates in place.
    assert library.add(str(first).upper(), audio_name=None, tags=None) is False
    assert len(library) == 1
    assert library.get(first).audio_name == "musica.mp3"
    assert library.get(first).tags == ["forró"]

    # Passing audio_name="" clears it; tags=None preserves tags.
    assert library.add(first, audio_name="", tags=None) is False
    assert library.get(first).audio_name == ""
    assert library.get(first).tags == ["forró"]

    assert library.set_tags(first, ["rock", "rock", " 80s "]) is True
    assert library.get(first).tags == ["rock", "80s"]
    assert library.all_tags() == ["80s", "rock"]
    assert library.set_tags(tmp_path / "nope.lrc", ["x"]) is False

    second = tmp_path / "b.lrc"
    library.add(second, tags=["forró", "Rock"])
    assert library.all_tags() == ["80s", "forró", "rock"] or library.all_tags() == ["80s", "forró", "Rock"]
    assert len(library) == 2

    assert library.remove(first) is True
    assert library.remove(first) is False
    assert len(library) == 1
    assert library.get(first) is None


def test_library_json_roundtrip_and_corrupt_input():
    library = Library()
    library.add("/tmp/Evidências.lrc", audio_name="Evidências.mp3", tags=["forró", "90s"])
    library.add("/tmp/outra.lrc", tags=[])

    raw = library.to_json()
    assert "Evidências" in raw
    restored = Library.from_json(raw)
    assert len(restored) == 2
    entries = restored.entries()
    assert entries[0].path.endswith("Evidências.lrc")
    assert entries[0].audio_name == "Evidências.mp3"
    assert entries[0].tags == ["forró", "90s"]
    assert entries[1].tags == []

    assert len(Library.from_json("")) == 0
    assert len(Library.from_json(None)) == 0
    assert len(Library.from_json("não é json")) == 0
    assert len(Library.from_json('{"entries": "errado"}')) == 0
    assert len(Library.from_json('{"entries": [1, {"path": ""}, {"path": "/tmp/ok.lrc"}]}')) == 1

    # A bare list is also accepted.
    legacy = Library.from_json('[{"path": "/tmp/legado.lrc", "tags": ["#x"]}]')
    assert len(legacy) == 1
    assert legacy.entries()[0].tags == ["x"]


def test_library_prune_missing_only_removes_absent_files(tmp_path):
    library = Library()
    existing = tmp_path / "existe.lrc"
    existing.write_text("x", encoding="utf-8")
    missing = tmp_path / "sumiu.lrc"
    library.add(existing, audio_name="a.mp3", tags=["t"])
    library.add(missing)

    removed = library.prune_missing()
    assert removed == [str(missing.resolve())] or removed == [str(missing)]
    assert len(library) == 1
    assert library.get(existing) is not None
    assert library.prune_missing() == []


def test_library_entry_from_dict_cleans_values():
    entry = LibraryEntry.from_dict(
        {
            "path": "relativo.lrc",
            "audio_name": "C:\\Musicas\\song.flac",
            "audio_path": "C:\\Musicas\\song.flac",
            "tags": ["#a", "A", "b"],
        }
    )
    assert entry is not None
    assert Path(entry.path).is_absolute()
    assert entry.audio_name == "song.flac"
    assert Path(entry.audio_path).is_absolute()
    assert entry.audio_path.endswith("song.flac")
    assert entry.tags == ["a", "b"]
    assert LibraryEntry.from_dict("texto") is None
    assert LibraryEntry.from_dict({"path": 123}) is None


def test_library_audio_path_roundtrip_and_updates(tmp_path):
    library = Library()
    lrc = tmp_path / "song.lrc"
    audio = tmp_path / "song.mp3"
    lrc.write_text("x", encoding="utf-8")
    audio.write_bytes(b"audio")

    library.add(lrc, audio_name="song.mp3", audio_path=audio, tags=["favorita"])
    entry = library.get(lrc)
    assert entry is not None
    assert entry.audio_name == "song.mp3"
    assert entry.audio_path == str(audio.resolve())

    # None preserves the path; a new string replaces it; tags survive.
    library.add(lrc, audio_name=None, audio_path=None)
    assert library.get(lrc).audio_path == str(audio.resolve())
    other = tmp_path / "other.flac"
    other.write_bytes(b"other")
    library.add(lrc, audio_name="other.flac", audio_path=other)
    assert library.get(lrc).audio_name == "other.flac"
    assert library.get(lrc).audio_path == str(other.resolve())
    assert library.get(lrc).tags == ["favorita"]

    restored = Library.from_json(library.to_json())
    assert restored.get(lrc).audio_path == str(other.resolve())
    assert restored.get(lrc).audio_name == "other.flac"

    assert library.set_audio_path(lrc, audio) is True
    assert library.get(lrc).audio_path == str(audio.resolve())
    assert library.set_audio_path(tmp_path / "nope.lrc", audio) is False

    library.add(lrc, audio_name="", audio_path="")
    assert library.get(lrc).audio_name == ""
    assert library.get(lrc).audio_path == ""
