"""Persistent application settings, backed by Qt's QSettings.

QSettings stores values in the platform-native location — on Windows that's the
registry under ``HKCU\\Software\\<organization>\\<application>``. The organization
and application names must be set on the QApplication (see ``client.main``) before
an ``AppSettings`` instance is constructed.

As more of the scanner is ported, its configurable options (capture monitor, fps,
overlay targets, ...) will be added here as typed properties.
"""

from __future__ import annotations

from PySide6.QtCore import QSettings


class AppSettings:
    """Typed accessor over QSettings for application preferences."""

    # Setting keys (grouped by "section/name").
    _MINIMIZE_ON_CLOSE = "window/minimize_to_tray_on_close"
    _CAPTURE_MONITOR = "display/capture_monitor"
    _OVERLAY_MONITOR = "display/overlay_monitor"
    _FPS = "scan/fps"
    _CONFIDENCE = "scan/confidence"
    _DEVICE = "scan/device"
    _PROFILER_ENABLED = "dev/profiler_enabled"
    _LOG_LEVEL = "dev/log_level"
    _DEBUG_MENU_ENABLED = "dev/debug_menu_enabled"
    _SAVE_DIGITS = "capture/save_digits"
    _SAVE_FRAMES = "capture/save_frames"
    _FRAME_SAVE_DIR = "capture/frame_save_dir"
    _DIGIT_SAVE_DIR = "capture/digit_save_dir"
    _CAPTURE_INTERVAL = "capture/interval"

    def __init__(self) -> None:
        self._settings = QSettings()

    @property
    def minimize_to_tray_on_close(self) -> bool:
        """When True, closing the main window hides it to the tray instead of
        quitting the application. Defaults to True."""
        return bool(self._settings.value(self._MINIMIZE_ON_CLOSE, True, type=bool))

    @minimize_to_tray_on_close.setter
    def minimize_to_tray_on_close(self, value: bool) -> None:
        self._settings.setValue(self._MINIMIZE_ON_CLOSE, bool(value))
        self._settings.sync()

    @property
    def capture_monitor(self) -> int:
        """1-based capture-subsystem (mss) monitor index to capture from."""
        return int(self._settings.value(self._CAPTURE_MONITOR, 1, type=int))

    @capture_monitor.setter
    def capture_monitor(self, value: int) -> None:
        self._settings.setValue(self._CAPTURE_MONITOR, int(value))
        self._settings.sync()

    @property
    def overlay_monitor(self) -> int:
        """1-based render-subsystem (Qt) screen index to render the overlay on."""
        return int(self._settings.value(self._OVERLAY_MONITOR, 1, type=int))

    @overlay_monitor.setter
    def overlay_monitor(self, value: int) -> None:
        self._settings.setValue(self._OVERLAY_MONITOR, int(value))
        self._settings.sync()

    # ===== scanning =====
    @property
    def fps(self) -> float:
        """Target capture/processing rate in frames per second. Defaults to 4.0."""
        return float(self._settings.value(self._FPS, 4.0, type=float))

    @fps.setter
    def fps(self, value: float) -> None:
        self._settings.setValue(self._FPS, float(value))
        self._settings.sync()

    @property
    def confidence(self) -> float:
        """Minimum detector confidence threshold [0, 1]. Defaults to 0.5."""
        return float(self._settings.value(self._CONFIDENCE, 0.5, type=float))

    @confidence.setter
    def confidence(self, value: float) -> None:
        self._settings.setValue(self._CONFIDENCE, float(value))
        self._settings.sync()

    @property
    def device(self) -> str:
        """Torch device override: "auto", "cuda", "mps", or "cpu". Defaults to "auto"."""
        return str(self._settings.value(self._DEVICE, "auto", type=str))

    @device.setter
    def device(self, value: str) -> None:
        self._settings.setValue(self._DEVICE, str(value))
        self._settings.sync()

    # ===== dev =====
    @property
    def profiler_enabled(self) -> bool:
        """When True, per-stage profiling is enabled while scanning. Defaults False."""
        return bool(self._settings.value(self._PROFILER_ENABLED, False, type=bool))

    @profiler_enabled.setter
    def profiler_enabled(self, value: bool) -> None:
        self._settings.setValue(self._PROFILER_ENABLED, bool(value))
        self._settings.sync()

    @property
    def log_level(self) -> str:
        """Logging level name for the app logger. Defaults to "INFO"."""
        return str(self._settings.value(self._LOG_LEVEL, "INFO", type=str))

    @log_level.setter
    def log_level(self, value: str) -> None:
        self._settings.setValue(self._LOG_LEVEL, str(value))
        self._settings.sync()

    @property
    def debug_menu_enabled(self) -> bool:
        """When True, the Help > Debug menu is shown. Defaults False."""
        return bool(self._settings.value(self._DEBUG_MENU_ENABLED, False, type=bool))

    @debug_menu_enabled.setter
    def debug_menu_enabled(self, value: bool) -> None:
        self._settings.setValue(self._DEBUG_MENU_ENABLED, bool(value))
        self._settings.sync()

    # ===== training capture =====
    @property
    def save_digits(self) -> bool:
        """Save digit-reader crops to disk (reader dataset). Defaults False."""
        return bool(self._settings.value(self._SAVE_DIGITS, False, type=bool))

    @save_digits.setter
    def save_digits(self, value: bool) -> None:
        self._settings.setValue(self._SAVE_DIGITS, bool(value))
        self._settings.sync()

    @property
    def save_frames(self) -> bool:
        """Save full frames on new detections (detector dataset). Defaults False."""
        return bool(self._settings.value(self._SAVE_FRAMES, False, type=bool))

    @save_frames.setter
    def save_frames(self, value: bool) -> None:
        self._settings.setValue(self._SAVE_FRAMES, bool(value))
        self._settings.sync()

    @property
    def frame_save_dir(self) -> str:
        """Directory for saved full frames. Empty until the user picks one."""
        return str(self._settings.value(self._FRAME_SAVE_DIR, "", type=str))

    @frame_save_dir.setter
    def frame_save_dir(self, value: str) -> None:
        self._settings.setValue(self._FRAME_SAVE_DIR, str(value))
        self._settings.sync()

    @property
    def digit_save_dir(self) -> str:
        """Directory for saved digit crops. Empty until the user picks one."""
        return str(self._settings.value(self._DIGIT_SAVE_DIR, "", type=str))

    @digit_save_dir.setter
    def digit_save_dir(self, value: str) -> None:
        self._settings.setValue(self._DIGIT_SAVE_DIR, str(value))
        self._settings.sync()

    @property
    def capture_interval(self) -> float:
        """Minimum seconds between saved captures of the same object. Defaults 3.0."""
        return float(self._settings.value(self._CAPTURE_INTERVAL, 3.0, type=float))

    @capture_interval.setter
    def capture_interval(self, value: float) -> None:
        self._settings.setValue(self._CAPTURE_INTERVAL, float(value))
        self._settings.sync()
