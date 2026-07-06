from __future__ import annotations

import contextvars
import json
import logging
import sys
from datetime import datetime, timezone

# ContextVar to hold correlation ID for async tasks/requests
correlation_id_ctx = contextvars.ContextVar("correlation_id", default=None)


class CorrelationIdFilter(logging.Filter):
    """Filter that injects the correlation ID from contextvars into the LogRecord."""

    def filter(self, record: logging.LogRecord) -> bool:
        corr_id = correlation_id_ctx.get()
        if corr_id:
            record.correlation_id = corr_id
        return True


class JsonFormatter(logging.Formatter):
    """Custom formatter to format log records as structured JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "correlation_id"):
            payload["correlation_id"] = record.correlation_id
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging() -> None:
    """Configures structured JSON logging with Correlation ID injection."""
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    handler.addFilter(CorrelationIdFilter())
    root.handlers = [handler]
