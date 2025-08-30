from __future__ import annotations

import logging
from PySide6.QtCore import QObject, Signal


class LogEmitter(QObject):
    message = Signal(str)


class QtLogHandler(logging.Handler):
    def __init__(self, emitter: LogEmitter) -> None:
        super().__init__()
        self._emitter = emitter

    def emit(self, record: logging.LogRecord) -> None:  # type: ignore[override]
        try:
            msg = self.format(record)
        except Exception:
            msg = record.getMessage()
        # スレッド間でも Qt の Signal は安全
        self._emitter.message.emit(msg)

