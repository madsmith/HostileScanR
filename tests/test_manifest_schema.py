"""Manifest schema validation, including the top-level 'app' version block."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

_ROOT = Path(__file__).resolve().parent.parent
_SCHEMA = json.loads(
    (_ROOT / "schemas" / "manifest.schema.json").read_text(encoding="utf-8")
)


def _minimal_manifest() -> dict:
    return {
        "manifest_version": 1,
        "generated_at": "2026-01-01T00:00:00Z",
        "base_url": "https://example.com/resources/",
        "resources": {
            "scanner": {
                "current": "1.0.0",
                "versions": [
                    {
                        "version": "1.0.0",
                        "path": "models/scanner/1.0.0/" + "0" * 128 + "/scanner.pt",
                        "sha512": "0" * 128,
                        "size_bytes": 1,
                        "format": "ultralytics-yolo-obb",
                        "min_app_version": "0.1.0",
                        "released_at": "2026-01-01T00:00:00Z",
                    }
                ],
            }
        },
    }


def test_tracked_manifest_validates():
    manifest = json.loads(
        (_ROOT / "resources" / "manifest.json").read_text(encoding="utf-8")
    )
    jsonschema.validate(manifest, _SCHEMA)


def test_manifest_without_app_block_validates():
    jsonschema.validate(_minimal_manifest(), _SCHEMA)


def test_app_block_accepted():
    manifest = _minimal_manifest()
    manifest["app"] = {"current": "1.0.1", "released_at": "2026-01-01T00:00:00Z"}
    jsonschema.validate(manifest, _SCHEMA)


def test_app_block_requires_current():
    manifest = _minimal_manifest()
    manifest["app"] = {"released_at": "2026-01-01T00:00:00Z"}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(manifest, _SCHEMA)


def test_app_block_rejects_extra_fields():
    manifest = _minimal_manifest()
    manifest["app"] = {
        "current": "1.0.1",
        "released_at": "2026-01-01T00:00:00Z",
        "download_url": "https://example.com",
    }
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(manifest, _SCHEMA)
