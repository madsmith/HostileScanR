"""Settings dialog.

Tabbed preferences for the scanner. Changes are written to AppSettings on Save and
applied live to the running engine where possible (fps, confidence).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

if TYPE_CHECKING:
    from hostile_scanner.config import AppSettings
    from hostile_scanner.scanner import ScannerEngine


class SettingsDialog(QDialog):
    """Tabbed settings dialog; persists to AppSettings and applies live."""

    def __init__(
        self,
        settings: "AppSettings",
        engine: "ScannerEngine",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self._settings = settings
        self._engine = engine

        tabs = QTabWidget()
        tabs.addTab(self._build_general_tab(), "General")

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        layout.addWidget(buttons)

    # ===== tabs =====
    def _build_general_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)

        self._fps = QDoubleSpinBox()
        self._fps.setRange(0.1, 30.0)
        self._fps.setSingleStep(0.5)
        self._fps.setDecimals(1)
        self._fps.setValue(self._settings.fps)
        form.addRow("Capture FPS", self._fps)

        self._confidence = QDoubleSpinBox()
        self._confidence.setRange(0.0, 1.0)
        self._confidence.setSingleStep(0.05)
        self._confidence.setDecimals(2)
        self._confidence.setValue(self._settings.confidence)
        form.addRow("Detection confidence", self._confidence)

        return tab

    # ===== lifecycle =====
    def accept(self) -> None:
        self._settings.fps = self._fps.value()
        self._settings.confidence = self._confidence.value()
        # Apply live to the running engine (no-op when stopped).
        self._engine.set_fps(self._settings.fps)
        self._engine.set_confidence(self._settings.confidence)
        super().accept()
