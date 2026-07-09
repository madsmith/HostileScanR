"""Frame capture for the active scanner.

TODO: port from active_scanner.Camera (mss-based grab of a chosen monitor). The
Configure Displays capture subsystem (hostile_scanner.capture) already wraps mss
and can likely be reused/extended here.
"""

from __future__ import annotations

from typing import Any


class Camera:
    """Captures frames from a capture-subsystem monitor. Placeholder (no-op)."""

    def __init__(self, monitor_index: int | None = None) -> None:
        self._monitor_index = monitor_index
        # TODO: initialize mss capture for the given monitor.

    def capture(self) -> Any | None:
        # TODO: grab and return a frame (numpy BGR array).
        # Returning None keeps the engine tick a safe no-op until ported.
        return None
