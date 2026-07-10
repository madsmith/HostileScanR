"""In-app log capture.

Bridges the standard ``logging`` module to a Qt-friendly buffer so log output can
be shown in a log window. Ported code that does the usual
``logger = logging.getLogger(__name__)`` is captured automatically once
``setup_logging()`` installs the handler on the ``hostile_scanner`` logger.

Records are buffered (bounded ring) and each formatted line is emitted via a Qt
signal, so a window can show history on open and append live afterwards. Emitting
the signal is thread-safe: logging from a worker thread queues delivery to the
GUI thread.
"""

from __future__ import annotations

import logging
import threading
from collections import deque

from PySide6.QtCore import QObject, Signal

_CAPACITY = 5000
_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
_DATEFMT = "%H:%M:%S"

# Log levels offered in the UI, in order.
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")


def level_from_name(name: str) -> int:
    """Map a level name (e.g. "DEBUG") to its logging int; INFO if unknown."""
    level = logging.getLevelName(str(name).upper())
    return level if isinstance(level, int) else logging.INFO


def set_log_level(name: str) -> None:
    """Set the app logger's level from a level name."""
    logging.getLogger("hostile_scanner").setLevel(level_from_name(name))


class LogBus(QObject):
    """Holds a bounded buffer of formatted log lines and emits each new line."""

    record_emitted = Signal(str)

    def __init__(self, capacity: int = _CAPACITY, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._buffer: deque[str] = deque(maxlen=capacity)
        self._lock = threading.Lock()

    @property
    def capacity(self) -> int | None:
        return self._buffer.maxlen

    def append(self, line: str) -> None:
        with self._lock:
            self._buffer.append(line)
        self.record_emitted.emit(line)

    def history(self) -> list[str]:
        with self._lock:
            return list(self._buffer)

    def clear(self) -> None:
        with self._lock:
            self._buffer.clear()


class _LogBusHandler(logging.Handler):
    def __init__(self, bus: LogBus) -> None:
        super().__init__()
        self._bus = bus

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._bus.append(self.format(record))
        except Exception:  # noqa: BLE001 - never let logging raise
            self.handleError(record)


_bus: LogBus | None = None


def get_log_bus() -> LogBus:
    """Return the process-wide LogBus (created on first use)."""
    global _bus
    if _bus is None:
        _bus = LogBus()
    return _bus


def setup_logging(level: int = logging.INFO) -> LogBus:
    """Install the log-bus and console handlers on the app logger. Idempotent."""
    bus = get_log_bus()
    logger = logging.getLogger("hostile_scanner")
    logger.setLevel(level)
    logger.propagate = False  # our handlers only; don't double-log via root

    if not any(isinstance(h, _LogBusHandler) for h in logger.handlers):
        formatter = logging.Formatter(_FORMAT, datefmt=_DATEFMT)

        bus_handler = _LogBusHandler(bus)
        bus_handler.setFormatter(formatter)
        logger.addHandler(bus_handler)

        console = logging.StreamHandler()
        console.setFormatter(formatter)
        logger.addHandler(console)

    return bus
