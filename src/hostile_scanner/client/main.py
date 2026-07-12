#!/usr/bin/env python3
"""Main entry point for HostileScanR.

A minimal Qt application with a main window and a system tray icon. Closing the
window hides it to the tray; the app keeps running until Exit is chosen from the
tray menu.
"""

from __future__ import annotations

import argparse
import ctypes
import os
import sys

# Request per-monitor-v2 DPI awareness (-4 == PER_MONITOR_AWARE_V2) before Qt
# initializes. NOTE: when run via python.exe / the console-script launcher, the
# interpreter's manifest has already locked awareness to per-monitor v1, so this
# call fails with ERROR_ACCESS_DENIED and is a no-op. It only takes effect in
# environments that don't pre-set awareness. Genuine v2 requires a manifest baked
# into the packaged executable (a PyInstaller concern) - revisit at packaging.
if sys.platform == "win32":
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
    except (AttributeError, OSError):
        pass

# Qt tries to set its own DPI context (it prefers v2) and logs a benign
# "Access is denied" warning when it finds awareness already set. Suppress it.
os.environ.setdefault("QT_LOGGING_RULES", "qt.qpa.window=false")

from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

import logging

from hostile_scanner import __version__
from hostile_scanner.actions import AppActions
from hostile_scanner.client.window import MainWindow
from hostile_scanner.config import AppSettings
from hostile_scanner.scanner import ScannerEngine
from hostile_scanner.scanner.updater import ResourceUpdater
from hostile_scanner.ui import TrayIcon
from hostile_scanner.ui.app_icon import app_icon
from hostile_scanner.utils.logbus import level_from_name, setup_logging

logger = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="hostile-scanner",
        description="Star Citizen active scanner - GUI companion.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser.parse_args()


def main() -> int:
    """Application entry point."""
    parse_args()

    app = QApplication(sys.argv)
    # Use the Fusion style: it renders controls itself with no native hover
    # transition animations, which avoids the ~1px edge-clip flicker seen with the
    # Windows Vista style's animated hover on spinboxes/checkboxes.
    app.setStyle("Fusion")
    # Default icon for all windows (title bar / taskbar); the tray sets its own.
    app.setWindowIcon(app_icon())
    # Organization + application names locate the QSettings store (registry on
    # Windows); set before constructing AppSettings.
    app.setOrganizationName("Bitforged")
    app.setOrganizationDomain("bitforged.com")
    app.setApplicationName("HostileScanR")
    # Keep the app alive when the main window is hidden/closed to the tray.
    app.setQuitOnLastWindowClosed(False)

    settings = AppSettings()
    setup_logging(level_from_name(settings.log_level))
    logger.info("HostileScanR %s started", __version__)

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(
            None,
            "HostileScanR",
            "No system tray is available on this system.",
        )
        return 1

    engine = ScannerEngine(settings)

    window = MainWindow(settings, engine)
    actions = AppActions(app, window, settings, engine)
    window.install_menubar(actions)

    tray = TrayIcon(window, app, actions)
    # Single tray-cleanup point shared by the Exit action and close-to-quit.
    app.aboutToQuit.connect(tray.hide)
    app.aboutToQuit.connect(engine.stop)
    tray.show()

    window.show()

    # Report scan-engine start failures (e.g. resources not downloaded) as a
    # pinned error on the status toast.
    toast = window.status_toast
    engine.failed.connect(lambda reason: toast.show_message(reason, error=True))
    # Explain the first-scan pause while the (torch-backed) models load. Shown
    # synchronously before the UI thread freezes on the import.
    engine.models_loading.connect(toast.show_blocking_message)

    # Check for and download resource updates in the background, reporting to the
    # status toast. Aborts on the first download failure.
    updater = ResourceUpdater()
    updater.status.connect(toast.show_message)
    updater.progress.connect(
        lambda label, received, total: toast.show_progress(label, received, total or 1)
    )
    updater.failed.connect(lambda reason: toast.show_message(reason, error=True))
    updater.update_available.connect(
        lambda ver: toast.show_message(
            f"HostileScanR {ver} is available (you have {__version__})"
        )
    )

    def _stop_updater() -> None:
        updater.requestInterruption()
        updater.wait(3000)

    app.aboutToQuit.connect(_stop_updater)
    updater.start()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
