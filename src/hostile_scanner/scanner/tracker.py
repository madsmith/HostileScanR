"""Object tracking across frames.

TODO: port from active_scanner.ObjectTracker (overlap-based matching, aging of
missing/unseen objects, and per-object metadata used by the ping-scan pipeline).
"""

from __future__ import annotations

from hostile_scanner.scanner.types import DetectedObject, TrackedObject


class ObjectTracker:
    """Matches detections to persistent tracked objects. Placeholder (no-op)."""

    def __init__(self) -> None:
        self._objects: dict[int, TrackedObject] = {}
        # TODO: port matching/aging state and metadata store.

    def update(self, detections: list[DetectedObject]) -> list[TrackedObject]:
        # TODO: match detections to tracked objects and age them.
        return []
