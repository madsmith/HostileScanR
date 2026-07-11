"""Tests for MainWindow / canvas double-click-to-toggle-scanning wiring."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QCloseEvent, QMouseEvent
from PySide6.QtWidgets import QApplication

from hostile_scanner.actions import AppActions
from hostile_scanner.client.window import MainWindow
from hostile_scanner.config import AppSettings
from hostile_scanner.scanner import ScannerEngine
from hostile_scanner.scanner.resources import ResourceManager
from hostile_scanner.ui.canvas_window import CanvasWindow
from hostile_scanner.utils.debug.profiler import Profiler


def _double_click(canvas: CanvasWindow, button: Qt.MouseButton = Qt.LeftButton) -> None:
    event = QMouseEvent(
        QEvent.Type.MouseButtonDblClick,
        QPointF(1.0, 1.0),  # local position
        QPointF(1.0, 1.0),  # global position
        button,
        button,
        Qt.KeyboardModifier.NoModifier,
    )
    canvas.mouseDoubleClickEvent(event)


def test_canvas_emits_double_clicked_on_left_button(qapp):
    canvas = CanvasWindow()
    fired: list[bool] = []
    canvas.doubleClicked.connect(lambda: fired.append(True))

    _double_click(canvas)
    assert fired == [True]


def test_canvas_ignores_right_double_click(qapp):
    canvas = CanvasWindow()
    fired: list[bool] = []
    canvas.doubleClicked.connect(lambda: fired.append(True))

    _double_click(canvas, Qt.RightButton)
    assert fired == []


def test_debug_menu_visibility_follows_setting(qapp, tmp_path):
    settings = AppSettings()
    settings.debug_menu_enabled = False
    engine = ScannerEngine(settings, manager=ResourceManager(root=tmp_path))
    window = MainWindow(settings, engine)
    actions = AppActions(QApplication.instance(), window, settings, engine)
    window.install_menubar(actions)

    # Hidden by default.
    assert not window._debug_menu.menuAction().isVisible()

    # Enabling and re-applying shows it.
    settings.debug_menu_enabled = True
    window.apply_debug_visibility()
    assert window._debug_menu.menuAction().isVisible()


def test_profiler_action_toggles_setting_and_engine(qapp, tmp_path):
    settings = AppSettings()
    settings.profiler_enabled = False
    engine = ScannerEngine(settings, manager=ResourceManager(root=tmp_path))
    window = MainWindow(settings, engine)
    actions = AppActions(QApplication.instance(), window, settings, engine)
    try:
        actions.profiler.setChecked(True)
        assert settings.profiler_enabled is True
        assert Profiler.is_enabled()
    finally:
        Profiler.enable(False)  # reset global state


def test_close_hides_to_tray_but_prepare_quit_accepts(qapp, tmp_path):
    settings = AppSettings()
    settings.minimize_to_tray_on_close = True
    engine = ScannerEngine(settings, manager=ResourceManager(root=tmp_path))
    window = MainWindow(settings, engine)

    # Normal close with minimize-to-tray on: ignored (hidden), not accepted.
    event = QCloseEvent()
    window.closeEvent(event)
    assert not event.isAccepted()

    # After prepare_quit(): the close is accepted so the quit isn't vetoed.
    window.prepare_quit()
    event2 = QCloseEvent()
    window.closeEvent(event2)
    assert event2.isAccepted()


def test_double_click_toggles_scanning_action(qapp, monkeypatch, tmp_path):
    settings = AppSettings()
    engine = ScannerEngine(settings, manager=ResourceManager(root=tmp_path))
    # Keep the toggle side-effect-free: we only care that the action flips.
    monkeypatch.setattr(engine, "start", lambda: None)
    monkeypatch.setattr(engine, "stop", lambda: None)

    window = MainWindow(settings, engine)
    actions = AppActions(QApplication.instance(), window, settings, engine)
    window.install_menubar(actions)

    assert not actions.scanning.isChecked()

    window._canvas.doubleClicked.emit()
    assert actions.scanning.isChecked()

    window._canvas.doubleClicked.emit()
    assert not actions.scanning.isChecked()
