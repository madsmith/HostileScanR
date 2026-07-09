"""Object detector (YOLO oriented bounding boxes).

TODO: port from active_scanner.load_detector_model / process_frame. Uses an
Ultralytics YOLO OBB model to detect objects (e.g. "Ping - Scan") in a frame.
"""

from __future__ import annotations

from typing import Any

from hostile_scanner.scanner.types import DetectedObject


class Detector:
    """Runs the detector model over a frame. Placeholder (no-op)."""

    def __init__(self) -> None:
        # TODO: load the YOLO model via hostile_scanner.scanner.resources.
        self._model: Any = None

    def detect(self, frame: Any, confidence: float) -> list[DetectedObject]:
        # TODO: run the detector and convert results to DetectedObject list.
        return []
