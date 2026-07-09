"""Tests for the geometry utilities."""

from __future__ import annotations

import math

import pytest

from hostile_scanner.utils.geometry import (
    BoundingBox,
    OrientedBoundingBox,
    _to_aabb,
    get_bounding_box,
    is_overlapping,
    rotate_point,
)


def test_bounding_box_normalizes_and_pads():
    box = BoundingBox(10, 20, 0, 5)  # unordered corners
    assert box.to_aabb() == (0, 5, 10, 20)
    assert box.to_aabb(pad=2) == (-2, 3, 12, 22)


def test_rotate_point_90_degrees():
    x, y = rotate_point(1.0, 0.0, math.pi / 2)
    assert x == pytest.approx(0.0, abs=1e-9)
    assert y == pytest.approx(1.0, abs=1e-9)


def test_obb_aabb_axis_aligned():
    obb = OrientedBoundingBox(100, 100, 40, 20, 0.0)
    x1, y1, x2, y2 = obb.to_aabb()
    assert (round(x1), round(y1), round(x2), round(y2)) == (80, 90, 120, 110)


def test_obb_aabb_rotated_90_swaps_extents():
    obb = OrientedBoundingBox(0, 0, 10, 2, math.radians(90))
    x1, y1, x2, y2 = obb.to_aabb()
    assert (round(x1), round(y1), round(x2), round(y2)) == (-1, -5, 1, 5)


def test_obb_has_four_corners():
    obb = OrientedBoundingBox(0, 0, 4, 2, 0.0)
    assert len(obb.corners()) == 4


def test_get_bounding_box_encloses_corners():
    corners = ((0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0))
    box = get_bounding_box(corners)
    assert box.to_aabb() == (0.0, 0.0, 4.0, 3.0)


def test_is_overlapping_true_and_false():
    a = OrientedBoundingBox(0, 0, 10, 10, 0.0)
    near = OrientedBoundingBox(5, 5, 10, 10, 0.0)
    far = OrientedBoundingBox(100, 100, 10, 10, 0.0)
    assert is_overlapping(a, near) is True
    assert is_overlapping(a, far) is False


def test_is_overlapping_touching_edges_is_false():
    a = (0, 0, 10, 10)
    b = (10, 0, 20, 10)  # shares the x=10 edge only
    assert is_overlapping(a, b) is False


def test_is_overlapping_pad_expands():
    a = (0, 0, 10, 10)
    b = (11, 0, 20, 10)  # 1px gap
    assert is_overlapping(a, b) is False
    assert is_overlapping(a, b, pad=1) is True


def test_is_overlapping_tuple_forms():
    assert is_overlapping((0, 0, 10, 10), (5, 5, 15, 15)) is True
    obb_tuple = (0.0, 0.0, 10.0, 10.0, 0.0)  # (xc, yc, w, h, angle)
    assert is_overlapping(obb_tuple, (1, 1, 2, 2)) is True


def test_to_aabb_rejects_unsupported_type():
    with pytest.raises(TypeError):
        _to_aabb("not a box")
