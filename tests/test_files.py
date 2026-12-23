import os
from pathlib import Path

import pytest

from lrcstudio.core import files as files_module
from lrcstudio.core.files import save_lrc


def test_writes_utf8_without_bom_and_with_lf(tmp_path):
    target = tmp_path / "Evidências.lrc"
    content = "[ti:Evidências]\n[00:01.00]Coração\n"
    result = save_lrc(target, content)
    assert result == target
    raw = target.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" not in raw
    assert raw.decode("utf-8") == content


def test_overwrites_existing_file(tmp_path):
    target = tmp_path / "song.lrc"
    target.write_text("antigo", encoding="utf-8")
    save_lrc(target, "novo\n")
    assert target.read_text(encoding="utf-8") == "novo\n"


def test_accepts_string_path_and_unicode_folder(tmp_path):
    folder = tmp_path / "Músicas & Letras"
    folder.mkdir()
    target = str(folder / "Coração.lrc")
    save_lrc(target, "[ti:Coração]\n")
    assert Path(target).read_text(encoding="utf-8") == "[ti:Coração]\n"


def test_leaves_no_temporary_files_behind(tmp_path):
    target = tmp_path / "song.lrc"
    save_lrc(target, "conteúdo\n")
    assert list(tmp_path.iterdir()) == [target]


def test_parent_must_exist(tmp_path):
    missing = tmp_path / "nao_existe" / "song.lrc"
    with pytest.raises(FileNotFoundError):
        save_lrc(missing, "x")
    assert not missing.parent.exists()


def test_parent_must_be_directory(tmp_path):
    not_a_dir = tmp_path / "arquivo"
    not_a_dir.write_text("x", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        save_lrc(not_a_dir / "song.lrc", "x")


def test_destination_cannot_be_directory(tmp_path):
    folder = tmp_path / "pasta.lrc"
    folder.mkdir()
    with pytest.raises(IsADirectoryError):
        save_lrc(folder, "x")


def test_failed_replace_keeps_original_and_cleans_temp(tmp_path, monkeypatch):
    target = tmp_path / "song.lrc"
    target.write_text("original\n", encoding="utf-8")

    def boom(src, dst):
        raise OSError("disco cheio")

    monkeypatch.setattr(files_module.os, "replace", boom)
    with pytest.raises(OSError, match="disco cheio"):
        save_lrc(target, "novo\n")
    assert target.read_text(encoding="utf-8") == "original\n"
    assert not list(tmp_path.glob(".lrcstudio-*.tmp"))
    assert list(tmp_path.iterdir()) == [target]


def test_failed_write_cleans_temp(tmp_path, monkeypatch):
    target = tmp_path / "song.lrc"

    class BrokenFile:
        def __init__(self, handle):
            self._handle = handle

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self._handle.close()

        def write(self, data):
            raise OSError("sem espaço")

    real_fdopen = os.fdopen
    monkeypatch.setattr(files_module.os, "fdopen", lambda fd, mode: BrokenFile(real_fdopen(fd, mode)))
    with pytest.raises(OSError, match="sem espaço"):
        save_lrc(target, "x")
    assert not target.exists()
    assert not list(tmp_path.glob(".lrcstudio-*.tmp"))
