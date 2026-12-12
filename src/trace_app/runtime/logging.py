"""Structured JSON logging with correlation context and secret redaction."""

from __future__ import annotations

import contextvars
import hashlib
import json
import logging
import os
import re
import sys
import uuid
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from typing import TextIO

_SENSITIVE_NAME = re.compile(
    r"(?:password|secret|token|api[_-]?key|authorization|credential|private[_-]?key)",
    re.IGNORECASE,
)
_TOKEN_METRICS = frozenset(
    {
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "cached_tokens",
        "cache_write_tokens",
        "reasoning_tokens",
        "charged_tokens",
        "call_charged_tokens",
    }
)
_CORRELATION_ID: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "trace_correlation_id", default=None
)
_STANDARD_RECORD_KEYS = frozenset(
    logging.LogRecord(
        name="", level=0, pathname="", lineno=0, msg="", args=(), exc_info=None
    ).__dict__
)


class SecretRedactor:
    """Redact sensitive fields and known secret values before JSON encoding."""

    def __init__(self, secret_values: Iterable[str] = ()) -> None:
        self._secret_values = tuple(
            sorted({value for value in secret_values if value}, key=len, reverse=True)
        )

    def sanitize(self, value: object, *, key: str | None = None) -> object:
        if key in _TOKEN_METRICS and (
            value is None or type(value) is int and value >= 0
        ):
            return value
        if key is not None and _SENSITIVE_NAME.search(key):
            return "[REDACTED]"
        if isinstance(value, str):
            for secret in self._secret_values:
                value = value.replace(secret, "[REDACTED]")
            return value
        if isinstance(value, Mapping):
            return {
                str(child_key): self.sanitize(child_value, key=str(child_key))
                for child_key, child_value in value.items()
            }
        if isinstance(value, (list, tuple, set, frozenset)):
            return [self.sanitize(item) for item in value]
        if value is None or isinstance(value, (bool, int, float)):
            return value
        return self.sanitize(str(value))


class JsonFormatter(logging.Formatter):
    """Serialize log records as one JSON object per line."""

    def __init__(self, redactor: SecretRedactor | None = None) -> None:
        super().__init__()
        self._redactor = redactor or SecretRedactor()

    def format(self, record: logging.LogRecord) -> str:
        correlation_id = (
            getattr(record, "correlation_id", None) or _CORRELATION_ID.get()
        )
        component = getattr(record, "component", None) or record.name.removeprefix(
            "trace_app."
        )
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc)
            .isoformat()
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "component": component,
            "correlation_id": correlation_id or "unassigned",
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key in _STANDARD_RECORD_KEYS or key in payload or key.startswith("_"):
                continue
            if key in {"message", "asctime", "exc_text"}:
                continue
            payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(
            self._redactor.sanitize(payload),
            ensure_ascii=False,
            separators=(",", ":"),
            default=str,
        )


# Only reviewed fields reach the shared container log. The protected journal
# remains the authority for model metadata, source identities and reservations.
_HOSTED_EVENTS = {
    "api.request": (
        "request_id",
        "operation",
        "http_status",
        "duration_ms",
        "execution_status",
    ),
    "worker.started": (),
    "worker.stopped": (),
    "worker.job.started": ("queue_wait_ms",),
    "worker.job.finished": ("execution_status", "failure_code", "duration_ms"),
    "worker.job.rejected": ("failure_code",),
    "worker.processor.error": (),
    "worker.lease.expired": ("failure_code",),
    "worker.lease.lost": (),
    "worker.outcome.unknown": (),
    "worker.queue.unavailable": ("retry_seconds", "failures"),
    "worker.queue.recovered": ("failures",),
    "workflow.phase": ("phase", "workflow_version"),
    "workflow.finished": (
        "workflow_version",
        "execution_status",
        "failure_code",
        "validation_outcome",
        "evidence_status",
        "timeline_truncated",
        "knowledge_omitted",
        "execution_configuration_id",
    ),
    "execution.model.dispatched": ("call_id", "execution_configuration_id"),
    "execution.call": (
        "execution_configuration_id",
        "execution_policy_version",
        "call_id",
        "kind",
        "purpose",
        "tool",
        "outcome",
        "dispatched",
        "execution_outcome",
        "retries",
        "corrections",
        "duration_ms",
    ),
}


