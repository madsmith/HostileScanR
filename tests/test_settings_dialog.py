"""Tests for the Settings dialog (persist + apply live)."""

from __future__ import annotations

import logging

import pytest

from hostile_scanner.config import AppSettings
from hostile_scanner.scanner import ScannerEngine
from hostile_scanner.scanner.resources import ResourceManager
from hostile_scanner.ui.settings_dialog import SettingsDialog
from hostile_scanner.utils.debug.profiler import Profiler


def test_general_tab_persists_and_applies(qapp, tmp_path):
    settings = AppSettings()
    settings.fps = 4.0
    settings.confidence = 0.5
    engine = ScannerEngine(settings, manager=ResourceManager(root=tmp_path))

    dialog = SettingsDialog(settings, engine)
    dialog._fps.setValue(8.0)
    dialog._confidence.setValue(0.7)
    dialog.accept()

    # Persisted (QSettings round-trips floats at single precision)...
    assert settings.fps == pytest.approx(8.0)
    assert settings.confidence == pytest.approx(0.7)
    # ...and applied to the engine live.
    assert engine._fps == pytest.approx(8.0)
    assert engine._confidence == pytest.approx(0.7)


def test_general_tab_seeds_from_settings(qapp, tmp_path):
    settings = AppSettings()
    settings.fps = 6.5
    settings.confidence = 0.35
    engine = ScannerEngine(settings, manager=ResourceManager(root=tmp_path))

    dialog = SettingsDialog(settings, engine)

    assert dialog._fps.value() == pytest.approx(6.5)
    assert dialog._confidence.value() == pytest.approx(0.35)


def test_advanced_tab_persists_and_applies(qapp, tmp_path):
    settings = AppSettings()
    settings.profiler_enabled = False
    settings.log_level = "INFO"
    settings.device = "auto"
    engine = ScannerEngine(settings, manager=ResourceManager(root=tmp_path))

    dialog = SettingsDialog(settings, engine)
    dialog._profiler.setChecked(True)
    dialog._log_level.setCurrentText("DEBUG")
    dialog._device.setCurrentText("cpu")
    try:
        dialog.accept()

        assert settings.profiler_enabled is True
        assert settings.log_level == "DEBUG"
        assert settings.device == "cpu"
        assert Profiler.is_enabled()
        assert logging.getLogger("hostile_scanner").level == logging.DEBUG
    finally:
        # Reset global profiler/log state so other tests aren't affected.
        Profiler.enable(False)
        logging.getLogger("hostile_scanner").setLevel(logging.WARNING)
