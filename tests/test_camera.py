"""Tests for the screen-capture Camera (mss mocked, no real display needed)."""

from __future__ import annotations

import numpy as np
import pytest

from hostile_scanner.capture import camera as camera_mod
from hostile_scanner.capture import Camera


class FakeSCT:
    def __init__(self) -> None:
        # [0] is the virtual union, [1..] are physical monitors.
        self.monitors = [
            {"left": 0, "top": 0, "width": 6, "height": 4},
            {"left": 0, "top": 0, "width": 2, "height": 2},
            {"left": 100, "top": 0, "width": 3, "height": 3},
        ]
        self.grabbed_monitor = None

    def grab(self, monitor):
        self.grabbed_monitor = monitor
        # BGRA frame: every pixel [B, G, R, A] = [10, 20, 30, 255]
        return np.tile(np.array([10, 20, 30, 255], dtype=np.uint8), (2, 2, 1))


@pytest.fixture
def fake_sct(monkeypatch) -> FakeSCT:
    sct = FakeSCT()
    monkeypatch.setattr(camera_mod.mss, "mss", lambda: sct)
    return sct


def test_capture_returns_contiguous_bgr(fake_sct):
    frame = Camera(1).capture()
    assert frame.shape == (2, 2, 3)
    assert frame.dtype == np.uint8
    assert frame.flags["C_CONTIGUOUS"]


def test_capture_drops_alpha_keeps_bgr(fake_sct):
    frame = Camera(1).capture()
    assert frame[0, 0].tolist() == [10, 20, 30]


def test_monitor_index_selects_monitor(fake_sct):
    Camera(2).capture()
    assert fake_sct.grabbed_monitor == fake_sct.monitors[2]


def test_default_monitor_is_one(fake_sct):
    Camera().capture()
    assert fake_sct.grabbed_monitor == fake_sct.monitors[1]


def test_last_frame_is_stored(fake_sct):
    cam = Camera(1)
    assert cam.last_frame is None
    frame = cam.capture()
    assert cam.last_frame is frame
