"""Object tracking across frames (ported from active_scanner.ObjectTracker).

Matches detections to persistent tracked objects by label + AABB overlap, ages
objects that go unseen, expires stale ones, and keeps a per-object metadata store
used by the ping-scan pipeline.
"""

from __future__ import annotations

import time
from collections import defaultdict
from typing import Any, Callable

from hostile_scanner.scanner.types import DetectedObject, TrackedObject
from hostile_scanner.utils.geometry import is_overlapping


class ObjectTracker:
    def __init__(self) -> None:
        self._objects: dict[int, TrackedObject] = {}
        self._object_metadata: defaultdict[int, dict[str, Any]] = defaultdict(dict)
        self._next_id = 0

    def update(self, objects: list[DetectedObject]) -> list[TrackedObject]:
        current_time = time.time()

        updated_objects = []
        for target_obj in objects:
            matched = False
            for tracked_obj in self._objects.values():
                if (
                    target_obj.label == tracked_obj.label
                    and is_overlapping(target_obj.bounding_box, tracked_obj.bounding_box)
                ):
                    tracked_obj.bounding_box = target_obj.bounding_box
                    tracked_obj.count_seen += 1
                    tracked_obj.count_missing = 0
                    tracked_obj.time_seen = current_time
                    updated_objects.append(tracked_obj)
                    matched = True
                    break

            if not matched:
                tracked_obj = TrackedObject(
                    id=self._next_id,
                    label=target_obj.label,
                    confidence=target_obj.confidence,
                    bounding_box=target_obj.bounding_box,
                    time_detected=current_time,
                    time_seen=current_time,
                    count_seen=1,
                    count_missing=0,
                )
                self._objects[self._next_id] = tracked_obj
                updated_objects.append(tracked_obj)
                self._next_id += 1

        # Age objects not seen
        for obj in self._objects.values():
            if obj.time_seen < current_time:
                obj.count_missing += 1

        return updated_objects

    def expire_missing(self, max_missing: int) -> list[TrackedObject]:
        # Redo with dict delete
        removed_objects = []

        for obj in self._objects.values():
            if obj.count_missing > max_missing:
                removed_objects.append(obj)
        for obj in removed_objects:
            del self._objects[obj.id]
            self._object_metadata.pop(obj.id, None)  # may have no metadata

        return removed_objects

    def expire_not_seen(self, max_age: int) -> list[TrackedObject]:
        current_time = time.time()
        removed_objects = []

        for obj in self._objects.values():
            if current_time - obj.time_seen > max_age:
                removed_objects.append(obj)
        for obj in removed_objects:
            del self._objects[obj.id]
            self._object_metadata.pop(obj.id, None)  # may have no metadata

        return removed_objects

    def get_metadata(self, object_id: int, key: str | None = None) -> dict[str, Any] | Any:
        if key is None:
            return self._object_metadata.get(object_id, {})
        return self._object_metadata.get(object_id, {}).get(key)

    def set_metadata(self, object_id: int, key: str, value: Any) -> None:
        if object_id in self._objects:
            self._object_metadata[object_id][key] = value

    def query(self, criteria: Callable[[TrackedObject, dict[str, Any]], bool]) -> list[TrackedObject]:
        return [obj for idx, obj in self._objects.items() if criteria(obj, self._object_metadata.get(idx, {}))]
