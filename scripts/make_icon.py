"""Generate the application icon from the animated radar/bullseye logo.

Renders a single frozen frame of AnimatedLogo to a transparent PNG, then builds a
multi-size Windows .ico from it. Both are written to the package's assets/ dir and
committed, so the app (and a future PyInstaller build) can use them without
regenerating.

    uv run python scripts/make_icon.py
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

from PIL import Image
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication

from hostile_scanner.ui.components.animated_logo import AnimatedLogo

_ASSETS = Path(__file__).resolve().parent.parent / "src" / "hostile_scanner" / "assets"
_SWEEP_ANGLE_DEG = 45.0  # beam pointing up-right, trail sweeping behind it
_BASE_SIZE = 256
_ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]


def _render(size: int) -> QImage:
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.Antialiasing, True)
        margin = size * 0.02  # small inset so the outer ring isn't clipped
        rect = QRectF(margin, margin, size - 2 * margin, size - 2 * margin)
        AnimatedLogo(sweep_angle_deg=_SWEEP_ANGLE_DEG).draw(painter, rect)
    finally:
        painter.end()
    return image


def main() -> int:
    QApplication([])
    _ASSETS.mkdir(parents=True, exist_ok=True)

    png_path = _ASSETS / "icon.png"
    ico_path = _ASSETS / "icon.ico"

    _render(_BASE_SIZE).save(str(png_path), "PNG")
    Image.open(png_path).save(str(ico_path), sizes=[(s, s) for s in _ICO_SIZES])

    print(f"Wrote {png_path}")
    print(f"Wrote {ico_path} ({', '.join(str(s) for s in _ICO_SIZES)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
