"""On-screen HUD for scan results.

TODO: port from active_scanner.ScanDisplay (confidence promotion/decay logic plus
rendering the current scan into a DrawableSurface overlay via TextBox/LabeledBox).
"""

from __future__ import annotations

from typing import Any


class ScanDisplay:
    """Tracks and renders the current scan result. Placeholder (no-op)."""

    def __init__(self) -> None:
        self.current_scan: Any = None
        # TODO: port confidence tracking / decay state.

    def update_prediction(self, ping: Any, confidence: float) -> None:
        # TODO: promote or decay the displayed scan based on confidence.
        pass

    def tick(self) -> None:
        # TODO: decay confidence when there was no update this tick.
        pass

    def draw_hud(self, surface: Any) -> None:
        # TODO: render the current scan into the overlay surface.
        pass
