"""Tests for the Log window's level selector."""

from __future__ import annotations

import logging

from hostile_scanner.config import AppSettings
from hostile_scanner.ui.log_window import LogWindow
from hostile_scanner.utils.logbus import LogBus


def test_level_combo_seeds_from_settings(qapp):
    settings = AppSettings()
    settings.log_level = "WARNING"
    win = LogWindow(LogBus(), settings)
    assert win._level.currentText() == "WARNING"


def test_changing_level_persists_and_applies(qapp):
    settings = AppSettings()
    settings.log_level = "INFO"
    win = LogWindow(LogBus(), settings)
    try:
        win._level.setCurrentText("DEBUG")
        assert settings.log_level == "DEBUG"
        assert logging.getLogger("hostile_scanner").level == logging.DEBUG
    finally:
        logging.getLogger("hostile_scanner").setLevel(logging.WARNING)  # reset global
