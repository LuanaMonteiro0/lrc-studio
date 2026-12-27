"""Application entry point."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from .core import AppearanceSettings
from .ui.logo import make_app_icon
from .ui.main_window import MainWindow
from .ui.theme import apply_theme


def _set_windows_app_id() -> None:
    """Give the taskbar its own identity so it shows our icon, not python's."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LRCStudio.Desktop.1")
    except Exception:
        pass


def create_app(argv: Sequence[str] | None = None) -> QApplication:
    existing = QApplication.instance()
    if isinstance(existing, QApplication):
        app = existing
    else:
        _set_windows_app_id()
        app = QApplication(list(argv) if argv is not None else sys.argv)
        app.setOrganizationName("LRC Studio")
        app.setOrganizationDomain("lrcstudio.local")
        app.setApplicationName("LRC Studio")
        app.setApplicationDisplayName("LRC Studio")
        stored = QSettings("LRC Studio", "LRC Studio").value("appearance/settings", "")
        appearance = AppearanceSettings.from_json(stored)
        apply_theme(app, appearance)
        app.setWindowIcon(make_app_icon())
    return app


def main(argv: Sequence[str] | None = None) -> int:
    app = create_app(argv)
    window = MainWindow()
    window.show()
    return app.exec()
