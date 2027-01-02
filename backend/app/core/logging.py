import json
import logging
from datetime import UTC, datetime


class JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line structured JSON for cloud observability."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for field in ("correlation_id", "method", "path", "status_code", "duration_ms"):
            val = getattr(record, field, None)
            if val is not None:
                payload[field] = val
        return json.dumps(payload, default=str)


def configure_json_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("cargoshare.http")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonLogFormatter())
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger
