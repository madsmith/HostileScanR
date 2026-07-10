"""Object detector (YOLO oriented bounding boxes).

Ported from active_scanner.load_detector_model / process_frame. Loads an
Ultralytics YOLO OBB model from the "scanner" resource and runs it over captured
frames, converting oriented-bounding-box results into DetectedObject instances.

torch and ultralytics are imported lazily (inside the model build), so importing
this module — and the scanner package as a whole — does not require the heavy ML
stack until scanning actually starts. The model is loaded on the best available
device (see cuda_install.py for pinning the GPU-appropriate torch build).
"""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any

from hostile_scanner.scanner.errors import ResourceLoadError
from hostile_scanner.scanner.resources import ResourceManager
from hostile_scanner.scanner.types import DetectedObject
from hostile_scanner.utils.debug.profiler import Profiler
from hostile_scanner.utils.geometry import OrientedBoundingBox

logger = logging.getLogger(__name__)

_RESOURCE = "scanner"
_DISPLAY = "Scanner model"


def _resolve_device() -> str:
    """Pick the best available torch device (cuda > mps > cpu)."""
    import torch

    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def _build_detector_model(path: Path) -> Any:
    """Load the YOLO OBB model from ``path`` onto the best available device.

    Isolated as a module-level seam so tests can substitute a fake model without
    the ML stack. Imports ultralytics/torch lazily.
    """
    from ultralytics import YOLO

    logger.debug("Loading detector model from %s", path)
    device = _resolve_device()
    model = YOLO(str(path), task="obb").to(device)
    logger.info("Detector model loaded on device '%s'", device)
    return model


def _normalize_whr(
    width: float, height: float, angle_rad: float, horizontal: bool = True
) -> tuple[float, float, float]:
    """Normalize an Ultralytics OBB so its long side prefers horizontal.

    Ultralytics OBB angles are in radians. Fold the angle into [-90deg, 90deg]
    and, when it's closer to vertical, swap w/h and rotate by +/-90deg so the long
    axis is closer to horizontal while preserving the notion of "up".
    """
    ang_deg = math.degrees(angle_rad)

    # Fold into [-180, 180).
    ang_deg = (ang_deg + 180.0) % 360.0 - 180.0

    # If closer to vertical (>45deg), rotate by -/+90 and swap w/h.
    if 45.0 < abs(ang_deg) <= 135.0:
        if ang_deg > 0:
            ang_deg -= 90.0
        else:
            ang_deg += 90.0
        width, height = height, width

    # Clamp to [-90, 90] to avoid large tilts.
    if ang_deg > 90.0:
        ang_deg -= 180.0
    elif ang_deg < -90.0:
        ang_deg += 180.0

    return width, height, math.radians(ang_deg)


def _convert_to_bounding_box(xywhr: Any) -> OrientedBoundingBox:
    """Convert a YOLO OBB (x, y, w, h, angle_rad) row into an OrientedBoundingBox."""
    x_center, y_center, width, height, angle_rad = xywhr
    width, height, angle_rad = _normalize_whr(width, height, angle_rad)
    return OrientedBoundingBox(x_center, y_center, width, height, angle_rad)


class Detector:
    """Runs the YOLO OBB detector model over a frame."""

    def __init__(self, manager: ResourceManager) -> None:
        self._manager = manager
        self._model: Any = None

    def load(self) -> None:
        """Load the detector model. Raises ResourceLoadError if unavailable."""
        path = self._manager.resolve_resource_path(_RESOURCE)
        if path is None:
            raise ResourceLoadError(
                f"{_DISPLAY} is not available yet. Waiting for the download to finish."
            )
        try:
            self._model = _build_detector_model(path)
        except Exception as exc:  # noqa: BLE001 - surface any load failure to the UI
            raise ResourceLoadError(f"{_DISPLAY} failed to load: {exc}") from exc

    def detect(self, frame: Any, confidence: float) -> list[DetectedObject]:
        """Detect objects in ``frame`` above the ``confidence`` threshold."""
        assert frame is not None, "No frame to process"
        if self._model is None:
            return []

        with Profiler("detector"):
            results = self._model(frame, verbose=False)

        objects: list[DetectedObject] = []
        for result in results:
            # Process the Oriented Bounding Box (OBB) results.
            obbs = getattr(result, "obb", None)
            if obbs is None:
                continue

            # Move results to CPU and convert to numpy arrays.
            class_ids = obbs.cls.cpu().numpy()
            confidences = obbs.conf.cpu().numpy()
            xywhrs = obbs.xywhr.cpu().numpy()

            for class_id, conf, xywhr in zip(class_ids, confidences, xywhrs):
                class_name = result.names[class_id]

                if conf < confidence:
                    logger.debug("Skipping %s with confidence %s", class_name, conf)
                    continue

                bounding_box = _convert_to_bounding_box(xywhr)
                objects.append(DetectedObject(class_name, conf, bounding_box))

        return objects
