"""Digit reader (CRNN).

Mock: load() currently just verifies the "digit_reader" resource is present on
disk; the actual model load is TODO (port from active_scanner.ScanReader). The
engine will not start until load() succeeds.
"""

from __future__ import annotations

from typing import Any

from hostile_scanner.scanner.errors import ResourceLoadError
from hostile_scanner.scanner.resources import ResourceManager

_RESOURCE = "digit_reader"
_DISPLAY = "Digit reader model"


class ScanReader:
    """Reads digits from a cropped scan region. Mock (no-op read)."""

    def __init__(self, manager: ResourceManager) -> None:
        self._manager = manager
        self._model: Any = None

    def load(self) -> None:
        """Verify (and eventually load) the reader model. Raises if unavailable."""
        path = self._manager.resolve_resource_path(_RESOURCE)
        if path is None:
            raise ResourceLoadError(
                f"{_DISPLAY} is not available yet. Waiting for the download to finish."
            )
        # TODO: load the CRNN model from `path`.
        self._model = path

    def read(self, crop: Any) -> tuple[str, float]:
        # TODO: run the reader model. Returns (text, confidence).
        return ("", 0.0)
