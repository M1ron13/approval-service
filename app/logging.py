from __future__ import annotations

import logging
import re
from typing import Any, cast

import structlog
from structlog.typing import EventDict, WrappedLogger

# Keys whose values must never be logged. Case-insensitive substring match.
_REDACT_PATTERN = re.compile(
    r"token|secret|password|email|authorization|url|payload|key", re.IGNORECASE
)
_REDACTED = "***redacted***"


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: (_REDACTED if _REDACT_PATTERN.search(str(k)) else _redact(v))
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact(v) for v in value]
    return value


def redaction_processor(
    _logger: WrappedLogger, _method: str, event_dict: EventDict
) -> EventDict:
    """structlog processor scrubbing any key matching the redaction pattern."""
    return {
        k: (_REDACTED if _REDACT_PATTERN.search(str(k)) else _redact(v))
        for k, v in event_dict.items()
    }


def configure_logging(log_level: str = "INFO") -> None:
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(format="%(message)s", level=level)

    structlog.configure(
        wrapper_class=structlog.make_filtering_bound_logger(level),
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            redaction_processor,
            structlog.processors.JSONRenderer(),
        ],
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = "approval") -> structlog.stdlib.BoundLogger:
    return cast(structlog.stdlib.BoundLogger, structlog.get_logger(name))
