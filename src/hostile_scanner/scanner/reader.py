"""Digit reader (CRNN).

TODO: port from active_scanner.ScanReader. Reads the numeric RS value from a
cropped ping-scan region using a CRNN model.
"""

from __future__ import annotations

from typing import Any


class ScanReader:
    """Reads digits from a cropped scan region. Placeholder (no-op)."""

    def __init__(self) -> None:
        # TODO: load the CRNN reader model via hostile_scanner.scanner.resources.
        self._model: Any = None

    def read(self, crop: Any) -> tuple[str, float]:
        # TODO: run the reader model. Returns (text, confidence).
        return ("", 0.0)
