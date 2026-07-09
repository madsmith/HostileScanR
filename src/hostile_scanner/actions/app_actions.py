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

        self.show = self._init_show_action()
        self.scanning = self._init_scanning_action()
        self.minimize_on_close = self._init_minimize_on_close_action()
        self.configure_displays = self._init_configure_displays_action()
        self.settings = self._init_settings_action()
        self.show_log = self._init_show_log_action()
        self.about = self._init_about_action()
        self.exit = self._init_exit_action()
        self.test_message = self._init_test_message_action()
        self.test_download = self._init_test_download_action()
        self.test_failure = self._init_test_failure_action()
        self.test_fail_load = self._init_test_fail_load_action()

        # Lazily-created log window and mock-download simulation state.
        self._log_window: QWidget | None = None
        self._dl_timer: QTimer | None = None
        self._dl_value = 0

    # ===== action initializers =====
    def _init_show_action(self) -> QAction:
        # Bring the window forward (tray-only; the menu bar is visible only when
        # the window already is).
        action = QAction("Show", self._window)
        action.triggered.connect(self._show_window)
        return action

    def _init_scanning_action(self) -> QAction:
        # Start/stop the scan engine — checkable, kept in sync with engine state.
        action = QAction("Enable Scanning", self._window)
        action.setCheckable(True)
        action.setChecked(self._engine.is_running())
        action.toggled.connect(self._engine.set_running)
        self._engine.running_changed.connect(action.setChecked)
        return action

    def _init_minimize_on_close_action(self) -> QAction:
        # Application behavior — checkable, backed by persistent settings.
        action = QAction("Minimize to Tray on Close", self._window)
        action.setCheckable(True)
        action.setChecked(self._settings.minimize_to_tray_on_close)
        action.toggled.connect(self._on_minimize_toggled)
        return action

    def _init_configure_displays_action(self) -> QAction:
        # Reconcile capture vs. overlay display enumerations.
        action = QAction("Configure Displays...", self._window)
        action.triggered.connect(self._configure_displays)
        return action

    def _init_settings_action(self) -> QAction:
        # Full configuration dialog — placeholder until the settings UI exists.
        action = QAction("Settings...", self._window)
        action.setEnabled(False)
        return action

    def _init_show_log_action(self) -> QAction:
        action = QAction("Show Log", self._window)
        action.triggered.connect(self._show_log)
        return action

    def _init_about_action(self) -> QAction:
        action = QAction("About HostileScanR...", self._window)
        action.triggered.connect(self._show_about)
        return action

    def _init_exit_action(self) -> QAction:
        action = QAction("Exit", self._window)
        action.triggered.connect(self._app.quit)
        return action

    def _init_test_message_action(self) -> QAction:
        action = QAction("Test Status Message", self._window)
        action.triggered.connect(self._test_message)
        return action

    def _init_test_download_action(self) -> QAction:
        action = QAction("Test Download", self._window)
        action.triggered.connect(self._test_download)
        return action

    def _init_test_failure_action(self) -> QAction:
        action = QAction("Test Failure", self._window)
        action.triggered.connect(self._test_failure)
        return action

    def _init_test_fail_load_action(self) -> QAction:
        # Force the scan engine's resource load to fail (test network/missing
        # resource failure modes without touching the network or disk).
        action = QAction("Force Resource Load Failure", self._window)
        action.setCheckable(True)
        action.toggled.connect(self._engine.set_simulate_load_failure)
        return action

    # ===== handlers =====
    def _show_window(self) -> None:
        self._window.showNormal()
        self._window.raise_()
        self._window.activateWindow()

    def _on_minimize_toggled(self, checked: bool) -> None:
        self._settings.minimize_to_tray_on_close = checked

    def _show_about(self) -> None:
        show_about(self._window)

    def _show_log(self) -> None:
        # Lazy import: the window lives in ui/, and importing it at module load
        # would create an actions -> ui -> actions cycle (the tray imports
        # AppActions).
        from hostile_scanner.ui.log_window import LogWindow
        from hostile_scanner.utils.logbus import get_log_bus

        if self._log_window is None:
            self._log_window = LogWindow(get_log_bus())
        self._log_window.show()
        self._log_window.raise_()
        self._log_window.activateWindow()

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
