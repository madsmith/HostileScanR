"""Resource management: locations, installed-state, and manifest resolution.

Downloaded resources (the detector/reader models and the ping-analyzer rules)
live in the per-user local app-data directory:

    <AppLocalData>/Bitforged/HostileScanR/
        installed.json
        models/<type>/<name>.pt
        config/ping_analyzer.yaml

Each resource is described by a ResourceSpec giving its canonical on-disk
location and update policy:
  * "sha" (models): update when the manifest's current sha512 differs.
  * "version" (ping rules): update only when the manifest version is newer than
    the local file's version, so a user-supplied newer/custom file is preserved.

Use the module-level ``resource_manager`` default, or construct a ResourceManager
with a ``root`` override (handy for tests).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QStandardPaths

from hostile_scanner.config import load_config

# Known manifest location (the manifest sits at the served resources root).
DEFAULT_MANIFEST_URL = "https://hostiletarget.bitforged.com/resources/manifest.json"

_INSTALLED_FILE = "installed.json"


def version_tuple(value) -> tuple[int, ...] | None:
    """Parse a dotted version ('1.0.0') into a comparable tuple, or None."""
    try:
        return tuple(int(part) for part in str(value).split("."))
    except (TypeError, ValueError):
        return None


def version_ge(a: tuple[int, ...] | None, b: tuple[int, ...] | None) -> bool:
    """Return True if version a >= b (zero-padded to equal length)."""
    if a is None or b is None:
        return False
    width = max(len(a), len(b))
    a = a + (0,) * (width - len(a))
    b = b + (0,) * (width - len(b))
    return a >= b


@dataclass(frozen=True)
class ResourceSpec:
    name: str                       # manifest key
    local_dir: str                  # subdirectory under the app-data dir
    filename: str                   # canonical local filename
    policy: str                     # "sha" or "version"
    version_key: tuple[str, ...] = ()  # for "version": path to the version in the file


# Registry of resources the app knows how to fetch.
DEFAULT_RESOURCES: dict[str, ResourceSpec] = {
    "scanner": ResourceSpec("scanner", "models/scanner", "scanner.pt", "sha"),
    "digit_reader": ResourceSpec("digit_reader", "models/digit_reader", "digit_reader.pt", "sha"),
    "ping_analyzer": ResourceSpec(
        "ping_analyzer", "config", "ping_analyzer.yaml", "version", ("ping_analyzer", "version")
    ),
}


class ResourceManager:
    """Resolves resource locations and decides what needs downloading."""

    def __init__(
        self,
        *,
        manifest_url: str = DEFAULT_MANIFEST_URL,
        resources: dict[str, ResourceSpec] | None = None,
        root: Path | None = None,
    ) -> None:
        self.manifest_url = manifest_url
        self.resources = resources if resources is not None else DEFAULT_RESOURCES
        self._root = root

    # ===== locations =====
    def app_data_dir(self) -> Path:
        """Per-user local app-data directory (or the injected root override)."""
        if self._root is not None:
            return self._root
        root = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation
        )
        return Path(root)

    def resource_path(self, name: str) -> Path:
        """Canonical on-disk path for a resource (whether or not it exists yet)."""
        spec = self.resources[name]
        return self.app_data_dir() / spec.local_dir / spec.filename

    def resolve_resource_path(self, name: str) -> Path | None:
        """Return the resource's on-disk path if present, else None."""
        path = self.resource_path(name)
        return path if path.exists() else None

    def _installed_path(self) -> Path:
        return self.app_data_dir() / _INSTALLED_FILE

    # ===== installed state =====
    def load_installed(self) -> dict:
        """Return the installed-state mapping (name -> {version, sha512, file})."""
        path = self._installed_path()
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def save_installed(self, state: dict) -> None:
        path = self._installed_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    # ===== manifest helpers =====
    def current_version(self, manifest: dict, name: str) -> dict | None:
        """Return the manifest version entry marked 'current' for a resource."""
        entry = manifest.get("resources", {}).get(name)
        if not entry:
            return None
        current = entry.get("current")
        for version in entry.get("versions", []):
            if version.get("version") == current:
                return version
        return None

    def needs_update(self, manifest: dict, name: str, installed: dict) -> dict | None:
        """Return the version entry to download if an update is needed, else None."""
        # TODO: honor min_app_version — skip/deny versions the app is too old to run.
        spec = self.resources[name]
        entry = self.current_version(manifest, name)
        if entry is None:
            return None
        local = self.resolve_resource_path(name)

        if spec.policy == "version":
            if local is None:
                return entry
            local_ver = self._local_file_version(local, spec.version_key)
            manifest_ver = version_tuple(entry.get("version"))
            # Preserve an equal/newer/custom local version.
            if version_ge(local_ver, manifest_ver):
                return None
            return entry

        # "sha" policy
        record = installed.get(name)
        if record and record.get("sha512") == entry.get("sha512") and local is not None:
            return None
        return entry

    @staticmethod
    def _local_file_version(path: Path, key: tuple[str, ...]) -> tuple[int, ...] | None:
        if not key:
            return None
        try:
            config = load_config(path)
        except Exception:  # noqa: BLE001 - malformed/unreadable file -> no version
            return None
        return version_tuple(config.get(".".join(key)))


# Module-level default used across the app (tests may inject their own).
resource_manager = ResourceManager()
