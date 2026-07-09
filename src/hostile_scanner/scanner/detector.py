"""Object detector (YOLO oriented bounding boxes).

Mock: load() currently just verifies the "scanner" resource is present on disk;
the actual model load is TODO (port from active_scanner.load_detector_model /
process_frame). The engine will not start until load() succeeds.
"""

from __future__ import annotations

from typing import Any

from hostile_scanner.scanner.errors import ResourceLoadError
from hostile_scanner.scanner.resources import ResourceManager
from hostile_scanner.scanner.types import DetectedObject

_RESOURCE = "scanner"
_DISPLAY = "Scanner model"


class Detector:
    """Runs the detector model over a frame. Mock (no-op detect)."""

    def __init__(self, manager: ResourceManager) -> None:
        self._manager = manager
        self._model: Any = None

    def load(self) -> None:
        """Verify (and eventually load) the detector model. Raises if unavailable."""
        path = self._manager.resolve_resource_path(_RESOURCE)
        if path is None:
            raise ResourceLoadError(
                f"{_DISPLAY} is not available yet. Waiting for the download to finish."
            )
        # TODO: load the YOLO model from `path`.
        self._model = path

    def detect(self, frame: Any, confidence: float) -> list[DetectedObject]:
        # TODO: run the detector and convert results to DetectedObject list.
        return []
