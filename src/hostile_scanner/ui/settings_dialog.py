"""Settings dialog.

Tabbed preferences for the scanner. Changes are written to AppSettings on Save.
General settings (fps, confidence) and dev toggles apply live; the training-capture
settings are read live by the scan worker, so toggling saving or changing a save
directory takes effect on the next save without restarting the scan.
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
    QFrame,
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
# Fixed width for the small numeric inputs; combos are a bit wider to fit text.
_NUMERIC_WIDTH = 60
_COMBO_WIDTH = 120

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

        self._fps = self._spinbox(0.1, 30.0, 0.01, 2, self._settings.fps)
        form.addRow("Capture FPS", self._right(self._fps))

        self._confidence = self._spinbox(0.0, 1.0, 0.01, 2, self._settings.confidence)
        form.addRow("Detection confidence", self._right(self._confidence))

        return tab

    def _build_capture_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)

        # --- Frames (detector dataset) ---
        self._save_frames_cb = QCheckBox("Save frames on new detection (detector dataset)")
        self._save_frames_cb.setChecked(self._settings.save_frames)
        form.addRow("Frames", self._right(self._save_frames_cb))

        self._frame_dir_edit, frame_dir_widget = self._dir_picker(self._settings.frame_save_dir)
        form.addRow("Frame save dir", frame_dir_widget)

        rule = QFrame()
        rule.setFrameShape(QFrame.Shape.HLine)
        rule.setFrameShadow(QFrame.Shadow.Sunken)
        form.addRow(rule)

        # --- Digits (reader dataset) ---
        self._save_digits_cb = QCheckBox("Save digit crops (reader dataset)")
        self._save_digits_cb.setChecked(self._settings.save_digits)
        form.addRow("Digits", self._right(self._save_digits_cb))

        self._digit_dir_edit, digit_dir_widget = self._dir_picker(self._settings.digit_save_dir)
        form.addRow("Digit save dir", digit_dir_widget)

        self._capture_interval = self._spinbox(0.0, 60.0, 0.5, 1, self._settings.capture_interval)
        form.addRow("Capture interval (s)", self._right(self._capture_interval))

        return tab

    def _build_advanced_tab(self) -> QWidget:
        tab = QWidget()
        form = QFormLayout(tab)

        self._log_level = QComboBox()
        self._log_level.addItems(LOG_LEVELS)
        self._log_level.setCurrentText(self._settings.log_level)
        self._log_level.setMaximumWidth(_COMBO_WIDTH)
        form.addRow("Log level", self._right(self._log_level))

        self._profiler = QCheckBox("Enable per-stage profiling")
        self._profiler.setChecked(self._settings.profiler_enabled)
        form.addRow("Profiler", self._right(self._profiler))

        self._device = QComboBox()
        self._device.addItems(_DEVICES)
        self._device.setCurrentText(self._settings.device)
        self._device.setMaximumWidth(_COMBO_WIDTH)
        # Device applies on the next scan start (models are loaded once).
        form.addRow("Device (restart scan)", self._right(self._device))

        return tab

    # ===== helpers =====
    @staticmethod
    def _right(widget: QWidget) -> QWidget:
        """Wrap a widget so it hugs the right edge of the form's field column."""
        container = QWidget()
        row = QHBoxLayout(container)
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch(1)
        row.addWidget(widget)
        return container

    @staticmethod
    def _spinbox(low: float, high: float, step: float, decimals: int, value: float) -> QDoubleSpinBox:
        box = QDoubleSpinBox()
        box.setRange(low, high)
        box.setSingleStep(step)
        box.setDecimals(decimals)
        box.setValue(value)
        box.setFixedWidth(_NUMERIC_WIDTH)  # fixed (not max) for consistent sizing
        return box

    def _dir_picker(self, initial: str) -> tuple[QLineEdit, QWidget]:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        edit = QLineEdit(initial)
        edit.setReadOnly(True)
        browse = QPushButton("Browse...")
        browse.clicked.connect(lambda: self._browse_into(edit))
        row.addWidget(edit, 1)
        row.addWidget(browse)
        widget = QWidget()
        widget.setLayout(row)
        return edit, widget

    def _browse_into(self, edit: QLineEdit) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, "Select capture directory", edit.text()
        )
        if chosen:
            edit.setText(chosen)

    # ===== lifecycle =====
    def accept(self) -> None:
        # Each save mode requires its own directory before it can be enabled.
        frame_dir = self._frame_dir_edit.text().strip()
        digit_dir = self._digit_dir_edit.text().strip()
        if self._save_frames_cb.isChecked() and not frame_dir:
            QMessageBox.warning(
                self, "Settings", "Choose a frame save directory to enable frame saving."
            )
            return
        if self._save_digits_cb.isChecked() and not digit_dir:
            QMessageBox.warning(
                self, "Settings", "Choose a digit save directory to enable digit saving."
            )
            return

        # General (applies live).
        self._settings.fps = self._fps.value()
        self._settings.confidence = self._confidence.value()
        self._engine.set_fps(self._settings.fps)
        self._engine.set_confidence(self._settings.confidence)

        # Capture (read live by the scan worker).
        self._settings.save_frames = self._save_frames_cb.isChecked()
        self._settings.frame_save_dir = frame_dir
        self._settings.save_digits = self._save_digits_cb.isChecked()
        self._settings.digit_save_dir = digit_dir
        self._settings.capture_interval = self._capture_interval.value()

        # Advanced.
        self._settings.log_level = self._log_level.currentText()
        self._settings.profiler_enabled = self._profiler.isChecked()
        self._settings.device = self._device.currentText()
        self._engine.enable_profiler(self._settings.profiler_enabled)
        set_log_level(self._settings.log_level)

        super().accept()
