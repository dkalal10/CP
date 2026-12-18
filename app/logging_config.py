"""Structured application logging configuration for NetPulse."""

import logging
import re

import structlog
from structlog.stdlib import ProcessorFormatter


SENSITIVE_FIELDS = {"password", "token", "api_key", "authorization", "secret"}
SAFE_DEVICE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")


def redact_sensitive_fields(
    logger: object, method_name: str, event_dict: dict[str, object]
) -> dict[str, object]:
    """Mask configured top-level sensitive fields before rendering."""
    for key in tuple(event_dict):
        if isinstance(key, str) and key.casefold() in SENSITIVE_FIELDS:
            event_dict[key] = "***"
    return event_dict


def redact_exception_message(
    logger: object, method_name: str, event_dict: dict[str, object]
) -> dict[str, object]:
    """Keep traceback frames while excluding potentially sensitive messages."""
    exception = event_dict.get("exception")
    if isinstance(exception, str):
        safe_lines = (
            line
            for line in exception.splitlines()
            if line.startswith(
                (
                    "Traceback ",
                    "  File ",
                    "During handling of the above exception",
                    "The above exception was the direct cause",
                )
            )
        )
        event_dict["exception"] = "\n".join(safe_lines)
    return event_dict


def safe_device_id(value: object) -> str | None:
    """Return a short identifier safe for log fields, or omit it."""
    if isinstance(value, str) and SAFE_DEVICE_ID.fullmatch(value):
        return value
    return None


def configure_logging() -> None:
    """Configure JSON output once for application loggers only."""
    application_logger = logging.getLogger("app")
    if getattr(application_logger, "_netpulse_configured", False):
        return

    timestamp = structlog.processors.TimeStamper(fmt="iso", utc=True)
    formatter = ProcessorFormatter(
        foreign_pre_chain=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            timestamp,
            redact_sensitive_fields,
        ],
        processors=[
            ProcessorFormatter.remove_processors_meta,
            structlog.processors.format_exc_info,
            redact_exception_message,
            structlog.processors.JSONRenderer(),
        ],
    )
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    handler._netpulse_structlog_handler = True  # type: ignore[attr-defined]
    application_logger.addHandler(handler)
    application_logger.setLevel(logging.INFO)
    application_logger.propagate = False
    application_logger._netpulse_configured = True  # type: ignore[attr-defined]

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            timestamp,
            redact_sensitive_fields,
            ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
