"""System tray integration.

Wraps a QSystemTrayIcon with the application's tray context menu (built from the
shared AppActions, so it stays in sync with the window menu bar), and toggles the
main window's visibility when the tray icon is activated (clicked).
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QStyle,
    QSystemTrayIcon,
    QWidget,
)

from hostile_scanner.actions import AppActions


class TrayIcon(QSystemTrayIcon):
    """Tray icon controlling the main window's visibility and app lifecycle."""

    def __init__(self, window: QWidget, app: QApplication, actions: AppActions) -> None:
        icon = app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        super().__init__(icon, parent=app)

        self._window = window
        self._app = app
        self._actions = actions

        self.setToolTip("HostileScanR")
        window.setWindowIcon(icon)

        self._build_menu()
        self.activated.connect(self._on_activated)

    def _build_menu(self) -> None:
        # Retain Python references to the menu and submenu; without them PySide6
        # can garbage-collect the wrappers even though Qt still shows them.
        menu = QMenu()
        self._menu = menu

        menu.addAction(self._actions.show)
        menu.addSeparator()

        menu.addAction(self._actions.scanning)
        menu.addSeparator()

        prefs = menu.addMenu("Preferences")
        self._prefs_menu = prefs
        prefs.addAction(self._actions.minimize_on_close)

        menu.addAction(self._actions.configure_displays)
        menu.addAction(self._actions.settings)
        menu.addSeparator()

        menu.addAction(self._actions.about)
        menu.addAction(self._actions.exit)

        self.setContextMenu(menu)

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        # Left click (Trigger) or double click toggles the window.
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self._window.isVisible():
                self._window.hide()
            else:
                self._actions.show.trigger()
