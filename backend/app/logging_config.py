"""Structured operational logs without source documents or model reasoning."""
import json
import logging
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {"timestamp": datetime.now(UTC).isoformat(), "level": record.levelname,
                   "logger": record.name, "event": record.getMessage()}
        for field in ("job_id", "elapsed_ms", "latency_seconds", "provider", "model", "path"):
            if hasattr(record, field):
                payload[field] = getattr(record, field)
        if record.exc_info:
            # Exception type is sufficient for persistent logs; parser/model text
            # can be sensitive and is intentionally not included in tracebacks.
            payload["error_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> None:
    logger = logging.getLogger("app")
    service_logger = logging.getLogger("orgdiff")
    for target in (logger, service_logger):
        if not target.handlers:
            handler = logging.StreamHandler()
            handler.setFormatter(JsonFormatter())
            target.addHandler(handler)
        target.setLevel(logging.INFO)
        target.propagate = False
