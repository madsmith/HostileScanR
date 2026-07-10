"""Tests for the Settings dialog (persist + apply live)."""

from __future__ import annotations

import logging

import pytest

from PySide6.QtWidgets import QDialog

from hostile_scanner.config import AppSettings
from hostile_scanner.scanner import ScannerEngine
from hostile_scanner.scanner.resources import ResourceManager
from hostile_scanner.ui import settings_dialog as settings_dialog_mod
from hostile_scanner.ui.settings_dialog import SettingsDialog
from hostile_scanner.utils.debug.profiler import Profiler


class _NoWarn:
    """Stand-in for QMessageBox that swallows the (modal) warning in tests."""

    @staticmethod
    def warning(*args, **kwargs):
        return None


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


def test_capture_tab_persists(qapp, tmp_path):
    settings = AppSettings()
    settings.save_digits = False
    settings.save_frames = False
    settings.save_dir = ""
    settings.capture_interval = 3.0
    engine = ScannerEngine(settings, manager=ResourceManager(root=tmp_path))

    dialog = SettingsDialog(settings, engine)
    dialog._save_digits_cb.setChecked(True)
    dialog._save_dir_edit.setText(str(tmp_path))
    dialog._capture_interval.setValue(5.0)
    dialog.accept()

    assert settings.save_digits is True
    assert settings.save_dir == str(tmp_path)
    assert settings.capture_interval == pytest.approx(5.0)


def test_capture_tab_requires_directory(qapp, tmp_path, monkeypatch):
    settings = AppSettings()
    settings.save_digits = False
    settings.save_dir = ""
    engine = ScannerEngine(settings, manager=ResourceManager(root=tmp_path))

    dialog = SettingsDialog(settings, engine)
    dialog._save_digits_cb.setChecked(True)
    dialog._save_dir_edit.setText("")  # no directory
    monkeypatch.setattr(settings_dialog_mod, "QMessageBox", _NoWarn)

    dialog.accept()  # should be blocked

    assert dialog.result() != QDialog.DialogCode.Accepted
    assert settings.save_digits is False  # not persisted
