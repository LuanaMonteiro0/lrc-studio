"""Library screen: lists saved .lrc paths, filters, tags and a file preview."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QMouseEvent
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core import (
    Library,
    LibraryEntry,
    LrcInfo,
    format_tags,
    guess_audio_name,
    inspect_lrc,
    parse_tags,
)
from . import theme
from .audio import SUPPORTED_AUDIO_EXTENSIONS
from .icons import icon
from .widgets import (
    ElidedLabel,
    make_button,
    set_dynamic_property,
    set_label_pixmap,
)


def _fold(text: str) -> str:
    """Case- and accent-insensitive text used by the search box."""
    decomposed = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def _files_label(count: int) -> str:
    return "1 arquivo" if count == 1 else f"{count} arquivos"


def _verses_label(count: int) -> str:
    return "1 verso" if count == 1 else f"{count} versos"


@dataclass
class _Item:
    entry: LibraryEntry
    info: LrcInfo
    error: str = ""

    @property
    def path(self) -> str:
        return self.entry.path

    @property
    def audio_name(self) -> str:
        if not self.info.synced:
            return ""
        if self.entry.audio_name:
            return self.entry.audio_name
        return guess_audio_name(self.entry.path, SUPPORTED_AUDIO_EXTENSIONS)


class LibraryRow(QFrame):
    """One clickable row in the library list."""

    clicked = Signal(str)
    removeRequested = Signal(str)

    def __init__(self, item: _Item, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.path = item.path
        self.item = item
        self._selected = False

        self.setObjectName("libraryRow")
        self.setProperty("selected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(f"{item.info.title} — {item.info.filename}")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 8, 10)
        layout.setSpacing(10)

        icon_holder = QLabel(self)
        icon_holder.setObjectName("libraryRowIcon")
        icon_holder.setFixedSize(32, 32)
        icon_holder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_label_pixmap(icon_holder, "file", "accent", 16)
        layout.addWidget(icon_holder, 0, Qt.AlignmentFlag.AlignVCenter)

        text_column = QVBoxLayout()
        text_column.setContentsMargins(0, 0, 0, 0)
        text_column.setSpacing(3)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        self.title_label = ElidedLabel(item.info.title, parent=self)
        self.title_label.setObjectName("libraryRowTitle")
        top.addWidget(self.title_label, 1)

        self.badge = QLabel(
            "Sincronizado" if item.info.synced else "Sem sincronia", self
        )
        self.badge.setObjectName("libraryBadge")
        self.badge.setProperty("kind", "synced" if item.info.synced else "unsynced")
        top.addWidget(self.badge, 0, Qt.AlignmentFlag.AlignVCenter)
        text_column.addLayout(top)

        if item.error:
            meta = f"{item.info.filename}  ·  Não foi possível ler o arquivo"
        elif item.info.synced:
            audio = item.audio_name or "não informado"
            meta = f"{item.info.filename}  ·  Áudio: {audio}"
        else:
            meta = item.info.filename
        self.meta_label = ElidedLabel(meta, parent=self)
        self.meta_label.setObjectName("libraryRowMeta")
        text_column.addWidget(self.meta_label)

        tags_text = "  ".join(f"#{tag}" for tag in item.entry.tags)
        self.tags_label = ElidedLabel(tags_text, parent=self)
        self.tags_label.setObjectName("libraryRowTags")
        self.tags_label.setVisible(bool(tags_text))
        text_column.addWidget(self.tags_label)

        layout.addLayout(text_column, 1)

        self.remove_button = make_button(
            "",
            "ghost",
            "trash",
            icon_tone="muted",
            icon_size=14,
            compact=True,
            parent=self,
        )
        self.remove_button.setFixedSize(28, 28)
        self.remove_button.setIconSize(QSize(14, 14))
        self.remove_button.setToolTip("Remover da biblioteca (o arquivo não é apagado)")
        self.remove_button.setAccessibleName("Remover da biblioteca")
        self.remove_button.clicked.connect(lambda: self.removeRequested.emit(self.path))
        layout.addWidget(self.remove_button, 0, Qt.AlignmentFlag.AlignVCenter)

    def set_selected(self, selected: bool) -> None:
        selected = bool(selected)
        if selected == self._selected:
            return
        self._selected = selected
        set_dynamic_property(self, "selected", selected)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.clicked.emit(self.path)
            event.accept()
            return
        super().mouseReleaseEvent(event)


class LibraryPage(QWidget):
    """Full-page library view embedded in the main window."""

    addRequested = Signal()
    editRequested = Signal(str)
    libraryChanged = Signal()
    messageRequested = Signal(str, str)

    def __init__(self, library: Library, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._library = library
        self._items: list[_Item] = []
        self._rows: dict[str, LibraryRow] = {}
        self._selected_path = ""
        self._selected_item: _Item | None = None
        self._tags_owner_path = ""

        self.setObjectName("libraryPage")
        self._build_ui()
        self._wire_signals()
        self.refresh()

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(18)

        outer.addWidget(self._build_list_card(), 48)
        outer.addWidget(self._build_preview_card(), 52)

    def _build_list_card(self) -> QFrame:
        card = QFrame(self)
        card.setObjectName("card")
        card.setMinimumWidth(360)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(0)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(10)
        eyebrow = QLabel("BIBLIOTECA", card)
        eyebrow.setObjectName("eyebrow")
        top_row.addWidget(eyebrow)
        top_row.addStretch(1)
        self._add_button = make_button(
            "Adicionar outros LRCs",
            "primary",
            "plus",
            icon_size=15,
            compact=True,
            parent=card,
        )
        self._add_button.setToolTip("Incluir na biblioteca arquivos .lrc que já estão no computador")
        self._add_button.setAccessibleName("Adicionar outros LRCs à biblioteca")
        top_row.addWidget(self._add_button)
        layout.addLayout(top_row)
        layout.addSpacing(10)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(8)
        title = QLabel("Seus arquivos .lrc", card)
        title.setObjectName("cardTitle")
        title_row.addWidget(title)
        title_row.addStretch(1)
        self._count_label = QLabel("0 arquivos", card)
        self._count_label.setObjectName("counterLabel")
        title_row.addWidget(self._count_label)
        layout.addLayout(title_row)
        layout.addSpacing(12)

        self._search = QLineEdit(card)
        self._search.setObjectName("librarySearch")
        self._search.setPlaceholderText("Buscar por título, arquivo, áudio, tag ou letra…")
        self._search.setClearButtonEnabled(True)
        self._search.setAccessibleName("Buscar na biblioteca")
        self._search_action = self._search.addAction(
            icon("search", theme.tone_color("muted"), 15),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        layout.addWidget(self._search)
        layout.addSpacing(10)

        filters = QHBoxLayout()
        filters.setContentsMargins(0, 0, 0, 0)
        filters.setSpacing(8)

        self._status_combo = QComboBox(card)
        self._status_combo.setObjectName("libraryCombo")
        self._status_combo.addItem("Todos os arquivos", "all")
        self._status_combo.addItem("Sincronizados", "synced")
        self._status_combo.addItem("Sem sincronia", "unsynced")
        self._status_combo.setToolTip("Filtrar pelo tipo de .lrc")
        self._status_combo.setAccessibleName("Filtrar por sincronização")
        self._status_combo.setMinimumWidth(150)
        filters.addWidget(self._status_combo, 1)

        self._tag_combo = QComboBox(card)
        self._tag_combo.setObjectName("libraryCombo")
        self._tag_combo.addItem("Todas as tags", "")
        self._tag_combo.setToolTip("Filtrar por tag")
        self._tag_combo.setAccessibleName("Filtrar por tag")
        self._tag_combo.setMinimumWidth(140)
        filters.addWidget(self._tag_combo, 1)

        self._clear_filters_btn = make_button(
            "Limpar filtros",
            "ghost",
            "x",
            icon_size=12,
            compact=True,
            parent=card,
        )
        self._clear_filters_btn.setToolTip("Limpar busca e filtros")
        self._clear_filters_btn.setVisible(False)
        filters.addWidget(self._clear_filters_btn)
        layout.addLayout(filters)
        layout.addSpacing(12)

        self._list_stack = QStackedWidget(card)
        self._list_stack.setObjectName("libraryStack")
        self._list_stack.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        # Page 0: rows -----------------------------------------------------
        self._scroll = QScrollArea(self._list_stack)
        self._scroll.setObjectName("libraryScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self._content = QWidget()
        self._content.setObjectName("libraryListContent")
        self._rows_layout = QVBoxLayout(self._content)
        self._rows_layout.setContentsMargins(0, 0, 4, 0)
        self._rows_layout.setSpacing(4)
        self._rows_layout.addStretch(1)
        self._scroll.setWidget(self._content)
        self._list_stack.addWidget(self._scroll)

        # Page 1: library empty -------------------------------------------
        empty_page = QWidget(self._list_stack)
        empty_page.setObjectName("libraryEmptyPage")
        empty_layout = QVBoxLayout(empty_page)
        empty_layout.setContentsMargins(24, 24, 24, 24)
        empty_layout.setSpacing(8)
        empty_layout.addStretch(1)

        empty_icon = QLabel(empty_page)
        empty_icon.setObjectName("emptyIcon")
        empty_icon.setFixedSize(54, 54)
        empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_label_pixmap(empty_icon, "library", "accent", 24)
        empty_layout.addWidget(empty_icon, 0, Qt.AlignmentFlag.AlignHCenter)

        empty_title = QLabel("Sua biblioteca está vazia", empty_page)
        empty_title.setObjectName("emptyTitle")
        empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(empty_title)

        empty_text = QLabel(
            "Ao salvar um .lrc no Estúdio, o caminho dele fica guardado aqui.\n"
            "Você também pode adicionar arquivos que já tem no computador.",
            empty_page,
        )
        empty_text.setObjectName("emptyText")
        empty_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_text.setWordWrap(True)
        empty_layout.addWidget(empty_text)

        self._empty_add_btn = make_button(
            "Adicionar outros LRCs",
            "secondary",
            "plus",
            icon_size=15,
            parent=empty_page,
        )
        empty_layout.addWidget(self._empty_add_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addStretch(1)
        self._list_stack.addWidget(empty_page)

        # Page 2: no results ----------------------------------------------
        no_results = QWidget(self._list_stack)
        no_results.setObjectName("libraryNoResultsPage")
        no_results_layout = QVBoxLayout(no_results)
        no_results_layout.setContentsMargins(24, 24, 24, 24)
        no_results_layout.setSpacing(8)
        no_results_layout.addStretch(1)

        no_results_icon = QLabel(no_results)
        no_results_icon.setObjectName("emptyIcon")
        no_results_icon.setFixedSize(54, 54)
        no_results_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_label_pixmap(no_results_icon, "search", "accent", 24)
        no_results_layout.addWidget(no_results_icon, 0, Qt.AlignmentFlag.AlignHCenter)

        no_results_title = QLabel("Nenhum .lrc encontrado", no_results)
        no_results_title.setObjectName("emptyTitle")
        no_results_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        no_results_layout.addWidget(no_results_title)

        no_results_text = QLabel(
            "Tente outro termo ou ajuste os filtros.", no_results
        )
        no_results_text.setObjectName("emptyText")
        no_results_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        no_results_text.setWordWrap(True)
        no_results_layout.addWidget(no_results_text)

        self._no_results_clear_btn = make_button(
            "Limpar filtros", "secondary", "x", icon_size=13, parent=no_results
        )
        no_results_layout.addWidget(
            self._no_results_clear_btn, 0, Qt.AlignmentFlag.AlignHCenter
        )
        no_results_layout.addStretch(1)
        self._list_stack.addWidget(no_results)

        layout.addWidget(self._list_stack, 1)
        return card

    def _build_preview_card(self) -> QFrame:
        card = QFrame(self)
        card.setObjectName("card")
        card.setMinimumWidth(360)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(0)

        eyebrow = QLabel("PRÉVIA DO ARQUIVO", card)
        eyebrow.setObjectName("eyebrow")
        layout.addWidget(eyebrow)
        layout.addSpacing(10)

        self._preview_stack = QStackedWidget(card)
        self._preview_stack.setObjectName("libraryPreviewStack")

        # Page 0: nothing selected ----------------------------------------
        placeholder = QWidget(self._preview_stack)
        placeholder.setObjectName("libraryEmptyPage")
        placeholder_layout = QVBoxLayout(placeholder)
        placeholder_layout.setContentsMargins(24, 24, 24, 24)
        placeholder_layout.setSpacing(8)
        placeholder_layout.addStretch(1)

        placeholder_icon = QLabel(placeholder)
        placeholder_icon.setObjectName("emptyIcon")
        placeholder_icon.setFixedSize(54, 54)
        placeholder_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_label_pixmap(placeholder_icon, "file", "accent", 24)
        placeholder_layout.addWidget(
            placeholder_icon, 0, Qt.AlignmentFlag.AlignHCenter
        )

        self._placeholder_title = QLabel("Selecione um arquivo", placeholder)
        self._placeholder_title.setObjectName("emptyTitle")
        self._placeholder_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder_layout.addWidget(self._placeholder_title)

        self._placeholder_text = QLabel(
            "Clique em um .lrc da lista para ver a prévia, as tags e o áudio usado como base.",
            placeholder,
        )
        self._placeholder_text.setObjectName("emptyText")
        self._placeholder_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder_text.setWordWrap(True)
        placeholder_layout.addWidget(self._placeholder_text)
        placeholder_layout.addStretch(1)
        self._preview_stack.addWidget(placeholder)

        # Page 1: selected file -------------------------------------------
        detail = QWidget(self._preview_stack)
        detail.setObjectName("libraryPreviewDetail")
        detail_layout = QVBoxLayout(detail)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        detail_layout.setSpacing(0)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(10)
        self._preview_title = QLabel("", detail)
        self._preview_title.setObjectName("libraryPreviewTitle")
        self._preview_title.setTextFormat(Qt.TextFormat.PlainText)
        self._preview_title.setWordWrap(True)
        self._preview_title.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        title_row.addWidget(self._preview_title, 1)
        self._preview_badge = QLabel("Sem sincronia", detail)
        self._preview_badge.setObjectName("libraryBadge")
        self._preview_badge.setProperty("kind", "unsynced")
        title_row.addWidget(self._preview_badge, 0, Qt.AlignmentFlag.AlignTop)
        detail_layout.addLayout(title_row)
        detail_layout.addSpacing(9)

        pill = QFrame(detail)
        pill.setObjectName("fileNamePill")
        pill.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        pill_layout = QHBoxLayout(pill)
        pill_layout.setContentsMargins(9, 6, 11, 6)
        pill_layout.setSpacing(7)
        pill_icon = QLabel(pill)
        pill_icon.setFixedSize(16, 16)
        pill_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_label_pixmap(pill_icon, "file", "accent", 14)
        pill_layout.addWidget(pill_icon)
        self._preview_filename = QLabel(pill)
        self._preview_filename.setObjectName("fileNameText")
        self._preview_filename.setTextFormat(Qt.TextFormat.PlainText)
        pill_layout.addWidget(self._preview_filename)

        pill_row = QHBoxLayout()
        pill_row.setContentsMargins(0, 0, 0, 0)
        pill_row.setSpacing(8)
        pill_row.addWidget(pill, 0, Qt.AlignmentFlag.AlignVCenter)
        pill_row.addStretch(1)
        self._edit_btn = make_button(
            "Editar no Estúdio",
            "primary",
            "studio",
            icon_size=14,
            compact=True,
            parent=detail,
        )
        self._edit_btn.setToolTip(
            "Abrir este .lrc no Estúdio para editar a letra, vincular um áudio e ajustar a sincronia"
        )
        self._edit_btn.setAccessibleName("Editar este LRC no Estúdio")
        pill_row.addWidget(self._edit_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        detail_layout.addLayout(pill_row)
        detail_layout.addSpacing(11)

        meta = QFrame(detail)
        meta.setObjectName("libraryMeta")
        meta_grid = QGridLayout(meta)
        meta_grid.setContentsMargins(12, 10, 12, 10)
        meta_grid.setHorizontalSpacing(12)
        meta_grid.setVerticalSpacing(6)
        meta_grid.setColumnStretch(1, 1)

        self._audio_label = QLabel("Baseado no áudio", meta)
        self._audio_label.setObjectName("libraryMetaLabel")
        meta_grid.addWidget(self._audio_label, 0, 0)
        self._preview_audio = ElidedLabel("", parent=meta)
        self._preview_audio.setObjectName("libraryMetaValue")
        meta_grid.addWidget(self._preview_audio, 0, 1)

        folder_label = QLabel("Pasta", meta)
        folder_label.setObjectName("libraryMetaLabel")
        meta_grid.addWidget(folder_label, 1, 0)
        self._preview_folder = ElidedLabel("", parent=meta)
        self._preview_folder.setObjectName("libraryMetaValue")
        meta_grid.addWidget(self._preview_folder, 1, 1)

        detail_layout.addWidget(meta)
        detail_layout.addSpacing(12)

        tags_header = QHBoxLayout()
        tags_header.setContentsMargins(0, 0, 0, 0)
        tags_header.setSpacing(8)
        tags_label = QLabel("Tags", detail)
        tags_label.setObjectName("fieldLabel")
        tags_header.addWidget(tags_label)
        tags_hint = QLabel("separe por vírgula", detail)
        tags_hint.setObjectName("hint")
        tags_header.addWidget(tags_hint)
        tags_header.addStretch(1)
        detail_layout.addLayout(tags_header)
        detail_layout.addSpacing(6)

        tags_row = QHBoxLayout()
        tags_row.setContentsMargins(0, 0, 0, 0)
        tags_row.setSpacing(8)
        self._tags_edit = QLineEdit(detail)
        self._tags_edit.setObjectName("libraryTags")
        self._tags_edit.setPlaceholderText("Ex.: forró, 90s, favorita")
        self._tags_edit.setClearButtonEnabled(True)
        self._tags_edit.setAccessibleName("Tags do arquivo")
        self._tags_action = self._tags_edit.addAction(
            icon("tag", theme.tone_color("muted"), 14),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        tags_row.addWidget(self._tags_edit, 1)
        self._tags_apply_btn = make_button(
            "Aplicar",
            "secondary",
            "check",
            icon_size=13,
            compact=True,
            parent=detail,
        )
        self._tags_apply_btn.setToolTip("Salvar as tags deste arquivo")
        tags_row.addWidget(self._tags_apply_btn)
        detail_layout.addLayout(tags_row)
        detail_layout.addSpacing(12)

        self._preview_edit = QPlainTextEdit(detail)
        self._preview_edit.setObjectName("codePreview")
        self._preview_edit.setReadOnly(True)
        self._preview_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._preview_edit.setTabChangesFocus(True)
        self._preview_edit.setPlaceholderText(
            "Selecione um arquivo da biblioteca para ver o conteúdo."
        )
        self._preview_edit.setAccessibleName("Prévia do arquivo LRC da biblioteca")
        detail_layout.addWidget(self._preview_edit, 1)
        detail_layout.addSpacing(10)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(6)
        self._preview_stats = QLabel("", detail)
        self._preview_stats.setObjectName("statsLabel")
        footer.addWidget(self._preview_stats)
        footer.addStretch(1)

        self._open_folder_btn = make_button(
            "Abrir pasta", "ghost", "folder", icon_size=13, compact=True, parent=detail
        )
        self._open_folder_btn.setToolTip("Abrir a pasta onde este .lrc está salvo")
        footer.addWidget(self._open_folder_btn)

        self._remove_btn = make_button(
            "Remover",
            "ghost",
            "trash",
            icon_size=13,
            compact=True,
            parent=detail,
        )
        self._remove_btn.setToolTip("Remover da biblioteca (o arquivo não é apagado)")
        footer.addWidget(self._remove_btn)
        detail_layout.addLayout(footer)

        self._preview_stack.addWidget(detail)
        layout.addWidget(self._preview_stack, 1)
        return card

    def _wire_signals(self) -> None:
        self._add_button.clicked.connect(self.addRequested.emit)
        self._empty_add_btn.clicked.connect(self.addRequested.emit)
        self._search.textChanged.connect(self._apply_filters)
        self._status_combo.currentIndexChanged.connect(self._apply_filters)
        self._tag_combo.currentIndexChanged.connect(self._apply_filters)
        self._clear_filters_btn.clicked.connect(self._clear_filters)
        self._no_results_clear_btn.clicked.connect(self._clear_filters)
        self._open_folder_btn.clicked.connect(self._open_folder)
        self._edit_btn.clicked.connect(self._request_edit_selected)
        self._remove_btn.clicked.connect(self._remove_selected)
        self._tags_apply_btn.clicked.connect(self._apply_tags)
        self._tags_edit.returnPressed.connect(self._apply_tags)
        self._tags_edit.editingFinished.connect(self._apply_tags)

    # ------------------------------------------------------------------
    # Public helpers (also used by tests)
    # ------------------------------------------------------------------
    def add_button(self):
        return self._add_button

    def edit_button(self):
        return self._edit_btn

    def apply_appearance(self, palette: theme.Palette | None = None) -> None:
        colors = palette or theme.active_palette()
        muted = theme.tone_color("muted", colors)
        self._search_action.setIcon(icon("search", muted, 15))
        self._tags_action.setIcon(icon("tag", muted, 14))

    def selected_path(self) -> str:
        return self._selected_path

    def visible_paths(self) -> list[str]:
        return list(self._rows.keys())

    def select_path(self, path: str) -> bool:
        if path not in self._rows:
            return False
        self._select(path)
        return True

    # ------------------------------------------------------------------
    # Data and filtering
    # ------------------------------------------------------------------
    @staticmethod
    def _build_item(entry: LibraryEntry) -> _Item:
        try:
            info = inspect_lrc(entry.path)
            error = ""
        except OSError as exc:
            source = Path(entry.path)
            error = exc.strerror or str(exc) or "Não foi possível ler o arquivo."
            info = LrcInfo(
                path=entry.path,
                title=source.stem or source.name,
                synced=False,
                verses=0,
                length="",
                content="",
            )
        return _Item(entry=entry, info=info, error=error)

    def refresh(self, select_path: str | None = None) -> None:
        previous = select_path if select_path is not None else self._selected_path
        self._items = [self._build_item(entry) for entry in self._library.entries()]
        self._rebuild_tag_combo()
        self._apply_filters(preferred_path=previous)

    def _rebuild_tag_combo(self) -> None:
        current = self._tag_combo.currentData() or ""
        self._tag_combo.blockSignals(True)
        self._tag_combo.clear()
        self._tag_combo.addItem("Todas as tags", "")
        for tag in self._library.all_tags():
            self._tag_combo.addItem(f"#{tag}", tag)
        if current:
            index = self._tag_combo.findData(current)
            self._tag_combo.setCurrentIndex(index if index >= 0 else 0)
        else:
            self._tag_combo.setCurrentIndex(0)
        self._tag_combo.blockSignals(False)

    def _apply_filters(self, *_args, preferred_path: str | None = None) -> None:
        query = _fold(self._search.text().strip())
        status = self._status_combo.currentData() or "all"
        tag = self._tag_combo.currentData() or ""

        visible: list[_Item] = []
        for item in self._items:
            if status == "synced" and not item.info.synced:
                continue
            if status == "unsynced" and item.info.synced:
                continue
            if tag and not any(_fold(t) == _fold(tag) for t in item.entry.tags):
                continue
            if query:
                haystack = " ".join(
                    [
                        item.info.title,
                        item.path,
                        item.info.filename,
                        item.entry.audio_name,
                        item.audio_name,
                        " ".join(item.entry.tags),
                        item.info.content,
                    ]
                )
                if query not in _fold(haystack):
                    continue
            visible.append(item)

        filtering = bool(query) or status != "all" or bool(tag)
        self._clear_filters_btn.setVisible(filtering)
        self._rebuild_rows(visible)

        if not self._items:
            self._count_label.setText("0 arquivos")
            self._list_stack.setCurrentIndex(1)
            self._clear_selection()
            return
        if not visible:
            self._count_label.setText(f"0 de {_files_label(len(self._items))}")
            self._list_stack.setCurrentIndex(2)
            self._clear_selection()
            return

        total = len(self._items)
        if filtering:
            if len(visible) == total:
                self._count_label.setText(_files_label(total))
            else:
                noun = "arquivo" if total == 1 else "arquivos"
                self._count_label.setText(f"{len(visible)} de {total} {noun}")
        else:
            self._count_label.setText(_files_label(total))
        self._list_stack.setCurrentIndex(0)

        target = preferred_path or self._selected_path
        if not target or not any(item.path == target for item in visible):
            target = visible[0].path
        self._select(target)

    def _rebuild_rows(self, visible: list[_Item]) -> None:
        while self._rows_layout.count():
            layout_item = self._rows_layout.takeAt(0)
            widget = layout_item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

        self._rows = {}
        for item in visible:
            row = LibraryRow(item, self._content)
            row.clicked.connect(self._on_row_clicked)
            row.removeRequested.connect(self._remove_path)
            self._rows[item.path] = row
            self._rows_layout.addWidget(row)
        self._rows_layout.addStretch(1)

    def _clear_filters(self) -> None:
        self._search.blockSignals(True)
        self._search.clear()
        self._search.blockSignals(False)
        self._status_combo.blockSignals(True)
        self._status_combo.setCurrentIndex(0)
        self._status_combo.blockSignals(False)
        self._tag_combo.blockSignals(True)
        self._tag_combo.setCurrentIndex(0)
        self._tag_combo.blockSignals(False)
        self._apply_filters(preferred_path=self._selected_path)

    # ------------------------------------------------------------------
    # Selection and preview
    # ------------------------------------------------------------------
    def _on_row_clicked(self, path: str) -> None:
        self._select(path)

    def _select(self, path: str) -> None:
        if path not in self._rows:
            self._clear_selection()
            return
        if self._selected_path and self._selected_path in self._rows:
            self._rows[self._selected_path].set_selected(False)
        self._selected_path = path
        self._rows[path].set_selected(True)
        item = next((entry for entry in self._items if entry.path == path), None)
        self._selected_item = item
        self._show_preview(item)

    def _clear_selection(self) -> None:
        if self._selected_path and self._selected_path in self._rows:
            self._rows[self._selected_path].set_selected(False)
        self._selected_path = ""
        self._selected_item = None
        self._show_preview(None)

    def _show_preview(self, item: _Item | None) -> None:
        if item is None:
            self._preview_stack.setCurrentIndex(0)
            if not self._items:
                self._placeholder_title.setText("Nada para pré-visualizar")
                self._placeholder_text.setText(
                    "Os arquivos .lrc salvos no Estúdio aparecem aqui. "
                    "Use “Adicionar outros LRCs” para incluir arquivos do computador."
                )
            else:
                self._placeholder_title.setText("Selecione um arquivo")
                self._placeholder_text.setText(
                    "Clique em um .lrc da lista para ver a prévia, as tags e o áudio usado como base."
                )
            self._tags_owner_path = ""
            return

        info = item.info
        self._preview_stack.setCurrentIndex(1)
        self._edit_btn.setEnabled(not bool(item.error))
        self._preview_title.setText(info.title)
        self._preview_badge.setText(
            "Sincronizado" if info.synced else "Sem sincronia"
        )
        set_dynamic_property(
            self._preview_badge,
            "kind",
            "synced" if info.synced else "unsynced",
            recursive=False,
        )
        self._preview_filename.setText(info.filename)
        self._preview_filename.setToolTip(item.path)

        show_audio = info.synced
        self._audio_label.setVisible(show_audio)
        self._preview_audio.setVisible(show_audio)
        if show_audio:
            audio = item.audio_name or "Não informado"
            self._preview_audio.set_full_text(audio)
            if item.entry.audio_name:
                self._preview_audio.setToolTip(item.entry.audio_name)
            else:
                self._preview_audio.setToolTip(
                    "O arquivo .lrc não informa o áudio original."
                )

        folder = str(Path(item.path).parent)
        self._preview_folder.set_full_text(folder)
        self._preview_folder.setToolTip(item.path)

        self._tags_owner_path = item.path
        self._tags_edit.blockSignals(True)
        self._tags_edit.setText(format_tags(item.entry.tags))
        self._tags_edit.blockSignals(False)

        if item.error:
            content = f"Não foi possível ler este arquivo.\n\n{item.error}"
        else:
            content = info.content
        self._preview_edit.setPlainText(content)

        chars = len(info.content)
        chars_text = "1 caractere" if chars == 1 else f"{chars} caracteres"
        self._preview_stats.setText(f"{_verses_label(info.verses)} · {chars_text}")

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def _request_edit_selected(self) -> None:
        item = self._selected_item
        if item is not None and not item.error:
            self.editRequested.emit(item.path)

    def _open_folder(self) -> None:
        if self._selected_item is not None:
            folder = str(Path(self._selected_item.path).parent)
        else:
            folder = ""
        if folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def _apply_tags(self) -> None:
        path = self._tags_owner_path or self._selected_path
        if not path:
            return
        entry = self._library.get(path)
        if entry is None:
            return
        new_tags = parse_tags(self._tags_edit.text())
        if new_tags == entry.tags:
            # Normalize the visible text when the user leaves the field.
            formatted = format_tags(new_tags)
            if self._tags_edit.text() != formatted:
                self._tags_edit.blockSignals(True)
                self._tags_edit.setText(formatted)
                self._tags_edit.blockSignals(False)
            return
        self._library.set_tags(path, new_tags)
        self._tags_edit.blockSignals(True)
        self._tags_edit.setText(format_tags(new_tags))
        self._tags_edit.blockSignals(False)
        self.libraryChanged.emit()
        self.refresh(select_path=path if path in {i.path for i in self._items} else None)

    def _remove_selected(self) -> None:
        if self._selected_path:
            self._remove_path(self._selected_path)

    def _remove_path(self, path: str) -> None:
        entry = self._library.get(path)
        if entry is None:
            return
        name = Path(entry.path).name
        self._library.remove(path)
        if self._selected_path == path:
            self._selected_path = ""
            self._selected_item = None
        self.libraryChanged.emit()
        self.refresh()
        self.messageRequested.emit(
            f"“{name}” saiu da biblioteca. O arquivo continua salvo no computador.",
            "info",
        )
