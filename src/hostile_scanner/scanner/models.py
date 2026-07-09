"""Model resolution and (future) fetching.

Right now the detector and reader model files are simply expected to already
exist in a local directory. This module is the seam where model management will
live so the rest of the scanner only asks for a resolved local path.

TODO (the upcoming work, before the scanner port continues):
  * Define a manifest format: model name -> {uri, sha256, version}.
  * Fetch the manifest from a known update URL and compare against local files.
  * Download missing/outdated models and verify sha256 before use.
  * Cache into a per-user data dir; expose resolved paths to the loaders below.
See detector.py / reader.py, which will call resolve_model_path().
"""

from __future__ import annotations

from pathlib import Path

# TODO: make configurable (settings / packaged resources dir / per-user cache).
MODELS_DIR = Path("resources/models")
DETECTOR_MODEL = "detector.pt"
READER_MODEL = "reader.pt"


def resolve_model_path(name: str) -> Path:
    """Return the local path for a model file.

    TODO: once fetching exists, ensure the model is present and sha256-verified
    (downloading if needed) before returning its path.
    """
    return MODELS_DIR / name
