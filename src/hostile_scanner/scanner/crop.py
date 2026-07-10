"""Perspective-warp cropping of oriented bounding-box regions.

Ported from active_scanner.crop_frame. Given a captured frame and an oriented
bounding box, warps the (possibly rotated) region to an upright rectangle for the
digit reader.
"""

from __future__ import annotations

import cv2
import numpy as np

from hostile_scanner.utils.geometry import OrientedBoundingBox


def crop_frame(
    frame: np.ndarray, bounding_box: OrientedBoundingBox, fast: bool = True
) -> np.ndarray | None:
    """Warp the OBB region out of ``frame`` into an upright crop.

    Returns None for a degenerate (zero-area) box.
    """
    assert isinstance(bounding_box, OrientedBoundingBox), "Only OrientedBoundingBox is supported"
    obb = bounding_box

    src_corners = np.array(obb.corners(), dtype=np.float32)
    # Stabilize by rounding to the nearest 2 pixels.
    width = int(round(obb.w / 2) * 2)
    height = int(round(obb.h / 2) * 2)
    if width <= 0 or height <= 0:
        return None

    dst_corners = np.array(
        [
            [0, 0],
            [width, 0],
            [width, height],
            [0, height],
        ],
        dtype=np.float32,
    )

    transform = cv2.getPerspectiveTransform(src_corners, dst_corners)
    return cv2.warpPerspective(
        frame,
        transform,
        (width, height),
        flags=cv2.INTER_LINEAR if fast else cv2.INTER_CUBIC,
    )
