"""Tests for perspective-warp OBB cropping."""

from __future__ import annotations

import numpy as np

from hostile_scanner.scanner.crop import crop_frame
from hostile_scanner.utils.geometry import OrientedBoundingBox


def _frame() -> np.ndarray:
    return np.zeros((100, 100, 3), dtype=np.uint8)


def test_axis_aligned_crop_size():
    obb = OrientedBoundingBox(50, 50, 20, 10, 0.0)
    crop = crop_frame(_frame(), obb)
    assert crop.shape == (10, 20, 3)


def test_crop_extracts_painted_region():
    frame = _frame()
    frame[45:55, 40:60] = 255  # white block exactly under the OBB
    obb = OrientedBoundingBox(50, 50, 20, 10, 0.0)
    crop = crop_frame(frame, obb)
    assert crop.mean() > 200  # crop is (nearly) all white


def test_degenerate_box_returns_none():
    obb = OrientedBoundingBox(50, 50, 0, 10, 0.0)
    assert crop_frame(_frame(), obb) is None


def test_crop_dimensions_are_rounded_even():
    obb = OrientedBoundingBox(50, 50, 21, 11, 0.0)
    crop = crop_frame(_frame(), obb)
    height, width = crop.shape[:2]
    assert width % 2 == 0
    assert height % 2 == 0
