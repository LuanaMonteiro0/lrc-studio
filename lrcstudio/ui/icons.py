"""Small stroke icons rendered from inline SVG, so there are no image assets to load."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_ICONS: dict[str, str] = {
    "play": (
        '<path d="M8 5.1v13.8a.75.75 0 0 0 1.14.64l11.2-6.9a.75.75 0 0 0 0-1.28L9.14 4.46A.75.75 0 0 0 8 5.1z" '
        'fill="{color}" stroke="none"/>'
    ),
    "pause": (
        '<rect x="6" y="4.5" width="4.2" height="15" rx="1.4" fill="{color}" stroke="none"/>'
        '<rect x="13.8" y="4.5" width="4.2" height="15" rx="1.4" fill="{color}" stroke="none"/>'
    ),
    "skip-back": (
        '<polygon points="19 20 9 12 19 4 19 20" fill="{color}" stroke="none"/>'
        '<rect x="4.5" y="4" width="2.6" height="16" rx="1.2" fill="{color}" stroke="none"/>'
    ),
    "skip-forward": (
        '<polygon points="5 20 15 12 5 4 5 20" fill="{color}" stroke="none"/>'
        '<rect x="16.9" y="4" width="2.6" height="16" rx="1.2" fill="{color}" stroke="none"/>'
    ),
    "restart": (
        '<path d="M3.3 12a8.7 8.7 0 1 0 2.55-6.15L3 8.5"/>'
        '<polyline points="3 3.8 3 8.5 7.7 8.5"/>'
    ),
    "undo": (
        '<polyline points="9 14 4 9 9 4"/>'
        '<path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>'
    ),
    "music": (
        '<path d="M9 18V5l12-2v13"/>'
        '<circle cx="6" cy="18" r="3"/>'
        '<circle cx="18" cy="16" r="3"/>'
    ),
    "file": (
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<polyline points="14 2 14 8 20 8"/>'
        '<line x1="8" y1="13" x2="16" y2="13"/>'
        '<line x1="8" y1="17" x2="13" y2="17"/>'
    ),
    "folder": (
        '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'
    ),
    "copy": (
        '<rect x="9" y="9" width="12" height="12" rx="2"/>'
        '<path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>'
    ),
    "check": '<polyline points="20 6 9 17 4 12"/>',
    "save": (
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="7 10 12 15 17 10"/>'
        '<line x1="12" y1="15" x2="12" y2="3"/>'
    ),
    "alert": (
        '<circle cx="12" cy="12" r="10"/>'
        '<line x1="12" y1="7.5" x2="12" y2="12.5"/>'
        '<line x1="12" y1="16.2" x2="12.01" y2="16.2"/>'
    ),
    "info": (
        '<circle cx="12" cy="12" r="10"/>'
        '<line x1="12" y1="11" x2="12" y2="16.5"/>'
        '<line x1="12" y1="7.6" x2="12.01" y2="7.6"/>'
    ),
    "x": (
        '<line x1="18" y1="6" x2="6" y2="18"/>'
        '<line x1="6" y1="6" x2="18" y2="18"/>'
    ),
    "clock": (
        '<circle cx="12" cy="12" r="10"/>'
        '<polyline points="12 6 12 12 16 14"/>'
    ),
    "headphones": (
        '<path d="M3 14v-2a9 9 0 0 1 18 0v2"/>'
        '<rect x="2.5" y="13" width="4.5" height="7" rx="2"/>'
        '<rect x="17" y="13" width="4.5" height="7" rx="2"/>'
    ),
    "library": (
        '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/>'
        '<path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>'
    ),
    "studio": (
        '<path d="M12 20h9"/>'
        '<path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4z"/>'
    ),
    "search": (
        '<circle cx="11" cy="11" r="7"/>'
        '<line x1="21" y1="21" x2="16.65" y2="16.65"/>'
    ),
    "plus": (
        '<line x1="12" y1="5" x2="12" y2="19"/>'
        '<line x1="5" y1="12" x2="19" y2="12"/>'
    ),
    "trash": (
        '<polyline points="3 6 5 6 21 6"/>'
        '<path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>'
        '<path d="M10 11v6"/><path d="M14 11v6"/>'
        '<path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>'
    ),
    "tag": (
        '<path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/>'
        '<line x1="7" y1="7" x2="7.01" y2="7"/>'
    ),
    "palette": (
        '<path d="M12 3a9 9 0 1 0 0 18h1.4a2.3 2.3 0 0 0 1.9-3.7 2.3 2.3 0 0 1 1.9-3.7H19a2.8 2.8 0 0 0 2.8-2.8A7.8 7.8 0 0 0 12 3z"/>'
        '<circle cx="7.8" cy="11.2" r="1" fill="{color}" stroke="none"/>'
        '<circle cx="10.2" cy="7.6" r="1" fill="{color}" stroke="none"/>'
        '<circle cx="14.4" cy="7.2" r="1" fill="{color}" stroke="none"/>'
        '<circle cx="17.2" cy="10.4" r="1" fill="{color}" stroke="none"/>'
    ),
}


def _svg_source(name: str, color: str, size: int) -> bytes:
    try:
        body = _ICONS[name]
    except KeyError as exc:  # programming error, fail loudly
        raise KeyError(f"Ícone desconhecido: {name}") from exc
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round">{body.format(color=color)}</svg>'
    ).encode("utf-8")


@lru_cache(maxsize=256)
def icon(name: str, color: str = "#F5F1E8", size: int = 20) -> QIcon:
    """Return a crisp QIcon rendered at 2x for high-DPI screens."""
    renderer = QSvgRenderer(QByteArray(_svg_source(name, color, size)))
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, size * scale, size * scale))
    painter.end()
    pixmap.setDevicePixelRatio(float(scale))
    return QIcon(pixmap)


@lru_cache(maxsize=128)
def pixmap(name: str, color: str = "#F5F1E8", size: int = 20) -> QPixmap:
    """Return a QPixmap (logical size ``size``) for QLabel icons."""
    renderer = QSvgRenderer(QByteArray(_svg_source(name, color, size)))
    scale = 2
    result = QPixmap(size * scale, size * scale)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, size * scale, size * scale))
    painter.end()
    result.setDevicePixelRatio(float(scale))
    return result
