"""Comparable dotted version numbers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, order=True)
class VersionTuple:
    """A dotted numeric version ('1.0.0') that compares semantically.

    Trailing zeros are stripped on parse, so ``1.0.0 == 1`` and comparisons
    across differing lengths order correctly (e.g. ``10.0.0 > 9.0.0``).
    """

    parts: tuple[int, ...]

    @classmethod
    def parse(cls, value: object) -> "VersionTuple | None":
        """Parse a dotted version into a VersionTuple, or None if unparseable."""
        try:
            parts = tuple(int(part) for part in str(value).split("."))
        except (TypeError, ValueError):
            return None
        while len(parts) > 1 and parts[-1] == 0:
            parts = parts[:-1]
        return cls(parts)
