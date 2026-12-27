from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QMimeData, QObject, QSettings, Qt, QUrl, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

import lrcstudio.ui.main_window as mw
from lrcstudio.core import AppearanceSettings, Library, build_synced, build_unsynced
from lrcstudio.ui.main_window import MODE_SYNCED, MODE_UNSYNCED, MainWindow

pytestmark = pytest.mark.usefixtures("app")


# ---------------------------------------------------------------------------
# Fakes and helpers
# ---------------------------------------------------------------------------
class FakePlayer(QObject):
    positionChanged = Signal(int)
    durationChanged = Signal(int)
    playingChanged = Signal(bool)
    ended = Signal()
    errorOccurred = Signal(str)

    def __init__(self, duration_ms: int = 12_000, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.loaded: list[str] = []
        self.rate = 1.0
        self.shutdown_called = False
        self._duration = duration_ms
        self._position = 0
        self._playing = False

    # -- AudioPlayer-like API ------------------------------------------------
    def load(self, path) -> None:
        self.loaded.append(str(path))
        self._position = 0
        self._playing = False
        self.durationChanged.emit(self._duration)
        self.positionChanged.emit(0)

    def unload(self) -> None:
        self._playing = False
        self._position = 0

    def shutdown(self) -> None:
        self._playing = False
        self.shutdown_called = True

    def play(self) -> None:
        if self._position >= self._duration > 0:
            self._position = 0
            self.positionChanged.emit(0)
        if not self._playing:
            self._playing = True
            self.playingChanged.emit(True)

    def pause(self) -> None:
        if self._playing:
            self._playing = False
            self.playingChanged.emit(False)

    def toggle(self) -> None:
        self.pause() if self._playing else self.play()

    def seek(self, ms: int) -> None:
        target = max(0, int(ms))
        if self._duration > 0:
            target = min(target, self._duration)
        self._position = target
        self.positionChanged.emit(target)

    def skip(self, delta_ms: int) -> None:
        self.seek(self._position + int(delta_ms))

    def set_rate(self, rate: float) -> None:
        self.rate = float(rate)

    def position(self) -> int:
        return self._position

    def duration(self) -> int:
        return self._duration

    def is_playing(self) -> bool:
        return self._playing

    # -- test triggers --------------------------------------------------------
    def emit_position(self, ms: int) -> None:
        self._position = max(0, min(int(ms), self._duration))
        self.positionChanged.emit(self._position)

    def emit_ended(self) -> None:
        self._playing = False
        self._position = self._duration
        self.playingChanged.emit(False)
        self.positionChanged.emit(self._duration)
        self.ended.emit()

    def emit_error(self, message: str = "Falha no codec") -> None:
        self._playing = False
        self.playingChanged.emit(False)
        self.errorOccurred.emit(message)


class FakeDialog:
    open_calls: list[tuple] = []
    save_calls: list[tuple] = []
    open_multi_calls: list[tuple] = []
    open_result: tuple[str, str] = ("", "")
    save_result: tuple[str, str] = ("", "")
    open_multi_result: tuple[list[str], str] = ([], "")

    @classmethod
    def reset(cls) -> None:
        cls.open_calls = []
        cls.save_calls = []
        cls.open_multi_calls = []
        cls.open_result = ("", "")
        cls.save_result = ("", "")
        cls.open_multi_result = ([], "")

    @classmethod
    def getOpenFileName(cls, *args, **kwargs):
        cls.open_calls.append(args)
        return cls.open_result

    @classmethod
    def getSaveFileName(cls, *args, **kwargs):
        cls.save_calls.append(args)
        return cls.save_result

    @classmethod
    def getOpenFileNames(cls, *args, **kwargs):
        cls.open_multi_calls.append(args)
        return cls.open_multi_result


@pytest.fixture
def dialog(monkeypatch):
    FakeDialog.reset()
    monkeypatch.setattr(mw, "QFileDialog", FakeDialog)
    return FakeDialog


@pytest.fixture
def window(app, tmp_path):
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    win = MainWindow(player=FakePlayer(), settings=settings)
    win.show()
    app.processEvents()
    yield win
    win.close()
    app.processEvents()


def pump(app: QApplication) -> None:
    for _ in range(4):
        app.processEvents()


def make_audio(tmp_path: Path, name: str = "musica.mp3", content: bytes = b"fake audio bytes") -> Path:
    path = tmp_path / name
    path.write_bytes(content)
    return path


def prepare_synced(
    window: MainWindow,
    tmp_path: Path,
    *,
    lines: tuple[str, ...] = ("Primeira linha", "Segunda linha", "Terceira linha"),
    audio_name: str = "musica.mp3",
) -> Path:
    window._title_edit.setText("Evidências")
    window._lyrics_edit.setPlainText("\n".join(lines))
    window._mode_switch._buttons["synced"].click()
    audio = make_audio(tmp_path, audio_name)
    window._load_audio(str(audio))
    return audio


def app_of(window: MainWindow) -> QApplication:
    return QApplication.instance()


# ---------------------------------------------------------------------------
# Initial state and unsynchronized mode
# ---------------------------------------------------------------------------
def test_initial_state(window):
    assert window.mode() == MODE_UNSYNCED
    assert window._title_edit.text() == ""
    assert window._lyrics_edit.toPlainText() == ""
    assert window._preview_edit.toPlainText() == ""
    assert window._preview_edit.isReadOnly()
    assert not window._copy_btn.isEnabled()
    assert window._save_button.isEnabled()
    assert not window._audio_card.isVisible()
    assert window._verse_list.showing_empty()
    assert window._player.loaded == []
    assert window._mark_btn.isEnabled() is False
    assert window._play_btn.isEnabled() is False
    assert window._seek.isEnabled() is False


def test_unsynced_preview_updates_live(window, app):
    window._title_edit.setText("Evidências")
    window._lyrics_edit.setPlainText("Primeira linha\r\n\r\n  Segunda linha  \r\n")
    pump(app)

    expected = "[ti:Evidências]\nPrimeira linha\nSegunda linha\n"
    assert window._preview_edit.toPlainText() == expected
    assert window._filename_label.text() == "Evidências.lrc"
    assert window._filename_label.toolTip() == "Evidências.lrc"
    assert window._lyrics_count.text() == "2 versos"
    assert window._preview_stats.text() == f"2 versos · {len(expected)} caracteres"
    assert window._copy_btn.isEnabled()

    # Without a title the preview still mirrors lyrics, and the fallback name is shown.
    window._title_edit.setText("")
    pump(app)
    assert window._preview_edit.toPlainText() == "Primeira linha\nSegunda linha\n"
    assert window._filename_label.text() == "sem-titulo.lrc" or window._filename_label.toolTip() == "sem-titulo.lrc"
    assert window._filename_label.toolTip() == "sem-titulo.lrc"

    # Forbidden file-name characters are replaced in the suggestion.
    window._title_edit.setText("A/B: C?")
    pump(app)
    assert window._filename_label.toolTip() == "A B C.lrc"
    assert window._preview_edit.toPlainText().startswith("[ti:A/B: C?]\n")

    # Singular/plural and empty state.
    window._lyrics_edit.setPlainText("Só uma linha")
    pump(app)
    assert window._lyrics_count.text() == "1 verso"

    window._lyrics_edit.clear()
    window._title_edit.clear()
    pump(app)
    assert window._preview_edit.toPlainText() == ""
    assert window._preview_stats.text() == "0 versos · 0 caracteres"
    assert not window._copy_btn.isEnabled()


def test_copy_preview_to_clipboard(window, app):
    window._title_edit.setText("Evidências")
    window._lyrics_edit.setPlainText("Primeira\nSegunda")
    pump(app)
    expected = window._preview_edit.toPlainText()

    window._copy_btn.click()
    pump(app)
    clipboard = QApplication.clipboard()
    assert clipboard.text() == expected
    assert window._copy_btn.text() == "Copiado!"


def test_save_unsynced_validation(window, app, dialog, tmp_path):
    # Empty form: both fields are flagged, no dialog opens.
    window._save()
    pump(app)
    assert dialog.save_calls == []
    assert window._toast.kind() == "error"
    assert "Preencha" in window._toast.message_text()
    assert window._title_error.isVisible()
    assert window._lyrics_error.isVisible()
    assert window._title_edit.property("invalid") is True
    assert window._lyrics_edit.property("invalid") is True

    # Typing clears each field error independently.
    window._title_edit.setText("Evidências")
    pump(app)
    assert not window._title_error.isVisible()
    assert window._title_edit.property("invalid") is False
    assert window._lyrics_error.isVisible()

    # Only title, no lyrics: still invalid, dialog stays closed.
    window._save()
    pump(app)
    assert dialog.save_calls == []
    assert window._lyrics_error.isVisible()

    window._lyrics_edit.setPlainText("Quando eu digo que deixei de te amar\n\nÉ porque eu te amo demais")
    pump(app)
    assert not window._lyrics_error.isVisible()

    # Cancelling the native dialog writes nothing.
    dialog.save_result = ("", "")
    window._save()
    pump(app)
    assert len(dialog.save_calls) == 1
    assert window._last_saved_path == ""

    # Saving without extension appends .lrc; the dialog suggests <title>.lrc.
    out = tmp_path / "saida"
    out.mkdir()
    dialog.save_result = (str(out / "Evidências"), "Arquivo LRC (*.lrc)")
    window._save()
    pump(app)
    saved = out / "Evidências.lrc"
    assert saved.exists()
    assert saved.read_text(encoding="utf-8") == build_unsynced(
        "Evidências", "Quando eu digo que deixei de te amar\n\nÉ porque eu te amo demais"
    )
    assert Path(dialog.save_calls[-1][2]).name == "Evidências.lrc"
    assert window._toast.kind() == "success"
    assert "Evidências.lrc" in window._toast.message_text()
    assert "salvo com sucesso" in window._toast.message_text()
    assert window._toast._action.isVisible()
    assert window._toast._action.text() == "Abrir pasta"
    assert window._last_saved_path == str(saved)
    assert window._settings.value("last_dir") == str(out)

    # The suggested filename follows the sanitized title.
    window._title_edit.setText("A/B: C?")
    dialog.save_result = ("", "")
    window._save()
    pump(app)
    assert Path(dialog.save_calls[-1][2]).name == "A B C.lrc"
    assert Path(dialog.save_calls[-1][2]).parent == out

    # If the user picks a name with another extension, .lrc is still appended.
    dialog.save_result = (str(out / "minha.letra"), "Arquivo LRC (*.lrc)")
    window._save()
    pump(app)
    assert (out / "minha.letra.lrc").exists()


def test_auto_title_switch_uses_audio_file_name(window, app, tmp_path):
    window._title_edit.setText("Título digitado")
    window._lyrics_edit.setPlainText("Primeira linha\nSegunda linha")
    window._mode_switch._buttons["synced"].click()
    audio = make_audio(tmp_path, "Evidências (Ao Vivo).mp3")
    window._load_audio(str(audio))
    pump(app)

    # Switch starts off: the typed title is kept untouched.
    assert window._auto_title_switch.isChecked() is False
    assert window.title_from_audio() is False
    assert window._title_edit.text() == "Título digitado"
    assert window._title_edit.isReadOnly() is False
    assert window._title_edit.property("autoTitle") is False
    assert window._title_auto_action.isVisible() is False

    # Turning the switch on erases the typed text and locks the field with the audio name.
    window._auto_title_switch.click()
    pump(app)
    assert window._auto_title_switch.isChecked() is True
    assert window.title_from_audio() is True
    assert window._title_edit.text() == "Evidências (Ao Vivo)"
    assert window._title_edit.isReadOnly() is True
    assert window._title_edit.property("autoTitle") is True
    assert window._title_edit.property("invalid") is False
    assert window._title_edit.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert window._title_edit.isClearButtonEnabled() is False
    assert window._title_auto_action.isVisible() is True
    assert window._preview_edit.toPlainText().startswith("[ti:Evidências (Ao Vivo)]\n")
    assert window._filename_label.toolTip() == "Evidências (Ao Vivo).lrc"

    # Changing the audio updates the automatic title (and still resets marks if any).
    window._player.emit_position(1000)
    window._mark_next()
    pump(app)
    other = make_audio(tmp_path, "Outra Música.flac")
    window._load_audio(str(other))
    pump(app)
    assert window._title_edit.text() == "Outra Música"
    assert window._title_edit.isReadOnly() is True
    assert window._preview_edit.toPlainText().startswith("[ti:Outra Música]\n")
    assert window._session.times == ()

    # A file that is not audio leaves the title alone.
    text = tmp_path / "letra.txt"
    text.write_text("x", encoding="utf-8")
    window._load_audio(str(text))
    pump(app)
    assert window._title_edit.text() == "Outra Música"

    # Turning the switch off makes the field editable again, keeping the current name.
    window._auto_title_switch.click()
    pump(app)
    assert window._auto_title_switch.isChecked() is False
    assert window.title_from_audio() is False
    assert window._title_edit.isReadOnly() is False
    assert window._title_edit.property("autoTitle") is False
    assert window._title_edit.isClearButtonEnabled() is True
    assert window._title_auto_action.isVisible() is False
    assert window._title_edit.text() == "Outra Música"
    assert window._title_edit.placeholderText() == "Ex.: Evidências"
    window._title_edit.setText("Nome escolhido à mão")
    pump(app)
    assert window._preview_edit.toPlainText().startswith("[ti:Nome escolhido à mão]\n")

    # Clicking the label works like clicking the switch and wipes the typed text again.
    window._auto_title_label.clicked.emit()
    pump(app)
    assert window._auto_title_switch.isChecked() is True
    assert window._title_edit.text() == "Outra Música"
    assert window._title_edit.isReadOnly() is True


def test_auto_title_without_audio_and_synced_save(window, app, dialog, tmp_path):
    window._lyrics_edit.setPlainText("Primeira linha\nSegunda linha")

    # A normal empty-title error appears while the switch is off.
    window._save()
    pump(app)
    assert dialog.save_calls == []
    assert window._title_error.isVisible()
    assert window._title_error.text() == "Dê um título à música."

    # The switch only exists in synchronized mode.
    window._mode_switch._buttons["synced"].click()
    pump(app)
    assert window._auto_title_switch.isVisible()

    # Turning the switch on clears the title error and locks the empty field until audio arrives.
    window._auto_title_switch.click()
    pump(app)
    assert window.title_from_audio() is True
    assert window._title_edit.text() == ""
    assert window._title_edit.isReadOnly() is True
    assert not window._title_error.isVisible()
    assert window._title_edit.property("invalid") is False
    assert window._title_auto_action.isVisible() is True
    assert "Escolha um áudio" in window._title_edit.placeholderText()
    assert window._auto_title_label.toolTip() == "Usar o nome do arquivo de áudio como título da música"

    # Saving explains that the automatic title needs an audio file.
    window._toast.hide()
    window._save()
    pump(app)
    assert dialog.save_calls == []
    assert window._title_error.isVisible()
    assert "Escolha um arquivo de áudio" in window._title_error.text()
    assert not window._lyrics_error.isVisible()
    assert window._toast.kind() == "error"

    # Loading audio fills the title and clears the title error.
    audio = make_audio(tmp_path, "Minha Canção.mp3")
    window._load_audio(str(audio))
    pump(app)
    assert window._title_edit.text() == "Minha Canção"
    assert not window._title_error.isVisible()
    assert window._title_edit.property("invalid") is False

    # With the title and verses marked, the synced file uses the audio name.
    window._player.emit_position(1500)
    window._mark_next()
    window._player.emit_position(4200)
    window._mark_next()
    pump(app)
    out = tmp_path / "saida"
    out.mkdir()
    dialog.save_result = (str(out / "Minha Canção"), "Arquivo LRC (*.lrc)")
    window._save()
    pump(app)
    saved = out / "Minha Canção.lrc"
    assert saved.exists()
    expected = build_synced(
        "Minha Canção",
        ["Primeira linha", "Segunda linha"],
        [1500, 4200],
        duration_ms=12_000,
    )
    assert saved.read_text(encoding="utf-8") == expected
    assert window._title_edit.text() == "Minha Canção"


def test_auto_title_switch_is_only_shown_in_synced_mode(window, app, tmp_path):
    # Unsynced mode: the switch and its label are hidden and the title is editable.
    assert not window._auto_title_label.isVisible()
    assert not window._auto_title_switch.isVisible()
    assert not window._title_edit.isReadOnly()

    window._title_edit.setText("Digitado")
    window._lyrics_edit.setPlainText("Primeira linha\nSegunda linha")
    window._mode_switch._buttons["synced"].click()
    pump(app)
    assert window._auto_title_label.isVisible()
    assert window._auto_title_switch.isVisible()

    audio = make_audio(tmp_path, "Evidências.mp3")
    window._load_audio(str(audio))
    pump(app)
    window._auto_title_switch.click()
    pump(app)
    assert window._title_from_audio is True
    assert window._title_edit.text() == "Evidências"
    assert window._title_edit.isReadOnly() is True

    # Back to unsynced: the switch disappears and the title becomes editable again,
    # keeping the name that came from the audio.
    window._mode_switch._buttons["unsynced"].click()
    pump(app)
    assert window.mode() == MODE_UNSYNCED
    assert not window._auto_title_label.isVisible()
    assert not window._auto_title_switch.isVisible()
    assert window._auto_title_switch.isChecked() is False
    assert window.title_from_audio() is False
    assert window._title_edit.isReadOnly() is False
    assert window._title_edit.property("autoTitle") is False
    assert window._title_auto_action.isVisible() is False
    assert window._title_edit.placeholderText() == "Ex.: Evidências"
    assert window._title_edit.text() == "Evidências"
    window._title_edit.setText("Editado no modo simples")
    pump(app)
    assert window._preview_edit.toPlainText().startswith("[ti:Editado no modo simples]\n")

    # Returning to synced shows the switch again (off) and keeps the manual title.
    window._mode_switch._buttons["synced"].click()
    pump(app)
    assert window._auto_title_label.isVisible()
    assert window._auto_title_switch.isVisible()
    assert window._auto_title_switch.isChecked() is False
    assert window._title_edit.isReadOnly() is False
    assert window._title_edit.text() == "Editado no modo simples"

    # Turning it on again takes the audio name over.
    window._auto_title_switch.click()
    pump(app)
    assert window._title_edit.text() == "Evidências"
    assert window._title_edit.isReadOnly() is True


# ---------------------------------------------------------------------------
# Synchronized mode: verses, audio and marking
# ---------------------------------------------------------------------------
def test_switch_to_synced_builds_verse_list(window, app):
    window._title_edit.setText("Evidências")
    window._lyrics_edit.setPlainText("Primeira\n\nSegunda\nTerceira")
    pump(app)

    window._mode_switch._buttons["synced"].click()
    pump(app)

    assert window.mode() == MODE_SYNCED
    assert window._right_stack.currentIndex() == 1
    assert window._audio_card.isVisible()
    rows = window._verse_list.rows()
    assert [row.text for row in rows] == ["Primeira", "Segunda", "Terceira"]
    assert window._verse_list.row_states() == ["current", "pending", "pending"]
    assert window._verse_list.active_index() == 0
    assert window._progress_label.text() == "0 de 3 marcados"
    assert window._progress.maximum() == 3
    assert window._progress.value() == 0
    assert window._status_pill.text() == "Sem áudio"
    assert window._mark_btn.text() == "Marcar verso"
    assert not window._mark_btn.isEnabled()
    assert not window._undo_btn.isEnabled()
    assert not window._reset_btn.isEnabled()
    assert not window._play_btn.isEnabled()
    assert not window._seek.isEnabled()
    assert not window._speed_combo.isEnabled()
    assert "Escolha um arquivo de áudio" in window._sync_hint.text()

    # Switching back hides the audio card and pauses nothing (nothing is playing).
    window._mode_switch._buttons["unsynced"].click()
    pump(app)
    assert window.mode() == MODE_UNSYNCED
    assert window._right_stack.currentIndex() == 0
    assert not window._audio_card.isVisible()

    # Lyrics typed in unsynced mode are reflected when going back.
    window._lyrics_edit.setPlainText("Primeira\nSegunda\nTerceira\nQuarta")
    window._mode_switch._buttons["synced"].click()
    pump(app)
    assert len(window._verse_list.rows()) == 4
    assert [r.text for r in window._verse_list.rows()][-1] == "Quarta"


def test_audio_validation_and_loading(window, app, dialog, tmp_path):
    window._title_edit.setText("Evidências")
    window._lyrics_edit.setPlainText("Primeira\nSegunda")
    window._mode_switch._buttons["synced"].click()
    pump(app)

    # Non-audio file.
    text_file = tmp_path / "notas.txt"
    text_file.write_text("não é áudio", encoding="utf-8")
    window._load_audio(str(text_file))
    pump(app)
    assert window._toast.kind() == "error"
    assert "Formato não suportado" in window._toast.message_text()
    assert window._audio_path == ""
    assert window._player.loaded == []

    # Missing file.
    window._load_audio(str(tmp_path / "sumiu.mp3"))
    pump(app)
    assert "não encontrado" in window._toast.message_text()
    assert window._audio_path == ""

    # Empty file.
    empty = make_audio(tmp_path, "vazio.mp3", b"")
    window._load_audio(str(empty))
    pump(app)
    assert "vazio" in window._toast.message_text()
    assert window._audio_path == ""

    # Valid file via the "choose" button and native-dialog fake.
    audio = make_audio(tmp_path, "Musica.MP3", b"conteudo de audio")
    dialog.open_result = (str(audio), "")
    window._audio_card.choose_button().click()
    pump(app)
    assert len(dialog.open_calls) == 1
    assert "*.mp3" in dialog.open_calls[0][3] and "*.flac" in dialog.open_calls[0][3]
    assert "*.mp4" in dialog.open_calls[0][3]
    assert window._audio_path == str(audio.resolve())
    assert window._player.loaded == [str(audio.resolve())]
    assert window._audio_card.state() == "loaded"
    assert window._audio_card._name.full_text() == "Musica.MP3"
    assert "MP3" in window._audio_card._meta.text()
    assert "00:12" in window._audio_card._meta.text()
    assert window._duration_ms == 12_000
    assert window._total_time.text() == "00:12"
    assert window._current_time.text() == "00:00.00"
    assert window._seek.maximum() == 12_000
    assert window._seek.value() == 0
    assert window._seek.isEnabled()
    assert window._play_btn.isEnabled()
    assert window._mark_btn.isEnabled()
    assert window._mark_btn.text() == "Marcar verso  ·  00:00.00"
    assert window._status_pill.text() == "Pronto"
    assert window._speed_combo.isEnabled()
    assert "Pressione P" in window._sync_hint.text()

    # Choosing the same file again does not reload or disturb anything.
    window._load_audio(str(audio))
    pump(app)
    assert window._player.loaded == [str(audio.resolve())]

    # Unsupported file while a good one is loaded leaves the good one intact.
    window._load_audio(str(text_file))
    pump(app)
    assert window._audio_path == str(audio.resolve())
    assert window._audio_card.state() == "loaded"

    # A different valid file replaces the audio and its metadata.
    window._player._duration = 65_000
    other = make_audio(tmp_path, "outra.flac", b"outro audio")
    window._load_audio(str(other))
    pump(app)
    assert window._player.loaded[-1] == str(other.resolve())
    assert window._audio_path == str(other.resolve())
    assert window._duration_ms == 65_000
    assert window._total_time.text() == "01:05"
    assert "FLAC" in window._audio_card._meta.text()
    assert "01:05" in window._audio_card._meta.text()


def test_marking_workflow_and_completion(window, app, tmp_path):
    prepare_synced(window, tmp_path)
    pump(app)
    player: FakePlayer = window._player

    # Playing updates the status, icons, labels and live time on the mark button.
    window._play_btn.click()
    pump(app)
    assert player.is_playing()
    assert window._status_pill.text() == "Tocando"
    assert window._status_pill.property("state") == "playing"
    assert window._play_btn.toolTip() == "Pausar (P)"

    player.emit_position(1200)
    pump(app)
    assert window._position_ms == 1200
    assert window._seek.value() == 1200
    assert window._current_time.text() == "00:01.20"
    assert window._mark_btn.text() == "Marcar verso  ·  00:01.20"

    window._mark_btn.click()
    pump(app)
    assert window._session.times == (1200,)
    assert window._verse_list.row_states() == ["done", "current", "pending"]
    assert [r.time_ms for r in window._verse_list.rows()] == [1200, None, None]
    assert window._verse_list.rows()[0]._time.text() == "00:01.20"
    assert window._progress_label.text() == "1 de 3 marcados"
    assert window._progress.value() == 1
    assert window._undo_btn.isEnabled()
    assert window._reset_btn.isEnabled()
    assert window._toast.isVisible() is False

    player.emit_position(2500)
    window._mark_next()
    pump(app)
    assert window._session.times == (1200, 2500)
    assert window._verse_list.row_states() == ["done", "done", "current"]

    # Undo makes the last line current again.
    window._undo_btn.click()
    pump(app)
    assert window._session.times == (1200,)
    assert window._verse_list.row_states() == ["done", "current", "pending"]
    assert window._progress_label.text() == "1 de 3 marcados"
    assert window._toast.isVisible() is False

    # Re-mark at a later time and finish.
    player.emit_position(3000)
    window._mark_next()
    player.emit_position(4100)
    window._mark_next()
    pump(app)
    assert window._session.is_complete
    assert window._session.times == (1200, 3000, 4100)
    assert window._verse_list.row_states() == ["done", "done", "done"]
    assert window._progress_label.text() == "3 de 3 marcados"
    assert window._progress.value() == 3
    assert window._progress.maximum() == 3
    assert not window._mark_btn.isEnabled()
    assert window._mark_btn.text() == "Marcar verso"
    assert window._sync_hint.property("tone") == "success"
    assert "Todos os versos foram marcados" in window._sync_hint.text()
    assert window._toast.kind() == "success"
    assert "Todos os versos foram marcados" in window._toast.message_text()
    assert window._undo_btn.isEnabled()

    # Undo from the complete state reopens marking and resets the hint.
    window._undo_btn.click()
    pump(app)
    assert not window._session.is_complete
    assert window._verse_list.row_states() == ["done", "done", "current"]
    assert window._mark_btn.isEnabled()
    assert window._mark_btn.text() == "Marcar verso  ·  00:04.10"
    assert window._sync_hint.property("tone") == "muted"
    assert "Pressione P" in window._sync_hint.text()

    # Reset clears everything.
    window._reset_btn.click()
    pump(app)
    assert window._session.times == ()
    assert window._verse_list.row_states() == ["current", "pending", "pending"]
    assert window._progress_label.text() == "0 de 3 marcados"
    assert not window._undo_btn.isEnabled()
    assert not window._reset_btn.isEnabled()


def test_marks_use_paused_position_after_seek(window, app, tmp_path):
    prepare_synced(window, tmp_path)
    pump(app)
    player: FakePlayer = window._player

    window._seek_to(2300)
    pump(app)
    window._mark_next()
    pump(app)
    assert window._session.times == (2300,)
    assert window._current_time.text() == "00:02.30"
    assert window._mark_btn.text() == "Marcar verso  ·  00:02.30"

    # While playing, the live player position wins over the cached position.
    window._play_btn.click()
    player._position = 5000
    player.positionChanged.emit(5000)
    window._mark_next()
    pump(app)
    assert window._session.times == (2300, 5000)


def test_backwards_time_blocks_marking(window, app, tmp_path):
    prepare_synced(window, tmp_path)
    pump(app)
    player: FakePlayer = window._player

    player.emit_position(2000)
    window._mark_next()
    pump(app)
    assert window._session.times == (2000,)

    # Going back in the song before the last mark disables marking and explains why.
    player.emit_position(1500)
    pump(app)
    assert not window._mark_btn.isEnabled()
    assert window._mark_btn.text() == "Marcar verso"
    assert window._sync_hint.property("tone") == "danger"
    assert "anterior ao último verso" in window._sync_hint.text()
    assert "00:01.50" in window._sync_hint.text()
    assert "00:02.00" in window._sync_hint.text()

    window._mark_next()
    pump(app)
    assert window._session.times == (2000,)
    assert window._toast.kind() == "error"
    assert "anterior ao último verso" in window._toast.message_text()

    # Equal time is allowed again and marking resumes.
    player.emit_position(2000)
    pump(app)
    assert window._mark_btn.isEnabled()
    assert window._sync_hint.property("tone") == "muted"
    window._mark_next()
    pump(app)
    assert window._session.times == (2000, 2000)

    # A new mark later on works as expected.
    player.emit_position(3500)
    window._mark_next()
    pump(app)
    assert window._session.is_complete
    assert window._session.times == (2000, 2000, 3500)


def test_editing_lyrics_preserves_marks_when_verses_are_unchanged(window, app, tmp_path):
    prepare_synced(window, tmp_path)
    pump(app)
    window._player.emit_position(1000)
    window._mark_next()
    pump(app)
    assert window._session.marked_count == 1

    # Adding blank lines does not change the verse list, so marks survive.
    window._lyrics_edit.setPlainText("Primeira linha\n\nSegunda linha\n  \nTerceira linha\n\n")
    pump(app)
    assert window._session.marked_count == 1
    assert window._lyrics_edit.property("invalid") is False
    assert len(window._verse_list.rows()) == 3
    assert window._verse_list.row_states() == ["done", "current", "pending"]

    # Changing an actual verse invalidates the timestamps and rebuilds the list.
    window._lyrics_edit.setPlainText("Primeira linha\nSegunda linha alterada\nTerceira linha\nQuarta linha")
    pump(app)
    rows = window._verse_list.rows()
    assert [r.text for r in rows] == [
        "Primeira linha",
        "Segunda linha alterada",
        "Terceira linha",
        "Quarta linha",
    ]
    assert window._session.times == ()
    assert window._verse_list.row_states() == ["current", "pending", "pending", "pending"]
    assert window._progress_label.text() == "0 de 4 marcados"
    assert window._toast.kind() == "info"
    assert "marcações foram reiniciadas" in window._toast.message_text()
    # Audio stays loaded.
    assert window._duration_ms == 12_000
    assert window._audio_card.state() == "loaded"
    assert window._mark_btn.isEnabled()

    # Clearing all lyrics switches to the empty state.
    window._lyrics_edit.clear()
    pump(app)
    assert window._verse_list.showing_empty()
    assert window._progress_label.text() == "Nenhum verso"
    assert not window._mark_btn.isEnabled()
    assert "Digite a letra" in window._sync_hint.text()


def test_changing_audio_resets_marks_but_reselecting_same_does_not(window, app, tmp_path):
    first = prepare_synced(window, tmp_path)
    pump(app)
    player: FakePlayer = window._player
    player.emit_position(1200)
    window._mark_next()
    pump(app)
    assert window._session.marked_count == 1

    window._load_audio(str(first))
    pump(app)
    assert window._session.marked_count == 1
    assert len(player.loaded) == 1

    player._duration = 20_000
    second = make_audio(tmp_path, "outra.wav", b"outro audio")
    window._load_audio(str(second))
    pump(app)
    assert player.loaded == [str(first.resolve()), str(second.resolve())]
    assert window._session.times == ()
    assert window._verse_list.row_states() == ["current", "pending", "pending"]
    assert window._progress_label.text() == "0 de 3 marcados"
    assert window._duration_ms == 20_000
    assert window._total_time.text() == "00:20"
    assert window._current_time.text() == "00:00.00"
    assert window._seek.maximum() == 20_000
    assert window._seek.value() == 0
    assert window._toast.kind() == "info"
    assert "Novo áudio carregado" in window._toast.message_text()
    assert window._audio_card.state() == "loaded"
    assert window._audio_card._name.full_text() == "outra.wav"
    assert "WAV" in window._audio_card._meta.text()
    assert window._status_pill.text() == "Pronto"


def test_player_error_disables_marking_until_another_audio_is_loaded(window, app, tmp_path):
    prepare_synced(window, tmp_path)
    pump(app)
    player: FakePlayer = window._player

    player.emit_error("codec indisponível")
    pump(app)
    assert window._audio_ok is False
    assert window._audio_card.state() == "error"
    assert window._audio_card._meta.text() == "Não foi possível abrir este áudio."
    assert window._toast.kind() == "error"
    assert "codec indisponível" in window._toast.message_text()
    assert window._status_pill.text() == "Erro no áudio"
    assert window._status_pill.property("state") == "error"
    assert not window._mark_btn.isEnabled()
    assert not window._play_btn.isEnabled()
    assert not window._seek.isEnabled()
    assert not window._speed_combo.isEnabled()
    assert window._sync_hint.property("tone") == "danger"
    assert "não pôde ser reproduzido" in window._sync_hint.text()

    # Saving is blocked while the audio is broken.
    window._toast.hide()
    window._save()
    pump(app)
    assert window._toast.kind() == "error"
    assert "não pôde ser reproduzido" in window._toast.message_text()

    # Retrying the same file is allowed after an error (no early return).
    path = Path(window._audio_path)
    window._load_audio(str(path))
    pump(app)
    assert window._audio_ok is True
    assert window._audio_card.state() == "loaded"
    assert len(player.loaded) == 2
    assert window._mark_btn.isEnabled()
    assert window._play_btn.isEnabled()
    assert player.loaded[-1] == str(path)


def test_transport_seek_speed_and_end_state(window, app, tmp_path):
    prepare_synced(window, tmp_path)
    pump(app)
    player: FakePlayer = window._player

    # Pause is reflected in the status pill and play tooltip.
    window._play_btn.click()
    pump(app)
    assert window._status_pill.text() == "Tocando"
    window._play_btn.click()
    pump(app)
    assert window._status_pill.text() == "Pausado"
    assert window._play_btn.toolTip() == "Tocar (P)"

    # Marks and seeking via the round buttons / _seek_by.
    player.emit_position(3000)
    window._mark_next()
    pump(app)
    window._forward_btn.click()
    pump(app)
    assert player.position() == 8000
    assert window._position_ms == 8000
    assert window._seek.value() == 8000
    assert window._current_time.text() == "00:08.00"
    assert window._mark_btn.text() == "Marcar verso  ·  00:08.00"

    window._back_btn.click()
    pump(app)
    assert player.position() == 3000
    assert window._mark_btn.isEnabled()

    window._restart_btn.click()
    pump(app)
    assert player.position() == 0
    assert window._current_time.text() == "00:00.00"
    assert not window._mark_btn.isEnabled()

    # Forward past the end clamps to duration.
    window._seek_by(99_000)
    pump(app)
    assert player.position() == 12_000
    window._seek_to(4000)
    pump(app)
    assert player.position() == 4000
    assert window._mark_btn.isEnabled()

    # Dragging the slider previews the time without moving the audio until release.
    window._seek._dragging = True
    window._seek.setValue(7000)
    pump(app)
    assert window._current_time.text() == "00:07.00"
    assert window._position_ms == 4000
    window._seek._dragging = False
    window._seek.seekRequested.emit(7000)
    pump(app)
    assert player.position() == 7000
    assert window._position_ms == 7000

    # Playback rate follows the speed combo.
    window._speed_combo.setCurrentIndex(3)
    pump(app)
    assert player.rate == pytest.approx(1.5)
    window._speed_combo.setCurrentIndex(0)
    pump(app)
    assert player.rate == pytest.approx(0.75)

    # End of media updates status/hint; seeking clears the ended state.
    player.emit_ended()
    pump(app)
    assert window._ended is True
    assert window._status_pill.text() == "Finalizado"
    assert window._sync_hint.property("tone") == "warning"
    assert "O áudio terminou" in window._sync_hint.text()
    window._seek_to(3500)  # at or after the last mark, so marking is allowed again
    pump(app)
    assert window._ended is False
    assert window._status_pill.text() == "Pausado"
    assert window._sync_hint.property("tone") == "muted"

    # Toggling play at the end restarts from zero in the fake, like the real player.
    player.emit_ended()
    pump(app)
    window._play_btn.click()
    pump(app)
    assert window._ended is False
    assert player.is_playing()
    assert player.position() == 0
    assert window._status_pill.text() == "Tocando"


def test_switching_to_unsynced_pauses_playback(window, app, tmp_path):
    prepare_synced(window, tmp_path)
    pump(app)
    player: FakePlayer = window._player
    window._play_btn.click()
    pump(app)
    assert player.is_playing()

    window._mode_switch._buttons["unsynced"].click()
    pump(app)
    assert window.mode() == MODE_UNSYNCED
    assert not player.is_playing()
    assert not window._audio_card.isVisible()
    assert window._right_stack.currentIndex() == 0

    # Back to synced: the loaded audio and its duration are still there.
    window._mode_switch._buttons["synced"].click()
    pump(app)
    assert window._audio_card.isVisible()
    assert window._duration_ms == 12_000
    assert window._play_btn.isEnabled()
    assert window._status_pill.text() == "Pausado"


def test_save_synced_requires_audio_and_all_marks(window, app, dialog, tmp_path):
    window._title_edit.setText("Evidências")
    window._lyrics_edit.setPlainText("Primeira linha\nSegunda linha\nTerceira linha")
    window._mode_switch._buttons["synced"].click()
    pump(app)

    # No audio yet.
    window._save()
    pump(app)
    assert dialog.save_calls == []
    assert window._toast.kind() == "error"
    assert "Escolha um arquivo de áudio" in window._toast.message_text()

    audio = make_audio(tmp_path, "musica.mp3")
    window._load_audio(str(audio))
    pump(app)

    # Audio, but zero marks.
    window._toast.hide()
    window._save()
    pump(app)
    assert dialog.save_calls == []
    assert window._toast.kind() == "error"
    assert "Ainda falta 3 versos" in window._toast.message_text()

    # One mark done, two remaining (singular/plural message uses the remaining count).
    window._mark_next()  # at 0
    pump(app)
    assert window._session.times == (0,)
    window._toast.hide()
    window._save()
    pump(app)
    assert dialog.save_calls == []
    assert "Ainda falta 2 versos" in window._toast.message_text()

    window._player.emit_position(1500)
    window._mark_next()
    window._player.emit_position(4300)
    window._mark_next()
    pump(app)
    assert window._session.is_complete

    # Cancel keeps everything as it was.
    window._toast.hide()
    dialog.save_result = ("", "")
    window._save()
    pump(app)
    assert len(dialog.save_calls) == 1
    assert window._last_saved_path == ""
    assert not window._toast.isVisible()

    # Saving writes the synchronized file, appending .lrc if needed.
    out = tmp_path / "saida"
    out.mkdir()
    dialog.save_result = (str(out / "Evidências"), "Arquivo LRC (*.lrc)")
    window._save()
    pump(app)
    saved = out / "Evidências.lrc"
    assert saved.exists()
    expected = build_synced(
        "Evidências",
        ["Primeira linha", "Segunda linha", "Terceira linha"],
        [0, 1500, 4300],
        duration_ms=12_000,
    )
    assert saved.read_text(encoding="utf-8") == expected
    assert not saved.read_bytes().startswith(b"\xef\xbb\xbf")
    assert Path(dialog.save_calls[-1][2]).name == "Evidências.lrc"
    assert window._toast.kind() == "success"
    assert "“Evidências.lrc” salvo com sucesso." == window._toast.message_text()
    assert window._toast._action.isVisible()
    assert window._toast._action.text() == "Abrir pasta"
    assert window._last_saved_path == str(saved)
    assert window._settings.value("last_dir") == str(out)
    assert window._play_btn.isEnabled()  # audio keeps working after saving


def test_save_shows_error_when_write_fails(window, app, dialog, tmp_path, monkeypatch):
    prepare_synced(window, tmp_path)
    pump(app)
    window._player.emit_position(1000)
    window._mark_next()
    window._player.emit_position(2000)
    window._mark_next()
    window._player.emit_position(3000)
    window._mark_next()
    pump(app)

    def boom(path, content):
        raise PermissionError(13, "Acesso negado")

    monkeypatch.setattr(mw, "save_lrc", boom)
    target = tmp_path / "saida" / "Evidências"
    target.parent.mkdir()
    dialog.save_result = (str(target), "Arquivo LRC (*.lrc)")
    window._save()
    pump(app)
    assert window._toast.kind() == "error"
    assert "Não foi possível salvar o arquivo" in window._toast.message_text()
    assert "Acesso negado" in window._toast.message_text()
    assert not (target.parent / "Evidências.lrc").exists()
    assert window._last_saved_path == ""


# ---------------------------------------------------------------------------
# Keyboard shortcuts and drag/drop helpers
# ---------------------------------------------------------------------------
def _press(window: MainWindow, app: QApplication, key: Qt.Key, modifiers=Qt.KeyboardModifier.NoModifier, *, autorepeat: bool = False) -> bool:
    event = QKeyEvent(
        QEvent.Type.KeyPress,
        key,
        modifiers,
        "",
        autorepeat,
    )
    return window.eventFilter(window, event)


def test_keyboard_shortcuts_outside_text_fields(window, app, tmp_path, monkeypatch):
    prepare_synced(window, tmp_path)
    pump(app)
    player: FakePlayer = window._player

    # Make the window "active" even under the offscreen platform.
    monkeypatch.setattr(window, "isActiveWindow", lambda: True)
    window._title_edit.clearFocus()
    window._mark_btn.setFocus(Qt.FocusReason.OtherFocusReason)
    pump(app)
    assert not isinstance(app.focusWidget(), (mw.QLineEdit, mw.QPlainTextEdit))

    # Space marks the next verse.
    window._seek_to(1000)
    pump(app)
    assert _press(window, app, Qt.Key.Key_Space) is True
    pump(app)
    assert window._session.times == (1000,)

    # Held Space does not spam marks.
    assert _press(window, app, Qt.Key.Key_Space, autorepeat=True) is True
    assert window._session.times == (1000,)

    # P toggles play/pause.
    assert _press(window, app, Qt.Key.Key_P) is True
    pump(app)
    assert player.is_playing()
    assert window._status_pill.text() == "Tocando"
    assert _press(window, app, Qt.Key.Key_P) is True
    pump(app)
    assert not player.is_playing()

    # Arrow keys jump five seconds; Home goes back to the start.
    assert _press(window, app, Qt.Key.Key_Right) is True
    pump(app)
    assert window._position_ms == 6000
    assert _press(window, app, Qt.Key.Key_Left) is True
    pump(app)
    assert window._position_ms == 1000
    assert _press(window, app, Qt.Key.Key_Home) is True
    pump(app)
    assert window._position_ms == 0

    # Ctrl+Z undoes the last mark.
    assert _press(window, app, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier) is True
    pump(app)
    assert window._session.times == ()

    # Unhandled/modified keys fall through to normal widgets.
    assert _press(window, app, Qt.Key.Key_P, Qt.KeyboardModifier.ControlModifier) is False
    assert _press(window, app, Qt.Key.Key_A) is False
    assert _press(window, app, Qt.Key.Key_Enter) is False

    # Space at a time earlier than the last mark is consumed but does not mark.
    window._seek_to(2000)
    pump(app)
    _press(window, app, Qt.Key.Key_Space)
    pump(app)
    assert window._session.times == (2000,)
    window._seek_to(500)
    pump(app)
    window._toast.hide()
    assert _press(window, app, Qt.Key.Key_Space) is True
    pump(app)
    assert window._session.times == (2000,)
    assert window._toast.kind() == "error"

    # Shortcuts are inactive in the unsynchronized mode.
    window._mode_switch._buttons["unsynced"].click()
    pump(app)
    window._title_edit.clearFocus()
    window._mark_btn.setFocus(Qt.FocusReason.OtherFocusReason)
    pump(app)
    assert _press(window, app, Qt.Key.Key_Space) is False
    assert _press(window, app, Qt.Key.Key_P) is False
    assert window._session.times == (2000,)


def test_keyboard_shortcuts_do_not_fire_while_typing(window, app, tmp_path, monkeypatch):
    prepare_synced(window, tmp_path)
    pump(app)
    monkeypatch.setattr(window, "isActiveWindow", lambda: True)

    window._title_edit.setFocus(Qt.FocusReason.OtherFocusReason)
    pump(app)
    if app.focusWidget() is window._title_edit:
        assert _press(window, app, Qt.Key.Key_Space) is False
        assert _press(window, app, Qt.Key.Key_P) is False
        assert window._session.times == ()
        assert not window._player.is_playing()

    window._lyrics_edit.setFocus(Qt.FocusReason.OtherFocusReason)
    pump(app)
    if app.focusWidget() is window._lyrics_edit:
        assert _press(window, app, Qt.Key.Key_Space) is False
        assert window._session.times == ()

    # Modal dialogs and popups also disable the shortcuts.
    window._mark_btn.setFocus(Qt.FocusReason.OtherFocusReason)
    pump(app)
    monkeypatch.setattr(app, "activeModalWidget", lambda: window)
    assert _press(window, app, Qt.Key.Key_Space) is False
    assert window._session.times == ()
    monkeypatch.setattr(app, "activeModalWidget", lambda: None)
    monkeypatch.setattr(window, "isActiveWindow", lambda: False)
    assert _press(window, app, Qt.Key.Key_Space) is False
    assert window._session.times == ()


def test_mp4_audio_is_accepted_and_loaded_like_other_audio(window, app, tmp_path):
    window._lyrics_edit.setPlainText("Primeira\nSegunda")
    window._mode_switch._buttons["synced"].click()
    pump(app)

    video = make_audio(tmp_path, "Clipe da Música.MP4", b"fake mp4 container")
    window._load_audio(str(video))
    pump(app)

    assert window._audio_path == str(video.resolve())
    assert window._player.loaded == [str(video.resolve())]
    assert window._audio_card.state() == "loaded"
    assert window._audio_card._name.full_text() == "Clipe da Música.MP4"
    assert window._audio_card._meta.text().startswith("MP4")
    assert window._play_btn.isEnabled()
    assert window._mark_btn.isEnabled()


def test_drop_helper_accepts_only_supported_audio_files(tmp_path):
    audio = make_audio(tmp_path, "song.mp3")
    flac = make_audio(tmp_path, "song.flac")
    mp4 = make_audio(tmp_path, "clip.mp4")
    text = tmp_path / "letra.txt"
    text.write_text("x", encoding="utf-8")

    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(text)), QUrl.fromLocalFile(str(audio))])
    assert MainWindow._drop_audio_path(mime) == str(audio)

    mime2 = QMimeData()
    mime2.setUrls([QUrl.fromLocalFile(str(flac))])
    assert MainWindow._drop_audio_path(mime2) == str(flac)

    mime_mp4 = QMimeData()
    mime_mp4.setUrls([QUrl.fromLocalFile(str(mp4))])
    assert MainWindow._drop_audio_path(mime_mp4) == str(mp4)

    mime3 = QMimeData()
    mime3.setUrls([QUrl.fromLocalFile(str(text))])
    assert MainWindow._drop_audio_path(mime3) is None

    mime4 = QMimeData()
    mime4.setText("não é url")
    assert MainWindow._drop_audio_path(mime4) is None
    assert MainWindow._drop_audio_path(None) is None

    mime5 = QMimeData()
    mime5.setUrls([QUrl("https://example.com/song.mp3")])
    assert MainWindow._drop_audio_path(mime5) is None


