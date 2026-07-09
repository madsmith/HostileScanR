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
from hostile_scanner.ui import CanvasWindow, StatusToast
from hostile_scanner.ui.components import AnimatedLogo

if TYPE_CHECKING:
    from hostile_scanner.actions import AppActions

# Animation refresh rate for the logo canvas (frames per second).
_ANIMATION_FPS = 100
_ANIMATION_INTERVAL_MS = 1000 / _ANIMATION_FPS


class MainWindow(QMainWindow):
    """Main window: a menu bar over an animated bullseye/radar logo canvas."""

    def __init__(self, settings: AppSettings) -> None:
        super().__init__()
        self._settings = settings
        self.setWindowTitle("HostileScanR")
        self.resize(900, 600)

        self._logo = AnimatedLogo()
        # The canvas is embedded, so it no longer receives window activation
        # events; animation pause/resume is driven from changeEvent below.
        self._canvas = CanvasWindow(
            drawable=self._logo,
            drawable_scale=0.90,
            pause_animation_when_unfocused=False,
        )
        self.setCentralWidget(self._canvas)
        self._canvas.start_timer(_ANIMATION_INTERVAL_MS)

        # Bottom status/progress toast, overlaid on the canvas.
        self.status_toast = StatusToast(self._canvas)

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

        test_menu = bar.addMenu("Test")
        test_menu.addAction(actions.test_message)
        test_menu.addAction(actions.test_download)
        test_menu.addAction(actions.test_failure)

        help_menu = bar.addMenu("Help")
        help_menu.addAction(actions.about)

        # Retain references so PySide6 doesn't garbage-collect the submenu
        # wrappers while Qt still shows them.
        self._menus = [file_menu, prefs_menu, scanner_menu, test_menu, help_menu]

    def changeEvent(self, event: QEvent) -> None:
        # Pause the logo animation while the window is inactive to save CPU.
        if event.type() == QEvent.ActivationChange:
            if self.isActiveWindow():
                self._canvas.start_timer(_ANIMATION_INTERVAL_MS)
            else:
                self._canvas.stop_timer()
        super().changeEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Hide to tray, or quit, depending on the minimize-on-close preference."""
        if self._settings.minimize_to_tray_on_close:
            event.ignore()
            self.hide()
        else:
            event.accept()
            QApplication.instance().quit()
