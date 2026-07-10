from __future__ import annotations

import time
from typing import Sequence

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QPaintEvent, QPainter
from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QScreen

from .components.base import AnimatedDrawable, Drawable


class CanvasWindow(QWidget):
    # Emitted on a left-button double-click anywhere on the canvas.
    doubleClicked = Signal()

    def __init__(
        self,
        title: str = "Canvas",
        *,
        background: Qt.GlobalColor | Qt.BrushStyle | Qt = Qt.black,
        initial_size: tuple[int, int] | None = None,
        drawable: Drawable | None = None,
        drawable_scale: float = 0.90,
        pause_animation_when_unfocused: bool = False,
    ) -> None:
        super().__init__()
        self.setWindowTitle(title)

        self.setFocusPolicy(Qt.StrongFocus)

        self._background = background
        self._drawables: list[Drawable] = []
        if drawable is not None:
            self._drawables = [drawable]
        self._drawable_scale = drawable_scale

        self._timer: QTimer | None = None
        self._last_tick: float | None = None
        self._timer_interval_ms: int = 16
        self._pause_animation_when_unfocused = pause_animation_when_unfocused
        self._resume_timer_on_focus: bool = False

        if initial_size is not None:
            self.resize(*initial_size)

    def showOnScreen(self, screen: QScreen) -> None:  # noqa: N802 (match existing naming convention)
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
        screen = self.screen()
        if screen is None:
            dpr = self.devicePixelRatioF() if hasattr(self, "devicePixelRatioF") else 1.0
            return int(round(self.width() * dpr))
        dpr = screen.devicePixelRatio()
        return int(round(screen.geometry().width() * dpr))

    def surface_height(self) -> int:
        screen = self.screen()
        if screen is None:
            dpr = self.devicePixelRatioF() if hasattr(self, "devicePixelRatioF") else 1.0
            return int(round(self.height() * dpr))
        dpr = screen.devicePixelRatio()
        return int(round(screen.geometry().height() * dpr))

    def clear_drawables(self) -> None:
        self._drawables.clear()
        self.update()

    def add_drawable(self, drawable: Drawable) -> None:
        self._drawables.append(drawable)
        self.update()

    def add_drawables(self, drawables: Sequence[Drawable]) -> None:
        self._drawables.extend(drawables)
        self.update()

    def set_drawables(self, drawables: Sequence[Drawable]) -> None:
        self._drawables = list(drawables)
        self.update()

    def set_drawable(self, drawable: Drawable | None) -> None:
        self._drawables = [] if drawable is None else [drawable]
        self.update()

    def start_timer(self, interval_ms: int = 16) -> None:
        self._timer_interval_ms = int(interval_ms)
        if self._timer is None:
            self._timer = QTimer(self)
            self._timer.setTimerType(Qt.PreciseTimer)
            self._timer.timeout.connect(self._on_tick)

        self._last_tick = time.perf_counter()
        self._timer.start(self._timer_interval_ms)

    def stop_timer(self) -> None:
        if self._timer is not None:
            self._timer.stop()
        self._last_tick = None

    def is_animating(self) -> bool:
        return self._timer is not None and self._timer.isActive()

    def set_pause_animation_when_unfocused(self, enabled: bool) -> None:
        self._pause_animation_when_unfocused = bool(enabled)
        if not self._pause_animation_when_unfocused and self._resume_timer_on_focus:
            self._resume_timer_on_focus = False
            if self._timer is not None:
                self._last_tick = time.perf_counter()
                self._timer.start(self._timer_interval_ms)

    def _pause_timer_due_to_focus(self) -> None:
        if self._timer is None:
            return
        if not self._timer.isActive():
            return

        self._resume_timer_on_focus = True
        self._timer.stop()
        self._last_tick = None

    def _resume_timer_due_to_focus(self) -> None:
        if self._timer is None:
            return
        if not self._resume_timer_on_focus:
            return

        self._resume_timer_on_focus = False
        self._last_tick = time.perf_counter()
        self._timer.start(self._timer_interval_ms)

    def mouseDoubleClickEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.LeftButton:
            self.doubleClicked.emit()
        super().mouseDoubleClickEvent(event)

    def focusInEvent(self, event) -> None:  # type: ignore[override]
        if self._pause_animation_when_unfocused:
            self._resume_timer_due_to_focus()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:  # type: ignore[override]
        if self._pause_animation_when_unfocused:
            self._pause_timer_due_to_focus()
        super().focusOutEvent(event)

    def changeEvent(self, event) -> None:  # type: ignore[override]
        if event.type() == QEvent.ActivationChange and self._pause_animation_when_unfocused:
            if self.isActiveWindow():
                self._resume_timer_due_to_focus()
            else:
                self._pause_timer_due_to_focus()
        super().changeEvent(event)

    def _on_tick(self) -> None:
        now = time.perf_counter()
        if self._last_tick is None:
            self._last_tick = now
        dt = max(0.0, now - self._last_tick)
        self._last_tick = now

        for drawable in self._drawables:
            if isinstance(drawable, AnimatedDrawable):
                drawable.tick(dt)

        self.update()

    def paint_canvas(self, painter: QPainter) -> None:
        if not self._drawables:
            return

        w = float(self.width())
        h = float(self.height())
        size = min(w, h) * float(self._drawable_scale)
        rect = QRectF((w - size) / 2.0, (h - size) / 2.0, size, size)

        for drawable in self._drawables:
            drawable.draw(painter, rect)

    def paintEvent(self, event: QPaintEvent) -> None:  # type: ignore[override]
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.fillRect(self.rect(), self._background)
            self.paint_canvas(painter)
        finally:
            painter.end()
