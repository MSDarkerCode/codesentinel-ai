"""structlog JSON logs (LOGGING_MONITORING §3): one object per line, standard fields, redaction.

User code, tokens and bodies never reach a log line (UCH-3, MA-5). Handlers log sizes and counts,
never values; the redaction processor is the second line of defence for keys that slip through.
"""

import logging
import sys
import traceback
from collections.abc import Mapping, MutableMapping
from importlib.metadata import PackageNotFoundError, version
from typing import Any, TextIO, get_args

import structlog
from structlog.typing import EventDict, Processor, WrappedLogger

from app.core.config import Settings
from app.schemas.common import ErrorCode

SERVICE_NAME = "ml"
REDACTED = "[REDACTED]"
# Keys whose values may hold code, credentials or request bodies (LOGGING_MONITORING §3.4):
# exact names, plus fragments that mark a credential anywhere in a key (e.g. "apiKey", "jwtToken").
SENSITIVE_KEYS = frozenset(
    {"code", "content", "patch", "snippet", "body", "query", "source", "headers", "st"}
)
SENSITIVE_FRAGMENTS = (
    "authorization",
    "cookie",
    "token",
    "secret",
    "password",
    "passwd",
    "key",
    "jwt",
)
# Stdlib loggers of the ASGI server, rendered as JSON like our own; the access log is replaced by
# request_completed, which logs the route template instead of the raw path and query string.
SERVER_LOGGERS = ("uvicorn", "uvicorn.error", "gunicorn.error")
ACCESS_LOGGERS = ("uvicorn.access", "gunicorn.access")
# `code` on request_failed lines is the error code (LOGGING_MONITORING §3.5); any other
# value under a `code` key is treated as source code.
ERROR_CODES = frozenset(get_args(ErrorCode))
_LEVELS = {"debug": logging.DEBUG, "info": logging.INFO, "warn": logging.WARNING}


def service_version() -> str:
    try:
        return version("codesentinel-ml")
    except PackageNotFoundError:
        return "0.0.0"


def _is_sensitive(key: object, value: object) -> bool:
    name = str(key).lower()
    if name == "code" and isinstance(value, str) and value in ERROR_CODES:
        return False
    return name in SENSITIVE_KEYS or any(fragment in name for fragment in SENSITIVE_FRAGMENTS)


def _redact(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            key: REDACTED if _is_sensitive(key, item) else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple):
        return [_redact(item) for item in value]
    return value


def redact_sensitive(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    redacted: EventDict = _redact(event_dict)
    return redacted


def _static_fields(env: str) -> Processor:
    fields = {"service": SERVICE_NAME, "env": env, "version": service_version()}

    def add(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
        for key, value in fields.items():
            event_dict.setdefault(key, value)
        return event_dict

    return add


def _level_names(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    if event_dict.get("level") == "warning":
        event_dict["level"] = "warn"
    return event_dict


def _error_fields(_logger: WrappedLogger, _method: str, event_dict: EventDict) -> EventDict:
    """err.type always; err.stack (frames only) at error level (LOGGING_MONITORING §3.2).

    The exception message is left out: it may quote input.
    """
    exc_info = event_dict.pop("exc_info", None)
    with_stack = event_dict.get("level") == "error"
    if exc_info is True:
        exc_info = sys.exc_info()
    if isinstance(exc_info, BaseException):
        exc_info = (type(exc_info), exc_info, exc_info.__traceback__)
    if isinstance(exc_info, tuple) and exc_info[0] is not None:
        err: MutableMapping[str, Any] = dict(event_dict.get("err") or {})
        err["type"] = exc_info[0].__name__
        if with_stack:
            err["stack"] = "".join(traceback.format_tb(exc_info[2]))
        event_dict["err"] = err
    return event_dict


def _processors(settings: Settings) -> list[Processor]:
    return [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        _level_names,
        structlog.processors.TimeStamper(fmt="iso", utc=True, key="ts"),
        _static_fields(settings.app_env),
        _error_fields,
        redact_sensitive,
        structlog.processors.EventRenamer("msg"),
    ]


def _configure_server_loggers(settings: Settings, stream: TextIO, level: int) -> None:
    handler = logging.StreamHandler(stream)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            processor=structlog.processors.JSONRenderer(),
            foreign_pre_chain=_processors(settings),
        )
    )
    for name in SERVER_LOGGERS:
        server_logger = logging.getLogger(name)
        server_logger.handlers = [handler]
        server_logger.setLevel(level)
        server_logger.propagate = False
    for name in ACCESS_LOGGERS:
        access_logger = logging.getLogger(name)
        access_logger.handlers = []
        access_logger.propagate = False
        access_logger.disabled = True


def configure_logging(settings: Settings, stream: TextIO | None = None) -> None:
    level = _LEVELS.get(settings.log_level, logging.ERROR)
    target = stream or sys.stdout
    structlog.configure(
        processors=[*_processors(settings), structlog.processors.JSONRenderer()],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.WriteLoggerFactory(file=target),
        cache_logger_on_first_use=False,
    )
    _configure_server_loggers(settings, target, level)
