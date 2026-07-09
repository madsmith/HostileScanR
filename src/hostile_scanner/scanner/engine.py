"""Active scanner engine.

Orchestrates the per-frame scan pipeline. This is a no-op scaffold: the flow is
wired end-to-end, but every component step is a placeholder to be ported from the
parent project's active_scanner.run_app.

Per-tick flow (mirrors active_scanner.run_app):
  1. capture a frame from the capture monitor
  2. run the detector -> detected objects
  3. track objects across frames
  4. for each "Ping - Scan" object: crop -> read digits -> analyze
  5. render results to the overlay HUD (and optional preview)

TODO: the parent runs this as an asyncio loop (qasync) at a low FPS. Heavy model
inference must not block the Qt event loop — when porting, move capture+inference
to a worker thread (QThread / executor) and marshal results back. For now a
QTimer drives the no-op tick on the UI thread.
"""

from __future__ import annotations

import logging
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

from hostile_scanner.analyzer import PingAnalyzer, PingAnalyzerConfig
from hostile_scanner.capture import Camera
from hostile_scanner.config import AppSettings
from hostile_scanner.scanner.detector import Detector
from hostile_scanner.scanner.errors import ResourceLoadError
from hostile_scanner.scanner.reader import ScanReader
from hostile_scanner.scanner.resources import ResourceManager, resource_manager
from hostile_scanner.scanner.scan_display import ScanDisplay
from hostile_scanner.scanner.tracker import ObjectTracker

logger = logging.getLogger(__name__)

# TODO: source these from settings once fps/confidence are added there.
_DEFAULT_FPS = 4.0
_DEFAULT_CONFIDENCE = 0.5


class ScannerEngine(QObject):
    """Start/stoppable orchestrator for the active-scan pipeline (no-op scaffold)."""

    running_changed = Signal(bool)
    failed = Signal(str)  # start-up failure reason (e.g. resources unavailable)
    # TODO: scan_updated = Signal(object)  # emit results for HUD/status display.

    def __init__(
        self,
        settings: AppSettings,
        manager: ResourceManager | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._manager = manager or resource_manager
        self._running = False
        self._simulate_load_failure = False

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

        # Pipeline components. The detector/reader require their resources; the
        # ping analyzer builds its lookup table from the (offline-capable) config.
        # The camera is created on start() for the configured capture monitor.
        self._camera: Camera | None = None
        self._detector = Detector(self._manager)
        self._reader = ScanReader(self._manager)
        self._tracker = ObjectTracker()
        self._analyzer = PingAnalyzer()
        self._display = ScanDisplay()

        # TODO: overlay (render target) + optional preview window, created on
        # start() using settings.overlay_monitor.
        self._overlay: Any = None

    def is_running(self) -> bool:
        return self._running

    def set_running(self, running: bool) -> None:
        if running:
            self.start()
        else:
            self.stop()

    def set_simulate_load_failure(self, enabled: bool) -> None:
        """Test hook: force the next start() to fail loading resources."""
        self._simulate_load_failure = bool(enabled)

    def start(self) -> None:
        if self._running:
            return
        try:
            self._load_resources()
        except ResourceLoadError as exc:
            # Could not start: report the reason and revert the UI toggle.
            logger.warning("Cannot start scanning: %s", exc)
            self.failed.emit(str(exc))
            self.running_changed.emit(False)
            return

        # TODO: show an Overlay on settings.overlay_monitor.
        self._camera = Camera(self._settings.capture_monitor)
        self._running = True
        self._timer.start(int(1000 / _DEFAULT_FPS))
        logger.info("Scanning started on capture monitor %d", self._settings.capture_monitor)
        self.running_changed.emit(True)

    def _load_resources(self) -> None:
        """Load everything scanning needs; raise ResourceLoadError if unavailable."""
        if self._simulate_load_failure:
            raise ResourceLoadError("Simulated resource load failure (test mode).")
        self._detector.load()
        self._reader.load()
        ping_config = PingAnalyzerConfig.load(self._manager.resolve_resource_path("ping_analyzer"))
        self._analyzer.load(ping_config)

    def stop(self) -> None:
        if not self._running:
            return
        self._timer.stop()
        # TODO: hide overlay/preview.
        self._camera = None
        self._running = False
        logger.info("Scanning stopped")
        self.running_changed.emit(False)

    def _tick(self) -> None:
        # Per-frame pipeline. Capture is live; detector/reader are still mock, so
        # downstream is a no-op until those are ported (Profiler wrappers + full
        # run_app body land in a later phase).
        if self._camera is None:
            return
        frame = self._camera.capture()

        detections = self._detector.detect(frame, _DEFAULT_CONFIDENCE)
        tracked = self._tracker.update(detections)

        # TODO: for each "Ping - Scan" object in `tracked`: crop the frame,
        # reader.read(crop) -> analyzer.analyze(value) ->
        # display.update_prediction(...). See active_scanner.process_ping_scans.
        _ = tracked

        self._display.tick()
        # TODO: self._display.draw_hud(self._overlay) and push detection drawables
        # to the overlay/preview surfaces.
