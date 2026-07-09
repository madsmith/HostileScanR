"""Capture-subsystem display enumeration and thumbnails.

This uses ``mss`` to enumerate and grab displays, which is a *different*
subsystem from Qt's screen enumeration used for rendering/overlays. The two are
not guaranteed to list displays in the same order, which is exactly why the
Configure Displays UI lets the user reconcile them.

Indices here are 1-based and match the ``mss`` physical-monitor numbering
(``mss.monitors[0]`` is the virtual "all displays" bounding box and is skipped),
consistent with the parent project's ``--monitor`` CLI convention.
"""

from __future__ import annotations

from dataclasses import dataclass

import mss
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap


@dataclass(frozen=True)
class CaptureDisplay:
    """A single capture-subsystem display."""

    index: int  # 1-based mss monitor index
    left: int
    top: int
    width: int
    height: int


def list_capture_displays() -> list[CaptureDisplay]:
    """Enumerate physical capture displays (mss monitor order)."""
    with mss.mss() as sct:
        monitors = sct.monitors
    displays: list[CaptureDisplay] = []
    for i, mon in enumerate(monitors):
        if i == 0:
            # Index 0 is the virtual union of all monitors; skip it.
            continue
        displays.append(
            CaptureDisplay(
                index=i,
                left=mon["left"],
                top=mon["top"],
                width=mon["width"],
                height=mon["height"],
            )
        )
    return displays


def grab_thumbnail(display: CaptureDisplay, max_size: int = 360) -> QPixmap:
    """Capture ``display`` and return a QPixmap scaled to fit ``max_size``."""
    region = {
        "left": display.left,
        "top": display.top,
        "width": display.width,
        "height": display.height,
    }
    with mss.mss() as sct:
        shot = sct.grab(region)

    image = QImage(
        shot.rgb,
        shot.width,
        shot.height,
        shot.width * 3,
        QImage.Format_RGB888,
    ).copy()  # copy() detaches from the temporary mss buffer

    pixmap = QPixmap.fromImage(image)
    return pixmap.scaled(
        max_size,
        max_size,
        Qt.KeepAspectRatio,
        Qt.SmoothTransformation,
    )
