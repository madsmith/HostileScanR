"""Log viewer window.

A modeless window showing captured log output: seeds from the LogBus history on
creation and appends live lines as they arrive.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hostile_scanner.utils.logbus import LOG_LEVELS, LogBus, set_log_level

if TYPE_CHECKING:
    from hostile_scanner.config import AppSettings


class LogWindow(QWidget):
    """Shows the application log (history + live updates), with a level selector."""

    def __init__(
        self, bus: LogBus, settings: "AppSettings", parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._bus = bus
        self._settings = settings
        self.setWindowTitle("HostileScanR - Log")
        self.resize(820, 440)

        self._view = QPlainTextEdit()
        self._view.setReadOnly(True)
        self._view.setMaximumBlockCount(bus.capacity or 0)  # 0 == unlimited
        font = QFont("Consolas")
        font.setStyleHint(QFont.StyleHint.Monospace)
        self._view.setFont(font)

        self._level = QComboBox()
        self._level.addItems(LOG_LEVELS)
        self._level.setCurrentText(settings.log_level)
        self._level.currentTextChanged.connect(self._on_level_changed)

        clear_button = QPushButton("Clear")
        clear_button.clicked.connect(self._clear)

        layout = QVBoxLayout(self)
        layout.addWidget(self._view)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Level:"))
        controls.addWidget(self._level)
        controls.addStretch()
        controls.addWidget(clear_button)
        layout.addLayout(controls)

        # Seed with history, then follow live.
        self._view.setPlainText("\n".join(bus.history()))
        self._view.verticalScrollBar().setValue(self._view.verticalScrollBar().maximum())
        bus.record_emitted.connect(self._append)

    def _append(self, line: str) -> None:
        self._view.appendPlainText(line)

    def _on_level_changed(self, name: str) -> None:
        self._settings.log_level = name
        set_log_level(name)

    def _clear(self) -> None:
        self._view.clear()
        self._bus.clear()
