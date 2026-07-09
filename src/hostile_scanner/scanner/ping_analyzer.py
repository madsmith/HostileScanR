"""Ping (RS scan) value analysis.

TODO: port from the parent project's ping_analyzer package. Interprets the RS
numeric value into a composition prediction (with alternates/confidence).
"""

from __future__ import annotations

from typing import Any


class PingAnalyzer:
    """Analyzes an RS value into a prediction. Placeholder (no-op)."""

    def __init__(self) -> None:
        # TODO: load analysis tables (commodity / regolith bodies, etc.).
        pass

    def analyze(self, rs_value: int) -> Any | None:
        # TODO: analyze the RS value and return a PingAnalysisResult.
        return None
