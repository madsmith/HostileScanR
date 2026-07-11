"""Active scanner engine.

Orchestrates the per-frame scan pipeline, recreating active_scanner.run_app's
loop body with Profiler timing. Capture and object tracking are live; the
detector/reader are still mock, so ping-scan reading and HUD rendering are TODO.

The loop runs on a dedicated worker thread (_ScanLoop, a QThread) so the UI stays
responsive during capture + inference. The engine's start()/stop()/signals live
on the UI thread; resource loading happens there too (so a failure reverts the
toggle synchronously) before the worker is started. The camera (mss) is created
inside the worker thread, where it is used.

TODO: results will be marshalled back to the UI thread via a queued signal
(scan_updated) once the detector/reader are ported.
"""

from __future__ import annotations

import io
import logging
import re
import time
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, QThread, Signal

from hostile_scanner.analyzer import PingAnalyzer, PingAnalyzerConfig, PingUnknown
from hostile_scanner.capture import Camera
from hostile_scanner.config import AppSettings
from hostile_scanner.scanner.crop import crop_frame
from hostile_scanner.scanner.errors import ResourceLoadError
from hostile_scanner.scanner.resources import ResourceManager, resource_manager
from hostile_scanner.scanner.saving import save_crop, save_frame
from hostile_scanner.scanner.scan_display import (
    ScanDisplay,
    build_detection_drawables,
    build_hud_drawables,
)
from hostile_scanner.scanner.tracker import ObjectTracker
from hostile_scanner.utils.debug.profiler import Profiler
from hostile_scanner.utils.rate_limiter import RateLimiters

if TYPE_CHECKING:
    # Imported for annotations only; the modules pull in torch and are imported
    # lazily at scan start (see ScannerEngine._ensure_components).
    from hostile_scanner.scanner.detector import Detector
    from hostile_scanner.scanner.reader import ScanReader

logger = logging.getLogger(__name__)

# Tracker aging thresholds (from active_scanner.run_app).
_MAX_MISSING = 3
_MAX_UNSEEN_AGE = 0.5

# How often the profiler dumps stats while profiling is enabled.
_PROFILE_DUMP_INTERVAL = 10.0

# Max sleep chunk while pacing, so stop() is responsive (ms).
_PACE_CHUNK_MS = 20

# Detector label for a ping-scan region, and the valid RS-value text format
# (1-3 digits, optionally grouped by commas, e.g. "1,234").
_PING_SCAN_LABEL = "Ping - Scan"
_RS_VALUE_RE = re.compile(r"^\d{1,3}(,\d{3})*$")

# A tracked object must persist this long before it counts as a genuinely new
# detection (suppresses transient false positives). From active_scanner.run_app.
_NEW_DETECTION_PERSISTENCE_S = 0.3


def _is_new_persistent(obj, metadata) -> bool:
    """True if `obj` is a newly-seen object that has persisted and not been logged.

    Ported from active_scanner.run_app.criteria_new_persistent: the object must
    have existed for at least _NEW_DETECTION_PERSISTENCE_S and not been processed
    since it was last modified.
    """
    now = time.time()
    time_updated = metadata.get("time_updated")
    time_processed = metadata.get("time_processed", 0)
    last_modify_time = time_updated or obj.time_detected
    if now - last_modify_time < _NEW_DETECTION_PERSISTENCE_S:
        return False
    return time_processed <= last_modify_time


