"""publish_resource.py: the 'version' publish type."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "publish_resource.py"
_spec = importlib.util.spec_from_file_location("publish_resource", _SCRIPT)
publish_resource = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(publish_resource)


def _seed_manifest(repo: Path) -> dict:
    manifest = {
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
    (repo / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return manifest


def test_version_publish_adds_app_block(tmp_path):
    seed = _seed_manifest(tmp_path)

    rc = publish_resource.main(["version", "9.9.9", "--repo", str(tmp_path)])

    assert rc == 0
    written = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert written["app"]["current"] == "9.9.9"
    assert written["app"]["released_at"]
    assert written["resources"] == seed["resources"]
    assert written["generated_at"] != seed["generated_at"]


def test_version_publish_replaces_existing_app_block(tmp_path):
    _seed_manifest(tmp_path)
    assert publish_resource.main(["version", "1.0.1", "--repo", str(tmp_path)]) == 0
    assert publish_resource.main(["version", "1.0.2", "--repo", str(tmp_path)]) == 0

    written = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert written["app"]["current"] == "1.0.2"


def test_version_publish_rejects_file_argument(tmp_path, capsys):
    _seed_manifest(tmp_path)
    stray = tmp_path / "stray.bin"
    stray.write_bytes(b"x")

    rc = publish_resource.main(["version", "9.9.9", str(stray), "--repo", str(tmp_path)])

    assert rc == 1
    assert "takes no file" in capsys.readouterr().err


def test_artifact_types_still_require_a_file(tmp_path, capsys):
    _seed_manifest(tmp_path)

    rc = publish_resource.main(["scanner", "2.0.0", "--repo", str(tmp_path)])

    assert rc == 1
    assert "file is required" in capsys.readouterr().err
