from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import json
import logging
import os
import sys


RESERVED_LOG_RECORD_FIELDS = {
    "args",
    "asctime",
    "created",
    "exc_info",
    "exc_text",
    "filename",
    "funcName",
    "levelname",
    "levelno",
    "lineno",
    "module",
    "msecs",
    "message",
    "msg",
    "name",
    "pathname",
    "process",
    "processName",
    "relativeCreated",
    "stack_info",
    "thread",
    "threadName",
}


DROP_FROM_LOG_FIELDS = {"traceback_preview", "traceback_excerpt", "raw_errors", "evidence", "html", "response_body"}


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "event": getattr(record, "event", "log"),
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key in RESERVED_LOG_RECORD_FIELDS or key in DROP_FROM_LOG_FIELDS:
                continue
            if key.startswith("_"):
                continue
            payload[key] = _json_safe(value)
        return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def configure_logging() -> None:
    level_name = os.environ.get("LOG_LEVEL", "INFO").strip().upper() or "INFO"
    level = getattr(logging, level_name, logging.INFO)
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonLogFormatter())
        root.addHandler(handler)
    else:
        for handler in root.handlers:
            handler.setFormatter(JsonLogFormatter())
    root.setLevel(level)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"review_crawler.{name}")


def log_event(logger: logging.Logger, level: int, event: str, message: str, **fields: Any) -> None:
    clean_fields = {key: _json_safe(value) for key, value in fields.items() if key not in DROP_FROM_LOG_FIELDS}
    logger.log(level, message, extra={"event": event, **clean_fields})


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return [_json_safe(item) for item in value[:20]]
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in list(value.items())[:20]}
    return str(value)
