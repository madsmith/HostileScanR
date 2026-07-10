"""Bottom status toast / progress overlay.

A rounded panel that slides up from the bottom of its parent, inset from the
edges. It shows a status message and, optionally, a progress bar beneath the text
(e.g. for downloads). Behavior:

  * Appears (slides up) whenever a message is shown.
  * Auto-hides (slides down) after 5 seconds with no updates.
  * Progress updates count as updates, so it stays visible while active.
  * An error message is "pinned": it stays until another message replaces it.

Intended to be parented to the widget it overlays (the main window's canvas).
"""

from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPoint,
    QPropertyAnimation,
    Qt,
    QTimer,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel, QProgressBar, QVBoxLayout, QWidget

_IDLE_MS = 5000
_ANIM_MS = 300
_SIDE_MARGIN = 24
_CORNER_RADIUS = 10  # must match the #StatusToast border-radius in _STYLE
_PROGRESS_HEIGHT = 6

_STYLE = """
#StatusToast { background-color: %s; border-radius: 10px; }
#StatusToast QLabel { color: #f0f0f0; font-size: 13px; background: transparent; }
#StatusToast QProgressBar { background-color: rgba(255, 255, 255, 40); border: none; border-radius: 3px; }
#StatusToast QProgressBar::chunk { background-color: #22c55e; border-radius: 3px; }
"""
_BG_NORMAL = "rgba(28, 28, 30, 230)"
_BG_ERROR = "rgba(120, 24, 24, 235)"


class StatusToast(QWidget):
    """Bottom-anchored status/progress toast overlay."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("StatusToast")
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._label = QLabel("", self)
        self._label.setWordWrap(True)

        self._progress = QProgressBar(self)
        self._progress.setTextVisible(False)
        self._progress.setFixedHeight(_PROGRESS_HEIGHT)
        self._progress.hide()

        layout = QVBoxLayout(self)
        # The bottom _CORNER_RADIUS px are clipped off-screen, so add it to the
        # bottom margin to keep visible padding under the content.
        layout.setContentsMargins(16, 10, 16, 10 + _CORNER_RADIUS)
        layout.setSpacing(8)
        layout.addWidget(self._label)
        layout.addWidget(self._progress)

        self._idle = QTimer(self)
        self._idle.setSingleShot(True)
        self._idle.setInterval(_IDLE_MS)
        self._idle.timeout.connect(self._hide_animated)

        self._anim = QPropertyAnimation(self, b"pos", self)
        self._anim.setDuration(_ANIM_MS)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.finished.connect(self._on_anim_finished)
        self._on_finished = None

        self._visible = False

        self._apply_style(error=False)
        self.hide()
        parent.installEventFilter(self)  # reposition on parent resize

    # ===== public API =====
    def show_message(self, text: str, *, error: bool = False) -> None:
        """Show a text-only message. Auto-hides after 5s unless error (pinned)."""
        self._apply_style(error=error)
        self._label.setText(text)
        self._progress.hide()
        self._present()
        if error:
            self._idle.stop()
        else:
            self._idle.start()

    def show_blocking_message(self, text: str) -> None:
        """Show a message immediately and paint it synchronously.

        Unlike show_message (which slides up over ~300ms), this snaps the toast to
        its resting position and forces a repaint, so the text is on screen before a
        long call that blocks the UI thread (e.g. importing torch on first scan).
        Auto-hides like a normal message once the event loop resumes.
        """
        self._anim.stop()
        self._apply_style(error=False)
        self._label.setText(text)
        self._progress.hide()
        self._resize_to_content()

        self._visible = True
        if not self.isVisible():
            self.show()
        self.move(self._resting_pos())
        self.raise_()
        self._idle.start()

        # Force the text on screen now: the caller is about to block the UI thread,
        # so a normal deferred repaint would not paint until after the freeze.
        self.repaint()
        QGuiApplication.processEvents()

    def show_progress(self, text: str, value: int, maximum: int = 100) -> None:
        """Show a message with a progress bar. Each call resets the idle timer."""
        self._apply_style(error=False)
        self._label.setText(text)
        self._progress.setMaximum(maximum)
        self._progress.setValue(value)
        self._progress.show()
        self._present()
        self._idle.start()

    def clear(self) -> None:
        """Hide the toast immediately (animated)."""
        self._idle.stop()
        self._hide_animated()

    # ===== internals =====
    def _apply_style(self, error: bool) -> None:
        self.setStyleSheet(_STYLE % (_BG_ERROR if error else _BG_NORMAL))

    def _present(self) -> None:
        self._resize_to_content()
        target = self._resting_pos()
        if not self._visible:
            self._visible = True
            if not self.isVisible():
                self.move(self._hidden_pos())
                self.show()
            self.raise_()
        self._animate(self.pos(), target)

    def _hide_animated(self) -> None:
        if not self._visible:
            return
        self._visible = False
        self._animate(self.pos(), self._hidden_pos(), on_finished=self.hide)

    def _animate(self, start: QPoint, end: QPoint, on_finished=None) -> None:
        # stop() does not emit finished, so interrupting a hide safely drops its
        # pending callback (overwritten below) rather than firing it.
        self._anim.stop()
        self._on_finished = on_finished
        self._anim.setStartValue(start)
        self._anim.setEndValue(end)
        self._anim.start()

    def _on_anim_finished(self) -> None:
        callback = self._on_finished
        self._on_finished = None
        if callback is not None:
            callback()

    def _resize_to_content(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        width = max(200, parent.width() - 2 * _SIDE_MARGIN)
        self.setFixedWidth(width)

        margins = self.layout().contentsMargins()
        inner_width = width - margins.left() - margins.right()
        text_height = self._label.heightForWidth(inner_width)
        if text_height <= 0:
            text_height = self._label.sizeHint().height()

        height = margins.top() + text_height + margins.bottom()
        if self._progress.isVisible():
            height += self.layout().spacing() + _PROGRESS_HEIGHT
        self.setFixedHeight(height)

    def _resting_pos(self) -> QPoint:
        parent = self.parentWidget()
        # Pin the bottom edge below the parent's bottom so the bottom corner
        # radius is clipped off-screen; only the top corners stay visible.
        y = parent.height() - self.height() + _CORNER_RADIUS
        return QPoint(_SIDE_MARGIN, y)

    def _hidden_pos(self) -> QPoint:
        parent = self.parentWidget()
        return QPoint(_SIDE_MARGIN, parent.height())  # fully below the visible area

    def eventFilter(self, obj: object, event: QEvent) -> bool:
        if obj is self.parentWidget() and event.type() == QEvent.Resize:
            self._resize_to_content()
            if self._visible:
                self.move(self._resting_pos())
        return super().eventFilter(obj, event)
