"""Application icon loader.

Loads the multi-size .ico bundled in the package's assets/ dir (generated from the
animated radar/bullseye logo by scripts/make_icon.py). Used for the window title
bar, taskbar, and system tray. Call after the QApplication exists.
"""

from __future__ import annotations

from functools import lru_cache
from importlib.resources import files

from PySide6.QtGui import QIcon


@lru_cache(maxsize=1)
def app_icon() -> QIcon:
    """Return the application QIcon (cached)."""
    icon_path = files("hostile_scanner").joinpath("assets", "icon.ico")
    return QIcon(str(icon_path))
