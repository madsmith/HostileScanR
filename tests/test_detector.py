"""Tests for the YOLO detector's result conversion and filtering (no torch)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from hostile_scanner.scanner import detector as detector_mod
from hostile_scanner.scanner.detector import (
    Detector,
    _convert_to_bounding_box,
    _normalize_whr,
)
from hostile_scanner.scanner.resources import ResourceManager


class FakeTensor:
    """Mimics the .cpu().numpy() chain on an Ultralytics result tensor."""

    def __init__(self, arr) -> None:
        self._arr = np.array(arr)

    def cpu(self) -> "FakeTensor":
        return self

    def numpy(self) -> np.ndarray:
        return self._arr


class FakeOBB:
    def __init__(self, cls, conf, xywhr) -> None:
        self.cls = FakeTensor(cls)
        self.conf = FakeTensor(conf)
        self.xywhr = FakeTensor(xywhr)


class FakeResult:
    def __init__(self, names, obb) -> None:
        self.names = names
        self.obb = obb


class FakeModel:
    def __init__(self, results) -> None:
        self._results = results
        self.calls = 0

    def __call__(self, frame, verbose: bool = False):
        self.calls += 1
        return self._results


def _detector_with(results) -> Detector:
    det = Detector(manager=None)  # manager unused by detect()
    det._model = FakeModel(results)
    return det


def _frame() -> np.ndarray:
    return np.zeros((8, 8, 3), dtype=np.uint8)


# ===== OBB conversion =====
def test_convert_axis_aligned_preserves_geometry():
    obb = _convert_to_bounding_box(np.array([100.0, 50.0, 40.0, 20.0, 0.0]))
    assert obb.xc == pytest.approx(100.0)
    assert obb.yc == pytest.approx(50.0)
    assert obb.w == pytest.approx(40.0)
    assert obb.h == pytest.approx(20.0)
    assert obb.angle_rad == pytest.approx(0.0)


def test_normalize_whr_swaps_when_vertical():
    # A ~90deg (vertical) box is rotated to horizontal with w/h swapped.
    width, height, angle = _normalize_whr(20.0, 40.0, math.radians(90.0))
    assert (width, height) == (40.0, 20.0)
    assert math.degrees(angle) == pytest.approx(0.0)


def test_normalize_whr_keeps_horizontal():
    width, height, angle = _normalize_whr(40.0, 20.0, math.radians(10.0))
    assert (width, height) == (40.0, 20.0)
    assert math.degrees(angle) == pytest.approx(10.0)


# ===== detect() =====
def test_detect_no_model_returns_empty():
    det = Detector(manager=None)
    assert det.detect(_frame(), 0.5) == []


def test_detect_filters_below_confidence_and_builds_objects():
    obb = FakeOBB(
        cls=[0.0, 1.0],
        conf=[0.9, 0.2],
        xywhr=[[100.0, 100.0, 40.0, 20.0, 0.0], [200.0, 200.0, 10.0, 10.0, 0.0]],
    )
    result = FakeResult(names={0: "Ping - Scan", 1: "Other"}, obb=obb)
    det = _detector_with([result])

    objects = det.detect(_frame(), confidence=0.5)

    assert len(objects) == 1
    assert objects[0].label == "Ping - Scan"
    assert objects[0].confidence == pytest.approx(0.9)
    assert objects[0].bounding_box.xc == pytest.approx(100.0)


def test_detect_skips_result_without_obb():
    result = FakeResult(names={0: "Ping - Scan"}, obb=None)
    det = _detector_with([result])
    assert det.detect(_frame(), 0.5) == []


def test_load_passes_device_override(monkeypatch, tmp_path):
    captured: dict = {}

    def fake_build(path, device=None):
        captured["device"] = device
        return object()

    monkeypatch.setattr(detector_mod, "_build_detector_model", fake_build)

    manager = ResourceManager(root=tmp_path)
    path = manager.resource_path("scanner")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")

    Detector(manager, device="cpu").load()
    assert captured["device"] == "cpu"
