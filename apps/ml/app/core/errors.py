"""Error envelope and exception handlers (ERROR_HANDLING §4.4, MODEL_SERVING SV-5).

Responses never carry stack traces, request values or internal messages.
"""

import re
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import Scope

from app.schemas.common import ErrorBody, ErrorCode, ErrorEnvelope

UNKNOWN_REQUEST_ID = "unknown"
# Path segments come from the schema or the caller (unknown dict keys); caller text is masked.
_SAFE_SEGMENT = re.compile(r"^[A-Za-z0-9_]{1,64}$")


class MLError(Exception):
    def __init__(
        self,
        code: ErrorCode,
        status: int,
        message: str,
        *,
        details: dict[str, Any] | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(code)
        self.code: ErrorCode = code
        self.status = status
        self.message = message
        self.details = details
        self.retryable = retryable


def internal_error() -> MLError:
    return MLError("INTERNAL", 500, "Internal error", retryable=True)


def request_id_of(scope: Scope) -> str:
    state = scope.get("state") or {}
    value = state.get("request_id")
    return value if isinstance(value, str) else UNKNOWN_REQUEST_ID


def error_response(exc: MLError, scope: Scope) -> JSONResponse:
    """Builds the envelope and records the code for the request log line."""
    scope.setdefault("state", {})["error_code"] = exc.code
    envelope = ErrorEnvelope(
        error=ErrorBody(
            code=exc.code,
            message=exc.message,
            details=exc.details,
            retryable=exc.retryable,
            request_id=request_id_of(scope),
        )
    )
    return JSONResponse(status_code=exc.status, content=envelope.model_dump(exclude_none=True))


def _field_problems(exc: RequestValidationError) -> list[dict[str, str]]:
    """Path and issue type per problem; the rejected input is never echoed."""
    problems = []
    for err in exc.errors():
        loc = [
            str(part) if _SAFE_SEGMENT.fullmatch(str(part)) else "*"
            for part in err.get("loc", ())
            if part != "body"
        ]
        problems.append({"path": ".".join(loc), "issue": str(err.get("type", "invalid"))})
    return problems


def _from_validation(exc: RequestValidationError) -> MLError:
    if any(err.get("type") == "json_invalid" for err in exc.errors()):
        return MLError("MALFORMED_JSON", 400, "The request could not be read.")
    return MLError(
        "VALIDATION_ERROR", 400, "Invalid request", details={"fields": _field_problems(exc)}
    )


def _from_http(exc: StarletteHTTPException) -> MLError:
    # Unknown routes and methods both answer 404: the catalogue has no 405 code.
    if exc.status_code in (404, 405):
        return MLError("NOT_FOUND", 404, "Not found.")
    if exc.status_code == 401:
        return MLError("UNAUTHENTICATED", 401, "Invalid service token.")
    if exc.status_code == 413:
        return MLError("PAYLOAD_TOO_LARGE", 413, "Request too large.")
    if exc.status_code < 500:
        return MLError("VALIDATION_ERROR", 400, "Invalid request")
    return internal_error()


def to_ml_error(exc: Exception) -> MLError:
    if isinstance(exc, MLError):
        return exc
    if isinstance(exc, RequestValidationError):
        return _from_validation(exc)
    if isinstance(exc, StarletteHTTPException):
        return _from_http(exc)
    return internal_error()


async def _handle(request: Request, exc: Exception) -> JSONResponse:
    return error_response(to_ml_error(exc), request.scope)


def register_error_handlers(app: FastAPI) -> None:
    """Unhandled exceptions are answered by RequestContextMiddleware, which also logs them."""
    for exc_type in (MLError, RequestValidationError, StarletteHTTPException):
        app.add_exception_handler(exc_type, _handle)
