"""Settings dialog.

Tabbed preferences for the scanner. Changes are written to AppSettings on Save and
applied live to the running engine where possible (fps, confidence).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from hostile_scanner.utils.logbus import LOG_LEVELS, set_log_level

_DEVICES = ("auto", "cuda", "mps", "cpu")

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
        tabs.addTab(self._build_capture_tab(), "Capture")
        tabs.addTab(self._build_advanced_tab(), "Advanced")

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

    def _build_capture_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)

        self._save_digits_cb = QCheckBox("Save digit crops (reader dataset)")
        self._save_digits_cb.setChecked(self._settings.save_digits)
        form.addRow("Digits", self._save_digits_cb)

        self._save_frames_cb = QCheckBox("Save frames on new detection (detector dataset)")
        self._save_frames_cb.setChecked(self._settings.save_frames)
        form.addRow("Frames", self._save_frames_cb)

        dir_row = QHBoxLayout()
        self._save_dir_edit = QLineEdit(self._settings.save_dir)
        self._save_dir_edit.setReadOnly(True)
        browse = QPushButton("Browse...")
        browse.clicked.connect(self._browse_save_dir)
        dir_row.addWidget(self._save_dir_edit, 1)
        dir_row.addWidget(browse)
        dir_widget = QWidget()
        dir_widget.setLayout(dir_row)
        form.addRow("Save directory", dir_widget)

        self._capture_interval = QDoubleSpinBox()
        self._capture_interval.setRange(0.0, 60.0)
        self._capture_interval.setSingleStep(0.5)
        self._capture_interval.setDecimals(1)
        self._capture_interval.setValue(self._settings.capture_interval)
        form.addRow("Capture interval (s)", self._capture_interval)

        return tab

    def _browse_save_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, "Select capture directory", self._save_dir_edit.text()
        )
        if chosen:
            self._save_dir_edit.setText(chosen)

    def _build_advanced_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)

        self._profiler = QCheckBox("Enable per-stage profiling")
        self._profiler.setChecked(self._settings.profiler_enabled)
        form.addRow("Profiler", self._profiler)

        self._log_level = QComboBox()
        self._log_level.addItems(LOG_LEVELS)
        self._log_level.setCurrentText(self._settings.log_level)
        form.addRow("Log level", self._log_level)

        self._device = QComboBox()
        self._device.addItems(_DEVICES)
        self._device.setCurrentText(self._settings.device)
        # Device applies on the next scan start (models are loaded once).
        form.addRow("Device (restart scan)", self._device)

        return tab

    # ===== lifecycle =====
    def accept(self) -> None:
        # Saving requires an explicit directory; block the save otherwise.
        save_dir = self._save_dir_edit.text().strip()
        if (self._save_digits_cb.isChecked() or self._save_frames_cb.isChecked()) and not save_dir:
            QMessageBox.warning(
                self, "Settings", "Choose a capture directory to enable saving."
            )
            return

        # General (applies live).
        self._settings.fps = self._fps.value()
        self._settings.confidence = self._confidence.value()
        self._engine.set_fps(self._settings.fps)
        self._engine.set_confidence(self._settings.confidence)

        # Capture (applies on next scan start).
        self._settings.save_digits = self._save_digits_cb.isChecked()
        self._settings.save_frames = self._save_frames_cb.isChecked()
        self._settings.save_dir = save_dir
        self._settings.capture_interval = self._capture_interval.value()

        # Advanced.
        self._settings.profiler_enabled = self._profiler.isChecked()
        self._settings.log_level = self._log_level.currentText()
        self._settings.device = self._device.currentText()
        self._engine.enable_profiler(self._settings.profiler_enabled)
        set_log_level(self._settings.log_level)

        super().accept()
