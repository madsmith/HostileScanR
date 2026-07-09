"""Domain types for the active scanner (ported from active_scanner.py)."""

from __future__ import annotations

from dataclasses import dataclass

from hostile_scanner.utils.geometry import OrientedBoundingBox


@dataclass
class DetectedObject:
    label: str
    confidence: float
    bounding_box: OrientedBoundingBox

    def __repr__(self):
        return (
            f"DetectedObject(label={self.label}, confidence={self.confidence:.2f}, "
            f"bounding_box={self.bounding_box})"
        )

    def __str__(self):
        return f"DetectedObject(label={self.label}, confidence={self.confidence:.2f})"


@dataclass
class TrackedObject(DetectedObject):
    id: int
    time_detected: float
    time_seen: float
    count_seen: int = 0
    count_missing: int = 0

    def __repr__(self):
        return (
            f"TrackedObject(label={self.label}, confidence={self.confidence:.2f}, "
            f"bounding_box={self.bounding_box}, id={self.id}, "
            f"time_detected={self.time_detected}, time_seen={self.time_seen}, "
            f"count_seen={self.count_seen}, count_missing={self.count_missing})"
        )

    def __str__(self):
        return f"TrackedObject(label={self.label}, confidence={self.confidence:.2f}, id={self.id})"
