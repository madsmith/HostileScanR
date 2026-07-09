from __future__ import annotations

import math
from dataclasses import dataclass, field

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QConicalGradient, QPainter, QPainterPath, QPen, QRadialGradient

from .base import AnimatedDrawable

from hostile_scanner.utils.debug.profiler import Profiler

@dataclass
class AnimatedLogo(AnimatedDrawable):
    """Draws an animated bullseye logo.

    Colors are concentric rings from outside to inside:
    white, black, blue, red, yellow.
    """

    sweep_angle_deg: float = 0.0
    sweep_speed_deg_per_sec: float = 80.0
    radar_opacity: float = 1
    radar_lines_color: QColor = field(default_factory=lambda: QColor(34, 197, 94))
    radar_glow_high: QColor = field(default_factory=lambda: QColor(134, 239, 172))
    radar_glow_low: QColor = field(default_factory=lambda: QColor(34, 197, 94))
    radar_bgcolor_inner: QColor = field(default_factory=lambda: QColor(16, 83, 45))
    radar_bgcolor_outer: QColor = field(default_factory=lambda: QColor(5, 26, 13))

    ring_colors: tuple[QColor, QColor, QColor, QColor, QColor] = (
        QColor(255, 255, 255),
        QColor(0, 0, 0),
        QColor(0, 102, 204),
        QColor(220, 0, 0),
        QColor(255, 215, 0),
    )

    def tick(self, dt_seconds: float) -> None:
        self.sweep_angle_deg = (self.sweep_angle_deg - self.sweep_speed_deg_per_sec * dt_seconds) % 360.0

    @Profiler.decorate("draw_bullseye")
    def _drawBullseye(self, painter: QPainter, rect: QRectF) -> QRectF:  # noqa: N802
        size = min(rect.width(), rect.height())
        cx = rect.center().x()
        cy = rect.center().y()
        half = size / 2.0
        bull_rect = QRectF(cx - half, cy - half, size, size)

        ring_count = len(self.ring_colors)
        ring_thickness = size / (2.0 * ring_count)

        pen = QPen()
        pen.setWidthF(max(1.0, size * 0.005))
        pen.setColor(QColor(0, 0, 0, 80))
        painter.setPen(pen)

        for i, color in enumerate(self.ring_colors):
            inset = i * ring_thickness
            r = bull_rect.adjusted(inset, inset, -inset, -inset)
            painter.setBrush(color)
            painter.drawEllipse(r)

        return bull_rect

    @Profiler.decorate("draw_radar")
    def _drawRadar(self, painter: QPainter, bull_rect: QRectF) -> None:
        radar_alpha = int(max(0.0, min(1.0, float(self.radar_opacity))) * 255.0)

        radar_lines_color = QColor(self.radar_lines_color)
        radar_lines_color.setAlpha(radar_alpha)

        center_x = bull_rect.center().x()
        center_y = bull_rect.center().y()
        radius = bull_rect.width() / 2.0
        size = bull_rect.width()

        # Radar dark screen fill
        gradient = QRadialGradient(center_x, center_y, radius * 0.5)
        c0 = QColor(self.radar_bgcolor_inner)
        c0.setAlpha(int(radar_alpha))
        c1 = QColor(self.radar_bgcolor_outer)
        c1.setAlpha(int(radar_alpha)*0.6)
        gradient.setColorAt(0.0, c0)
        gradient.setColorAt(1.0, c1)

        painter.setPen(Qt.NoPen)
        painter.setBrush(gradient)
        painter.drawEllipse(bull_rect)

        # Radar rings
        painter.setBrush(Qt.NoBrush)


        with Profiler("rings"):
            ring_count = len(self.ring_colors)
            ring_thickness = size / (2.0 * ring_count)

            pen = QPen(radar_lines_color)
            pen.setWidthF(max(1.0, size * 0.006))
            painter.setPen(pen)

            for i in range(ring_count):
                inset = i * ring_thickness
                r = bull_rect.adjusted(inset, inset, -inset, -inset)
                painter.drawEllipse(r)

        with Profiler("crossed lines"):
            # Draw cross lines
            pen.setWidthF(max(1.0, size * 0.004))
            painter.setPen(pen)

            for a in (0.0, 45.0, 90.0, 135.0):
                rad = math.radians(a)
                x1 = center_x - radius * math.cos(rad)
                y1 = center_y - radius * math.sin(rad)
                x2 = center_x + radius * math.cos(rad)
                y2 = center_y + radius * math.sin(rad)
                painter.drawLine(x1, y1, x2, y2)

        # Sweeping neon arm + trail
        with Profiler("Sweep"):
            sweep_rad = math.radians(self.sweep_angle_deg)
            sweep_x = center_x + radius * math.cos(sweep_rad)
            sweep_y = center_y - radius * math.sin(sweep_rad)

            for width_scale, alpha_scale in ((0.020, 0.18), (0.012, 0.45), (0.006, 0.65), (0.004, 0.95)):
                c = QColor(self.radar_glow_high)
                c.setAlpha(int(radar_alpha * alpha_scale))
                p = QPen(c)
                p.setWidthF(max(1.0, size * width_scale))
                painter.setPen(p)
                painter.drawLine(center_x, center_y, sweep_x, sweep_y)

        trail_span_deg = 70.0
        with Profiler("Wedge"):
            painter.save()
            try:
                wedge = QPainterPath()
                wedge.moveTo(center_x, center_y)

                # Qt arc angles are degrees; positive sweepLength goes counter-clockwise.
                # Since our sweep_angle_deg decreases over time (clockwise motion), the trail is
                # "behind" the sweep in the positive (CCW) direction.
                wedge.arcTo(bull_rect, self.sweep_angle_deg, trail_span_deg)
                wedge.closeSubpath()

                # Conical gradient: opaque at sweep edge (0.0), fading to transparent at trail span.
                gradient = QConicalGradient(center_x, center_y, self.sweep_angle_deg)
                span = trail_span_deg / 360.0

                lead = QColor(self.radar_glow_high)
                lead.setAlpha(int(radar_alpha * 0.95))
                mid = QColor(self.radar_glow_low)
                mid.setAlpha(int(radar_alpha * 0.40))
                tail = QColor(self.radar_glow_low)
                tail.setAlpha(0)

                gradient.setColorAt(0.0, lead)
                gradient.setColorAt(min(1.0, span * 0.4), mid)
                gradient.setColorAt(min(1.0, span), tail)
                gradient.setColorAt(1.0, tail)

                painter.setPen(Qt.NoPen)
                painter.fillPath(wedge, gradient)

            finally:

                painter.restore()

    def draw(self, painter: QPainter, rect: QRectF) -> None:
        painter.save()
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)

            size = min(rect.width(), rect.height())
            if size <= 1:
                return

            # Bullseye rings
            bull_rect = self._drawBullseye(painter, rect)

            # Radar overlay (screen fill + sweep)
            self._drawRadar(painter, bull_rect)
        finally:
            painter.restore()
