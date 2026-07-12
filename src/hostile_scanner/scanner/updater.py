"""Background resource updater.

On start-up, fetches the manifest, determines whether any registered resource
(detector/reader models, ping-analyzer rules) is out of date, and downloads
current versions into the per-user resource directory, verifying each by sha512.
Runs on a background thread and reports progress via Qt signals (consumed by the
status toast on the UI thread).

The update process aborts on the first download failure (network error or
checksum mismatch): remaining resources are not downloaded and installed-state is
left untouched for the failed resource.
"""

from __future__ import annotations

import hashlib
import json
import logging
import urllib.request
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from hostile_scanner import __version__
from hostile_scanner.scanner.resources import ResourceManager, resource_manager
from hostile_scanner.utils.versions import VersionTuple

logger = logging.getLogger(__name__)

_CHUNK = 256 * 1024
_TIMEOUT = 30
_USER_AGENT = f"HostileScanR/{__version__}"

# Friendly names for status text.
_FRIENDLY = {
    "scanner": "scanner model",
    "digit_reader": "digit reader model",
    "ping_analyzer": "ping analyzer rules",
}


class ResourceUpdater(QThread):
    """Fetches the manifest and downloads out-of-date resources on a worker thread."""

    status = Signal(str)              # general status text (auto-hides)
    progress = Signal(str, int, int)  # label, received bytes, total bytes
    failed = Signal(str)             # failure reason (pinned)
    completed = Signal(bool)         # True: up-to-date/updated; False: aborted
    update_available = Signal(str)   # newer app version advertised by the manifest

    def __init__(self, manager: ResourceManager | None = None, parent=None) -> None:
        super().__init__(parent)
        self._manager = manager or resource_manager

    def run(self) -> None:  # executes on the worker thread
        manager = self._manager
        try:
            logger.info("Checking for resource updates at %s", manager.manifest_url)
            self.status.emit("Checking for updates...")
            manifest = self._fetch_manifest()
        except Exception as exc:  # noqa: BLE001 - report any fetch failure
            logger.warning("Update check failed: %s", exc)
            self.failed.emit(f"Could not check for updates: {exc}")
            self.completed.emit(False)
            return

        self._check_app_version(manifest)

        installed = manager.load_installed()
        pending = []
        for name in manager.resources:
            entry = manager.needs_update(manifest, name, installed)
            if entry is not None:
                pending.append((name, entry))

        if not pending:
            logger.info("All resources are up to date")
            self.status.emit("Everything is up to date.")
            self.completed.emit(True)
            return

        logger.info("Resources to update: %s", ", ".join(name for name, _ in pending))

        base_url = manifest.get("base_url", "").rstrip("/") + "/"
        for name, entry in pending:
            if self.isInterruptionRequested():
                self.completed.emit(False)
                return
            if not self._download(name, entry, base_url, installed):
                # Abort on download failed: stop, leave state untouched.
                self.completed.emit(False)
                return

        manager.save_installed(installed)
        logger.info("Resource download complete")
        self.status.emit("Download complete.")
        self.completed.emit(True)

    def _check_app_version(self, manifest: dict) -> None:
        """Emit update_available if the manifest advertises a newer app version."""
        app = manifest.get("app")
        remote_raw = app.get("current") if isinstance(app, dict) else None
        remote = VersionTuple.parse(remote_raw)
        local = VersionTuple.parse(__version__)
        if remote is not None and local is not None and remote > local:
            logger.info(
                "Update available: HostileScanR %s (running %s)", remote_raw, __version__
            )
            self.update_available.emit(str(remote_raw))

    def _fetch_manifest(self) -> dict:
        request = urllib.request.Request(
            self._manager.manifest_url, headers={"User-Agent": _USER_AGENT}
        )
        with urllib.request.urlopen(request, timeout=_TIMEOUT) as response:
            return json.loads(response.read())

    def _download(self, name: str, entry: dict, base_url: str, installed: dict) -> bool:
        friendly = _FRIENDLY.get(name, name)
        label = f"Downloading {friendly}..."
        url = base_url + entry["path"]
        dest = self._manager.resource_path(name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        partial = dest.with_name(dest.name + ".part")
        total = int(entry.get("size_bytes", 0))
        digest = hashlib.sha512()
        received = 0

        logger.info(
            "Downloading %s v%s from %s", name, entry.get("version", "?"), url
        )
        try:
            request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
            with urllib.request.urlopen(request, timeout=_TIMEOUT) as response, open(partial, "wb") as handle:
                self.progress.emit(label, 0, total)
                while True:
                    if self.isInterruptionRequested():
                        partial.unlink(missing_ok=True)
                        return False
                    chunk = response.read(_CHUNK)
                    if not chunk:
                        break
                    handle.write(chunk)
                    digest.update(chunk)
                    received += len(chunk)
                    self.progress.emit(label, received, total)
        except Exception as exc:  # noqa: BLE001 - report any download failure
            partial.unlink(missing_ok=True)
            logger.error("Download failed for %s (%s): %s", name, url, exc)
            self.failed.emit(f"Download failed for {friendly}: {exc}")
            return False

        if digest.hexdigest() != entry.get("sha512"):
            partial.unlink(missing_ok=True)
            logger.error(
                "Checksum mismatch for %s (%s); discarded. "
                "received %d bytes (expected %d), sha512 %s (expected %s)",
                name, url, received, total, digest.hexdigest(), entry.get("sha512"),
            )
            self.failed.emit(f"Checksum mismatch for {friendly}; discarded.")
            return False

        try:
            partial.replace(dest)  # atomic move into place
        except OSError as exc:
            partial.unlink(missing_ok=True)
            logger.error("Could not install %s to %s: %s", name, dest, exc)
            self.failed.emit(f"Could not install {friendly}: {exc}")
            return False

        logger.debug("Downloaded %s (%d bytes) -> %s", name, received, dest)

        installed[name] = {
            "version": entry["version"],
            "sha512": entry["sha512"],
            "file": self._manager.resources[name].filename,
        }
        return True
