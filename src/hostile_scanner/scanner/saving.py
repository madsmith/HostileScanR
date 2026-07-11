"""Save training captures to disk.

Two dataset modes, each with its own directory:
  * digit crops (reader dataset)
  * full frames on new detections (detector dataset)
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def save_crop(save_dir: str, crop: np.ndarray, obj_id: int) -> None:
    """Write a digit-reader crop into ``save_dir``."""
    out_dir = Path(save_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{_timestamp()}_{obj_id}.png"
    if not cv2.imwrite(str(path), crop):
        logger.warning("Failed to save digit crop to %s", path)


def save_frame(save_dir: str, frame: np.ndarray) -> None:
    """Write a full capture frame into ``save_dir``."""
    out_dir = Path(save_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{_timestamp()}.png"
    if not cv2.imwrite(str(path), frame):
        logger.warning("Failed to save frame to %s", path)
