"""ResourceUpdater: the manifest app-version check."""

from __future__ import annotations

from hostile_scanner import __version__
from hostile_scanner.scanner.updater import ResourceUpdater


class FakeManager:
    """Minimal ResourceManager stand-in: no resources, nothing to update."""

    manifest_url = "https://example.invalid/manifest.json"
    resources: dict = {}

    def load_installed(self) -> dict:
        return {}

    def needs_update(self, manifest: dict, name: str, installed: dict) -> dict | None:
        return None

    def save_installed(self, installed: dict) -> None:  # pragma: no cover - unused
        pass


def _manifest(app: object = None) -> dict:
    manifest = {
        "manifest_version": 1,
        "generated_at": "2026-01-01T00:00:00Z",
        "base_url": "https://example.com/resources/",
        "resources": {},
    }
    if app is not None:
        manifest["app"] = app
    return manifest


def _run(manifest: dict) -> tuple[list[str], list[bool]]:
    """Run the updater synchronously against a canned manifest."""
    updater = ResourceUpdater(manager=FakeManager())
    updater._fetch_manifest = lambda: manifest
    versions: list[str] = []
    completed: list[bool] = []
    updater.update_available.connect(versions.append)
    updater.completed.connect(completed.append)
    updater.run()
    return versions, completed


def test_newer_version_emits_update_available(qapp):
    versions, completed = _run(
        _manifest({"current": "999.0.0", "released_at": "2026-01-01T00:00:00Z"})
    )
    assert versions == ["999.0.0"]
    assert completed == [True]  # the check never aborts the resource flow


def test_equal_version_does_not_emit(qapp):
    versions, completed = _run(
        _manifest({"current": __version__, "released_at": "2026-01-01T00:00:00Z"})
    )
    assert versions == []
    assert completed == [True]


def test_missing_app_block_does_not_emit(qapp):
    versions, completed = _run(_manifest())
    assert versions == []
    assert completed == [True]


def test_unparseable_version_does_not_emit(qapp):
    versions, completed = _run(
        _manifest({"current": "banana", "released_at": "2026-01-01T00:00:00Z"})
    )
    assert versions == []
    assert completed == [True]


def test_app_block_not_a_dict_does_not_emit(qapp):
    versions, completed = _run(_manifest("999.0.0"))
    assert versions == []
    assert completed == [True]
