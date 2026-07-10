"""Tests for the HUD overlay window attributes."""

from __future__ import annotations

from PySide6.QtCore import Qt

from hostile_scanner.ui.overlay import Overlay


def test_overlay_is_click_through_and_non_activating(qapp):
    overlay = Overlay()
    # Showing the overlay must not steal activation from the active window
    # (otherwise the focus-gated main-window animation pauses).
    assert overlay.testAttribute(Qt.WA_ShowWithoutActivating)
    assert overlay.testAttribute(Qt.WA_TransparentForMouseEvents)
    assert bool(overlay.windowFlags() & Qt.WindowDoesNotAcceptFocus)
