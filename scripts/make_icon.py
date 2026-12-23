"""Gera assets/icon.png e assets/icon.ico a partir do logotipo desenhado com QPainter."""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# O logotipo não usa texto, então o backend offscreen é suficiente e não abre janela.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QGuiApplication

from lrcstudio.ui.logo import render_logo_pixmap

ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def _png_bytes(size: int) -> bytes:
    pixmap = render_logo_pixmap(size)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    pixmap.save(buffer, "PNG")
    return bytes(buffer.data())


def build_ico(png_by_size: dict[int, bytes]) -> bytes:
    """Monta um .ico com PNGs embutidos (formato suportado desde o Windows Vista)."""
    sizes = sorted(png_by_size)
    header = struct.pack("<HHH", 0, 1, len(sizes))
    entries: list[bytes] = []
    payload: list[bytes] = []
    offset = 6 + 16 * len(sizes)
    for size in sizes:
        data = png_by_size[size]
        dimension = 0 if size >= 256 else size
        entries.append(
            struct.pack("<BBBBHHII", dimension, dimension, 0, 0, 1, 32, len(data), offset)
        )
        payload.append(data)
        offset += len(data)
    return header + b"".join(entries) + b"".join(payload)


def main() -> int:
    _app = QGuiApplication.instance() or QGuiApplication(["make-icon"])
    assets = ROOT / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    pngs = {size: _png_bytes(size) for size in ICO_SIZES}
    (assets / "icon.png").write_bytes(pngs[256])
    (assets / "icon.ico").write_bytes(build_ico(pngs))
    print(f"Gerados: {assets / 'icon.png'} e {assets / 'icon.ico'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
