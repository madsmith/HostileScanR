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
