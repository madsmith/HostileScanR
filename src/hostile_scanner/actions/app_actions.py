"""Shared application actions.

A single set of QAction objects used by both the window menu bar and the tray
context menu. Sharing one QAction per command keeps state consistent across every
menu that shows it — most importantly the checkable "Minimize to Tray on Close"
toggle, which would otherwise drift between the two menus.
"""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QWidget

from hostile_scanner.config import AppSettings
from hostile_scanner.actions.about import show_about
from hostile_scanner.scanner import ScannerEngine


class AppActions:
    """Owns the shared QActions and their handlers."""

    def __init__(
        self,
        app: QApplication,
        window: QWidget,
        settings: AppSettings,
        engine: ScannerEngine,
    ) -> None:
        self._app = app
        self._window = window
        self._settings = settings
        self._engine = engine

        # Bring the window forward (tray-only; the menu bar is visible only when
        # the window already is).
        self.show = QAction("Show", window)
        self.show.triggered.connect(self._show_window)

        # Start/stop the scan engine — checkable, kept in sync with engine state.
        self.scanning = QAction("Enable Scanning", window)
        self.scanning.setCheckable(True)
        self.scanning.setChecked(engine.is_running())
        self.scanning.toggled.connect(engine.set_running)
        engine.running_changed.connect(self.scanning.setChecked)

        # Application behavior — checkable, backed by persistent settings.
        self.minimize_on_close = QAction("Minimize to Tray on Close", window)
        self.minimize_on_close.setCheckable(True)
        self.minimize_on_close.setChecked(settings.minimize_to_tray_on_close)
        self.minimize_on_close.toggled.connect(self._on_minimize_toggled)

        # Reconcile capture vs. overlay display enumerations.
        self.configure_displays = QAction("Configure Displays...", window)
        self.configure_displays.triggered.connect(self._configure_displays)

        # Full configuration dialog — placeholder until the settings UI exists.
        self.settings = QAction("Settings...", window)
        self.settings.setEnabled(False)

        self.about = QAction("About HostileScanR...", window)
        self.about.triggered.connect(self._show_about)

        self.exit = QAction("Exit", window)
        self.exit.triggered.connect(app.quit)

        # Test/dev controls for the status toast.
        self.test_message = QAction("Test Status Message", window)
        self.test_message.triggered.connect(self._test_message)
        self.test_download = QAction("Test Download", window)
        self.test_download.triggered.connect(self._test_download)
        self.test_failure = QAction("Test Failure", window)
        self.test_failure.triggered.connect(self._test_failure)
        # Force the scan engine's resource load to fail (test network/missing
        # resource failure modes without touching the network or disk).
        self.test_fail_load = QAction("Force Resource Load Failure", window)
        self.test_fail_load.setCheckable(True)
        self.test_fail_load.toggled.connect(engine.set_simulate_load_failure)

        # Mock-download simulation state.
        self._dl_timer: QTimer | None = None
        self._dl_value = 0

    def _show_window(self) -> None:
        self._window.showNormal()
        self._window.raise_()
        self._window.activateWindow()

    def _on_minimize_toggled(self, checked: bool) -> None:
        self._settings.minimize_to_tray_on_close = checked

    def _show_about(self) -> None:
        show_about(self._window)

    # ===== test/dev status-toast handlers =====
    def _test_message(self) -> None:
        self._window.status_toast.show_message("This is a test status message.")

    def _test_failure(self) -> None:
        # Pinned until another message replaces it.
        self._window.status_toast.show_message(
            "Download failed: connection reset.", error=True
        )

    def _test_download(self) -> None:
        self._dl_value = 0
        if self._dl_timer is None:
            self._dl_timer = QTimer(self._window)
            self._dl_timer.setInterval(150)
            self._dl_timer.timeout.connect(self._dl_tick)
        self._window.status_toast.show_progress("Downloading scanner model...", 0, 100)
        self._dl_timer.start()

    def _dl_tick(self) -> None:
        toast = self._window.status_toast
        self._dl_value += 5
        if self._dl_value >= 100:
            if self._dl_timer is not None:
                self._dl_timer.stop()
            toast.show_progress("Downloading scanner model...", 100, 100)
            toast.show_message("Download complete.")
            return
        toast.show_progress("Downloading scanner model...", self._dl_value, 100)

    def _configure_displays(self) -> None:
        # Imported lazily: the dialog lives in ui/, and importing it at module
        # load would create an actions -> ui -> actions import cycle (the tray
        # imports AppActions). It is only needed when the action fires.
        from hostile_scanner.ui.configure_displays import ConfigureDisplaysDialog

        dialog = ConfigureDisplaysDialog(self._settings, self._window)
        dialog.exec()