def test_audio_dropped_while_unsynced_does_not_switch_mode_until_drop_event(window, app, tmp_path):
    # _load_audio itself is mode-agnostic; the drop handler switches mode first.
    audio = make_audio(tmp_path, "song.ogg")
    window._load_audio(str(audio))
    pump(app)
    assert window.mode() == MODE_UNSYNCED
    assert window._audio_path == str(audio.resolve())
    assert window._player.loaded == [str(audio.resolve())]
    assert window._duration_ms == 12_000


def test_close_removes_event_filter_and_shuts_player(window, app, tmp_path):
    prepare_synced(window, tmp_path)
    pump(app)
    player: FakePlayer = window._player
    window.close()
    pump(app)
    assert player.shutdown_called is True
    # Closing twice must not raise (filter already removed, player already shut down).
    window.close()
    pump(app)


# ---------------------------------------------------------------------------
# Library
# ---------------------------------------------------------------------------
def write_lrc(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path


def make_window(app, settings: QSettings) -> MainWindow:
    win = MainWindow(player=FakePlayer(), settings=settings)
    win.show()
    pump(app)
    return win


def test_library_navigation_button_toggles_screens(window, app):
    assert window.current_page() == "studio"
    assert window._library_btn.text() == "Ir para biblioteca"
    assert window._mode_switch.isVisible()
    assert window._save_button.isVisible()
    assert window._page_stack.currentWidget() is not window._library_page

    # Empty library shown when entering it for the first time.
    window._library_btn.click()
    pump(app)
    assert window.current_page() == "library"
    assert window._library_btn.text() == "Ir para estúdio"
    assert window._library_btn.accessibleName() == "Ir para estúdio"
    assert window._page_stack.currentWidget() is window._library_page
    assert not window._mode_switch.isVisible()
    assert not window._save_button.isVisible()
    page = window._library_page
    assert page._list_stack.currentIndex() == 1
    assert page._count_label.text() == "0 arquivos"
    assert page._placeholder_title.text() == "Nada para pré-visualizar"
    assert page.visible_paths() == []

    # Going back restores the studio controls and preserves what was typed.
    window._title_edit.setText("Evidências")
    window._lyrics_edit.setPlainText("Primeira linha")
    window.show_library()
    pump(app)
    window.show_studio()
    pump(app)
    assert window.current_page() == "studio"
    assert window._library_btn.text() == "Ir para biblioteca"
    assert window._library_btn.accessibleName() == "Ir para biblioteca"
    assert window._mode_switch.isVisible()
    assert window._save_button.isVisible()
    assert window._page_stack.currentWidget() is not window._library_page
    assert window._title_edit.text() == "Evidências"
    assert window._lyrics_edit.toPlainText() == "Primeira linha"


def test_library_pauses_playback_and_disables_studio_shortcuts(window, app, tmp_path, monkeypatch):
    prepare_synced(window, tmp_path)
    pump(app)
    player: FakePlayer = window._player
    monkeypatch.setattr(window, "isActiveWindow", lambda: True)
    window._play_btn.click()
    pump(app)
    assert player.is_playing()

    window._library_btn.click()
    pump(app)
    assert window.current_page() == "library"
    assert not player.is_playing()
    assert window._status_pill.text() == "Pausado"

    # Studio shortcuts (Space/P/arrows) must not act while the library is open.
    window._title_edit.clearFocus()
    window._mark_btn.setFocus(Qt.FocusReason.OtherFocusReason)
    pump(app)
    assert _press(window, app, Qt.Key.Key_Space) is False
    assert _press(window, app, Qt.Key.Key_P) is False
    assert _press(window, app, Qt.Key.Key_Right) is False
    assert window._session.times == ()
    assert not player.is_playing()

    # Returning to the studio enables them again.
    window._library_btn.click()
    pump(app)
    assert _press(window, app, Qt.Key.Key_Space) is True
    pump(app)
    assert window._session.times == (0,)


def test_saving_registers_library_entries_with_audio_name(window, app, dialog, tmp_path):
    # Unsynced save -> no audio name.
    window._title_edit.setText("Evidências")
    window._lyrics_edit.setPlainText("Quando eu digo\nÉ porque eu te amo")
    out = tmp_path / "saida"
    out.mkdir()
    dialog.save_result = (str(out / "Evidências"), "Arquivo LRC (*.lrc)")
    window._save()
    pump(app)
    unsynced = out / "Evidências.lrc"
    assert len(window._library) == 1
    entry = window._library.get(unsynced)
    assert entry is not None
    assert entry.audio_name == ""
    assert entry.tags == []
    persisted = window._settings.value("library/entries")
    assert "Evidências.lrc" in persisted

    window._library_btn.click()
    pump(app)
    page = window._library_page
    assert page.visible_paths() == [str(unsynced)]
    assert page.selected_path() == str(unsynced)
    assert page._count_label.text() == "1 arquivo"
    assert page._preview_title.text() == "Evidências"
    assert page._preview_badge.text() == "Sem sincronia"
    assert page._preview_badge.property("kind") == "unsynced"
    assert page._preview_filename.text() == "Evidências.lrc"
    assert page._preview_audio.isVisible() is False
    assert page._preview_audio.full_text() == ""
    assert page._preview_edit.toPlainText() == unsynced.read_text(encoding="utf-8")
    assert page._preview_stats.text().startswith("2 versos · ")
    row = page._rows[str(unsynced)]
    assert row.title_label.full_text() == "Evidências"
    assert row.meta_label.full_text() == "Evidências.lrc"
    assert row.badge.text() == "Sem sincronia"
    page._remove_btn.click()
    pump(app)
    assert len(window._library) == 0
    assert unsynced.exists()
    assert window._toast.kind() == "info"
    assert "saiu da biblioteca" in window._toast.message_text()

    # Synced save -> records the base audio file name.
    window.show_studio()
    pump(app)
    window._title_edit.setText("Evidências")
    window._lyrics_edit.setPlainText("Primeira linha\nSegunda linha")
    window._mode_switch._buttons["synced"].click()
    audio = make_audio(tmp_path, "Evidências (Ao Vivo).mp3")
    window._load_audio(str(audio))
    pump(app)
    window._player.emit_position(1000)
    window._mark_next()
    window._player.emit_position(3000)
    window._mark_next()
    pump(app)
    dialog.save_result = (str(out / "Evidências"), "Arquivo LRC (*.lrc)")
    window._save()
    pump(app)
    entry = window._library.get(unsynced)
    assert entry.audio_name == "Evidências (Ao Vivo).mp3"
    # Re-saving replaces the file and keeps the same library entry.
    assert len(window._library) == 1

    window.show_library()
    pump(app)
    assert page._preview_badge.text() == "Sincronizado"
    assert page._preview_badge.property("kind") == "synced"
    assert page._preview_audio.isVisible() is True
    assert page._preview_audio.full_text() == "Evidências (Ao Vivo).mp3"
    row = page._rows[str(unsynced)]
    assert "Sincronizado" == row.badge.text()
    assert "Evidências (Ao Vivo).mp3" in row.meta_label.full_text()
    assert page._preview_edit.toPlainText().startswith("[ti:Evidências]\n[length:00:12]\n")


def test_library_missing_files_are_removed_and_reported_on_startup(app, tmp_path):
    existing = write_lrc(tmp_path / "Fica.lrc", "[ti:Fica]\nUma linha\n")
    missing = tmp_path / "Sumiu.lrc"
    library = Library()
    library.add(existing, tags=["ok"])
    library.add(missing, audio_name="sumiu.mp3", tags=["perdida"])

    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    settings.setValue("last_dir", str(tmp_path))
    settings.setValue("library/entries", library.to_json())
    settings.sync()

    win = make_window(app, settings)
    try:
        # The missing path is pruned from the model and from the persisted settings.
        assert len(win._library) == 1
        assert win._library.get(existing) is not None
        assert win._library.get(missing) is None
        saved = win._settings.value("library/entries")
        assert "Fica.lrc" in saved
        assert "Sumiu.lrc" not in saved

        # A clear warning explains that the file may have been moved or deleted.
        message = win._toast.message_text().lower()
        assert "parece que o arquivo" in message
        assert "foi movido" in message
        assert "sumiu.lrc" in message
        assert win._toast.kind() == "info"

        win._library_btn.click()
        pump(app)
        page = win._library_page
        assert page.visible_paths() == [str(existing)]
        assert page._count_label.text() == "1 arquivo"
        assert "Sumiu.lrc" not in page._preview_edit.toPlainText()
    finally:
        win.close()
        pump(app)


def test_library_prunes_file_removed_while_app_is_running(window, app, tmp_path, dialog):
    out = tmp_path / "saida"
    out.mkdir()
    window._title_edit.setText("Some depois")
    window._lyrics_edit.setPlainText("Uma linha")
    dialog.save_result = (str(out / "Some depois"), "Arquivo LRC (*.lrc)")
    window._save()
    pump(app)
    saved = out / "Some depois.lrc"
    assert len(window._library) == 1

    saved.unlink()
    window._toast.hide()
    window._library_btn.click()
    pump(app)
    assert len(window._library) == 0
    assert window._library_page.visible_paths() == []
    assert "parece que o arquivo" in window._toast.message_text().lower()
    assert "some depois.lrc" in window._toast.message_text().lower()


def test_library_add_other_lrcs_button_guesses_audio_and_skips_duplicates(
    window, app, dialog, tmp_path
):
    synced = write_lrc(
        tmp_path / "Externa.lrc",
        "[ti:Externa]\n[length:00:30]\n[00:01.00]Linha um\n[00:03.00]Linha dois\n",
    )
    make_audio(tmp_path, "Externa.flac", b"audio")
    simple = write_lrc(tmp_path / "Simples.lrc", "[ti:Simples]\nSó letra\n")
    text_file = tmp_path / "notas.txt"
    text_file.write_text("não é lrc", encoding="utf-8")
    absent = tmp_path / "Sumiu.lrc"

    window._library_btn.click()
    pump(app)
    page = window._library_page

    dialog.open_multi_result = (
        [str(synced), str(simple), str(text_file), str(absent)],
        "Arquivos LRC (*.lrc)",
    )
    page.add_button().click()
    pump(app)

    assert len(dialog.open_multi_calls) == 1
    assert "*.lrc" in dialog.open_multi_calls[0][3]
    assert len(window._library) == 2
    assert window._library.get(synced).audio_name == "Externa.flac"
    assert window._library.get(simple).audio_name == ""
    assert window._library.get(text_file) is None
    assert window._toast.kind() == "success"
    assert "2 arquivos adicionados à biblioteca." in window._toast.message_text()
    assert "notas.txt" in window._toast.message_text()
    assert page.visible_paths() == [str(synced), str(simple)]
    assert page._count_label.text() == "2 arquivos"
    assert page.selected_path() == str(synced)
    assert page._preview_title.text() == "Externa"
    assert page._preview_badge.text() == "Sincronizado"
    assert page._preview_audio.full_text() == "Externa.flac"
    assert page._preview_edit.toPlainText().startswith("[ti:Externa]")
    assert page._rows[str(synced)].tags_label.isVisible() is False

    # Adding the same files again does not duplicate them.
    dialog.open_multi_result = ([str(synced), str(simple)], "Arquivos LRC (*.lrc)")
    page.add_button().click()
    pump(app)
    assert len(window._library) == 2
    assert window._toast.kind() == "info"
    assert "já estavam na biblioteca" in window._toast.message_text()

    # Cancelling the dialog changes nothing.
    window._toast.hide()
    dialog.open_multi_result = ([], "")
    page.add_button().click()
    pump(app)
    assert len(window._library) == 2
    assert not window._toast.isVisible()

    # Selecting the unsynced file shows no audio row.
    assert page.select_path(str(simple))
    pump(app)
    assert page.selected_path() == str(simple)
    assert page._preview_badge.text() == "Sem sincronia"
    assert page._preview_audio.isVisible() is False
    row = page._rows[str(simple)]
    row.clicked.emit(str(synced))
    pump(app)
    assert page.selected_path() == str(synced)


def test_library_filters_tags_and_remove(app, tmp_path):
    synced = write_lrc(
        tmp_path / "Evidências.lrc",
        "[ti:Evidências]\n[length:00:12]\n[00:01.00]Quando eu digo\n[00:03.00]É porque eu te amo\n",
    )
    make_audio(tmp_path, "Evidências.mp3", b"audio")
    rock = write_lrc(tmp_path / "Rock.lrc", "[ti:Rock]\nSó o refrão\n")
    coracao = write_lrc(
        tmp_path / "Coração.lrc",
        "[ti:Coração]\n[00:02.00]Bate forte\n",
    )

    library = Library()
    library.add(synced, audio_name="Evidências.mp3", tags=["forró"])
    library.add(rock, tags=["rock"])
    library.add(coracao, audio_name="", tags=["forró", "90s"])

    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    settings.setValue("library/entries", library.to_json())
    settings.sync()

    win = make_window(app, settings)
    try:
        win._library_btn.click()
        pump(app)
        page = win._library_page
        assert page.visible_paths() == [str(synced), str(rock), str(coracao)]
        assert page._count_label.text() == "3 arquivos"
        assert page.selected_path() == str(synced)
        assert page._preview_title.text() == "Evidências"
        assert page._preview_audio.full_text() == "Evidências.mp3"
        assert page._tags_edit.text() == "forró"
        assert page._rows[str(synced)].tags_label.full_text() == "#forró"
        assert not page._clear_filters_btn.isVisible()

        # Tag combo lists every unique tag.
        tag_values = [
            page._tag_combo.itemData(i) for i in range(page._tag_combo.count())
        ]
        assert tag_values == ["", "90s", "forró", "rock"]

        # Accent-insensitive search by title/lyrics.
        page._search.setText("evidencias")
        pump(app)
        assert page.visible_paths() == [str(synced)]
        assert page._count_label.text() == "1 de 3 arquivos"
        assert page._clear_filters_btn.isVisible()
        assert page.selected_path() == str(synced)

        page._search.setText("refrão")
        pump(app)
        assert page.visible_paths() == [str(rock)]
        assert page.selected_path() == str(rock)
        assert page._preview_badge.text() == "Sem sincronia"
        assert page._preview_audio.isVisible() is False

        page._search.setText("não existe xyz")
        pump(app)
        assert page.visible_paths() == []
        assert page._list_stack.currentIndex() == 2
        assert page._count_label.text() == "0 de 3 arquivos"
        assert page.selected_path() == ""
        assert page._preview_stack.currentIndex() == 0
        assert page._placeholder_title.text() == "Selecione um arquivo"

        # Clearing filters via the no-results button restores all files.
        page._no_results_clear_btn.click()
        pump(app)
        assert page._search.text() == ""
        assert page.visible_paths() == [str(synced), str(rock), str(coracao)]
        assert not page._clear_filters_btn.isVisible()

        # Status filter.
        page._status_combo.setCurrentIndex(1)  # Sincronizados
        pump(app)
        assert page.visible_paths() == [str(synced), str(coracao)]
        assert "Sincronizado" == page._preview_badge.text()
        page._status_combo.setCurrentIndex(2)  # Sem sincronia
        pump(app)
        assert page.visible_paths() == [str(rock)]
        assert page._preview_badge.text() == "Sem sincronia"
        page._status_combo.setCurrentIndex(0)
        pump(app)
        assert page.visible_paths() == [str(synced), str(rock), str(coracao)]

        # Tag filter. Entries without an audio name say so in the preview.
        index_90s = page._tag_combo.findData("90s")
        page._tag_combo.setCurrentIndex(index_90s)
        pump(app)
        assert page.visible_paths() == [str(coracao)]
        assert page._preview_audio.full_text() == "Não informado"
        assert page._rows[str(coracao)].badge.text() == "Sincronizado"
        page._tag_combo.setCurrentIndex(page._tag_combo.findData("forró"))
        pump(app)
        assert page.visible_paths() == [str(synced), str(coracao)]
        page._clear_filters_btn.click()
        pump(app)
        assert page.visible_paths() == [str(synced), str(rock), str(coracao)]

        # Editing tags on the selected file updates model, list, combo and settings.
        assert page.select_path(str(rock))
        page._tags_edit.setText("rock, anos 80, #Rock")
        page._tags_apply_btn.click()
        pump(app)
        assert win._library.get(rock).tags == ["rock", "anos 80"]
        assert page._selected_path == str(rock)
        assert page._tags_edit.text() == "rock, anos 80"
        assert page._rows[str(rock)].tags_label.full_text() == "#rock  #anos 80"
        tag_values = [
            page._tag_combo.itemData(i) for i in range(page._tag_combo.count())
        ]
        assert "anos 80" in tag_values
        saved = win._settings.value("library/entries")
        assert "anos 80" in saved

        # Removing via the row button deletes only the library entry, not the file.
        page._rows[str(rock)].remove_button.click()
        pump(app)
        assert len(win._library) == 2
        assert win._library.get(rock) is None
        assert rock.exists()
        assert page.visible_paths() == [str(synced), str(coracao)]
        assert win._toast.kind() == "info"
        assert "Rock.lrc" in win._toast.message_text()
        assert "saiu da biblioteca" in win._toast.message_text()
        assert "Rock.lrc" not in win._settings.value("library/entries")
        tag_values = [
            page._tag_combo.itemData(i) for i in range(page._tag_combo.count())
        ]
        assert "anos 80" not in tag_values
        assert "rock" not in tag_values

        # Removing via the preview button also updates the screen.
        assert page.select_path(str(coracao))
        page._remove_btn.click()
        pump(app)
        assert len(win._library) == 1
        assert coracao.exists()
        assert page.visible_paths() == [str(synced)]
        assert page.selected_path() == str(synced)
    finally:
        win.close()
        pump(app)


# ---------------------------------------------------------------------------
# Editing existing library files in the Studio
# ---------------------------------------------------------------------------
def open_edit_from_library(window: MainWindow, app: QApplication, path: Path) -> None:
    window._library_btn.click()
    pump(app)
    page = window._library_page
    assert page.select_path(str(path))
    pump(app)
    assert page.edit_button().isEnabled()
    page.edit_button().click()
    pump(app)


def test_library_edit_opens_synced_lrc_with_marks_and_linked_audio(window, app, tmp_path):
    lrc = write_lrc(
        tmp_path / "Externa.lrc",
        "[ti:Externa]\n"
        "[ar:Artista]\n"
        "[length:00:12]\n"
        "[00:01.00]Linha um\n"
        "[00:03.00]Linha dois\n"
        "[00:05.00]Linha três\n",
    )
    audio = make_audio(tmp_path, "Externa.mp3")
    window._library.add(lrc, audio_name="Externa.mp3", audio_path=audio, tags=["forró"])
    window._persist_library()

    open_edit_from_library(window, app, lrc)

    assert window.current_page() == "studio"
    assert window.editing_path() == str(lrc)
    assert window.mode() == MODE_SYNCED
    assert window._title_edit.text() == "Externa"
    assert window._lyrics_edit.toPlainText() == "Linha um\nLinha dois\nLinha três"
    assert window._session.times == (1000, 3000, 5000)
    assert window._verse_list.row_states() == ["done", "done", "done"]
    assert window._player.loaded == [str(audio.resolve())]
    assert window._audio_path == str(audio.resolve())
    assert window._audio_ok is True
    assert window._audio_card.state() == "loaded"
    assert window._audio_card._name.full_text() == "Externa.mp3"
    assert window._total_time.text() == "00:12"
    assert not window._mark_btn.isEnabled()
    assert "Clique em um verso" in window._sync_hint.text()
    assert window._sync_hint.property("tone") == "success"
    assert window._save_button.text() == "Salvar alterações"
    assert window._music_eyebrow.text() == "EDITANDO ARQUIVO"
    assert window._new_file_btn.isVisible()
    assert window._toast.kind() == "info"
    assert "Editando “Externa.lrc”" in window._toast.message_text()
    assert window._library.get(lrc).tags == ["forró"]


def test_edit_synced_lrc_without_audio_links_audio_and_keeps_marks(
    window, app, dialog, tmp_path
):
    lrc = write_lrc(
        tmp_path / "Sem audio.lrc",
        "[ti:Sem áudio]\n"
        "[00:01.00]Primeira\n"
        "[00:04.00]Segunda\n"
        "[00:08.00]Terceira\n",
    )
    window._library.add(lrc, tags=["manual"])
    window._persist_library()
    open_edit_from_library(window, app, lrc)

    assert window._audio_path == ""
    assert window._audio_card.state() == "empty"
    assert window._player.loaded == []
    assert window._session.times == (1000, 4000, 8000)
    assert window._verse_list.row_states() == ["done", "done", "done"]
    assert "Escolha o arquivo de áudio para ouvir e ajustar a sincronia." == window._sync_hint.text()

    audio = make_audio(tmp_path, "Musica Boa.mp3")
    dialog.open_result = (str(audio), "Arquivos de áudio (*.mp3)")
    window._audio_card.choose_button().click()
    pump(app)

    assert window._audio_path == str(audio.resolve())
    assert window._player.loaded[-1] == str(audio.resolve())
    assert window._audio_ok is True
    assert window._audio_card.state() == "loaded"
    # Linking the audio must not reset the marks loaded from the file.
    assert window._session.times == (1000, 4000, 8000)
    assert window._verse_list.row_states() == ["done", "done", "done"]
    assert window._toast.kind() == "info"
    assert "marcações existentes foram mantidas" in window._toast.message_text()

    entry = window._library.get(lrc)
    assert entry is not None
    assert entry.audio_name == "Musica Boa.mp3"
    assert entry.audio_path == str(audio.resolve())
    assert entry.tags == ["manual"]
    persisted = Library.from_json(window._settings.value("library/entries"))
    assert persisted.get(lrc).audio_path == str(audio.resolve())

    # Returning to the library shows the new link; editing again auto-loads it.
    window._library_btn.click()
    pump(app)
    page = window._library_page
    assert page._preview_audio.full_text() == "Musica Boa.mp3"
    assert "Musica Boa.mp3" in page._rows[str(lrc)].meta_label.full_text()
    page.edit_button().click()
    pump(app)
    assert window.current_page() == "studio"
    assert window._player.loaded[-1] == str(audio.resolve())
    assert window._session.times == (1000, 4000, 8000)


def test_edit_synced_lrc_remarcar_one_verse_and_save_same_file(
    window, app, dialog, tmp_path
):
    original = (
        "[ti:Externa]\n"
        "[ar:Artista]\n"
        "[length:00:12]\n"
        "[00:01.00]Linha um\n"
        "[00:03.00]Linha dois\n"
        "[00:05.00]Linha três\n"
    )
    lrc = write_lrc(tmp_path / "Externa.lrc", original)
    audio = make_audio(tmp_path, "Externa.mp3")
    window._library.add(lrc, audio_name="Externa.mp3", audio_path=audio, tags=["favorita"])
    window._persist_library()
    open_edit_from_library(window, app, lrc)

    rows = window._verse_list.rows()
    rows[1].clicked.emit(1)
    pump(app)
    assert window._selected_verse_index == 1
    assert window._verse_list.selected_index() == 1
    assert window._remarcar_btn.isEnabled()
    assert window._mark_btn.isEnabled()
    assert window._mark_btn.text().startswith("Remarcar verso 2")
    assert "Verso 2 selecionado" in window._sync_hint.text()

    window._player.emit_position(3500)
    pump(app)
    window._mark_next()  # same as pressing Space with a verse selected
    pump(app)
    assert window._session.times == (1000, 3500, 5000)
    assert [row.time_ms for row in window._verse_list.rows()] == [1000, 3500, 5000]
    assert window._verse_list.row_states() == ["done", "done", "done"]
    assert window._selected_verse_index == 1
    assert window._toast.kind() == "success"
    assert "Verso 2 remarcado em 00:03.50" in window._toast.message_text()

    # A time that would break the order is blocked and explained.
    window._player.emit_position(500)
    pump(app)
    assert not window._mark_btn.isEnabled()
    assert window._sync_hint.property("tone") == "danger"
    assert "anterior ao verso anterior" in window._sync_hint.text()
    window._mark_next()
    pump(app)
    assert window._session.times == (1000, 3500, 5000)
    assert window._toast.kind() == "error"
    assert "anterior ao verso anterior" in window._toast.message_text()

    window._player.emit_position(6000)
    pump(app)
    assert not window._mark_btn.isEnabled()
    assert "posterior ao próximo verso" in window._sync_hint.text()

    window._player.emit_position(4200)
    pump(app)
    assert window._mark_btn.isEnabled()
    window._mark_btn.click()
    pump(app)
    assert window._session.times == (1000, 4200, 5000)

    # Clicking the selected verse again clears the selection.
    window._verse_list.rows()[1].clicked.emit(1)
    pump(app)
    assert window._selected_verse_index is None
    assert window._verse_list.selected_index() is None
    assert not window._remarcar_btn.isEnabled()
    assert not window._mark_btn.isEnabled()
    assert window._mark_btn.text() == "Marcar verso"

    # Saving edits the same file in place and does not open the Save dialog.
    window._toast.hide()
    window._save()
    pump(app)
    assert dialog.save_calls == []
    assert lrc.read_text(encoding="utf-8") == (
        "[ti:Externa]\n"
        "[ar:Artista]\n"
        "[length:00:12]\n"
        "[00:01.00]Linha um\n"
        "[00:04.20]Linha dois\n"
        "[00:05.00]Linha três\n"
    )
    assert len(window._library) == 1
    entry = window._library.get(lrc)
    assert entry is not None
    assert entry.tags == ["favorita"]
    assert entry.audio_name == "Externa.mp3"
    assert entry.audio_path == str(audio.resolve())
    assert window._editing_path == str(lrc)
    assert window._save_button.text() == "Salvar alterações"
    assert window._toast.kind() == "success"
    assert "“Externa.lrc” atualizado com sucesso." == window._toast.message_text()


def test_edit_synced_lrc_remarcar_from_selected_keeps_earlier_marks(
    window, app, tmp_path
):
    lrc = write_lrc(
        tmp_path / "Trecho.lrc",
        "[ti:Trecho]\n"
        "[length:00:12]\n"
        "[00:01.00]Um\n"
        "[00:03.00]Dois\n"
        "[00:05.00]Três\n"
        "[00:07.00]Quatro\n",
    )
    audio = make_audio(tmp_path, "Trecho.wav")
    window._library.add(lrc, audio_name="Trecho.wav", audio_path=audio)
    open_edit_from_library(window, app, lrc)

    window._verse_list.rows()[2].clicked.emit(2)
    pump(app)
    assert window._selected_verse_index == 2
    assert window._remarcar_btn.isEnabled()
    window._remarcar_btn.click()
    pump(app)

    # Earlier verses keep their times; the selected verse and following ones wait.
    assert window._session.times == (1000, 3000)
    assert window._verse_list.row_states() == ["done", "done", "current", "pending"]
    assert window._progress_label.text() == "2 de 4 marcados"
    assert window._selected_verse_index is None
    assert not window._remarcar_btn.isEnabled()
    assert window._mark_btn.isEnabled()
    assert window._mark_btn.text().startswith("Marcar verso")
    # The audio jumps to where the selected verse used to start.
    assert window._player.position() == 5000
    assert window._toast.kind() == "info"
    assert "verso 3 em diante" in window._toast.message_text()
    assert "anteriores foram mantidos" in window._toast.message_text()

    window._player.emit_position(5200)
    pump(app)
    window._mark_next()
    window._player.emit_position(7100)
    pump(app)
    window._mark_next()
    pump(app)
    assert window._session.times == (1000, 3000, 5200, 7100)
    assert window._session.is_complete

    # Saving keeps all four final timestamps.
    window._save()
    pump(app)
    assert lrc.read_text(encoding="utf-8") == (
        "[ti:Trecho]\n"
        "[length:00:12]\n"
        "[00:01.00]Um\n"
        "[00:03.00]Dois\n"
        "[00:05.20]Três\n"
        "[00:07.10]Quatro\n"
    )


def test_edit_unsynced_lrc_can_add_synchronization_in_place(
    window, app, dialog, tmp_path
):
    lrc = write_lrc(
        tmp_path / "Simples.lrc",
        "[ti:Simples]\n[ar:Artista]\nLinha um\nLinha dois\n",
    )
    window._library.add(lrc, tags=["forró"])
    window._persist_library()
    open_edit_from_library(window, app, lrc)

    assert window.mode() == MODE_UNSYNCED
    assert window.editing_path() == str(lrc)
    assert window._title_edit.text() == "Simples"
    assert window._lyrics_edit.toPlainText() == "Linha um\nLinha dois"
    assert window._audio_path == ""
    assert window._save_button.text() == "Salvar alterações"

    # Add synchronization to the existing unsynced file.
    window._mode_switch._buttons["synced"].click()
    pump(app)
    assert window.mode() == MODE_SYNCED
    assert window._verse_list.row_states() == ["current", "pending"]
    assert not window._mark_btn.isEnabled()
    assert "Escolha um arquivo de áudio" in window._sync_hint.text()

    audio = make_audio(tmp_path, "Simples.mp3")
    dialog.open_result = (str(audio), "Arquivos de áudio (*.mp3)")
    window._audio_card.choose_button().click()
    pump(app)
    assert window._session.times == ()
    assert window._title_edit.text() == "Simples"  # automatic title is off while editing

    window._player.emit_position(1000)
    pump(app)
    window._mark_next()
    window._player.emit_position(2500)
    pump(app)
    window._mark_next()
    pump(app)
    assert window._session.times == (1000, 2500)
    assert window._session.is_complete

    window._save()
    pump(app)
    assert dialog.save_calls == []
    assert lrc.read_text(encoding="utf-8") == (
        "[ti:Simples]\n"
        "[ar:Artista]\n"
        "[length:00:12]\n"
        "[00:01.00]Linha um\n"
        "[00:02.50]Linha dois\n"
    )
    entry = window._library.get(lrc)
    assert entry is not None
    assert entry.tags == ["forró"]
    assert entry.audio_name == "Simples.mp3"
    assert entry.audio_path == str(audio.resolve())
    assert "atualizado com sucesso" in window._toast.message_text()

    window._library_btn.click()
    pump(app)
    page = window._library_page
    assert page._preview_badge.text() == "Sincronizado"
    assert page._preview_audio.full_text() == "Simples.mp3"
    assert page._preview_edit.toPlainText().startswith("[ti:Simples]\n[ar:Artista]")


def test_edit_synced_lrc_without_audio_preserves_times_length_and_metadata(
    window, app, dialog, tmp_path
):
    lrc = write_lrc(
        tmp_path / "SemAudio.lrc",
        "[ti:Original]\n"
        "[ar:Artista]\n"
        "[al:Álbum]\n"
        "[length:03:12]\n"
        "[00:01.00]Um\n"
        "[00:04.00]Dois\n"
        "[00:09.00]Três\n",
    )
    window._library.add(lrc, tags=["guardada"])
    window._persist_library()
    open_edit_from_library(window, app, lrc)

    assert window._audio_path == ""
    assert window._session.times == (1000, 4000, 9000)
    assert window._verse_list.row_states() == ["done", "done", "done"]
    assert window._loaded_length_ms == 192_000

    # Changing lyrics of existing lines keeps every mark aligned by position.
    window._toast.hide()
    window._title_edit.setText("Editada")
    window._lyrics_edit.setPlainText("Um novo\nDois\nTrês")
    pump(app)
    assert window._session.times == (1000, 4000, 9000)
    assert window._verse_list.row_states() == ["done", "done", "done"]
    assert not window._toast.isVisible()  # no "marks were reset" warning

    # Complete marks from the file can be saved even without an audio link.
    window._save()
    pump(app)
    assert dialog.save_calls == []
    assert lrc.read_text(encoding="utf-8") == (
        "[ti:Editada]\n"
        "[ar:Artista]\n"
        "[al:Álbum]\n"
        "[length:03:12]\n"
        "[00:01.00]Um novo\n"
        "[00:04.00]Dois\n"
        "[00:09.00]Três\n"
    )
    entry = window._library.get(lrc)
    assert entry is not None
    assert entry.tags == ["guardada"]
    assert entry.audio_name == ""
    assert entry.audio_path == ""
    assert window._toast.kind() == "success"
    assert "atualizado com sucesso" in window._toast.message_text()


def test_edit_synced_lrc_lyrics_and_audio_changes_keep_marks(
    window, app, tmp_path
):
    lrc = write_lrc(
        tmp_path / "Cancao.lrc",
        "[ti:Canção]\n"
        "[length:00:12]\n"
        "[00:01.00]Um\n"
        "[00:03.00]Dois\n"
        "[00:05.00]Três\n",
    )
    first = make_audio(tmp_path, "Cancao.mp3")
    window._library.add(lrc, audio_name="Cancao.mp3", audio_path=first)
    open_edit_from_library(window, app, lrc)

    window._toast.hide()
    window._lyrics_edit.setPlainText("Um\nDois alterado\nTrês\nQuatro")
    pump(app)
    assert window._session.times == (1000, 3000, 5000)
    assert window._verse_list.row_states() == ["done", "done", "done", "current"]
    assert not window._toast.isVisible()  # marks were not reset

    second = make_audio(tmp_path, "Outra.wav", b"outro audio")
    window._player._duration = 20_000
    window._load_audio(str(second))
    pump(app)
    assert window._session.times == (1000, 3000, 5000)
    assert window._verse_list.row_states() == ["done", "done", "done", "current"]
    assert window._toast.kind() == "info"
    assert "marcações existentes foram mantidas" in window._toast.message_text()
    assert window._library.get(lrc).audio_name == "Outra.wav"
    assert window._library.get(lrc).audio_path == str(second.resolve())

    window._player.emit_position(6500)
    pump(app)
    window._mark_next()
    pump(app)
    assert window._session.times == (1000, 3000, 5000, 6500)
    window._save()
    pump(app)
    assert lrc.read_text(encoding="utf-8") == (
        "[ti:Canção]\n"
        "[length:00:20]\n"
        "[00:01.00]Um\n"
        "[00:03.00]Dois alterado\n"
        "[00:05.00]Três\n"
        "[00:06.50]Quatro\n"
    )


def test_new_file_button_leaves_edit_mode_and_saves_as_new_file(
    window, app, dialog, tmp_path
):
    lrc = write_lrc(
        tmp_path / "Existente.lrc",
        "[ti:Existente]\n[00:01.00]Uma linha\n",
    )
    audio = make_audio(tmp_path, "Existente.mp3")
    original = lrc.read_text(encoding="utf-8")
    window._library.add(lrc, audio_name="Existente.mp3", audio_path=audio)
    open_edit_from_library(window, app, lrc)
    assert window.editing_path() == str(lrc)

    window._new_file_btn.click()
    pump(app)
    assert window.editing_path() == ""
    assert window.mode() == MODE_UNSYNCED
    assert window._title_edit.text() == ""
    assert window._lyrics_edit.toPlainText() == ""
    assert window._audio_path == ""
    assert window._audio_card.state() == "empty"
    assert window._verse_list.showing_empty()
    assert not window._new_file_btn.isVisible()
    assert window._music_eyebrow.text() == "A MÚSICA"
    assert window._save_button.text() == "Salvar .lrc"
    assert lrc.read_text(encoding="utf-8") == original

    # Saving now asks for a new path and does not touch the old file.
    out = tmp_path / "saida"
    out.mkdir()
    window._title_edit.setText("Nova")
    window._lyrics_edit.setPlainText("Primeira\nSegunda")
    dialog.save_result = (str(out / "Nova"), "Arquivo LRC (*.lrc)")
    window._save()
    pump(app)
    assert len(dialog.save_calls) == 1
    assert (out / "Nova.lrc").exists()
    assert lrc.read_text(encoding="utf-8") == original
    assert window._toast.kind() == "success"
    assert "salvo com sucesso" in window._toast.message_text()


# ---------------------------------------------------------------------------
# Appearance and accessibility
# ---------------------------------------------------------------------------
def test_appearance_settings_apply_live_and_persist(window, app, tmp_path):
    custom = AppearanceSettings(
        ui_font_size=20,
        editor_font_size=26,
        reader_font_size=32,
        preview_font_size=21,
        background="#000000",
        surface="#101010",
        field="#050505",
        border="#444444",
        text="#FFFFFF",
        muted="#BBBBBB",
        accent="#FFD43B",
        editor_background="#010203",
        editor_text="#FEDCBA",
        reader_background="#070707",
        reader_pending_text="#CCCCCC",
        reader_current_text="#FFFF00",
        reader_done_text="#AAFFAA",
        reader_current_background="#112233",
        reader_selected_background="#123456",
        reader_accent="#FF8800",
        reader_done_accent="#00FFCC",
        preview_background="#040506",
        preview_text="#ABCDEF",
    )
    before_icon = window._library_btn.icon().cacheKey()
    window.apply_appearance(custom)
    pump(app)

    assert window.appearance() == custom
    assert window._appearance_btn.text() == "Aparência"
    sheet = app.styleSheet()
    assert "font-size: 26px" in sheet
    assert "font-size: 32px" in sheet
    for color in (
        "#010203",
        "#FEDCBA",
        "#070707",
        "#112233",
        "#123456",
        "#FF8800",
        "#00FFCC",
        "#040506",
        "#ABCDEF",
    ):
        assert color in sheet
    assert app.palette().window().color().name().upper() == "#000000"
    assert app.font().pixelSize() == 20
    window._lyrics_edit.ensurePolished()
    window._preview_edit.ensurePolished()
    assert window._lyrics_edit.font().pixelSize() == 26
    assert window._preview_edit.font().pixelSize() == 21
    assert window._library_btn.icon().cacheKey() != before_icon

    scale = 20 / 13
    assert window._current_time.minimumWidth() == round(70 * scale)
    assert window._current_time.maximumWidth() == round(70 * scale)
    assert window._play_btn.minimumWidth() == round(54 * scale)
    assert window._play_btn.maximumWidth() == round(54 * scale)

    window._title_edit.setText("Teste")
    window._lyrics_edit.setPlainText("Primeiro verso\nSegundo verso\nTerceiro verso")
    window._mode_switch._buttons["synced"].click()
    pump(app)
    rows = window._verse_list.rows()
    assert len(rows) == 3
    assert rows[0]._time.maximumWidth() == round(32 * 5.2)
    assert rows[0]._marker.maximumWidth() == 32
    assert rows[0].layout().contentsMargins().top() >= 20

    stored = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    assert AppearanceSettings.from_json(stored.value("appearance/settings")) == custom

    # A fresh window restores the saved appearance before building its widgets.
    second = MainWindow(player=FakePlayer(), settings=stored)
    try:
        second.show()
        pump(app)
        assert second.appearance() == custom
        assert second._lyrics_edit.font().pixelSize() == 26
    finally:
        second.close()
        pump(app)

    window.apply_appearance(AppearanceSettings())
    pump(app)


def test_appearance_dialog_controls_previews_and_presets(window, app):
    dialog = mw.AppearanceDialog(AppearanceSettings(), window)
    emitted: list[AppearanceSettings] = []
    dialog.previewRequested.connect(emitted.append)

    assert [
        dialog._tabs.tabText(index) for index in range(dialog._tabs.count())
    ] == ["Geral", "Editor de letras", "Leitor de letras", "Prévia .lrc"]

    dialog._spins["reader_font_size"].setValue(34)
    assert dialog.appearance().reader_font_size == 34
    assert dialog._sliders["reader_font_size"].value() == 34
    assert emitted[-1].reader_font_size == 34

    dialog._sliders["editor_font_size"].setValue(23)
    assert dialog.appearance().editor_font_size == 23
    assert dialog._spins["editor_font_size"].value() == 23

    color_button = dialog._color_buttons["reader_accent"]
    color_button.set_color("#12ab34", emit=True)
    assert dialog.appearance().reader_accent == "#12AB34"
    assert color_button.color() == "#12AB34"
    assert emitted[-1].reader_accent == "#12AB34"
    assert any(
        "#12AB34" in entry["marker"].styleSheet()
        for entry in dialog._reader_preview_rows
    )

    dialog._apply_preset("large")
    assert dialog.appearance().ui_font_size == 20
    assert dialog.appearance().editor_font_size == 26
    assert dialog.appearance().reader_font_size == 32
    assert dialog.appearance().preview_font_size == 21
    assert dialog._spins["reader_font_size"].value() == 32
    assert dialog._sliders["ui_font_size"].value() == 20
    assert emitted[-1] == dialog.appearance()
    assert any(
        "font-size: 32px" in entry["text"].styleSheet()
        for entry in dialog._reader_preview_rows
    )
    assert "font-size: 26px" in dialog._editor_sample.styleSheet()
    assert "font-size: 21px" in dialog._preview_sample.styleSheet()

    dialog._restore_btn.click()
    assert dialog.appearance() == AppearanceSettings()
    assert dialog._spins["ui_font_size"].value() == 13
    assert emitted[-1] == AppearanceSettings()
    dialog.close()


def test_open_appearance_dialog_cancel_restores_and_apply_persists(
    window, app, monkeypatch
):
    original = window.appearance()
    seen_live: list[AppearanceSettings] = []

    def cancel_exec(dialog):
        dialog._apply_preset("light")
        seen_live.append(window.appearance())
        assert window.appearance().background == "#EEF2F8"
        assert "#eef2f8" in app.styleSheet().lower()
        dialog.reject()
        return 0

    monkeypatch.setattr(mw.AppearanceDialog, "exec", cancel_exec)
    window._open_appearance_dialog()
    pump(app)
    assert seen_live and seen_live[0].background == "#EEF2F8"
    assert window.appearance() == original

    def apply_exec(dialog):
        dialog._spins["reader_font_size"].setValue(30)
        dialog._color_buttons["reader_current_text"].set_color("#FF00AA", emit=True)
        assert window.appearance().reader_font_size == 30
        dialog.accept()
        return 0

    monkeypatch.setattr(mw.AppearanceDialog, "exec", apply_exec)
    window._open_appearance_dialog()
    pump(app)
    saved = window.appearance()
    assert saved.reader_font_size == 30
    assert saved.reader_current_text == "#FF00AA"
    assert saved.ui_font_size == 13
    stored = AppearanceSettings.from_json(
        window._settings.value("appearance/settings")
    )
    assert stored == saved
    assert window._toast.kind() == "success"
    assert "Aparência atualizada" in window._toast.message_text()

    window.apply_appearance(AppearanceSettings())
    pump(app)
