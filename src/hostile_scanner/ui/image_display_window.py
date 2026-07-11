"""Preview window: renders the current capture frame with Drawables over it.

Ported from HostileCoPilot's ImageDisplayWindow. Shows the live BGR frame as a
QImage, fit to the window (letterboxed), with pan (drag) and zoom (wheel). Used as
a debug preview of what the scanner sees. Emits ``closed`` when the window closes
so the engine can stop pushing frames.
"""

from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QCursor,
    QImage,
    QMouseEvent,
    QPainter,
    QScreen,
    QTransform,
    QWheelEvent,
)

from .canvas_window import CanvasWindow
from .components import Drawable


class ImageDisplayWindow(CanvasWindow):
    """Window that renders the current frame and draws Drawables over it."""

    closed = Signal()

    def __init__(self, title: str = "Preview") -> None:
        super().__init__(title=title)
        self._image: QImage | None = None
        self._drawables: list[Drawable] = []
        self._img_width: int = 0
        self._img_height: int = 0
        self._scale: float = 1.0
        self._fit_scale: float = 1.0
        self._zoom: float = 1.0
        self._offset_x: float = 0.0
        self._offset_y: float = 0.0
        self._hint_screen_width: int = 0
        self._hint_screen_height: int = 0
        # Drag state.
        self._dragging: bool = False
        self._last_mouse_x: float = 0.0
        self._last_mouse_y: float = 0.0

    def showOnScreen(self, screen: QScreen) -> None:  # noqa: N802
        self._hint_screen_width = screen.size().width()
        self._hint_screen_height = screen.size().height()

        self.setAttribute(Qt.WA_NativeWindow, True)
        _ = self.winId()
        handle = self.windowHandle()
        if handle is not None:
            handle.setScreen(screen)

        geo = screen.availableGeometry()
        width = max(1, int(geo.width() * 0.6))
        height = max(1, int(geo.height() * 0.6))
        x = geo.x() + max(0, (geo.width() - width) // 2)
        y = geo.y() + max(0, (geo.height() - height) // 2)
        self.setGeometry(x, y, width, height)

        self.show()
        self.raise_()
        self.activateWindow()

    def surface_width(self) -> int:
        if self._img_width:
            return int(self._img_width)
        return max(1, int(round(self.width() / max(1e-6, self._scale))))

    def surface_height(self) -> int:
        if self._img_height:
            return int(self._img_height)
        return max(1, int(round(self.height() / max(1e-6, self._scale))))

    def set_frame(self, frame_bgr: np.ndarray) -> None:
        height, width = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        qimg = QImage(rgb.data, width, height, rgb.strides[0], QImage.Format_RGB888)
        # Deep copy: the source buffer may be reused/freed.
        self._image = qimg.copy()
        self._img_width, self._img_height = width, height
        if not self.isVisible() or (self.width() == 0 and self.height() == 0):
            self.resize(width, height)
        self._compute_layout()
        self._clamp_offset()
        self.update()

    def clear_drawables(self) -> None:
        self._drawables.clear()
        self.update()

    def add_drawable(self, drawable: Drawable) -> None:
        self._drawables.append(drawable)
        self.update()

    def add_drawables(self, drawables: list[Drawable]) -> None:
        self._drawables.extend(drawables)
        self.update()

    def set_drawables(self, drawables: list[Drawable]) -> None:
        self._drawables = list(drawables)
        self.update()

    def paint_canvas(self, painter: QPainter) -> None:
        if self._image is not None:
            dest_rect = QRectF(
                self._offset_x,
                self._offset_y,
                self._img_width * self._scale,
                self._img_height * self._scale,
            )
            painter.drawImage(dest_rect, self._image)

        if self._drawables and self._image is not None:
            rect = QRectF(0, 0, float(self.surface_width()), float(self.surface_height()))
            transform = QTransform()
            transform.translate(self._offset_x, self._offset_y)
            transform.scale(self._scale, self._scale)
            painter.setWorldTransform(transform, combine=False)
            for drawable in self._drawables:
                try:
                    drawable.draw(painter, rect)
                except Exception as exc:  # noqa: BLE001 - one bad drawable shouldn't stop paint
                    print(f"Error drawing drawable: {exc}")

    # ===== pan / zoom =====
    def mousePressEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if self._image is None:
            return
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._last_mouse_x = event.position().x()
            self._last_mouse_y = event.position().y()
            self.setCursor(QCursor(Qt.ClosedHandCursor))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if not self._dragging or self._image is None:
            return
        mx = event.position().x()
        my = event.position().y()
        self._offset_x += mx - self._last_mouse_x
        self._offset_y += my - self._last_mouse_y
        self._last_mouse_x = mx
        self._last_mouse_y = my
        self._clamp_offset()
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # type: ignore[override]
        if event.button() == Qt.LeftButton:
            self._dragging = False
            self.unsetCursor()

    def wheelEvent(self, event: QWheelEvent) -> None:  # type: ignore[override]
        if self._image is None or self._img_width == 0 or self._img_height == 0:
            return
        delta = event.angleDelta().y()
        if delta == 0:
            return
        factor = 1.1 ** (delta / 120.0)

        old_zoom = self._zoom
        new_zoom = max(1.0, min(20.0, old_zoom * factor))
        if abs(new_zoom - old_zoom) < 1e-6:
            return

        mx = event.position().x()
        my = event.position().y()
        old_scale = self._fit_scale * old_zoom
        ix = (mx - self._offset_x) / max(1e-6, old_scale)
        iy = (my - self._offset_y) / max(1e-6, old_scale)

        self._zoom = new_zoom
        self._scale = self._fit_scale * self._zoom
        self._offset_x = mx - ix * self._scale
        self._offset_y = my - iy * self._scale
        self._clamp_offset()
        self.update()

    # ===== layout =====
    def resizeEvent(self, event) -> None:  # type: ignore[override]
        self._compute_layout()
        return super().resizeEvent(event)

    def sizeHint(self) -> QSize:  # type: ignore[override]
        if self._img_width and self._img_height:
            return QSize(self._img_width, self._img_height)
        if self._hint_screen_width and self._hint_screen_height:
            return QSize(self._hint_screen_width, self._hint_screen_height)
        return QSize(1920, 1080)

    def _compute_layout(self) -> None:
        if self._image is None or self._img_width == 0 or self._img_height == 0:
            self._scale = 1.0
            self._offset_x = 0.0
            self._offset_y = 0.0
            return

        window_width = max(1, self.width())
        window_height = max(1, self.height())
        self._fit_scale = min(window_width / self._img_width, window_height / self._img_height)
        self._scale = self._fit_scale * self._zoom

        # Center only when not zoomed; if zoomed, keep current offsets.
        if abs(self._zoom - 1.0) < 1e-6:
            draw_width = self._img_width * self._scale
            draw_height = self._img_height * self._scale
            self._offset_x = (window_width - draw_width) / 2.0
            self._offset_y = (window_height - draw_height) / 2.0

    def _clamp_offset(self) -> None:
        window_width = max(1, self.width())
        window_height = max(1, self.height())
        image_width = self._img_width * self._scale if self._img_width else 0
        image_height = self._img_height * self._scale if self._img_height else 0

        min_x = min(0.0, window_width - image_width)
        max_x = max(0.0, window_width - image_width)
        min_y = min(0.0, window_height - image_height)
        max_y = max(0.0, window_height - image_height)

        self._offset_x = max(min_x, min(max_x, self._offset_x))
        self._offset_y = max(min_y, min(max_y, self._offset_y))

    def closeEvent(self, event: QCloseEvent) -> None:  # type: ignore[override]
        self.closed.emit()
        super().closeEvent(event)
