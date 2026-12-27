"""LRC Studio main window."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QEvent, QSettings, QSize, QStandardPaths, QTimer, QUrl, Qt
from PySide6.QtGui import (
    QCloseEvent,
    QDesktopServices,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDropEvent,
    QGuiApplication,
    QKeyEvent,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..core import (
    AppearanceSettings,
    Library,
    SyncError,
    SyncSession,
    build_synced,
    build_unsynced,
    ensure_lrc_extension,
    filename_for_title,
    format_clock,
    guess_audio_name,
    inspect_lrc,
    parse_lrc_document,
    read_lrc_text,
    save_lrc,
    split_lyrics,
    title_for_tag,
)
from . import theme
from .appearance_dialog import AppearanceDialog
from .audio import (
    AUDIO_FILE_FILTER,
    SUPPORTED_AUDIO_EXTENSIONS,
    AudioPlayer,
    is_supported_audio,
)
from .audio_card import AudioCard
from .icons import icon
from .library_page import LibraryPage
from .logo import LogoMark, make_app_icon
from .theme import apply_theme, repolish
from .verse_list import VerseList
from .widgets import (
    ClickableLabel,
    ModeSwitch,
    SeekSlider,
    Toast,
    ToggleSwitch,
    make_button,
    make_key_hint,
    make_round_button,
    refresh_icons,
    refresh_pixmaps,
    set_button_icon,
    set_dynamic_property,
    set_label_pixmap,
)

MODE_UNSYNCED = "unsynced"
MODE_SYNCED = "synced"
PAGE_STUDIO = "studio"
PAGE_LIBRARY = "library"
SPEED_OPTIONS: tuple[tuple[str, float], ...] = (
    ("0,75x", 0.75),
    ("1,0x", 1.0),
    ("1,25x", 1.25),
    ("1,5x", 1.5),
)
DEFAULT_SPEED_INDEX = 1

_TEXT_INPUT_TYPES = (QLineEdit, QPlainTextEdit, QTextEdit, QAbstractSpinBox)


class MainWindow(QMainWindow):
    def __init__(
        self,
        *,
        player: AudioPlayer | None = None,
        settings: QSettings | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("LRC Studio")
        self.setWindowIcon(make_app_icon())
        self.resize(1240, 840)
        self.setMinimumSize(1040, 720)
        self.setAcceptDrops(True)

        # State -----------------------------------------------------------
        self._page = PAGE_STUDIO
        self._mode = MODE_UNSYNCED
        self._lines: list[str] = []
        self._session: SyncSession | None = None
        self._title_from_audio = False
        self._audio_path = ""
        self._audio_ok = False
        self._duration_ms = 0
        self._position_ms = 0
        self._ended = False
        self._started = False
        self._shutting_down = False
        self._copy_token = 0
        self._last_saved_path = ""
        self._editing_path = ""
        self._editing_metadata: list[tuple[str, str]] = []
        self._loaded_length_ms = 0
        self._selected_verse_index: int | None = None

        self._settings = settings or QSettings("LRC Studio", "LRC Studio")
        self._last_dir = self._setting_str("last_dir")
        self._audio_dir = self._setting_str("last_audio_dir")

        # Appearance: load and apply before building widgets so icons and metrics
        # are created with the saved palette and font sizes.
        self._appearance = AppearanceSettings.from_json(
            self._settings.value("appearance/settings", "")
        )
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, self._appearance)

        # Library: load persisted paths and drop any file that no longer exists.
        self._library = Library.from_json(self._setting_str("library/entries"))
        self._missing_on_start = self._library.prune_missing()
        if self._missing_on_start:
            self._settings.setValue("library/entries", self._library.to_json())

        self._player = player or AudioPlayer(self)

        # UI --------------------------------------------------------------
        self._build_ui()
        self._wire_signals()
        self._right_stack.setCurrentIndex(0)
        self._audio_card.setVisible(False)
        self._mode_switch.set_mode(MODE_UNSYNCED)
        self._refresh_preview()
        self._refresh_sync_controls()
        self._apply_appearance_metrics()

        if self._missing_on_start:
            missing = list(self._missing_on_start)
            QTimer.singleShot(0, lambda: self._notify_missing_files(missing))

        if app is not None:
            app.installEventFilter(self)
        self._title_edit.setFocus(Qt.FocusReason.OtherFocusReason)

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("root")
        self.setCentralWidget(central)
        self._central = central

        root = QVBoxLayout(central)
        root.setContentsMargins(28, 22, 28, 24)
        root.setSpacing(18)
        root.addLayout(self._build_header())

        self._page_stack = QStackedWidget(central)
        self._page_stack.setObjectName("pageStack")
        self._page_stack.addWidget(self._build_studio_page())
        self._library_page = LibraryPage(self._library, central)
        self._page_stack.addWidget(self._library_page)
        root.addWidget(self._page_stack, 1)

        self._toast = Toast(central)

    def _build_studio_page(self) -> QWidget:
        page = QWidget(self)
        page.setObjectName("studioPage")
        body = QHBoxLayout(page)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(18)
        body.addWidget(self._build_left_card(), 42)

        self._right_stack = QStackedWidget(page)
        self._right_stack.setObjectName("contentStack")
        self._right_stack.addWidget(self._build_unsynced_page())
        self._right_stack.addWidget(self._build_synced_page())
        body.addWidget(self._right_stack, 58)
        return page

    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(14)

        brand = QWidget(self)
        brand_layout = QHBoxLayout(brand)
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(12)
        brand_layout.addWidget(LogoMark(44, brand), 0, Qt.AlignmentFlag.AlignVCenter)

        brand_text = QVBoxLayout()
        brand_text.setContentsMargins(0, 0, 0, 0)
        brand_text.setSpacing(0)
        name = QLabel("LRC Studio", brand)
        name.setObjectName("brandName")
        tagline = QLabel("Letras .lrc simples ou sincronizadas, direto no seu computador.", brand)
        tagline.setObjectName("brandTagline")
        brand_text.addWidget(name)
        brand_text.addWidget(tagline)
        brand_layout.addLayout(brand_text)
        header.addWidget(brand, 1)

        self._mode_switch = ModeSwitch(
            (("Sem sincronia", MODE_UNSYNCED), ("Sincronizado", MODE_SYNCED)),
            self,
        )
        self._mode_switch.setAccessibleName("Modo do arquivo LRC")
        header.addWidget(self._mode_switch, 0, Qt.AlignmentFlag.AlignVCenter)

        right = QWidget(self)
        right_layout = QHBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)
        right_layout.addStretch(1)
        self._appearance_btn = make_button(
            "Aparência", "ghost", "palette", icon_size=16, parent=right
        )
        self._appearance_btn.setToolTip(
            "Personalizar tamanhos de fonte e cores da interface, das letras e do leitor"
        )
        self._appearance_btn.setAccessibleName("Abrir configurações de aparência")
        right_layout.addWidget(self._appearance_btn)
        self._library_btn = make_button(
            "Ir para biblioteca", "secondary", "library", icon_size=16, parent=right
        )
        self._library_btn.setToolTip("Abrir a biblioteca de arquivos .lrc salvos")
        self._library_btn.setAccessibleName("Ir para biblioteca")
        right_layout.addWidget(self._library_btn)
        self._save_button = make_button("Salvar .lrc", "primary", "save", icon_size=17, parent=right)
        self._save_button.setToolTip("Salvar o arquivo .lrc no computador")
        self._save_button.setAccessibleName("Salvar arquivo .lrc")
        right_layout.addWidget(self._save_button)
        header.addWidget(right, 1)

        return header

    def _build_left_card(self) -> QFrame:
        card = QFrame(self)
        card.setObjectName("card")
        card.setMinimumWidth(360)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(0)

        eyebrow_row = QHBoxLayout()
        eyebrow_row.setContentsMargins(0, 0, 0, 0)
        eyebrow_row.setSpacing(8)
        self._music_eyebrow = QLabel("A MÚSICA", card)
        self._music_eyebrow.setObjectName("eyebrow")
        eyebrow_row.addWidget(self._music_eyebrow)
        eyebrow_row.addStretch(1)
        self._new_file_btn = make_button(
            "Novo arquivo",
            "ghost",
            "plus",
            icon_size=12,
            compact=True,
            parent=card,
        )
        self._new_file_btn.setToolTip(
            "Começar um novo .lrc em branco sem alterar o arquivo que está sendo editado"
        )
        self._new_file_btn.setAccessibleName("Começar um novo arquivo em branco")
        self._new_file_btn.setVisible(False)
        eyebrow_row.addWidget(self._new_file_btn)
        layout.addLayout(eyebrow_row)
        layout.addSpacing(12)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(7)
        title_label = QLabel("Título da música", card)
        title_label.setObjectName("fieldLabel")
        title_row.addWidget(title_label)
        title_row.addStretch(1)

        toggle_tooltip = "Usar o nome do arquivo de áudio como título da música"
        self._auto_title_label = ClickableLabel("Usar nome do áudio", card)
        self._auto_title_label.setObjectName("toggleLabel")
        self._auto_title_label.setToolTip(toggle_tooltip)
        self._auto_title_label.setVisible(False)  # only shown in synchronized mode
        title_row.addWidget(self._auto_title_label)
        self._auto_title_switch = ToggleSwitch(card)
        self._auto_title_switch.setAccessibleName(toggle_tooltip)
        self._auto_title_switch.setToolTip(toggle_tooltip)
        self._auto_title_switch.setVisible(False)  # only shown in synchronized mode
        title_row.addWidget(self._auto_title_switch)
        layout.addLayout(title_row)
        layout.addSpacing(6)

        self._title_edit = QLineEdit(card)
        self._title_edit.setPlaceholderText("Ex.: Evidências")
        self._title_edit.setMaxLength(120)
        self._title_edit.setClearButtonEnabled(True)
        self._title_edit.setAccessibleName("Título da música")
        self._title_edit.setProperty("invalid", False)
        self._title_edit.setProperty("autoTitle", False)
        self._title_auto_action = self._title_edit.addAction(
            icon("music", theme.tone_color("accent"), 14),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self._title_auto_action.setVisible(False)
        layout.addWidget(self._title_edit)
        layout.addSpacing(4)

        self._title_error = QLabel("", card)
        self._title_error.setObjectName("errorLabel")
        self._title_error.setWordWrap(True)
        self._title_error.hide()
        layout.addWidget(self._title_error)
        layout.addSpacing(10)

        lyrics_header = QHBoxLayout()
        lyrics_header.setContentsMargins(0, 0, 0, 0)
        lyrics_header.setSpacing(8)
        lyrics_label = QLabel("Letra da música", card)
        lyrics_label.setObjectName("fieldLabel")
        lyrics_header.addWidget(lyrics_label)
        lyrics_header.addStretch(1)
        self._lyrics_count = QLabel("0 versos", card)
        self._lyrics_count.setObjectName("counterLabel")
        lyrics_header.addWidget(self._lyrics_count)
        layout.addLayout(lyrics_header)
        layout.addSpacing(6)

        self._lyrics_edit = QPlainTextEdit(card)
        self._lyrics_edit.setObjectName("lyricsEditor")
        self._lyrics_edit.setPlaceholderText(
            "Cole ou digite a letra aqui...\n\nUma linha por verso. As linhas em branco são ignoradas."
        )
        self._lyrics_edit.setTabChangesFocus(True)
        self._lyrics_edit.setAccessibleName("Letra da música")
        self._lyrics_edit.setProperty("invalid", False)
        self._lyrics_edit.setMinimumHeight(150)
        self._lyrics_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self._lyrics_edit, 1)
        layout.addSpacing(5)

        self._lyrics_error = QLabel("", card)
        self._lyrics_error.setObjectName("errorLabel")
        self._lyrics_error.setWordWrap(True)
        self._lyrics_error.hide()
        layout.addWidget(self._lyrics_error)
        layout.addSpacing(6)

        hint = QLabel("Uma linha por verso. Linhas em branco são ignoradas.", card)
        hint.setObjectName("hint")
        layout.addWidget(hint)
        layout.addSpacing(12)

        self._audio_card = AudioCard(card)
        layout.addWidget(self._audio_card)
        return card

    def _build_unsynced_page(self) -> QWidget:
        page = QWidget(self)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        card = QFrame(page)
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(0)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)
        eyebrow = QLabel("PRÉVIA DO ARQUIVO", card)
        eyebrow.setObjectName("eyebrow")
        top_row.addWidget(eyebrow)
        top_row.addStretch(1)
        self._copy_btn = make_button("Copiar", "ghost", "copy", icon_size=14, compact=True, parent=card)
        self._copy_btn.setToolTip("Copiar o conteúdo da prévia")
        top_row.addWidget(self._copy_btn)
        layout.addLayout(top_row)
        layout.addSpacing(10)

        pill = QFrame(card)
        pill.setObjectName("fileNamePill")
        pill.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        pill_layout = QHBoxLayout(pill)
        pill_layout.setContentsMargins(9, 6, 11, 6)
        pill_layout.setSpacing(7)
        file_icon = QLabel(pill)
        file_icon.setFixedSize(16, 16)
        file_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_label_pixmap(file_icon, "file", "accent", 14)
        pill_layout.addWidget(file_icon)
        self._filename_label = QLabel(pill)
        self._filename_label.setObjectName("fileNameText")
        self._filename_label.setTextFormat(Qt.TextFormat.PlainText)
        pill_layout.addWidget(self._filename_label)
        layout.addWidget(pill, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addSpacing(12)

        self._preview_edit = QPlainTextEdit(card)
        self._preview_edit.setObjectName("codePreview")
        self._preview_edit.setReadOnly(True)
        self._preview_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._preview_edit.setTabChangesFocus(True)
        self._preview_edit.setPlaceholderText("A prévia do arquivo aparece aqui conforme você digita.")
        self._preview_edit.setAccessibleName("Prévia do arquivo LRC")
        layout.addWidget(self._preview_edit, 1)
        layout.addSpacing(10)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(8)
        self._preview_stats = QLabel("0 versos · 0 caracteres", card)
        self._preview_stats.setObjectName("statsLabel")
        footer.addWidget(self._preview_stats)
        footer.addStretch(1)
        encoding = QLabel("UTF-8 · arquivo .lrc", card)
        encoding.setObjectName("statsLabel")
        footer.addWidget(encoding)
        layout.addLayout(footer)

        page_layout.addWidget(card)
        return page

    def _build_synced_page(self) -> QWidget:
        page = QWidget(self)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        card = QFrame(page)
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(8)
        eyebrow = QLabel("ESTÚDIO DE SINCRONIZAÇÃO", card)
        eyebrow.setObjectName("eyebrow")
        top_row.addWidget(eyebrow)
        top_row.addStretch(1)
        self._status_pill = QLabel("Sem áudio", card)
        self._status_pill.setObjectName("statusPill")
        self._status_pill.setProperty("state", "idle")
        self._status_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_pill.setAccessibleName("Estado da reprodução")
        top_row.addWidget(self._status_pill)
        layout.addLayout(top_row)

        # Player -----------------------------------------------------------
        player_box = QFrame(card)
        player_box.setObjectName("playerBox")
        player_layout = QVBoxLayout(player_box)
        player_layout.setContentsMargins(16, 12, 16, 12)
        player_layout.setSpacing(8)

        seek_row = QHBoxLayout()
        seek_row.setContentsMargins(0, 0, 0, 0)
        seek_row.setSpacing(10)
        self._current_time = QLabel("00:00.00", player_box)
        self._current_time.setObjectName("currentTime")
        self._current_time.setFixedWidth(70)
        seek_row.addWidget(self._current_time)

        self._seek = SeekSlider(player_box)
        self._seek.setAccessibleName("Posição da música")
        seek_row.addWidget(self._seek, 1)

        self._total_time = QLabel("00:00", player_box)
        self._total_time.setObjectName("totalTime")
        self._total_time.setMinimumWidth(44)
        self._total_time.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        seek_row.addWidget(self._total_time)
        player_layout.addLayout(seek_row)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(8)

        self._restart_btn = make_round_button("restart", "Voltar ao início (Home)", parent=player_box)
        controls.addWidget(self._restart_btn)

        self._back_btn = make_round_button("skip-back", "Voltar 5 segundos (←)", parent=player_box)
        controls.addWidget(self._back_btn)

        self._play_btn = QPushButton(player_box)
        self._play_btn.setObjectName("playButton")
        self._play_btn.setFixedSize(54, 54)
        palette = theme.active_palette()
        self._play_btn.setIcon(icon("play", palette.disabled_text, 22))
        self._play_btn.setIconSize(QSize(22, 22))
        self._play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._play_btn.setToolTip("Tocar (P)")
        self._play_btn.setAccessibleName("Tocar ou pausar")
        controls.addWidget(self._play_btn)

        self._forward_btn = make_round_button("skip-forward", "Avançar 5 segundos (→)", parent=player_box)
        controls.addWidget(self._forward_btn)
        controls.addStretch(1)

        speed_label = QLabel("Velocidade", player_box)
        speed_label.setObjectName("speedLabel")
        controls.addWidget(speed_label)

        self._speed_combo = QComboBox(player_box)
        self._speed_combo.setObjectName("speedCombo")
        for label, rate in SPEED_OPTIONS:
            self._speed_combo.addItem(label, rate)
        self._speed_combo.setCurrentIndex(DEFAULT_SPEED_INDEX)
        self._speed_combo.setFixedWidth(84)
        self._speed_combo.setToolTip("Velocidade de reprodução")
        self._speed_combo.setAccessibleName("Velocidade de reprodução")
        controls.addWidget(self._speed_combo)
        player_layout.addLayout(controls)
        layout.addWidget(player_box)

        # Sync header ------------------------------------------------------
        list_header = QHBoxLayout()
        list_header.setContentsMargins(0, 2, 0, 0)
        list_header.setSpacing(8)
        verses_title = QLabel("Versos", card)
        verses_title.setObjectName("cardTitle")
        list_header.addWidget(verses_title)

        self._progress_label = QLabel("Nenhum verso", card)
        self._progress_label.setObjectName("counterLabel")
        list_header.addWidget(self._progress_label)
        list_header.addStretch(1)

        self._remarcar_btn = make_button(
            "Remarcar daqui",
            "ghost",
            "clock",
            icon_size=13,
            compact=True,
            parent=card,
        )
        self._remarcar_btn.setToolTip(
            "Selecionar um verso acima e apagar as marcações dele em diante, "
            "mantendo os versos anteriores"
        )
        self._remarcar_btn.setAccessibleName("Remarcar do verso selecionado em diante")
        self._remarcar_btn.setEnabled(False)
        list_header.addWidget(self._remarcar_btn)

        self._undo_btn = make_button(
            "Desfazer",
            "ghost",
            "undo",
            icon_size=14,
            compact=True,
            parent=card,
        )
        self._undo_btn.setToolTip("Desfazer a última marcação (Ctrl+Z)")
        list_header.addWidget(self._undo_btn)

        self._reset_btn = make_button(
            "Recomeçar",
            "ghost",
            "restart",
            icon_size=14,
            compact=True,
            parent=card,
        )
        self._reset_btn.setToolTip("Remover todas as marcações e começar de novo")
        list_header.addWidget(self._reset_btn)
        layout.addLayout(list_header)

        self._progress = QProgressBar(card)
        self._progress.setObjectName("syncProgress")
        self._progress.setRange(0, 1)
        self._progress.setValue(0)
        self._progress.setTextVisible(False)
        self._progress.setFixedHeight(6)
        layout.addWidget(self._progress)

        self._verse_list = VerseList(card)
        self._verse_list.setMinimumHeight(120)
        self._verse_list.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self._verse_list, 1)

        self._mark_btn = make_button("Marcar verso", "primary", parent=card)
        self._mark_btn.setObjectName("markButton")
        self._mark_btn.setFixedHeight(46)
        self._mark_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._mark_btn.setToolTip("Marcar o próximo verso no tempo atual da música (Espaço)")
        self._mark_btn.setAccessibleName("Marcar próximo verso")
        layout.addWidget(self._mark_btn)

        self._sync_hint = QLabel("", card)
        self._sync_hint.setObjectName("syncHint")
        self._sync_hint.setProperty("tone", "muted")
        self._sync_hint.setWordWrap(True)
        layout.addWidget(self._sync_hint)

        keys = QHBoxLayout()
        keys.setContentsMargins(0, 0, 0, 0)
        keys.setSpacing(12)
        keys.addWidget(make_key_hint("P", "tocar / pausar", card))
        keys.addWidget(make_key_hint("Espaço", "marcar verso", card))
        keys.addWidget(make_key_hint("← →", "5 s", card))
        keys.addWidget(make_key_hint("Ctrl+Z", "desfazer", card))
        keys.addStretch(1)
        layout.addLayout(keys)

        page_layout.addWidget(card)
        return page

    def _wire_signals(self) -> None:
        self._title_edit.textChanged.connect(self._on_title_changed)
        self._lyrics_edit.textChanged.connect(self._on_lyrics_changed)
        self._auto_title_switch.toggled.connect(self._on_auto_title_toggled)
        self._auto_title_label.clicked.connect(self._auto_title_switch.click)
        self._mode_switch.modeChanged.connect(self._on_mode_requested)
        self._save_button.clicked.connect(self._save)
        self._copy_btn.clicked.connect(self._copy_preview)
        self._audio_card.chooseRequested.connect(self._choose_audio)

        self._appearance_btn.clicked.connect(self._open_appearance_dialog)
        self._library_btn.clicked.connect(self._toggle_library_page)
        self._library_page.addRequested.connect(self._add_other_lrcs)
        self._library_page.editRequested.connect(self._edit_library_file)
        self._library_page.libraryChanged.connect(self._persist_library)
        self._library_page.messageRequested.connect(self._on_library_message)
        self._new_file_btn.clicked.connect(self._start_new_file)

        self._player.positionChanged.connect(self._on_position_changed)
        self._player.durationChanged.connect(self._on_duration_changed)
        self._player.playingChanged.connect(self._on_playing_changed)
        self._player.ended.connect(self._on_ended)
        self._player.errorOccurred.connect(self._on_player_error)

        self._seek.seekRequested.connect(self._on_seek_requested)
        self._seek.valueChanged.connect(self._on_seek_value_changed)
        self._play_btn.clicked.connect(self._toggle_play)
        self._back_btn.clicked.connect(lambda: self._seek_by(-5000))
        self._forward_btn.clicked.connect(lambda: self._seek_by(5000))
        self._restart_btn.clicked.connect(self._restart)
        self._speed_combo.currentIndexChanged.connect(self._on_speed_changed)

        self._mark_btn.clicked.connect(self._mark_next)
        self._remarcar_btn.clicked.connect(self._remarcar_from_selected)
        self._verse_list.verseClicked.connect(self._on_verse_clicked)
        self._undo_btn.clicked.connect(self._undo_mark)
        self._reset_btn.clicked.connect(self._reset_marks)

    # ------------------------------------------------------------------
    # Small settings helpers
    # ------------------------------------------------------------------
    def _setting_str(self, key: str) -> str:
        value = self._settings.value(key, "")
        return "" if value is None else str(value)

    @staticmethod
    def _fallback_dir() -> str:
        for location in (
            QStandardPaths.StandardLocation.MusicLocation,
            QStandardPaths.StandardLocation.DocumentsLocation,
        ):
            candidate = QStandardPaths.writableLocation(location)
            if candidate and Path(candidate).is_dir():
                return candidate
        return str(Path.home())

    def _default_save_dir(self) -> str:
        if self._last_dir and Path(self._last_dir).is_dir():
            return self._last_dir
        return self._fallback_dir()

    def _default_audio_dir(self) -> str:
        if self._audio_dir and Path(self._audio_dir).is_dir():
            return self._audio_dir
        return self._fallback_dir()

    # ------------------------------------------------------------------
    # Appearance and accessibility
    # ------------------------------------------------------------------
    def appearance(self) -> AppearanceSettings:
        return self._appearance

    def apply_appearance(
        self, appearance: AppearanceSettings, *, persist: bool = True
    ) -> None:
        """Apply and optionally persist a complete appearance configuration."""
        self._set_appearance(appearance, persist=persist)

    def _set_appearance(
        self, appearance: AppearanceSettings, *, persist: bool
    ) -> None:
        self._appearance = appearance
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, appearance)
        if persist:
            self._settings.setValue("appearance/settings", appearance.to_json())
            self._settings.sync()
        self._apply_appearance_metrics()

    def _apply_appearance_metrics(self) -> None:
        settings = self._appearance
        scale = settings.ui_font_size / 13.0
        self._current_time.setFixedWidth(max(70, round(70 * scale)))
        self._total_time.setMinimumWidth(max(44, round(44 * scale)))
        self._speed_combo.setFixedWidth(max(84, round(84 * scale)))
        self._mark_btn.setFixedHeight(max(46, round(46 * scale)))
        play_size = theme.play_button_size(settings)
        self._play_btn.setFixedSize(play_size, play_size)

        self._verse_list.apply_appearance(settings)
        self._library_page.apply_appearance()
        refresh_icons(self)
        refresh_pixmaps(self)
        for toggle in self.findChildren(ToggleSwitch):
            toggle.update()

        title_icon_size = max(14, round(14 * min(scale, 1.6)))
        self._title_auto_action.setIcon(
            icon("music", theme.tone_color("accent"), title_icon_size)
        )
        self._refresh_play_button()

    def _open_appearance_dialog(self) -> None:
        original = self._appearance
        dialog = AppearanceDialog(original, self)
        dialog.previewRequested.connect(
            lambda settings: self._set_appearance(settings, persist=False)
        )
        dialog.rejected.connect(
            lambda: self._set_appearance(original, persist=False)
        )

        def commit() -> None:
            self._set_appearance(dialog.appearance(), persist=True)
            if not self._shutting_down:
                self._toast.show_message(
                    "Aparência atualizada e salva.", "success", timeout_ms=3200
                )

        dialog.accepted.connect(commit)
        dialog.exec()
        dialog.deleteLater()

    # ------------------------------------------------------------------
    # Library navigation and persistence
    # ------------------------------------------------------------------
    def current_page(self) -> str:
        return self._page

    def _toggle_library_page(self) -> None:
        if self._page == PAGE_LIBRARY:
            self.show_studio()
        else:
            self.show_library()

    def show_library(self) -> None:
        if self._page == PAGE_LIBRARY:
            return
        if self._player.is_playing():
            self._player.pause()

        removed = self._library.prune_missing()
        if removed:
            self._persist_library()

        self._page = PAGE_LIBRARY
        self._library_page.refresh()
        self._page_stack.setCurrentIndex(1)
        self._mode_switch.setVisible(False)
        self._save_button.setVisible(False)
        self._library_btn.setText("Ir para estúdio")
        set_button_icon(self._library_btn, "studio", "secondary", base_size=16)
        self._library_btn.setToolTip("Voltar ao Estúdio para criar ou sincronizar letras")
        self._library_btn.setAccessibleName("Ir para estúdio")

        if removed:
            self._notify_missing_files(removed)

    def show_studio(self) -> None:
        if self._page == PAGE_STUDIO:
            return
        self._page = PAGE_STUDIO
        self._page_stack.setCurrentIndex(0)
        self._mode_switch.setVisible(True)
        self._save_button.setVisible(True)
        self._library_btn.setText("Ir para biblioteca")
        set_button_icon(self._library_btn, "library", "secondary", base_size=16)
        self._library_btn.setToolTip("Abrir a biblioteca de arquivos .lrc salvos")
        self._library_btn.setAccessibleName("Ir para biblioteca")
        if self._mode == MODE_SYNCED:
            self._verse_list.reveal_active()

    def _persist_library(self) -> None:
        self._settings.setValue("library/entries", self._library.to_json())

    def _on_library_message(self, message: str, kind: str) -> None:
        if self._shutting_down:
            return
        self._toast.show_message(message, kind, timeout_ms=4200)

    def _notify_missing_files(self, paths: list[str]) -> None:
        if self._shutting_down or not paths:
            return
        names = [Path(path).name for path in paths]
        if len(names) == 1:
            message = (
                f"Parece que o arquivo “{names[0]}” foi movido ou apagado "
                "e saiu da Biblioteca."
            )
        else:
            shown = ", ".join(f"“{name}”" for name in names[:3])
            if len(names) > 3:
                shown += "…"
            message = (
                f"Parece que {len(names)} arquivos foram movidos ou apagados "
                f"e saíram da Biblioteca: {shown}."
            )
        self._toast.show_message(message, "info", timeout_ms=9000)

    def _add_other_lrcs(self) -> None:
        selected, _ = QFileDialog.getOpenFileNames(
            self,
            "Adicionar arquivos .lrc à biblioteca",
            self._default_save_dir(),
            "Arquivos LRC (*.lrc);;Todos os arquivos (*)",
        )
        if not selected:
            return

        added = 0
        existing = 0
        invalid: list[str] = []
        unreadable: list[str] = []
        first_added = ""

        for raw in selected:
            source = Path(raw)
            if source.suffix.lower() != ".lrc" or not source.is_file():
                invalid.append(source.name)
                continue
            try:
                info = inspect_lrc(source)
            except OSError:
                unreadable.append(source.name)
                continue
            audio_name = (
                guess_audio_name(source, SUPPORTED_AUDIO_EXTENSIONS)
                if info.synced
                else ""
            )
            audio_path = ""
            if audio_name:
                candidate = source.parent / audio_name
                if candidate.is_file():
                    audio_path = str(candidate.resolve())
            is_new = self._library.add(
                str(source),
                audio_name=audio_name or None,
                audio_path=audio_path or None,
            )
            if is_new:
                added += 1
                if not first_added:
                    first_added = str(source)
            else:
                existing += 1

        if added:
            self._persist_library()
            self._library_page.refresh(select_path=first_added)

        parts: list[str] = []
        if added:
            parts.append(
                "1 arquivo adicionado à biblioteca."
                if added == 1
                else f"{added} arquivos adicionados à biblioteca."
            )
        if existing:
            parts.append(
                "1 já estava na biblioteca."
                if existing == 1
                else f"{existing} já estavam na biblioteca."
            )
        if invalid:
            shown = ", ".join(invalid[:2]) + ("…" if len(invalid) > 2 else "")
            parts.append(f"Ignorado por não ser um .lrc válido: {shown}.")
        if unreadable:
            shown = ", ".join(unreadable[:2]) + ("…" if len(unreadable) > 2 else "")
            parts.append(f"Não foi possível ler: {shown}.")
        if parts:
            kind = "success" if added else "error" if (invalid or unreadable) else "info"
            self._toast.show_message(" ".join(parts), kind, timeout_ms=7000)

    # ------------------------------------------------------------------
    # Editing an existing library file
    # ------------------------------------------------------------------
    def editing_path(self) -> str:
        return self._editing_path

    def _update_editing_chrome(self) -> None:
        editing = bool(self._editing_path)
        self._new_file_btn.setVisible(editing)
        if editing:
            name = Path(self._editing_path).name
            self._music_eyebrow.setText("EDITANDO ARQUIVO")
            self._music_eyebrow.setToolTip(f"Editando: {self._editing_path}")
            self._save_button.setText("Salvar alterações")
            self._save_button.setToolTip(f"Salvar as alterações em {name}")
            self._save_button.setAccessibleName("Salvar alterações no arquivo .lrc")
        else:
            self._music_eyebrow.setText("A MÚSICA")
            self._music_eyebrow.setToolTip("")
            self._save_button.setText("Salvar .lrc")
            self._save_button.setToolTip("Salvar o arquivo .lrc no computador")
            self._save_button.setAccessibleName("Salvar arquivo .lrc")

    def _disable_auto_title(self) -> None:
        self._auto_title_switch.blockSignals(True)
        self._auto_title_switch.setChecked(False)
        self._auto_title_switch.blockSignals(False)
        self._title_from_audio = False
        self._apply_auto_title_state()

    def _reset_audio_state(self) -> None:
        if self._player.is_playing():
            self._player.pause()
        unload = getattr(self._player, "unload", None)
        if callable(unload):
            try:
                unload()
            except Exception:
                pass
        self._audio_path = ""
        self._audio_ok = False
        self._duration_ms = 0
        self._position_ms = 0
        self._ended = False
        self._started = False
        self._seek.blockSignals(True)
        self._seek.setRange(0, 0)
        self._seek.setValue(0)
        self._seek.blockSignals(False)
        self._current_time.setText(format_clock(0, centiseconds=True))
        self._total_time.setText("00:00")
        self._audio_card.set_dragging(False)
        self._audio_card.set_empty()

    def _entry_audio_candidate(self, entry, source: Path) -> tuple[str, bool]:
        """Find the audio linked to a library entry, falling back to a sibling."""
        if entry is None:
            return "", False
        missing_linked = False
        if entry.audio_path:
            candidate = Path(entry.audio_path)
            if candidate.is_file() and is_supported_audio(candidate):
                return str(candidate.resolve()), False
            missing_linked = True
        if entry.audio_name:
            candidate = source.parent / entry.audio_name
            if candidate.is_file() and is_supported_audio(candidate):
                return str(candidate.resolve()), missing_linked
            return "", missing_linked
        guessed = guess_audio_name(source, SUPPORTED_AUDIO_EXTENSIONS)
        if guessed:
            candidate = source.parent / guessed
            if candidate.is_file() and is_supported_audio(candidate):
                return str(candidate.resolve()), missing_linked
        return "", missing_linked

    def _remember_editing_audio(self, resolved: str) -> None:
        """Persist the audio link as soon as the user chooses it while editing."""
        if not self._editing_path:
            return
        entry = self._library.get(self._editing_path)
        if entry is None:
            return
        name = Path(resolved).name
        if entry.audio_name == name and entry.audio_path == resolved:
            return
        self._library.add(self._editing_path, audio_name=name, audio_path=resolved)
        self._persist_library()

    def _edit_library_file(self, path: str) -> bool:
        source = Path(path)
        try:
            content = read_lrc_text(source)
        except OSError as exc:
            detail = exc.strerror or str(exc) or "erro desconhecido"
            self._toast.show_message(
                f"Não foi possível abrir “{source.name}” para editar: {detail}",
                "error",
                timeout_ms=8000,
            )
            return False

        document = parse_lrc_document(content)
        entry = self._library.get(path)
        self._reset_audio_state()
        self._editing_path = entry.path if entry is not None else str(source)
        self._editing_metadata = list(document.metadata)
        self._loaded_length_ms = document.length_ms or 0
        self._selected_verse_index = None
        self._verse_list.select_index(None)
        self._disable_auto_title()

        lines = list(document.lines)
        title = document.title or source.stem
        self._title_edit.blockSignals(True)
        self._title_edit.setText(title)
        self._title_edit.blockSignals(False)
        self._lyrics_edit.blockSignals(True)
        self._lyrics_edit.setPlainText("\n".join(lines))
        self._lyrics_edit.blockSignals(False)
        self._clear_field_error(self._title_error, self._title_edit)
        self._clear_field_error(self._lyrics_error, self._lyrics_edit)

        self._lines = lines
        if document.synced:
            initial_times: list[int] = []
            for value in document.line_times:
                if value is None or initial_times and value < initial_times[-1]:
                    break
                initial_times.append(value)
            self._session = (
                SyncSession(lines, times=initial_times) if lines else None
            )
            target_mode = MODE_SYNCED
        else:
            self._session = SyncSession(lines) if lines else None
            target_mode = MODE_UNSYNCED

        self._switch_mode(target_mode, initial=True)
        self._verse_list.set_lines(lines)
        self._verse_list.select_index(None)
        self._verse_list.update_states(self._session)
        self._update_editing_chrome()
        self._refresh_preview()
        self._refresh_sync_controls()

        linked_audio, missing_linked = self._entry_audio_candidate(entry, source)
        if linked_audio:
            self._load_audio(linked_audio, quiet=True)

        self.show_studio()
        self._refresh_sync_controls()

        if missing_linked and not linked_audio:
            self._toast.show_message(
                "O áudio vinculado não foi encontrado no caminho salvo. "
                "Escolha o áudio novamente para ajustar a sincronia.",
                "info",
                timeout_ms=7000,
            )
        else:
            self._toast.show_message(
                f"Editando “{source.name}”. As alterações serão salvas neste arquivo.",
                "info",
                timeout_ms=5000,
            )
        return True

    def _start_new_file(self) -> None:
        self._reset_audio_state()
        self._editing_path = ""
        self._editing_metadata = []
        self._loaded_length_ms = 0
        self._selected_verse_index = None
        self._disable_auto_title()
        self._switch_mode(MODE_UNSYNCED, initial=True)

        self._title_edit.blockSignals(True)
        self._title_edit.clear()
        self._title_edit.blockSignals(False)
        self._lyrics_edit.blockSignals(True)
        self._lyrics_edit.clear()
        self._lyrics_edit.blockSignals(False)
        self._clear_field_error(self._title_error, self._title_edit)
        self._clear_field_error(self._lyrics_error, self._lyrics_edit)
        self._lines = []
        self._session = None
        self._verse_list.set_lines([])
        self._verse_list.select_index(None)
        self._verse_list.update_states(None)
        self._update_editing_chrome()
        self._refresh_preview()
        self._refresh_sync_controls()
        self._title_edit.setFocus(Qt.FocusReason.OtherFocusReason)

    # ------------------------------------------------------------------
    # Mode and text fields
    # ------------------------------------------------------------------
    def mode(self) -> str:
        return self._mode

    def _on_mode_requested(self, mode: str) -> None:
        self._switch_mode(mode)

    def _switch_mode(self, mode: str, *, initial: bool = False) -> None:
        if mode not in (MODE_UNSYNCED, MODE_SYNCED):
            return
        if not initial and mode == self._mode:
            self._mode_switch.set_mode(mode)
            return

        self._mode = mode
        self._mode_switch.set_mode(mode)
        self._right_stack.setCurrentIndex(1 if mode == MODE_SYNCED else 0)
        self._audio_card.setVisible(mode == MODE_SYNCED)

        # The automatic title switch belongs to the synchronized mode only. Leaving
        # that mode unlocks the field while keeping the name already filled in.
        show_auto_title = mode == MODE_SYNCED
        if not show_auto_title and self._title_from_audio:
            self._auto_title_switch.setChecked(False)
        self._auto_title_label.setVisible(show_auto_title)
        self._auto_title_switch.setVisible(show_auto_title)

        if mode == MODE_UNSYNCED and self._player.is_playing():
            self._player.pause()
        if mode != MODE_SYNCED:
            self._selected_verse_index = None
            self._verse_list.select_index(None)
        if mode == MODE_SYNCED:
            self._verse_list.reveal_active()
        self._refresh_sync_controls()

    def _on_title_changed(self, _text: str = "") -> None:
        self._clear_field_error(self._title_error, self._title_edit)
        self._refresh_preview()

    def title_from_audio(self) -> bool:
        return self._title_from_audio

    def _audio_title(self) -> str:
        """Song name taken from the audio file: its name without extension."""
        if not self._audio_path:
            return ""
        return Path(self._audio_path).stem.strip()[:120]

    def _fill_title_from_audio(self) -> None:
        title = self._audio_title()
        if self._title_edit.text() != title:
            self._title_edit.setText(title)
        else:
            self._refresh_preview()

    def _apply_auto_title_state(self) -> None:
        auto = self._title_from_audio
        self._title_edit.setReadOnly(auto)
        self._title_edit.setClearButtonEnabled(not auto)
        self._title_edit.setFocusPolicy(
            Qt.FocusPolicy.NoFocus if auto else Qt.FocusPolicy.StrongFocus
        )
        self._title_edit.setProperty("autoTitle", auto)
        self._title_edit.setPlaceholderText(
            "Escolha um áudio para usar o nome como título." if auto else "Ex.: Evidências"
        )
        self._title_auto_action.setVisible(auto)
        repolish(self._title_edit)

    def _on_auto_title_toggled(self, checked: bool) -> None:
        self._title_from_audio = bool(checked)
        if self._title_from_audio:
            # Turning the switch on discards whatever was typed and mirrors the audio name.
            self._title_edit.clear()
            self._clear_field_error(self._title_error, self._title_edit)
        self._apply_auto_title_state()

        if self._title_from_audio:
            app = QApplication.instance()
            if app is not None:
                focus = app.focusWidget()
                if focus is not None and (focus is self._title_edit or self._is_typing(focus)):
                    focus.clearFocus()
            self._fill_title_from_audio()
        else:
            self._refresh_preview()
            if (
                self._mode == MODE_SYNCED
                and self.isVisible()
                and not self._shutting_down
            ):
                # Ready to type: select the current value so new text replaces it.
                self._title_edit.setFocus(Qt.FocusReason.OtherFocusReason)
                self._title_edit.selectAll()

    def _on_lyrics_changed(self) -> None:
        self._clear_field_error(self._lyrics_error, self._lyrics_edit)
        new_lines = split_lyrics(self._lyrics_edit.toPlainText())

        if new_lines != self._lines:
            old_times = list(self._session.times) if self._session is not None else []
            old_marked = len(old_times)
            had_marks = old_marked > 0
            preserve_marks = bool(self._editing_path) and had_marks
            self._lines = new_lines
            kept: list[int] = []
            if new_lines:
                if preserve_marks:
                    kept = old_times[: min(old_marked, len(new_lines))]
                    self._session = SyncSession(new_lines, times=kept)
                else:
                    self._session = SyncSession(new_lines)
            else:
                self._session = None
            self._selected_verse_index = None
            self._verse_list.set_lines(new_lines)
            self._verse_list.select_index(None)
            self._verse_list.update_states(self._session)
            if had_marks and self._mode == MODE_SYNCED:
                if preserve_marks:
                    if len(kept) < old_marked:
                        self._toast.show_message(
                            "Algumas marcações foram removidas porque versos foram apagados.",
                            "info",
                            timeout_ms=4500,
                        )
                else:
                    self._toast.show_message(
                        "A letra mudou, então as marcações foram reiniciadas.",
                        "info",
                        timeout_ms=4500,
                    )

        self._refresh_preview()
        self._refresh_sync_controls()

    @staticmethod
    def _verses_text(count: int) -> str:
        return "1 verso" if count == 1 else f"{count} versos"

    def _refresh_preview(self) -> None:
        title = self._title_edit.text()
        lines = split_lyrics(self._lyrics_edit.toPlainText())

        # Partial preview while typing, built from the same primitives the file uses.
        tag_title = title_for_tag(title)
        parts: list[str] = []
        if tag_title:
            parts.append(f"[ti:{tag_title}]")
        parts.extend(lines)
        preview = "\n".join(parts) + ("\n" if parts else "")
        self._preview_edit.setPlainText(preview)

        filename = filename_for_title(title)
        self._filename_label.ensurePolished()
        elide_width = round(330 * min(theme.active_palette().ui_scale, 1.7))
        shown_name = self._filename_label.fontMetrics().elidedText(
            filename, Qt.TextElideMode.ElideMiddle, elide_width
        )
        self._filename_label.setText(shown_name)
        self._filename_label.setToolTip(filename)
        self._filename_label.setAccessibleName(f"Arquivo: {filename}")

        verses = self._verses_text(len(lines))
        self._lyrics_count.setText(verses)
        chars = len(preview)
        chars_text = "1 caractere" if chars == 1 else f"{chars} caracteres"
        self._preview_stats.setText(f"{verses} · {chars_text}")
        self._copy_btn.setEnabled(bool(preview))

    def _show_field_error(self, label: QLabel, field: QWidget, message: str) -> None:
        label.setText(message)
        label.show()
        field.setProperty("invalid", True)
        repolish(field)

    def _clear_field_error(self, label: QLabel, field: QWidget) -> None:
        if label.isVisible() or field.property("invalid") is True:
            label.clear()
            label.hide()
            field.setProperty("invalid", False)
            repolish(field)

    # ------------------------------------------------------------------
    # Audio selection and transport
    # ------------------------------------------------------------------
    def _choose_audio(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Escolher arquivo de áudio",
            self._default_audio_dir(),
            AUDIO_FILE_FILTER,
        )
        if selected:
            self._load_audio(selected)

    def _load_audio(self, path: str, *, quiet: bool = False) -> None:
        source = Path(path)
        if not source.is_file():
            self._toast.show_message("Arquivo de áudio não encontrado.", "error")
            return
        if not is_supported_audio(source):
            extensions = ", ".join(ext.lstrip(".").upper() for ext in SUPPORTED_AUDIO_EXTENSIONS)
            self._toast.show_message(f"Formato não suportado. Use {extensions}.", "error", timeout_ms=7000)
            return
        try:
            size = source.stat().st_size
        except OSError as exc:
            self._toast.show_message(f"Não foi possível ler o áudio: {exc}", "error")
            return
        if size <= 0:
            self._toast.show_message("O arquivo de áudio está vazio.", "error")
            return

        resolved = str(source.resolve())
        same_file = bool(self._audio_path) and os.path.normcase(
            os.path.abspath(self._audio_path)
        ) == os.path.normcase(resolved)
        if same_file and self._audio_ok:
            return

        marks_were_reset = False
        has_marks = self._session is not None and self._session.marked_count > 0
        preserve_existing_marks = bool(self._editing_path)
        if not same_file and has_marks and not preserve_existing_marks:
            self._session.reset()
            self._selected_verse_index = None
            self._verse_list.select_index(None)
            marks_were_reset = True

        self._audio_path = resolved
        self._audio_ok = True
        if self._title_from_audio:
            self._fill_title_from_audio()
        self._duration_ms = 0
        self._position_ms = 0
        self._ended = False
        self._started = False
        self._seek.setRange(0, 0)
        self._seek.setValue(0)
        self._current_time.setText(format_clock(0, centiseconds=True))
        self._total_time.setText("00:00")
        self._audio_card.set_file(resolved, size, 0)
        self._audio_dir = str(source.parent)
        self._settings.setValue("last_audio_dir", self._audio_dir)

        try:
            self._player.load(resolved)
        except Exception as exc:  # defensive: backend errors should not crash the app
            self._on_player_error(str(exc))
            return

        self._remember_editing_audio(resolved)

        if not quiet:
            if marks_were_reset and self._session is not None:
                self._verse_list.update_states(self._session)
                self._toast.show_message(
                    "Novo áudio carregado. As marcações foram reiniciadas.",
                    "info",
                    timeout_ms=4500,
                )
            elif not same_file and has_marks and preserve_existing_marks:
                self._toast.show_message(
                    "Novo áudio carregado. As marcações existentes foram mantidas.",
                    "info",
                    timeout_ms=4500,
                )
        self._refresh_sync_controls()

    def _on_duration_changed(self, ms: int) -> None:
        duration = max(0, int(ms))
        self._duration_ms = duration
        self._seek.blockSignals(True)
        self._seek.setRange(0, duration)
        self._seek.setValue(min(self._position_ms, duration) if duration > 0 else 0)
        self._seek.blockSignals(False)
        self._total_time.setText(format_clock(duration, centiseconds=False))
        if self._audio_path and self._audio_ok:
            self._audio_card.set_duration(duration)
        self._refresh_sync_controls()

    def _on_position_changed(self, ms: int) -> None:
        position = max(0, int(ms))
        if self._duration_ms > 0:
            position = min(position, self._duration_ms)
        self._position_ms = position

        if not self._seek.is_dragging:
            self._seek.blockSignals(True)
            if self._duration_ms > 0:
                self._seek.setValue(position)
            self._seek.blockSignals(False)
            self._current_time.setText(format_clock(position, centiseconds=True))
        self._refresh_sync_controls()

    def _on_seek_value_changed(self, value: int) -> None:
        if self._seek.is_dragging:
            self._current_time.setText(format_clock(value, centiseconds=True))

    def _on_seek_requested(self, ms: int) -> None:
        if not (self._audio_path and self._audio_ok):
            return
        self._seek_to(ms)

    def _seek_to(self, ms: int) -> None:
        if not (self._audio_path and self._audio_ok):
            return
        duration = self._duration_ms
        target = max(0, int(ms))
        if duration > 0:
            target = min(target, duration)
        self._ended = False
        if target == 0:
            self._started = False
        self._player.seek(target)
        self._position_ms = target
        self._seek.blockSignals(True)
        if duration > 0:
            self._seek.setValue(target)
        self._seek.blockSignals(False)
        self._current_time.setText(format_clock(target, centiseconds=True))
        self._refresh_sync_controls()

    def _seek_by(self, delta_ms: int) -> None:
        if not (self._audio_path and self._audio_ok and self._duration_ms > 0):
            return
        self._seek_to(self._current_mark_time() + delta_ms)

    def _restart(self) -> None:
        if not (self._audio_path and self._audio_ok and self._duration_ms > 0):
            return
        self._seek_to(0)

    def _toggle_play(self) -> None:
        if not (self._audio_path and self._audio_ok):
            return
        if not self._player.is_playing():
            self._ended = False
        self._player.toggle()

    def _on_playing_changed(self, playing: bool) -> None:
        if playing:
            self._ended = False
            self._started = True
        self._refresh_sync_controls()

    def _on_ended(self) -> None:
        if self._shutting_down:
            return
        self._ended = True
        self._refresh_sync_controls()

    def _on_player_error(self, message: str) -> None:
        if self._shutting_down:
            return
        self._audio_ok = False
        self._ended = False
        if self._audio_path:
            self._audio_card.set_error("Não foi possível abrir este áudio.")
        detail = (message or "").strip() or "erro desconhecido"
        self._toast.show_message(f"Erro no áudio: {detail}", "error", timeout_ms=8000)
        self._refresh_sync_controls()

    def _on_speed_changed(self, index: int) -> None:
        rate = self._speed_combo.itemData(index)
        if rate is None:
            return
        try:
            self._player.set_rate(float(rate))
        except Exception:
            pass

    def _current_mark_time(self) -> int:
        if self._audio_ok and self._player.is_playing():
            value = max(0, int(self._player.position()))
            if self._duration_ms > 0:
                value = min(value, self._duration_ms)
            return value
        return self._position_ms

    # ------------------------------------------------------------------
    # Synchronization
    # ------------------------------------------------------------------
    def _mark_block_reason(self) -> str | None:
        session = self._session
        if not self._lines or session is None:
            return "Digite a letra ao lado para montar a lista de versos."
        if not self._audio_path:
            return "Escolha um arquivo de áudio para liberar a reprodução e a marcação."
        if not self._audio_ok:
            return "O áudio atual não pôde ser reproduzido. Escolha outro arquivo."
        if session.is_complete:
            return "Todos os versos já foram marcados."
        return session.block_reason(self._current_mark_time())

    def _set_sync_hint(self, text: str, tone: str) -> None:
        self._sync_hint.setText(text)
        set_dynamic_property(self._sync_hint, "tone", tone, recursive=False)

    def _refresh_play_button(self) -> None:
        playing = self._audio_ok and self._player.is_playing()
        palette = theme.active_palette()
        color = palette.accent_ink if self._audio_ok else palette.disabled_text
        size = max(22, round(22 * min(palette.ui_scale, 1.5)))
        self._play_btn.setIcon(icon("pause" if playing else "play", color, size))
        self._play_btn.setIconSize(QSize(size, size))
        if not self._audio_ok:
            tooltip = "Escolha um áudio para tocar"
        elif playing:
            tooltip = "Pausar (P)"
        else:
            tooltip = "Tocar (P)"
        self._play_btn.setToolTip(tooltip)

    def _refresh_status_pill(self) -> None:
        if not self._audio_path:
            text, state = "Sem áudio", "idle"
        elif not self._audio_ok:
            text, state = "Erro no áudio", "error"
        elif self._player.is_playing():
            text, state = "Tocando", "playing"
        elif self._ended:
            text, state = "Finalizado", "idle"
        elif self._duration_ms > 0 and (self._started or self._position_ms > 0):
            text, state = "Pausado", "paused"
        else:
            text, state = "Pronto", "paused"
        self._status_pill.setText(text)
        set_dynamic_property(self._status_pill, "state", state, recursive=False)

    def _refresh_sync_controls(self) -> None:
        session = self._session
        total = len(self._lines)
        marked = session.marked_count if session is not None else 0

        selected = self._selected_verse_index
        if selected is not None and (
            session is None or selected < 0 or selected >= marked or selected >= total
        ):
            selected = None
            self._selected_verse_index = None
            self._verse_list.select_index(None)

        self._progress.setRange(0, max(1, total))
        self._progress.setValue(marked if total else 0)
        if total == 0:
            self._progress_label.setText("Nenhum verso")
        else:
            self._progress_label.setText(f"{marked} de {total} marcados")

        has_marks = marked > 0
        self._undo_btn.setEnabled(has_marks)
        self._reset_btn.setEnabled(has_marks)
        self._remarcar_btn.setEnabled(selected is not None)

        ready = bool(self._audio_path) and self._audio_ok
        can_seek = ready and self._duration_ms > 0
        self._play_btn.setEnabled(ready)
        self._seek.setEnabled(can_seek)
        self._back_btn.setEnabled(can_seek)
        self._forward_btn.setEnabled(can_seek)
        self._restart_btn.setEnabled(can_seek)
        self._speed_combo.setEnabled(ready)

        if selected is not None and session is not None:
            time_ms = self._current_mark_time()
            selected_reason = (
                session.update_block_reason(selected, time_ms) if ready else None
            )
            can_apply = ready and selected_reason is None
            self._mark_btn.setEnabled(can_apply)
            if can_apply:
                self._mark_btn.setText(
                    f"Remarcar verso {selected + 1}  ·  "
                    f"{format_clock(time_ms, centiseconds=True)}"
                )
            else:
                self._mark_btn.setText(f"Remarcar verso {selected + 1}")
            self._mark_btn.setToolTip(
                "Aplicar o tempo atual ao verso selecionado (Espaço)"
            )
            self._mark_btn.setAccessibleName("Remarcar verso selecionado")
        else:
            reason = self._mark_block_reason()
            can_mark = reason is None
            self._mark_btn.setEnabled(can_mark)
            if can_mark:
                self._mark_btn.setText(
                    f"Marcar verso  ·  "
                    f"{format_clock(self._current_mark_time(), centiseconds=True)}"
                )
            else:
                self._mark_btn.setText("Marcar verso")
            self._mark_btn.setToolTip(
                "Marcar o próximo verso no tempo atual da música (Espaço)"
            )
            self._mark_btn.setAccessibleName("Marcar próximo verso")

        if not self._lines or session is None:
            hint, tone = "Digite a letra ao lado para montar a lista de versos.", "muted"
        elif selected is not None:
            if not self._audio_path:
                if self._editing_path:
                    hint, tone = (
                        "Escolha o arquivo de áudio para ouvir e ajustar a sincronia.",
                        "muted",
                    )
                else:
                    hint, tone = (
                        "Escolha um arquivo de áudio para liberar a reprodução e a marcação.",
                        "muted",
                    )
            elif not self._audio_ok:
                hint, tone = (
                    "O áudio atual não pôde ser reproduzido. Escolha outro arquivo.",
                    "danger",
                )
            else:
                selected_reason = session.update_block_reason(
                    selected, self._current_mark_time()
                )
                if selected_reason is not None:
                    hint, tone = selected_reason, "danger"
                else:
                    hint, tone = (
                        f"Verso {selected + 1} selecionado. Use P para ouvir e "
                        "Espaço (ou o botão) para aplicar o tempo atual.",
                        "muted",
                    )
        elif not self._audio_path:
            if self._editing_path and marked > 0:
                hint, tone = (
                    "Escolha o arquivo de áudio para ouvir e ajustar a sincronia.",
                    "muted",
                )
            else:
                hint, tone = (
                    "Escolha um arquivo de áudio para liberar a reprodução e a marcação.",
                    "muted",
                )
        elif not self._audio_ok:
            hint, tone = "O áudio atual não pôde ser reproduzido. Escolha outro arquivo.", "danger"
        elif session.is_complete:
            if self._editing_path:
                hint, tone = (
                    "Todos os versos estão marcados. Clique em um verso para ajustar "
                    "o tempo ou salve as alterações.",
                    "success",
                )
            else:
                hint, tone = "Todos os versos foram marcados. Agora é só salvar o arquivo .lrc.", "success"
        elif session.block_reason(self._current_mark_time()) is not None:
            hint, tone = str(session.block_reason(self._current_mark_time())), "danger"
        elif self._ended:
            hint, tone = "O áudio terminou. Volte ao início para continuar.", "warning"
        else:
            hint, tone = "Pressione P para tocar ou pausar e Espaço a cada troca de verso.", "muted"
        self._set_sync_hint(hint, tone)

        self._refresh_play_button()
        self._refresh_status_pill()

    def _on_verse_clicked(self, index: int) -> None:
        session = self._session
        if self._mode != MODE_SYNCED or session is None:
            return
        if index < 0 or index >= session.marked_count:
            if self._selected_verse_index is not None:
                self._selected_verse_index = None
                self._verse_list.select_index(None)
                self._refresh_sync_controls()
            return
        if self._selected_verse_index == index:
            self._selected_verse_index = None
            self._verse_list.select_index(None)
            self._refresh_sync_controls()
            return
        self._selected_verse_index = index
        self._verse_list.select_index(index)
        # Start from the verse's current time so it can be adjusted right away.
        if self._audio_path and self._audio_ok:
            self._seek_to(session.times[index])
        else:
            self._refresh_sync_controls()

    def _remarcar_selected(self) -> None:
        session = self._session
        index = self._selected_verse_index
        if session is None or index is None or index >= session.marked_count:
            self._refresh_sync_controls()
            return
        if not (self._audio_path and self._audio_ok):
            self._refresh_sync_controls()
            return
        time_ms = self._current_mark_time()
        order_reason = session.update_block_reason(index, time_ms)
        if order_reason is not None:
            self._refresh_sync_controls()
            self._toast.show_message(order_reason, "error", timeout_ms=4200)
            return
        try:
            session.set_time(index, time_ms)
        except SyncError as exc:
            self._toast.show_message(str(exc), "error", timeout_ms=4200)
            return
        self._verse_list.update_states(session)
        self._refresh_sync_controls()
        self._toast.show_message(
            f"Verso {index + 1} remarcado em {format_clock(time_ms, centiseconds=True)}.",
            "success",
            timeout_ms=3500,
        )

    def _remarcar_from_selected(self) -> None:
        session = self._session
        index = self._selected_verse_index
        if session is None or index is None or index >= session.marked_count:
            return
        start_ms = session.times[index]
        session.clear_from(index)
        self._selected_verse_index = None
        self._verse_list.select_index(None)
        self._verse_list.update_states(session)
        if self._audio_path and self._audio_ok:
            self._seek_to(start_ms)
        self._refresh_sync_controls()
        if index == 0:
            message = "As marcações foram removidas. Os versos voltaram a ficar pendentes."
        else:
            message = (
                f"As marcações do verso {index + 1} em diante foram removidas; "
                "os versos anteriores foram mantidos."
            )
        self._toast.show_message(message, "info", timeout_ms=5500)

    def _mark_next(self) -> None:
        if self._selected_verse_index is not None:
            self._remarcar_selected()
            return
        session = self._session
        reason = self._mark_block_reason()
        if reason is not None or session is None:
            self._refresh_sync_controls()
            if reason is not None and "anterior ao último verso" in reason:
                self._toast.show_message(reason, "error", timeout_ms=3800)
            return

        time_ms = self._current_mark_time()
        order_reason = session.block_reason(time_ms)
        if order_reason is not None:
            self._refresh_sync_controls()
            if "anterior ao último verso" in order_reason:
                self._toast.show_message(order_reason, "error", timeout_ms=3800)
            return

        try:
            session.mark(time_ms)
        except SyncError as exc:
            self._toast.show_message(str(exc), "error", timeout_ms=3800)
            return

        self._verse_list.update_states(session)
        self._refresh_sync_controls()
        if session.is_complete:
            self._toast.show_message(
                "Todos os versos foram marcados! Agora é só salvar o arquivo .lrc.",
                "success",
                timeout_ms=5200,
            )

    def _undo_mark(self) -> None:
        if self._session is None or self._session.marked_count == 0:
            return
        self._session.undo()
        self._selected_verse_index = None
        self._verse_list.select_index(None)
        self._verse_list.update_states(self._session)
        self._refresh_sync_controls()

    def _reset_marks(self) -> None:
        if self._session is None or self._session.marked_count == 0:
            return
        self._session.reset()
        self._selected_verse_index = None
        self._verse_list.select_index(None)
        self._verse_list.update_states(self._session)
        self._refresh_sync_controls()

    # ------------------------------------------------------------------
    # Keyboard shortcuts (active in synchronized mode, outside text fields)
    # ------------------------------------------------------------------
    @staticmethod
    def _is_typing(widget: QWidget | None) -> bool:
        return isinstance(widget, _TEXT_INPUT_TYPES)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if (
            event.type() != QEvent.Type.KeyPress
            or self._mode != MODE_SYNCED
            or self._page != PAGE_STUDIO
            or self._shutting_down
        ):
            return super().eventFilter(watched, event)

        app = QApplication.instance()
        if app is None or not self.isActiveWindow():
            return False
        if app.activeModalWidget() is not None or app.activePopupWidget() is not None:
            return False
        if self._is_typing(app.focusWidget()):
            return False

        key_event: QKeyEvent = event
        key = key_event.key()
        modifiers = key_event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier

        if modifiers == Qt.KeyboardModifier.ControlModifier and key == Qt.Key.Key_Z:
            if not key_event.isAutoRepeat():
                self._undo_mark()
            return True
        if modifiers != Qt.KeyboardModifier.NoModifier:
            return False

        if key_event.isAutoRepeat():
            # Let auto-repeat do nothing for single-shot shortcuts.
            if key in (
                Qt.Key.Key_Space,
                Qt.Key.Key_P,
                Qt.Key.Key_Left,
                Qt.Key.Key_Right,
                Qt.Key.Key_Home,
            ):
                return True
            return False

        if key == Qt.Key.Key_Space:
            self._mark_next()
            return True
        if key == Qt.Key.Key_P:
            self._toggle_play()
            return True
        if key == Qt.Key.Key_Left:
            self._seek_by(-5000)
            return True
        if key == Qt.Key.Key_Right:
            self._seek_by(5000)
            return True
        if key == Qt.Key.Key_Home:
            self._restart()
            return True
        return False

    # ------------------------------------------------------------------
    # Preview copy
    # ------------------------------------------------------------------
    def _copy_preview(self) -> None:
        text = self._preview_edit.toPlainText()
        if not text:
            return
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)
        self._copy_token += 1
        token = self._copy_token
        self._copy_btn.setText("Copiado!")
        set_button_icon(self._copy_btn, "check", "success", base_size=14)
        QTimer.singleShot(1800, lambda: self._restore_copy_button(token))

    def _restore_copy_button(self, token: int) -> None:
        if token != self._copy_token or self._shutting_down:
            return
        self._copy_btn.setText("Copiar")
        set_button_icon(self._copy_btn, "copy", "ghost", base_size=14)

    # ------------------------------------------------------------------
    # Saving
    # ------------------------------------------------------------------
    def _save(self) -> None:
        title = self._title_edit.text().strip()
        raw_lyrics = self._lyrics_edit.toPlainText()
        lines = split_lyrics(raw_lyrics)

        valid = True
        focus_target: QWidget | None = None
        if not title:
            if self._title_from_audio:
                self._show_field_error(
                    self._title_error,
                    self._title_edit,
                    "Escolha um arquivo de áudio ou desligue o nome automático para digitar o título.",
                )
                focus_target = focus_target or self._auto_title_switch
            else:
                self._show_field_error(self._title_error, self._title_edit, "Dê um título à música.")
                focus_target = focus_target or self._title_edit
            valid = False
        if not lines:
            self._show_field_error(self._lyrics_error, self._lyrics_edit, "Digite ou cole a letra da música.")
            focus_target = focus_target or self._lyrics_edit
            valid = False
        if not valid:
            if focus_target is not None:
                focus_target.setFocus(Qt.FocusReason.OtherFocusReason)
            self._toast.show_message("Preencha o título e a letra para salvar o arquivo.", "error")
            return

        is_edit = bool(self._editing_path)
        metadata = self._editing_metadata if is_edit else None
        if self._mode == MODE_SYNCED:
            session_matches = self._session is not None and list(self._session.lines) == lines
            editing_complete = (
                is_edit
                and session_matches
                and self._session is not None
                and self._session.is_complete
            )
            if not editing_complete:
                if not self._audio_path:
                    self._toast.show_message(
                        "Escolha um arquivo de áudio e marque os versos antes de salvar.",
                        "error",
                    )
                    self._audio_card.choose_button().setFocus(Qt.FocusReason.OtherFocusReason)
                    return
                if not self._audio_ok:
                    self._toast.show_message(
                        "O áudio atual não pôde ser reproduzido. Escolha outro arquivo antes de salvar.",
                        "error",
                    )
                    self._audio_card.choose_button().setFocus(Qt.FocusReason.OtherFocusReason)
                    return

            if not session_matches:
                self._lines = lines
                self._session = SyncSession(lines)
                self._selected_verse_index = None
                self._verse_list.set_lines(lines)
                self._verse_list.select_index(None)
                self._verse_list.update_states(self._session)
                self._refresh_sync_controls()

            if not self._session.is_complete:
                remaining = self._session.remaining
                word = "verso" if remaining == 1 else "versos"
                self._toast.show_message(
                    f"Ainda falta {remaining} {word} para marcar. Pressione Espaço a cada troca de verso.",
                    "error",
                    timeout_ms=6500,
                )
                return

            duration_ms = self._duration_ms
            if not duration_ms and is_edit:
                duration_ms = self._loaded_length_ms
            try:
                content = build_synced(
                    title,
                    lines,
                    self._session.times,
                    duration_ms=duration_ms or None,
                    metadata=metadata,
                )
            except ValueError as exc:
                self._toast.show_message(str(exc), "error")
                return
        else:
            try:
                content = build_unsynced(title, raw_lyrics, metadata=metadata)
            except ValueError as exc:
                self._toast.show_message(str(exc), "error")
                return

        if is_edit:
            target = self._editing_path
        else:
            filename = filename_for_title(title)
            default_path = str(Path(self._default_save_dir()) / filename)
            selected, _ = QFileDialog.getSaveFileName(
                self,
                "Salvar arquivo .lrc",
                default_path,
                "Arquivo LRC (*.lrc);;Todos os arquivos (*)",
            )
            if not selected:
                return
            target = ensure_lrc_extension(selected)

        try:
            saved = save_lrc(target, content)
        except OSError as exc:
            detail = exc.strerror or str(exc) or "erro desconhecido"
            self._toast.show_message(f"Não foi possível salvar o arquivo: {detail}", "error", timeout_ms=8000)
            return

        self._last_saved_path = str(saved)
        self._last_dir = str(saved.parent)
        self._settings.setValue("last_dir", self._last_dir)
        if is_edit:
            self._editing_path = str(saved)
            self._update_editing_chrome()
        if self._mode == MODE_SYNCED and self._audio_path:
            audio_name = Path(self._audio_path).name
            audio_path = self._audio_path
        elif self._mode == MODE_SYNCED and is_edit:
            entry = self._library.get(self._editing_path)
            audio_name = entry.audio_name if entry is not None else ""
            audio_path = entry.audio_path if entry is not None else ""
        else:
            audio_name = ""
            audio_path = ""
        self._library.add(str(saved), audio_name=audio_name, audio_path=audio_path)
        self._persist_library()
        self._library_page.refresh()
        folder = str(saved.parent)

        def open_folder() -> None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

        message = (
            f"“{saved.name}” atualizado com sucesso."
            if is_edit
            else f"“{saved.name}” salvo com sucesso."
        )
        self._toast.show_message(
            message,
            "success",
            action_label="Abrir pasta",
            action=open_folder,
            timeout_ms=7000,
        )

    # ------------------------------------------------------------------
    # Drag and drop audio
    # ------------------------------------------------------------------
    @staticmethod
    def _drop_audio_path(mime) -> str | None:
        if mime is None or not mime.hasUrls():
            return None
        for url in mime.urls():
            if not url.isLocalFile():
                continue
            candidate = Path(url.toLocalFile())
            if candidate.is_file() and is_supported_audio(candidate):
                return str(candidate)
        return None

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if self._page != PAGE_STUDIO:
            event.ignore()
            return
        if self._drop_audio_path(event.mimeData()) is not None:
            event.acceptProposedAction()
            if self._mode == MODE_SYNCED:
                self._audio_card.set_dragging(True)
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802
        if self._page != PAGE_STUDIO:
            event.ignore()
            return
        if self._drop_audio_path(event.mimeData()) is not None:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:  # noqa: N802
        self._audio_card.set_dragging(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        self._audio_card.set_dragging(False)
        if self._page != PAGE_STUDIO:
            event.ignore()
            return
        path = self._drop_audio_path(event.mimeData())
        if path is None:
            event.ignore()
            return
        event.acceptProposedAction()
        if self._mode != MODE_SYNCED:
            self._switch_mode(MODE_SYNCED)
        # If the user was typing, release the editor focus so shortcuts work.
        app = QApplication.instance()
        if app is not None and self._is_typing(app.focusWidget()):
            app.focusWidget().clearFocus()
        self._load_audio(path)

    # ------------------------------------------------------------------
    # Window events
    # ------------------------------------------------------------------
    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        toast = getattr(self, "_toast", None)
        if toast is not None and toast.isVisible():
            toast.reposition()

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        self._shutting_down = True
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        toast = getattr(self, "_toast", None)
        if toast is not None:
            toast.hide()
        try:
            self._player.shutdown()
        except Exception:
            pass
        super().closeEvent(event)
