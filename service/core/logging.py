"""
Structured JSON logging with a request-scoped correlation id.

THE PRIVACY CONSTRAINT IS PART OF THE LOGGING DESIGN, not a rule applied on
top of it. A log line in this service may never contain question text, a
request body, or a provider's raw error payload. The correlation id is what
makes that workable: a user quotes the request id they were shown, and an
operator finds every line for that request without the text ever having been
written down.

`request_id` is carried in a ContextVar rather than passed through every call,
because the pipeline adapter calls into `src/` code that knows nothing about
the web layer and must not have to.

One deliberate asymmetry: a traceback IS logged (server-side, at ERROR) and is
NEVER returned to the client. The client gets the request id and a generic
message; the operator gets the stack. That is the whole point of the pairing.
"""

from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from contextvars import ContextVar
from typing import Any

_request_id: ContextVar[str] = ContextVar("request_id", default="-")
_route: ContextVar[str] = ContextVar("route", default="-")

# Fields a LogRecord always carries. Anything outside this set that a caller
# attaches via `extra=` is emitted as structured data.
_STANDARD_RECORD_FIELDS = frozenset(
    {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "taskName",
        "message",
        "asctime",
    }
)

# Keys that must never be logged, whatever a caller passes. This is a
# belt-and-braces guard: the code paths are written not to pass them, and this
# makes a future mistake fail closed rather than leak. Asserted by
# tests/service/test_privacy.py.
_FORBIDDEN_KEYS = frozenset(
    {
        "question",
        "question_text",
        "answer",
        "answer_markdown",
        "body",
        "prompt",
        "user_prompt",
        "system_prompt",
        "comment",
        "text",
        "authorization",
        "token",
        "api_key",
        "password",
        "secret",
    }
)


def new_request_id() -> str:
    return uuid.uuid4().hex[:16]


def set_request_context(request_id: str, route: str = "-") -> None:
    _request_id.set(request_id)
    _route.set(route)


def get_request_id() -> str:
    return _request_id.get()


class JsonFormatter(logging.Formatter):
    """One JSON object per line, with the request context folded in."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created))
            + f".{int(record.msecs):03d}Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": _request_id.get(),
            "route": _route.get(),
        }

        for key, value in record.__dict__.items():
            if key in _STANDARD_RECORD_FIELDS or key.startswith("_"):
                continue
            if key in _FORBIDDEN_KEYS:
                payload[f"{key}__suppressed"] = True
                continue
            try:
                json.dumps(value)
                payload[key] = value
            except (TypeError, ValueError):
                payload[key] = repr(value)[:200]

        if record.exc_info:
            # Server-side only. The client receives a request id and a generic
            # message; see core/errors.py.
            payload["exception"] = self.formatException(record.exc_info)
        if record.stack_info:
            payload["stack"] = self.formatStack(record.stack_info)

        return json.dumps(payload, default=str, ensure_ascii=False)


class ConsoleFormatter(logging.Formatter):
    """Readable single-line output for local development."""

    def format(self, record: logging.LogRecord) -> str:
        base = (
            f"{time.strftime('%H:%M:%S', time.localtime(record.created))} "
            f"{record.levelname:<7} [{_request_id.get()}] "
            f"{record.name}: {record.getMessage()}"
        )
        extras = {
            key: value
            for key, value in record.__dict__.items()
            if key not in _STANDARD_RECORD_FIELDS
            and not key.startswith("_")
            and key not in _FORBIDDEN_KEYS
        }
        if extras:
            base += "  " + " ".join(f"{k}={v}" for k, v in extras.items())
        if record.exc_info:
            base += "\n" + self.formatException(record.exc_info)
        return base


def configure_logging(level: str = "INFO", fmt: str = "json") -> None:
    """Install the formatter on the root logger.

    Replaces existing handlers rather than adding to them: uvicorn installs
    its own, and leaving both produces every line twice - once structured and
    once not, which defeats log parsing.
    """
    formatter = JsonFormatter() if fmt == "json" else ConsoleFormatter()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    # uvicorn's access log duplicates what the request middleware records, and
    # without the request id. The middleware's line is the useful one.
    for name in ("uvicorn.access",):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = False
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True

    # The pipeline logs one INFO line per retrieval stage. At 85,000 chunks and
    # several retrievals per request that is a wall of text per query, and it
    # is not what the service's own logs are for. Raised to WARNING; the
    # per-stage numbers are captured as metrics and in the response timings
    # instead, where they are actually usable.
    for name in (
        "src.hybrid_retrieval",
        "src.tier_selection",
        "src.decomposition",
        "src.pipeline",
        "src.reranker",
        "src.embeddings",
        "src.context_builder",
        "src.citations",
        "src.clinical_factors",
    ):
        logging.getLogger(name).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
