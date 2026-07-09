"""Log viewer window.

A modeless window showing captured log output: seeds from the LogBus history on
creation and appends live lines as they arrive.
"""

from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hostile_scanner.utils.logbus import LogBus


class LogWindow(QWidget):
    """Shows the application log (history + live updates)."""

    def __init__(self, bus: LogBus, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._bus = bus
        self.setWindowTitle("HostileScanR - Log")
        self.resize(820, 440)

        self._view = QPlainTextEdit()
        self._view.setReadOnly(True)
        self._view.setMaximumBlockCount(bus.capacity or 0)  # 0 == unlimited
        font = QFont("Consolas")
        font.setStyleHint(QFont.StyleHint.Monospace)
        self._view.setFont(font)

        clear_button = QPushButton("Clear")
        clear_button.clicked.connect(self._clear)

        layout = QVBoxLayout(self)
        layout.addWidget(self._view)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(clear_button)
        layout.addLayout(buttons)

        # Seed with history, then follow live.
        self._view.setPlainText("\n".join(bus.history()))
        self._view.verticalScrollBar().setValue(self._view.verticalScrollBar().maximum())
        bus.record_emitted.connect(self._append)

    def _append(self, line: str) -> None:
        self._view.appendPlainText(line)

    def _clear(self) -> None:
        self._view.clear()
        self._bus.clear()
