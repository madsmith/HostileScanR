"""Configure Displays dialog.

Reconciles the two display enumerations, which are not guaranteed to match:

  * Capture (top): paginate captured thumbnails of each capture-subsystem
    display and pick which one to capture from.
  * Overlay (bottom): paginate the render-subsystem (Qt) screens. The currently
    selected screen shows a live "Overlay Screen" overlay so the user can see
    which physical monitor it lands on, then pick which one to render on.

Selections persist to AppSettings as 1-based indices (capture uses the mss
monitor index; overlay uses the Qt screen index), matching the parent project's
CLI conventions.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QScreen, QShowEvent
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from hostile_scanner.capture import CaptureDisplay, grab_thumbnail, list_capture_displays
from hostile_scanner.config import AppSettings
from hostile_scanner.ui.components import Box, Drawable, TextBox
from hostile_scanner.ui.overlay import Overlay

_THUMB_MAX = 360
_OVERLAY_COLOR = (34, 197, 94, 255)  # same green as the logo radar


class ConfigureDisplaysDialog(QDialog):
    """Dialog to select the capture display and the overlay display."""

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Configure Displays")
        self._settings = settings

        self._captures: list[CaptureDisplay] = list_capture_displays()
        self._screens: list[QScreen] = QGuiApplication.screens()

        # Live overlay used to highlight the candidate overlay screen.
        self._overlay: Overlay | None = None
        self._overlay_shown_once = False

        # Current page positions (0-based positions within the lists).
        self._capture_pos = self._initial_pos(len(self._captures), settings.capture_monitor)
        self._overlay_pos = self._initial_pos(len(self._screens), settings.overlay_monitor)

        self._build_ui()
        self._update_capture_view()
        self._update_overlay_caption()

    @staticmethod
    def _initial_pos(count: int, one_based_index: int) -> int:
        if count <= 0:
            return 0
        return max(0, min(count - 1, one_based_index - 1))

    # ===== UI construction =====
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # --- Capture display (top) ---
        cap_group = QGroupBox("Capture Display")
        cap_row = QHBoxLayout(cap_group)

        self._cap_prev = QPushButton("←")  # left arrow
        self._cap_next = QPushButton("→")  # right arrow
        self._cap_prev.clicked.connect(lambda: self._page_capture(-1))
        self._cap_next.clicked.connect(lambda: self._page_capture(+1))

        cap_center = QVBoxLayout()
        self._cap_thumb = QLabel()
        self._cap_thumb.setAlignment(Qt.AlignCenter)
        self._cap_thumb.setMinimumSize(_THUMB_MAX, _THUMB_MAX // 2)
        self._cap_caption = QLabel()
        self._cap_caption.setAlignment(Qt.AlignCenter)
        cap_center.addWidget(self._cap_thumb, 1)
        cap_center.addWidget(self._cap_caption)

        cap_row.addWidget(self._cap_prev)
        cap_row.addLayout(cap_center, 1)
        cap_row.addWidget(self._cap_next)
        layout.addWidget(cap_group)

        # --- Overlay display (bottom) ---
        ov_group = QGroupBox("Overlay Display")
        ov_row = QHBoxLayout(ov_group)

        self._ov_prev = QPushButton("←")
        self._ov_next = QPushButton("→")
        self._ov_prev.clicked.connect(lambda: self._page_overlay(-1))
        self._ov_next.clicked.connect(lambda: self._page_overlay(+1))

        self._ov_caption = QLabel("Overlay Display")
        self._ov_caption.setAlignment(Qt.AlignCenter)

        ov_row.addWidget(self._ov_prev)
        ov_row.addWidget(self._ov_caption, 1)
        ov_row.addWidget(self._ov_next)
        layout.addWidget(ov_group)

        # --- Save / Cancel ---
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    # ===== Capture paging =====
    def _page_capture(self, delta: int) -> None:
        if not self._captures:
            return
        self._capture_pos = (self._capture_pos + delta) % len(self._captures)
        self._update_capture_view()

    def _update_capture_view(self) -> None:
        if not self._captures:
            self._cap_caption.setText("No capture displays found")
            self._cap_prev.setEnabled(False)
            self._cap_next.setEnabled(False)
            return

        display = self._captures[self._capture_pos]
        self._cap_thumb.setPixmap(grab_thumbnail(display, _THUMB_MAX))
        self._cap_caption.setText(
            f"Capture Display {display.index}  ({display.width}x{display.height})"
            f"   |   {self._capture_pos + 1} of {len(self._captures)}"
        )
        multiple = len(self._captures) > 1
        self._cap_prev.setEnabled(multiple)
        self._cap_next.setEnabled(multiple)

    # ===== Overlay paging =====
    def _page_overlay(self, delta: int) -> None:
        if not self._screens:
            return
        self._overlay_pos = (self._overlay_pos + delta) % len(self._screens)
        self._update_overlay_caption()
        self._show_overlay()

    def _update_overlay_caption(self) -> None:
        if not self._screens:
            self._ov_caption.setText("No overlay displays found")
            self._ov_prev.setEnabled(False)
            self._ov_next.setEnabled(False)
            return
        self._ov_caption.setText(
            f"Overlay Display   |   {self._overlay_pos + 1} of {len(self._screens)}"
        )
        multiple = len(self._screens) > 1
        self._ov_prev.setEnabled(multiple)
        self._ov_next.setEnabled(multiple)

    def _show_overlay(self) -> None:
        if not self._screens:
            return
        screen = self._screens[self._overlay_pos]
        if self._overlay is None:
            self._overlay = Overlay()
        self._overlay.showOnScreen(screen)
        w = self._overlay.surface_width()
        h = self._overlay.surface_height()
        self._overlay.set_drawables(self._overlay_drawables(w, h))
        self._overlay.update()

    @staticmethod
    def _overlay_drawables(w: int, h: int) -> list[Drawable]:
        border = Box(x1=4, y1=4, x2=w - 4, y2=h - 4, color=_OVERLAY_COLOR, thickness=8)
        text = TextBox(
            x=w // 2,
            y=h // 2,
            text="Overlay Screen",
            anchor="center",
            font_size=64,
            font_color=_OVERLAY_COLOR,
        )
        return [border, text]

    def _close_overlay(self) -> None:
        if self._overlay is not None:
            self._overlay.hide()
            self._overlay.deleteLater()
            self._overlay = None

    # ===== Lifecycle =====
    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        # Show the live overlay once the dialog itself is on screen.
        if not self._overlay_shown_once:
            self._overlay_shown_once = True
            self._show_overlay()

    def accept(self) -> None:
        if self._captures:
            self._settings.capture_monitor = self._captures[self._capture_pos].index
        if self._screens:
            self._settings.overlay_monitor = self._overlay_pos + 1
        self._close_overlay()
        super().accept()

    def reject(self) -> None:
        self._close_overlay()
        super().reject()
