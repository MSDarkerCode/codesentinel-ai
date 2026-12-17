"""Request context middleware: request ID, request log line, last-resort error envelope.

Pure ASGI so it sees every response, including unhandled exceptions (ERROR_HANDLING §4.4).
"""

import re
import secrets
import time

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_response, internal_error

REQUEST_ID_HEADER = "X-Request-Id"
# API_SPECIFICATION §2: ≤ 64 characters of [A-Za-z0-9_-].
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

log = structlog.get_logger()


def new_request_id() -> str:
    return f"req_{secrets.token_hex(12)}"


def incoming_request_id(scope: Scope) -> str | None:
    value = Headers(scope=scope).get(REQUEST_ID_HEADER)
    return value if value is not None and REQUEST_ID_PATTERN.fullmatch(value) else None


def _route_template(scope: Scope) -> str:
    # The template, never the raw path: raw paths of unmatched routes are caller-controlled.
    route = scope.get("route")
    path = getattr(route, "path", None)
    return path if isinstance(path, str) else "unmatched"


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = incoming_request_id(scope) or new_request_id()
        scope.setdefault("state", {})["request_id"] = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(requestId=request_id)
        started = time.perf_counter()
        status = 500
        response_started = False

        async def send_with_id(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            log.error("unhandled_exception", exc_info=True)
            if response_started:
                # Too late for an envelope; still log the request as failed, not completed.
                scope.setdefault("state", {})["error_code"] = "INTERNAL"
                raise
            await error_response(internal_error(), scope)(scope, receive, send_with_id)
        finally:
            self._log_request(scope, status, started)
            structlog.contextvars.clear_contextvars()

    @staticmethod
    def _log_request(scope: Scope, status: int, started: float) -> None:
        http = {
            "method": scope["method"],
            "route": _route_template(scope),
            "status": status,
            "durationMs": round((time.perf_counter() - started) * 1000, 1),
        }
        code = (scope.get("state") or {}).get("error_code")
        if code is None:
            # No error envelope was sent: a success, or a probe such as /readyz answering 503.
            log.info("request_completed", http=http)
        elif status >= 500 or code == "INTERNAL":
            # INTERNAL also covers a crash after a 2xx status line was already sent.
            log.error("request_failed", http=http, code=code)
        elif status in (401, 403, 429):
            log.warning("request_failed", http=http, code=code)
        else:
            log.info("request_failed", http=http, code=code)
