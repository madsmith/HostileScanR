"""Tests for ScanDisplay confidence promotion/decay and HUD rendering."""

from __future__ import annotations

import pytest

from hostile_scanner.analyzer import (
    PingAnalysisResult,
    PingDetection,
    PingPrediction,
    PingUnknown,
)
from hostile_scanner.scanner.scan_display import ScanDisplay, build_hud_drawables
from hostile_scanner.ui.components import LabeledBox, TextBox


def _result(rs_value: int, *detections: tuple[int, str], alternates=None) -> PingAnalysisResult:
    prediction = PingPrediction([PingDetection(count=c, label=l) for c, l in detections])
    alt_predictions = None
    if alternates is not None:
        alt_predictions = [
            PingPrediction([PingDetection(count=c, label=l) for c, l in alt])
            for alt in alternates
        ]
    return PingAnalysisResult(rs_value=rs_value, prediction=prediction, alternates=alt_predictions)


class FakeSurface:
    """Minimal DrawableSurface stand-in that records added drawables."""

    def __init__(self, width: int = 1920, height: int = 1080) -> None:
        self._width = width
        self._height = height
        self.drawables: list = []

    def surface_width(self) -> int:
        return self._width

    def surface_height(self) -> int:
        return self._height

    def add_drawable(self, drawable) -> None:
        self.drawables.append(drawable)


def test_first_prediction_sets_scan():
    display = ScanDisplay()
    display.update_prediction(_result(1234, (1, "Quantanium")), 0.8)
    assert display.current_scan is not None
    assert display.current_scan.rs_value == 1234
    assert display.confidence == pytest.approx(0.8)


def test_same_value_reinforces_confidence():
    display = ScanDisplay()
    display.update_prediction(_result(1234, (1, "Quantanium")), 0.5)
    display.update_prediction(_result(1234, (1, "Quantanium")), 0.9)
    # (0.5 + 0.9 + 0.1) / 2 = 0.75
    assert display.confidence == pytest.approx(0.75)
    assert display.current_scan.rs_value == 1234


def test_unknown_decays_confidence():
    display = ScanDisplay()
    display.update_prediction(_result(1234, (1, "Quantanium")), 0.8)
    display.update_prediction(PingUnknown(0), 0.0)
    assert display.confidence == pytest.approx(0.8 * 0.9)
    assert display.current_scan.rs_value == 1234


def test_tick_decays_only_when_not_updated():
    display = ScanDisplay()
    display.update_prediction(_result(1234, (1, "Quantanium")), 0.8)
    # The tick right after an update consumes the update flag without decaying.
    display.tick()
    assert display.confidence == pytest.approx(0.8)
    # A subsequent idle tick decays.
    display.tick()
    assert display.confidence == pytest.approx(0.8 * 0.9)


def test_different_value_low_confidence_drops_scan():
    display = ScanDisplay()
    display.update_prediction(_result(1234, (1, "Quantanium")), 0.5)
    # A conflicting read halves confidence (0.25) -> below dropout (0.40) -> drop.
    display.update_prediction(_result(9999, (1, "Bexalite")), 0.3)
    assert display.current_scan is None
    assert display.confidence == 0.0


def test_different_value_promotes_stronger_read():
    display = ScanDisplay()
    display.update_prediction(_result(1234, (1, "Quantanium")), 0.9)
    # Conflicting read halves confidence to 0.45 (>= dropout); incoming 0.8 > 0.45
    # so the new value is promoted.
    display.update_prediction(_result(9999, (1, "Bexalite")), 0.8)
    assert display.current_scan.rs_value == 9999
    assert display.confidence == pytest.approx(0.8)


def test_hud_text_none_below_threshold():
    display = ScanDisplay()
    display.update_prediction(_result(1234, (1, "Quantanium")), 0.3)
    assert display.hud_text() is None


def test_hud_text_returns_render_above_threshold():
    display = ScanDisplay()
    display.update_prediction(_result(1234, (1, "Quantanium")), 0.95)
    assert display.hud_text() == "Quantanium"


def test_build_hud_drawables_returns_text_and_box(qapp):
    drawables = build_hud_drawables("1,234", 1920, 1080)
    kinds = {type(d) for d in drawables}
    assert TextBox in kinds
    assert LabeledBox in kinds


def test_draw_hud_below_threshold_draws_nothing(qapp):
    display = ScanDisplay()
    display.update_prediction(_result(1234, (1, "Quantanium")), 0.3)
    surface = FakeSurface()
    display.draw_hud(surface)
    assert surface.drawables == []


def test_draw_hud_adds_text_and_box(qapp):
    display = ScanDisplay()
    display.update_prediction(_result(1234, (1, "Quantanium")), 0.95)
    surface = FakeSurface()
    display.draw_hud(surface)
    kinds = {type(d) for d in surface.drawables}
    assert TextBox in kinds
    assert LabeledBox in kinds


def test_render_ping_includes_alternates():
    display = ScanDisplay()
    display.update_prediction(
        _result(
            8675,
            (2, "Quantanium"),
            (1, "Bexalite"),
            alternates=[[(1, "Taranite"), (2, "Bexalite")]],
        ),
        0.95,
    )
    rendered = display._render_ping()
    assert "Quantanium" in rendered
    assert "or" in rendered
    assert "Taranite" in rendered
    assert rendered.count("\n") == 1
