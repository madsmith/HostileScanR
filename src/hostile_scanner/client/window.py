"""Main application window.

A QMainWindow with a menu bar above an animated-logo canvas (the canvas widget is
ported from the parent project's `test_animated` sample). Its close behavior
depends on the "minimize to tray on close" preference: when enabled, closing hides
the window to the system tray; when disabled, closing quits the application.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QEvent
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QApplication, QMainWindow

from hostile_scanner.config import AppSettings
from hostile_scanner.scanner import ScannerEngine
from hostile_scanner.ui import CanvasWindow, StatusToast
from hostile_scanner.ui.components import AnimatedLogo

if TYPE_CHECKING:
    from hostile_scanner.actions import AppActions

# Animation refresh rate for the logo canvas (frames per second).
_ANIMATION_FPS = 100
_ANIMATION_INTERVAL_MS = 1000 / _ANIMATION_FPS


class MainWindow(QMainWindow):
    """Main window: a menu bar over an animated bullseye/radar logo canvas."""

    def __init__(self, settings: AppSettings, engine: ScannerEngine) -> None:
        super().__init__()
        self._settings = settings
        self._engine = engine
        self.setWindowTitle("HostileScanR")
        self.resize(900, 600)

        self._logo = AnimatedLogo()
        # The canvas animates only while scanning is running AND the window is
        # focused; it does not self-manage focus (see _update_animation).
        self._canvas = CanvasWindow(
            drawable=self._logo,
            drawable_scale=0.90,
            pause_animation_when_unfocused=False,
        )
        self.setCentralWidget(self._canvas)

        # Bottom status/progress toast, overlaid on the canvas.
        self.status_toast = StatusToast(self._canvas)

        # Set when the app is intentionally quitting, so closeEvent accepts the
        # close instead of minimizing to tray (which would veto the quit).
        self._quitting = False

        # Start/stop the logo animation as scanning state changes.
        engine.running_changed.connect(self._update_animation)

    def prepare_quit(self) -> None:
        """Signal that the app is quitting; the next close will not hide to tray."""
        self._quitting = True

    def install_menubar(self, actions: "AppActions") -> None:
        """Build the window menu bar from the shared application actions."""
        bar = self.menuBar()

        file_menu = bar.addMenu("File")
        file_menu.addAction(actions.configure_displays)

        prefs_menu = file_menu.addMenu("Preferences")
        prefs_menu.addAction(actions.minimize_on_close)

        file_menu.addAction(actions.settings)
        file_menu.addSeparator()
        file_menu.addAction(actions.exit)

        scanner_menu = bar.addMenu("Scanner")
        scanner_menu.addAction(actions.scanning)

        # Double-clicking the animation canvas toggles scanning, going through the
        # same checkable action as the menu (so state stays in sync).
        self._canvas.doubleClicked.connect(actions.scanning.toggle)

        help_menu = bar.addMenu("Help")
        help_menu.addAction(actions.show_log)

        debug_menu = help_menu.addMenu("Debug")
        self._debug_menu = debug_menu
        debug_menu.addAction(actions.show_preview)
        debug_menu.addAction(actions.profiler)
        debug_menu.addSeparator()

        sim_menu = debug_menu.addMenu("Simulation")
        sim_menu.addAction(actions.test_message)
        sim_menu.addAction(actions.test_download)
        sim_menu.addAction(actions.test_failure)
        sim_menu.addSeparator()
        sim_menu.addAction(actions.test_fail_load)
        sim_menu.addSeparator()

        display_test_menu = sim_menu.addMenu("Display Test")
        display_test_menu.addAction(actions.test_display_single)
        display_test_menu.addAction(actions.test_display_composite)

        help_menu.addSeparator()
        help_menu.addAction(actions.about)

        # Retain references so PySide6 doesn't garbage-collect the submenu
        # wrappers while Qt still shows them.
        self._menus = [
            file_menu,
            prefs_menu,
            scanner_menu,
            help_menu,
            debug_menu,
            sim_menu,
            display_test_menu,
        ]

        self.apply_debug_visibility()

    def apply_debug_visibility(self) -> None:
        """Show/hide the whole Debug menu per the debug-menu-enabled setting."""
        self._debug_menu.menuAction().setVisible(self._settings.debug_menu_enabled)

    def changeEvent(self, event: QEvent) -> None:
        # Window activation is one of the two animation conditions.
        if event.type() == QEvent.ActivationChange:
            self._update_animation()
        super().changeEvent(event)

    def _update_animation(self) -> None:
        # Animate only while scanning is running and the window is focused.
        should_run = self._engine.is_running() and self.isActiveWindow()
        if should_run and not self._canvas.is_animating():
            self._canvas.start_timer(_ANIMATION_INTERVAL_MS)
        elif not should_run and self._canvas.is_animating():
            self._canvas.stop_timer()

    def closeEvent(self, event: QCloseEvent) -> None:
        """Hide to tray, or quit, depending on the minimize-on-close preference."""
        # An explicit quit (tray Exit) must always accept the close; otherwise the
        # minimize-to-tray ignore() can veto the quit and leave the app running.
        if self._quitting:
            event.accept()
            return
        if self._settings.minimize_to_tray_on_close:
            event.ignore()
            self.hide()
        else:
            event.accept()
            QApplication.instance().quit()
