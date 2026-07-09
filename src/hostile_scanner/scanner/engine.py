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

from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal

from hostile_scanner.config import AppSettings
from hostile_scanner.scanner.camera import Camera
from hostile_scanner.scanner.detector import Detector
from hostile_scanner.scanner.ping_analyzer import PingAnalyzer
from hostile_scanner.scanner.reader import ScanReader
from hostile_scanner.scanner.scan_display import ScanDisplay
from hostile_scanner.scanner.tracker import ObjectTracker

# TODO: source these from settings once fps/confidence are added there.
_DEFAULT_FPS = 4.0
_DEFAULT_CONFIDENCE = 0.5


class ScannerEngine(QObject):
    """Start/stoppable orchestrator for the active-scan pipeline (no-op scaffold)."""

    running_changed = Signal(bool)
    # TODO: scan_updated = Signal(object)  # emit results for HUD/status display.

    def __init__(self, settings: AppSettings, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._running = False

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

        # Placeholder pipeline components (not yet ported).
        self._camera = Camera()
        self._detector = Detector()
        self._reader = ScanReader()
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

    def start(self) -> None:
        if self._running:
            return
        # TODO: load models (scanner.resources), build Camera for
        # settings.capture_monitor, and show an Overlay on settings.overlay_monitor.
        self._running = True
        self._timer.start(int(1000 / _DEFAULT_FPS))
        self.running_changed.emit(True)

    def stop(self) -> None:
        if not self._running:
            return
        self._timer.stop()
        # TODO: hide overlay/preview and release the camera.
        self._running = False
        self.running_changed.emit(False)

    def _tick(self) -> None:
        # No-op scaffold of the per-frame pipeline. Each step calls a placeholder
        # component; porting means filling those in. The placeholder Camera
        # returns None, so this short-circuits and does nothing for now.
        frame = self._camera.capture()
        if frame is None:
            return

        detections = self._detector.detect(frame, _DEFAULT_CONFIDENCE)
        tracked = self._tracker.update(detections)

        # TODO: for each "Ping - Scan" object in `tracked`: crop the frame,
        # reader.read(crop) -> analyzer.analyze(value) ->
        # display.update_prediction(...). See active_scanner.process_ping_scans.
        _ = tracked

        self._display.tick()
        # TODO: self._display.draw_hud(self._overlay) and push detection drawables
        # to the overlay/preview surfaces.
