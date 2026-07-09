"""Screen-capture camera (mss-based), ported from active_scanner.Camera.

Grabs frames from a capture-subsystem monitor. ``monitor_index`` is the 1-based
mss monitor index (``mss.monitors[0]`` is the virtual union of all displays;
``[1..]`` are the physical monitors), matching the app's capture_monitor setting.
"""

from __future__ import annotations

import mss
import numpy as np


class Camera:
    """Live screen capture for a single monitor."""

    def __init__(self, monitor_index: int = 1) -> None:
        self._sct = mss.mss()
        self._monitor = self._sct.monitors[monitor_index]
        self._last_frame: np.ndarray | None = None

    def capture(self) -> np.ndarray:
        """Grab the monitor and return a contiguous BGR frame (H, W, 3)."""
        shot = self._sct.grab(self._monitor)  # BGRA
        frame = np.array(shot, dtype=np.uint8)
        if frame.ndim == 3 and frame.shape[2] == 4:
            # BGRA -> BGR: drop the alpha channel (equivalent to cv2 BGRA2BGR).
            frame = np.ascontiguousarray(frame[:, :, :3])
        self._last_frame = frame
        return frame

    @property
    def last_frame(self) -> np.ndarray | None:
        return self._last_frame
