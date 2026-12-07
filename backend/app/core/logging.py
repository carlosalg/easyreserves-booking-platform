from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from app.core.config import Settings
from app.core.correlation import get_correlation_id

_CONFIGURED = False
_LOGGER_NAME = "easyreserves"


class CorrelationFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = get_correlation_id()
        return True


class JsonFormatter(logging.Formatter):
    def __init__(self, config: Settings) -> None:
        super().__init__()
        self._config = config

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "service": self._config.service_name,
            "environment": self._config.environment,
            "module": record.name,
            "correlation_id": getattr(record, "correlation_id", "") or None,
        }
        for field in (
            "operation",
            "duration_ms",
            "error_type",
            "method",
            "route",
            "status_code",
            "booking_id",
            "event_id",
            "notification_id",
        ):
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


class TextFormatter(logging.Formatter):
    def __init__(self, config: Settings) -> None:
        super().__init__()
        self._config = config

    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.now().strftime("%H:%M:%S")
        corr = getattr(record, "correlation_id", "") or "-"
        base = (
            f"{timestamp} {record.levelname:<8} [{corr}] "
            f"{record.name}: {record.getMessage()}"
        )
        extra = []
        for field in (
            "operation",
            "duration_ms",
            "error_type",
            "method",
            "route",
            "status_code",
            "booking_id",
            "event_id",
            "notification_id",
        ):
            value = getattr(record, field, None)
            if value is not None:
                extra.append(f"{field}={value}")
        if extra:
            base += " | " + " ".join(extra)
        if record.exc_info:
            base += "\n" + self.formatException(record.exc_info)
        return base


def configure_logging(config: Settings) -> None:
    global _CONFIGURED
    level = getattr(logging, config.log_level.upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(level)
    if _CONFIGURED:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    handler.addFilter(CorrelationFilter())
    if config.log_format == "json":
        handler.setFormatter(JsonFormatter(config))
    else:
        handler.setFormatter(TextFormatter(config))
    marker = "_easyreserves_handler"
    if not any(getattr(existing, marker, False) for existing in root.handlers):
        setattr(handler, marker, True)
        root.addHandler(handler)
    _CONFIGURED = True


def get_logger(module: str) -> logging.Logger:
    return logging.getLogger(f"{_LOGGER_NAME}.{module}")
