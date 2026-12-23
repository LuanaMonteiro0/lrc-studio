"""Safe writing of the generated .lrc file."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def save_lrc(path: str | os.PathLike[str], content: str) -> Path:
    """Write ``content`` as UTF-8 (no BOM) to ``path`` atomically.

    A temporary file is written in the same directory and then renamed over the
    destination, so an interruption never leaves a half-written .lrc. The
    destination directory must already exist. Raises OSError on failure.
    """
    destination = Path(path)
    parent = destination.parent if str(destination.parent) else Path(".")
    if not parent.exists():
        raise FileNotFoundError(f"A pasta de destino não existe: {parent}")
    if not parent.is_dir():
        raise NotADirectoryError(f"O destino não é uma pasta: {parent}")
    if destination.is_dir():
        raise IsADirectoryError(f"O destino é uma pasta: {destination}")

    payload = content.encode("utf-8")
    fd, temp_name = tempfile.mkstemp(prefix=".lrcstudio-", suffix=".tmp", dir=parent)
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, destination)
    except BaseException:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return destination
