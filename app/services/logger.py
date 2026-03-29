from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Any


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": _utc_iso(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "extra_data"):
            payload.update(getattr(record, "extra_data"))
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=True)


def build_logger(name: str = "auto_apply") -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logger.setLevel(level)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.propagate = False
    return logger


class LoggerService:
    def __init__(self, name: str = "auto_apply") -> None:
        self.logger = build_logger(name)

    def debug(self, message: str, **kwargs: Any) -> None:
        self.logger.debug(message, extra={"extra_data": kwargs})

    def info(self, message: str, **kwargs: Any) -> None:
        self.logger.info(message, extra={"extra_data": kwargs})

    def warning(self, message: str, **kwargs: Any) -> None:
        self.logger.warning(message, extra={"extra_data": kwargs})

    def error(self, message: str, **kwargs: Any) -> None:
        self.logger.error(message, extra={"extra_data": kwargs})

