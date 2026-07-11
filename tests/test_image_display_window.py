"""Tests for the preview (ImageDisplayWindow)."""

from __future__ import annotations

import numpy as np

from hostile_scanner.ui.components import LabeledBox
from hostile_scanner.ui.image_display_window import ImageDisplayWindow


def _frame() -> np.ndarray:
    return np.zeros((30, 40, 3), dtype=np.uint8)


def test_set_frame_sets_image_and_surface_dims(qapp):
    win = ImageDisplayWindow()
    win.set_frame(_frame())
    assert win._image is not None
    assert win.surface_width() == 40
    assert win.surface_height() == 30


def test_set_drawables_replaces(qapp):
    win = ImageDisplayWindow()
    win.set_frame(_frame())
    box = LabeledBox(x1=0, y1=0, x2=10, y2=10, label="x")
    win.set_drawables([box])
    assert win._drawables == [box]


def test_close_emits_closed(qapp):
    win = ImageDisplayWindow()
    fired: list[bool] = []
    win.closed.connect(lambda: fired.append(True))
    win.close()
    assert fired == [True]
