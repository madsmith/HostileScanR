from __future__ import annotations

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QGuiApplication, QPainter, QPaintEvent, QScreen, QTransform
from PySide6.QtWidgets import QWidget

from .components.base import Drawable


class Overlay(QWidget):
    """Transparent overlay that renders any list of Drawables."""

    def __init__(self) -> None:
        super().__init__()
        # A click-through HUD: never take focus or activation. Without this,
        # showing the overlay deactivates whatever window was active (e.g. the
        # main window), which pauses the focus-gated logo animation.
        self.setWindowFlags(
            Qt.WindowStaysOnTopHint
            | Qt.FramelessWindowHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        self._drawables: list[Drawable] = []

    def showOnScreen(self, screen: QScreen) -> None:
        # Ensure native window exists
        self.setAttribute(Qt.WA_NativeWindow)

        win = self.windowHandle()
        if win is not None:
            win.setScreen(screen)

        # Move/size widget to that screen
        geo = screen.geometry()
        self.setGeometry(geo)

        # NOW show fullscreen
        self.showFullScreen()

        # Avoid a 1-frame black flash on initial show by forcing the first paint
        QGuiApplication.processEvents()
        self.repaint()
        QGuiApplication.processEvents()

    def surface_width(self) -> int:
        screen = self.screen()
        if screen is None:
            # fallback: widget logical width * widget DPR (best effort)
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
        """Clear all drawables and repaint."""
        self._drawables.clear()
        self.update()

    def add_drawable(self, drawable: Drawable) -> None:
        """Add a single drawable to the overlay."""
        self._drawables.append(drawable)
        self.update()

    def add_drawables(self, drawables: list[Drawable]) -> None:
        """Add a list of drawables to the overlay."""
        self._drawables.extend(drawables)
        self.update()

    def set_drawables(self, drawables: list[Drawable]) -> None:
        """Replace all drawables and repaint."""
        self._drawables = drawables
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        dpr = self.screen().devicePixelRatio()

        rect = QRectF(0, 0, float(self.surface_width()), float(self.surface_height()))

        # Make drawables use REAL physical screen coords
        transform = QTransform().scale(1.0 / dpr, 1.0 / dpr)
        painter.setWorldTransform(transform)
        painter.setRenderHint(QPainter.Antialiasing, True)

        try:
            for drawable in self._drawables:
                try:
                    drawable.draw(painter, rect)
                except Exception as e:
                    print(f"Error drawing drawable: {e}")
        finally:
            painter.end()
