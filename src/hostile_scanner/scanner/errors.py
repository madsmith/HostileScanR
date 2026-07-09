"""Scanner error types."""

from __future__ import annotations


class ResourceLoadError(Exception):
    """Raised when a required resource cannot be loaded (e.g. not yet downloaded)."""