class _ScanLoop(QThread):
    """Runs the per-frame scan pipeline on a worker thread until interrupted."""

    # HUD text (str) or None (hide), emitted each frame. Delivered to the UI
    # thread via a queued connection, where the overlay is built and painted.
    hud_updated = Signal(object)
    # (frame, detection_drawables) for the preview window; only emitted while a
    # preview is open. Delivered to the UI thread via a queued connection.
    frame_updated = Signal(object)

    def __init__(
        self,
        *,
        settings: AppSettings,
        detector: Detector,
        reader: ScanReader,
        tracker: ObjectTracker,
        analyzer: PingAnalyzer,
        display: ScanDisplay,
        fps: float,
        confidence: float,
        preview_enabled: bool = False,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._detector = detector
        self._reader = reader
        self._tracker = tracker
        self._analyzer = analyzer
        self._display = display
        self._fps = fps
        self._confidence = confidence
        self._preview_enabled = preview_enabled
        self.frame_count = 0

    def set_fps(self, fps: float) -> None:
        # Plain float assignment is atomic under the GIL; safe cross-thread.
        self._fps = max(0.1, float(fps))

    def set_confidence(self, confidence: float) -> None:
        self._confidence = max(0.0, min(1.0, float(confidence)))

    def set_preview_enabled(self, enabled: bool) -> None:
        self._preview_enabled = bool(enabled)

    def run(self) -> None:  # executes on the worker thread
        try:
            camera = Camera(self._settings.capture_monitor)
        except Exception:  # noqa: BLE001 - can't open capture; nothing to do
            logger.exception("Failed to open capture camera")
            return

        RateLimiters.configure_limiter("profile_dump", _PROFILE_DUMP_INTERVAL)
        while not self.isInterruptionRequested():
            tick_start = time.perf_counter()
            self._process_frame(camera)
            self._pace(tick_start)

    def _process_frame(self, camera: Camera) -> None:
        with Profiler("tick"):
            with Profiler("capture"):
                frame = camera.capture()
                self.frame_count += 1

            if Profiler.is_enabled() and RateLimiters.get_limiter("profile_dump").check():
                self._dump_profile()

            with Profiler("process_frame"):
                detections = self._detector.detect(frame, self._confidence)

            with Profiler("track_objects"):
                tracked = self._tracker.update(detections)

            if self._preview_enabled:
                with Profiler("draw_detections"):
                    self.frame_updated.emit((frame, build_detection_drawables(tracked)))

            with Profiler("process_ping_scans"):
                self._process_ping_scans(tracked, frame)

            with Profiler("new_detections"):
                self._log_new_detections(frame)

            self._display.tick()
            # Hand the HUD text to the UI thread (queued) to draw on the overlay.
            self.hud_updated.emit(self._display.hud_text())

            self._tracker.expire_missing(_MAX_MISSING)
            self._tracker.expire_not_seen(_MAX_UNSEEN_AGE)

    def _process_ping_scans(self, tracked, frame) -> None:
        # For each tracked ping-scan region: crop it out, read the RS value, parse
        # and analyze it, and feed the prediction to the display. Ported from
        # active_scanner.process_ping_scans.
        for obj in tracked:
            if obj.label != _PING_SCAN_LABEL:
                continue

            crop = crop_frame(frame, obj.bounding_box)
            if crop is None:
                logger.warning("Skipping ping scan %d: empty crop", obj.id)
                continue

            previous_text = self._tracker.get_metadata(obj.id, "text")
            if previous_text:
                self._tracker.set_metadata(obj.id, "previous_text", previous_text)

            text, confidence = self._reader.read(crop)
            self._tracker.set_metadata(obj.id, "text", text)
            self._maybe_save_crop(obj.id, crop)

            try:
                if not _RS_VALUE_RE.match(text):
                    raise ValueError(f"Invalid format: {text}")
                rs_value = int(text.replace(",", ""))
                result = self._analyzer.analyze(rs_value)
                self._display.update_prediction(result, confidence)
            except ValueError:
                self._display.update_prediction(PingUnknown(0), confidence)
            except Exception:  # noqa: BLE001 - never let one bad read kill the loop
                logger.warning("Failed to process ping scan %d", obj.id, exc_info=True)
                self._display.update_prediction(PingUnknown(0), confidence)

            if text != previous_text:
                self._tracker.set_metadata(obj.id, "time_changed", time.time())

    def _maybe_save_crop(self, obj_id: int, crop) -> None:
        # Save a digit crop for the reader dataset, rate-limited per object by the
        # capture interval so we sample rather than flood. Settings are read live,
        # so toggling saving or changing the directory applies to the next save.
        if not (self._settings.save_digits and self._settings.digit_save_dir):
            return
        last_saved = self._tracker.get_metadata(obj_id, "time_saved") or 0
        if time.time() - last_saved < self._settings.capture_interval:
            return
        save_crop(self._settings.digit_save_dir, crop, obj_id)
        self._tracker.set_metadata(obj_id, "time_saved", time.time())

    def _log_new_detections(self, frame) -> None:
        # Log each monitored object once, shortly after it first appears (the
        # persistence filter suppresses transient false detections). Marking
        # time_processed retires the detection so it isn't logged again next frame.
        # Ported from active_scanner.run_app's new-detection handling.
        new_detections = self._tracker.query(_is_new_persistent)
        for detection in new_detections:
            if detection.label == _PING_SCAN_LABEL:
                logger.info("Detected new object: %s", detection)
            self._tracker.set_metadata(detection.id, "time_processed", time.time())

        # Save the whole frame once per new-detection event (detector dataset).
        # Settings are read live so toggling/redirecting applies to the next save.
        if new_detections and self._settings.save_frames and self._settings.frame_save_dir:
            save_frame(self._settings.frame_save_dir, frame)

    def _dump_profile(self) -> None:
        # Route the profiler table through logging (not stdout) so it lands in the
        # Log window and respects the app log level.
        buffer = io.StringIO()
        Profiler.dump(file=buffer)
        logger.info("Profiler stats:\n%s", buffer.getvalue().rstrip())

    def _pace(self, tick_start: float) -> None:
        deadline = tick_start + 1.0 / max(0.1, self._fps)
        while not self.isInterruptionRequested():
            remaining = deadline - time.perf_counter()
            if remaining <= 0:
                break
            self.msleep(min(_PACE_CHUNK_MS, int(remaining * 1000) + 1))


class ScannerEngine(QObject):
    """Start/stoppable orchestrator for the active-scan pipeline."""

    running_changed = Signal(bool)
    failed = Signal(str)  # start-up failure reason (e.g. resources unavailable)
    # Emitted once, before the first scan's torch-importing load freezes the UI
    # thread, so the UI can explain the pause. Carries a user-facing message.
    models_loading = Signal(str)
    # (frame, detection_drawables) re-emitted from the worker for the preview.
    frame_updated = Signal(object)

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
        self._preview_enabled = False
        self._fps = settings.fps
        self._confidence = settings.confidence

        # Pipeline components. The torch-backed detector/reader are created lazily
        # at scan start (see _ensure_components); the rest are cheap to build now.
        self._detector: Detector | None = None
        self._reader: ScanReader | None = None
        self._tracker = ObjectTracker()
        self._analyzer = PingAnalyzer()
        self._display = ScanDisplay()

        self._loop: _ScanLoop | None = None
        # Transparent HUD overlay, created on start() and torn down on stop().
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

    def set_fps(self, fps: float) -> None:
        """Set the capture/processing rate; applies live while running."""
        self._fps = max(0.1, float(fps))
        if self._loop is not None:
            self._loop.set_fps(self._fps)

    def set_confidence(self, confidence: float) -> None:
        """Set the detector confidence threshold; applies live while running."""
        self._confidence = max(0.0, min(1.0, float(confidence)))
        if self._loop is not None:
            self._loop.set_confidence(self._confidence)

    def set_preview_enabled(self, enabled: bool) -> None:
        """Enable/disable emitting frames for the preview window (live)."""
        self._preview_enabled = bool(enabled)
        if self._loop is not None:
            self._loop.set_preview_enabled(self._preview_enabled)

    def enable_profiler(self, enabled: bool = True) -> None:
        """Enable/disable per-stage profiling (dumps periodically while running)."""
        Profiler.enable(enabled)
        if enabled:
            Profiler.track_nested()

    def start(self) -> None:
        if self._running:
            return
        # First enable: the components aren't imported yet, so the load below will
        # pull in torch and freeze the UI thread briefly. Announce it first so the
        # pause is understood. Emitted synchronously, before the blocking import.
        if self._detector is None:
            self.models_loading.emit(
                "Loading scanner models — this may take a moment the first time..."
            )
        try:
            self._load_resources()
        except ResourceLoadError as exc:
            # Could not start: report the reason and revert the UI toggle.
            logger.warning("Cannot start scanning: %s", exc)
            self.failed.emit(str(exc))
            self.running_changed.emit(False)
            return

        self.enable_profiler(self._settings.profiler_enabled)
        self._overlay = self._create_overlay()
        self._loop = _ScanLoop(
            settings=self._settings,
            detector=self._detector,
            reader=self._reader,
            tracker=self._tracker,
            analyzer=self._analyzer,
            display=self._display,
            fps=self._fps,
            confidence=self._confidence,
            preview_enabled=self._preview_enabled,
        )
        # Queued (worker -> UI thread): build + paint the overlay on the UI thread.
        self._loop.hud_updated.connect(self._on_hud_updated)
        # Re-emit worker frames through the engine's own signal for the preview.
        self._loop.frame_updated.connect(self.frame_updated)
        self._running = True
        self._loop.start()
        logger.info("Scanning started on capture monitor %d", self._settings.capture_monitor)
        self.running_changed.emit(True)

    def _create_overlay(self) -> Any:
        """Create and show a transparent HUD overlay on the overlay monitor."""
        # Lazy import: importing the ui package at module load would be circular
        # (ui -> tray -> actions -> scanner -> engine).
        from PySide6.QtGui import QGuiApplication

        from hostile_scanner.ui.overlay import Overlay

        screens = QGuiApplication.screens()
        index = self._settings.overlay_monitor - 1
        screen = screens[index] if 0 <= index < len(screens) else QGuiApplication.primaryScreen()

        overlay = Overlay()
        overlay.showOnScreen(screen)
        return overlay

    def _on_hud_updated(self, text: Any) -> None:
        """Build the HUD drawables and paint them on the overlay (UI thread)."""
        if self._overlay is None:
            return
        if text:
            drawables = build_hud_drawables(
                text, self._overlay.surface_width(), self._overlay.surface_height()
            )
        else:
            drawables = []
        self._overlay.set_drawables(drawables)

    def _teardown_overlay(self) -> None:
        if self._overlay is not None:
            self._overlay.hide()
            self._overlay.deleteLater()
            self._overlay = None

    def _ensure_components(self) -> None:
        """Create the torch-backed detector/reader, importing them lazily.

        This is the single deferral point that keeps the tray responsive: importing
        the detector/reader modules pulls in torch (~3s warm, ~16s cold), so it's
        postponed until the user actually starts scanning rather than at launch.
        """
        if self._detector is None or self._reader is None:
            from hostile_scanner.scanner.detector import Detector
            from hostile_scanner.scanner.reader import ScanReader

            device = self._settings.device
            self._detector = Detector(self._manager, device=device)
            self._reader = ScanReader(self._manager, device=device)

    def _load_resources(self) -> None:
        """Load everything scanning needs; raise ResourceLoadError if unavailable."""
        if self._simulate_load_failure:
            raise ResourceLoadError("Simulated resource load failure (test mode).")
        self._ensure_components()
        self._detector.load()
        self._reader.load()
        ping_config = PingAnalyzerConfig.load(self._manager.resolve_resource_path("ping_analyzer"))
        self._analyzer.load(ping_config)

    def stop(self) -> None:
        if not self._running:
            return
        if self._loop is not None:
            self._loop.requestInterruption()
            self._loop.wait(3000)
            self._loop = None
        self._teardown_overlay()
        self._running = False
        logger.info("Scanning stopped")
        self.running_changed.emit(False)
