"""On-screen HUD for scan results.

Ported from active_scanner.ScanDisplay. Tracks the currently-displayed ping scan
with a running confidence, promoting a new value when a stronger/consistent read
arrives and decaying trust when reads are unknown, inconsistent, or absent. When
confident enough, renders the scan into a DrawableSurface (the overlay) as a
labeled text box.

The prediction/decay state (update_prediction/tick) is plain Python and can run on
the scan worker thread; draw_hud builds Qt drawables and must be called on the UI
thread.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from hostile_scanner.analyzer import (
    PingAnalysis,
    PingAnalysisResult,
    PingUnknown,
)

if TYPE_CHECKING:
    from hostile_scanner.ui.drawable_surface import DrawableSurface

logger = logging.getLogger(__name__)


class ScanDisplay:
    """Tracks and renders the current scan result with a decaying confidence."""

    # Minimum confidence before the scan is rendered at all.
    _CONFIDENCE_THRESHOLD = 0.60
    # Confidence below which an inconsistent scan is dropped entirely.
    _CONFIDENCE_DROPOUT = 0.40
    # Multiplicative decay applied on an idle tick or an unknown/weak read.
    _DECAY_FACTOR = 0.9

    def __init__(
        self,
        *,
        confidence_threshold: float | None = None,
        confidence_dropout: float | None = None,
    ) -> None:
        self.current_scan: PingAnalysisResult | None = None
        self._confidence = 0.0
        self._was_updated = False

        self._confidence_threshold = (
            confidence_threshold
            if confidence_threshold is not None
            else self._CONFIDENCE_THRESHOLD
        )
        self._confidence_dropout = (
            confidence_dropout
            if confidence_dropout is not None
            else self._CONFIDENCE_DROPOUT
        )

    @property
    def confidence(self) -> float:
        return self._confidence

    def tick(self) -> None:
        """Advance one frame; decay confidence if nothing updated this tick."""
        if not self._was_updated:
            self._confidence *= self._DECAY_FACTOR
        self._was_updated = False

    def update_prediction(self, ping: PingAnalysis, confidence: float) -> None:
        """Fold a new ping reading into the displayed scan.

        - Unknown reads decay confidence in the current scan.
        - A read matching the current scan reinforces it.
        - A differing read decays confidence, dropping (or eventually replacing)
          the current scan once trust falls far enough.
        """
        logger.debug("Prediction: %s (%.2f) [%s]", ping.rs_value, confidence, ping)
        self._was_updated = True

        if isinstance(ping, PingUnknown):
            self._confidence *= self._DECAY_FACTOR
            logger.debug("Prediction: Unknown - decayed to %.2f", self._confidence)
            return

        assert isinstance(ping, PingAnalysisResult), f"Unsupported ping {type(ping)}"
        valid_ping: PingAnalysisResult = ping

        if self.current_scan is None:
            self.current_scan = valid_ping
            self._confidence = confidence
            logger.debug(
                "Prediction: New scan - %s (%.2f)",
                self.current_scan.rs_value,
                self._confidence,
            )
            return

        if self.current_scan.rs_value == valid_ping.rs_value:
            # Same value: nudge confidence upward, capped at 1.0.
            self._confidence = min(1.0, (self._confidence + confidence + 0.1) / 2)
            logger.debug(
                "Prediction: Same scan - %s (%.2f)",
                self.current_scan.rs_value,
                self._confidence,
            )
            return

        # Different value: decay trust in the current scan.
        self._confidence *= 0.5
        logger.debug(
            "Prediction: Different scan - %s (%.2f)",
            self.current_scan.rs_value,
            self._confidence,
        )

        if self._confidence < self._confidence_dropout:
            logger.debug(
                "Prediction: Drop scan - %s (%.2f)",
                self.current_scan.rs_value,
                self._confidence,
            )
            self.current_scan = None
            self._confidence = 0.0
            return

        if confidence > self._confidence:
            # The new read is stronger than our (now-decayed) trust: promote it.
            self.current_scan = valid_ping
            self._confidence = confidence
            logger.debug(
                "Prediction: Promote scan - %s (%.2f)",
                self.current_scan.rs_value,
                self._confidence,
            )

    def hud_text(self) -> str | None:
        """The scan text to display, or None if not confident enough.

        Reads the scan/confidence state, so call it on the thread that owns the
        display (the scan worker); hand the result to build_hud_drawables on the
        UI thread. This split keeps Qt font work off the worker thread.
        """
        if self.current_scan is None or self._confidence < self._confidence_threshold:
            return None
        return self._render_ping()

    def draw_hud(self, surface: DrawableSurface) -> None:
        """Render the current scan into the surface, if confident enough."""
        text = self.hud_text()
        if text is None:
            logger.debug("Prediction: Not enough confidence to display scan")
            return
        for drawable in build_hud_drawables(text, surface.surface_width(), surface.surface_height()):
            surface.add_drawable(drawable)

    def _render_ping(self) -> str:
        if self.current_scan is None:
            return "No scan data"

        lines = [str(self.current_scan.prediction)]
        for alternate in self.current_scan.alternates or []:
            lines.append(f"  or {alternate}")
        return "\n".join(lines)


def build_hud_drawables(text: str, width: int, height: int) -> list:
    """Build the HUD drawables (a labeled text box) for ``text``.

    Centered horizontally and near the top of a width x height surface. Uses Qt
    font metrics, so call it on the UI thread only.
    """
    # Imported here rather than at module load: the ui package eagerly pulls in
    # the tray -> actions -> scanner chain, so a top-level ui import from inside
    # the scanner package would be circular.
    from hostile_scanner.ui.components import LabeledBox, TextBox

    margin = (24, 14)
    min_bbox = (200, 60)

    center_x = width // 2
    center_y = height // 8

    logger.debug("Rendering scan: %s", text)
    text_box = TextBox(
        x=center_x,
        y=center_y,
        text=text,
        anchor="center",
        font_size=28,
        font_color=(230, 230, 230, 200),
    )

    bbox_width = max(text_box.width() + margin[0] * 2, min_bbox[0])
    bbox_height = max(text_box.height() + margin[1] * 2, min_bbox[1])

    bounding_box = LabeledBox(
        x1=center_x - bbox_width // 2,
        y1=center_y - bbox_height // 2,
        x2=center_x + bbox_width // 2,
        y2=center_y + bbox_height // 2,
        label="RS Scan Result",
        label_color=(20, 20, 20, 255),
    )

    return [text_box, bounding_box]


def build_detection_drawables(tracked) -> list:
    """Build labeled AABB + oriented-box drawables for tracked objects.

    In frame-pixel coordinates, for the preview window. Construction is Qt-font-
    metrics free, so this is safe to call off the UI thread.
    """
    from PySide6.QtGui import QColor

    from hostile_scanner.ui.components import LabeledBox, OrientedBox

    drawables: list = []
    for obj in tracked:
        aabb = obj.bounding_box.to_aabb()
        drawables.append(
            LabeledBox(
                x1=int(aabb[0]),
                y1=int(aabb[1]),
                x2=int(aabb[2]),
                y2=int(aabb[3]),
                label=obj.label,
                color=QColor("red"),
                font_opacity=0.5,
                opacity=0.2,
            )
        )
        obb = obj.bounding_box
        drawables.append(
            OrientedBox(
                center_x=obb.xc,
                center_y=obb.yc,
                width=obb.w,
                height=obb.h,
                angle_rad=obb.angle_rad,
                color=QColor("blue"),
                opacity=0.5,
            )
        )
    return drawables
