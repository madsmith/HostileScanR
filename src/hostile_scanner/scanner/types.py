"""Placeholder domain types for the active scanner.

TODO: port the full definitions from the parent project's active_scanner.py
(DetectedObject / TrackedObject), including the OrientedBoundingBox geometry from
its utils.geometry module.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class DetectedObject:
    label: str
    confidence: float
    # TODO: port OrientedBoundingBox (utils.geometry) instead of Any.
    bounding_box: Any = None


@dataclass
class TrackedObject(DetectedObject):
    id: int = -1
    time_detected: float = 0.0
    time_seen: float = 0.0
    count_seen: int = 0
    count_missing: int = 0