class HostedEvents(logging.Filter):
    """Project records before formatting, without interpolating messages or exceptions."""

    def __init__(self) -> None:
        super().__init__()
        digest = os.environ.get("TRACE_IMAGE_DIGEST", "")
        self.image_digest = (
            digest if re.fullmatch(r"sha256:[0-9a-f]{64}", digest) else None
        )

    def filter(self, record: logging.LogRecord) -> bool | logging.LogRecord:
        data = vars(record)
        event = data.get("event")
        if not isinstance(event, str) or event not in _HOSTED_EVENTS:
            return False
        if event == "execution.call":
            if data.get("kind") == "model" and data.get("outcome") == "dispatched":
                event = "execution.model.dispatched"
            elif data.get("outcome") in ("admitted", "reserved", "dispatched"):
                return False
        allowed = (
            "investigation_id",
            "attempt_id",
            "correlation_id",
            *_HOSTED_EVENTS[event],
        )
        fields = {
            key: data[key]
            for key in allowed
            if key in data and isinstance(data[key], (str, int, float, type(None)))
        }
        if event == "execution.call" and data.get("kind") == "model":
            usage = data.get("usage", {})
            fields["usage"] = {
                key: usage[key]
                for key in (
                    "availability",
                    "input_tokens",
                    "output_tokens",
                    "cached_tokens",
                    "cache_write_tokens",
                )
                if key in usage
            }
            fields["estimated_cost_nusd"] = data.get("estimated_cost_nusd")
            fields["call_charged_tokens"] = data.get("call_charged_tokens")
            operation = data.get("provider_operation_id")
            if isinstance(operation, str) and operation:
                fields["provider_operation_sha256"] = hashlib.sha256(
                    operation.encode()
                ).hexdigest()
        # Python 3.12 lets a handler replace a record without changing other sinks.
        return logging.makeLogRecord(
            {
                "name": record.name,
                "levelname": record.levelname,
                "levelno": record.levelno,
                "created": record.created,
                "msg": event,
                "event": event,
                "image_digest": self.image_digest,
                **fields,
            }
        )


def configure_logging(
    *,
    level: str = "INFO",
    secret_values: Iterable[str] = (),
    stream: TextIO | None = None,
    correlation_id: str | None = None,
    hosted: bool = False,
) -> str:
    """Configure TRACE's JSON handler and return the invocation correlation ID."""
    invocation_id = correlation_id or str(uuid.uuid4())
    _CORRELATION_ID.set(invocation_id)

    logger = logging.getLogger("trace_app")
    logger.handlers.clear()
    logger.setLevel(level)
    logger.propagate = False

    handler = logging.StreamHandler(stream or sys.stderr)
    if hosted:
        handler.addFilter(HostedEvents())
    handler.setFormatter(JsonFormatter(SecretRedactor(secret_values)))
    logger.addHandler(handler)
    return invocation_id


def get_correlation_id() -> str | None:
    """Return the correlation ID bound to the current execution context."""
    return _CORRELATION_ID.get()


def set_correlation_id(correlation_id: str | None) -> contextvars.Token[str | None]:
    """Bind a correlation ID for a future investigation or execution attempt."""
    return _CORRELATION_ID.set(correlation_id)


def reset_correlation_id(token: contextvars.Token[str | None]) -> None:
    """Restore the correlation ID that was active before a scoped operation."""
    _CORRELATION_ID.reset(token)


def collect_secret_values(*sources: Mapping[str, str]) -> tuple[str, ...]:
    """Collect values from mappings whose names identify secrets or credentials."""
    return tuple(
        value
        for source in sources
        for key, value in source.items()
        if _SENSITIVE_NAME.search(key) and value
    )
