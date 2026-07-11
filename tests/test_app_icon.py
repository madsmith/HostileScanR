"""Test that the bundled application icon loads."""

from __future__ import annotations

from hostile_scanner.ui.app_icon import app_icon


def test_app_icon_loads_multiple_sizes(qapp):
    icon = app_icon()
    assert not icon.isNull()
    sizes = {(s.width(), s.height()) for s in icon.availableSizes()}
    assert (16, 16) in sizes
    assert (256, 256) in sizes
