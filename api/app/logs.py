"""JSON logs, one line per event, each carrying the request ID.

Names and contact details must never reach the logs (NFR3), and neither may
accept tokens. Code should not log them in the first place; the masking here
is a second line of defense that catches common emails and phone numbers.
"""

import json
import logging
import re
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# 10 or more digits, allowing spaces, dots, dashes, and brackets between them.
_PHONE = re.compile(r"(?<![\w-])\+?\(?\d(?:[\s().-]*\d){9,14}(?![\w-])")
_ACCEPT_TOKEN = re.compile(r"(/accept/)[^/?#\s]+")

# Attributes every LogRecord has. Anything else was passed with `extra=`.
_STANDARD_ATTRS = set(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {
    "message",
    "asctime",
    "taskName",
    "color_message",  # uvicorn's copy of the message with terminal colors
}


def mask(text: str) -> str:
    """Hide emails, phone numbers, and accept tokens in a piece of text."""
    text = _EMAIL.sub("[email]", text)
    text = _PHONE.sub("[phone]", text)
    return _ACCEPT_TOKEN.sub(r"\1[token]", text)


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        return mask(value)
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_clean(v) for v in value]
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRS and not key.startswith("_"):
                entry[key] = value
        if record.exc_info:
            entry["error"] = self.formatException(record.exc_info)
        return json.dumps(_clean(entry), default=str)


def configure_logging(level: int = logging.INFO) -> None:
    """Send every log, including uvicorn's, to stdout as JSON lines."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers = []
        uvicorn_logger.propagate = True
    # Our own "request" line replaces uvicorn's access log, which also records
    # the visitor's IP address.
    access = logging.getLogger("uvicorn.access")
    access.handlers = []
    access.propagate = False
    access.disabled = True
