"""Tests for the object tracker.

Uses a fake clock (monkeypatched into the tracker module) so aging/expiry are
deterministic and fast — no real sleeps.
"""

from __future__ import annotations

import pytest

from hostile_scanner.scanner import tracker as tracker_mod
from hostile_scanner.scanner.tracker import ObjectTracker
from hostile_scanner.scanner.types import DetectedObject
from hostile_scanner.utils.geometry import OrientedBoundingBox


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def time(self) -> float:
        return self.now

    def advance(self, dt: float = 1.0) -> None:
        self.now += dt


@pytest.fixture
def clock(monkeypatch) -> FakeClock:
    fake = FakeClock()
    monkeypatch.setattr(tracker_mod, "time", fake)
    return fake


def det(label: str, x: float, y: float, w: float = 10, h: float = 10, conf: float = 0.9) -> DetectedObject:
    return DetectedObject(label, conf, OrientedBoundingBox(x, y, w, h, 0.0))


def test_new_detection_creates_tracked_object(clock):
    tracker = ObjectTracker()
    (obj,) = tracker.update([det("Ping - Scan", 100, 100)])
    assert obj.id == 0
    assert obj.count_seen == 1
    assert obj.count_missing == 0
    assert obj.time_detected == clock.now
    assert obj.time_seen == clock.now


def test_overlapping_same_label_matches(clock):
    tracker = ObjectTracker()
    (first,) = tracker.update([det("Ping - Scan", 100, 100)])
    clock.advance()
    new_box = det("Ping - Scan", 103, 102)
    (matched,) = tracker.update([new_box])
    assert matched.id == first.id
    assert matched.count_seen == 2
    assert matched.count_missing == 0
    assert matched.bounding_box is new_box.bounding_box


def test_non_overlapping_creates_new_object(clock):
    tracker = ObjectTracker()
    (first,) = tracker.update([det("Ping - Scan", 100, 100)])
    clock.advance()
    (second,) = tracker.update([det("Ping - Scan", 500, 500)])
    assert second.id != first.id


def test_different_label_does_not_match(clock):
    tracker = ObjectTracker()
    (first,) = tracker.update([det("Ping - Scan", 100, 100)])
    clock.advance()
    (second,) = tracker.update([det("Rock", 100, 100)])
    assert second.id != first.id


def test_unseen_object_is_aged(clock):
    tracker = ObjectTracker()
    (first,) = tracker.update([det("Ping - Scan", 100, 100)])
    clock.advance()
    tracker.update([])
    assert tracker._objects[first.id].count_missing == 1


def test_rematched_object_resets_missing(clock):
    tracker = ObjectTracker()
    (first,) = tracker.update([det("Ping - Scan", 100, 100)])
    clock.advance()
    tracker.update([])
    assert tracker._objects[first.id].count_missing == 1
    clock.advance()
    tracker.update([det("Ping - Scan", 101, 101)])
    assert tracker._objects[first.id].count_missing == 0


def test_expire_missing(clock):
    tracker = ObjectTracker()
    (first,) = tracker.update([det("Ping - Scan", 100, 100)])
    tracker.set_metadata(first.id, "text", "4300")
    clock.advance()
    tracker.update([])  # ages first -> count_missing 1
    removed = tracker.expire_missing(0)
    assert [o.id for o in removed] == [first.id]
    assert first.id not in tracker._objects


def test_expire_missing_without_metadata(clock):
    """Regression: expiring an object that never had metadata must not raise."""
    tracker = ObjectTracker()
    (first,) = tracker.update([det("Ping - Scan", 100, 100)])
    clock.advance()
    tracker.update([])
    removed = tracker.expire_missing(0)  # no metadata was ever set
    assert [o.id for o in removed] == [first.id]


def test_expire_not_seen(clock):
    tracker = ObjectTracker()
    (first,) = tracker.update([det("Ping - Scan", 100, 100)])
    clock.advance(5.0)
    removed = tracker.expire_not_seen(1.0)
    assert [o.id for o in removed] == [first.id]
    assert tracker._objects == {}


def test_metadata_set_and_get(clock):
    tracker = ObjectTracker()
    (obj,) = tracker.update([det("Ping - Scan", 100, 100)])
    tracker.set_metadata(obj.id, "text", "4300")
    assert tracker.get_metadata(obj.id, "text") == "4300"
    assert tracker.get_metadata(obj.id) == {"text": "4300"}


def test_metadata_set_unknown_id_ignored(clock):
    tracker = ObjectTracker()
    tracker.set_metadata(999, "text", "x")
    assert tracker.get_metadata(999) == {}


def test_query_filters_by_predicate(clock):
    tracker = ObjectTracker()
    tracker.update([det("Ping - Scan", 100, 100)])
    clock.advance()
    tracker.update([det("Rock", 500, 500)])
    hits = tracker.query(lambda obj, md: obj.label == "Ping - Scan")
    assert len(hits) == 1
    assert hits[0].label == "Ping - Scan"
