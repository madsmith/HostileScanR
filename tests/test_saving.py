"""Tests for training-capture saving."""

from __future__ import annotations

import numpy as np

from hostile_scanner.scanner.saving import save_crop, save_frame


def test_save_crop_writes_to_digits(tmp_path):
    crop = np.zeros((10, 20, 3), dtype=np.uint8)
    save_crop(str(tmp_path), crop, 5)
    files = list((tmp_path / "digits").glob("*_5.png"))
    assert len(files) == 1


def test_save_frame_writes_to_frames(tmp_path):
    frame = np.zeros((30, 40, 3), dtype=np.uint8)
    save_frame(str(tmp_path), frame)
    assert len(list((tmp_path / "frames").glob("*.png"))) == 1
