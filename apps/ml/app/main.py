"""FastAPI app factory and lifespan (MODEL_SERVING §2).

Run locally: `uv run uvicorn app.main:app --port 8000` with ML_SERVICE_JWT_KEY set.
Settings are read when `app` is first accessed, so importing this module needs no environment.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from app.api import health, v1
from app.core.config import Settings, load_settings
from app.core.context import RequestContextMiddleware
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging, service_version
from app.core.security import ServiceJwtVerifier
from app.models.state import NO_MODEL_SET, STARTING

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # T-MLS-004 loads and verifies the model set here, then warms up (MA-3, MA-4).
    app.state.model_state = NO_MODEL_SET
    log.info("startup", modelState=app.state.model_state.reason)
    yield
    log.info("shutdown")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    configure_logging(settings)
    app = FastAPI(
        title="CodeSentinel AI ML service",
        version=service_version(),
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        # Served by app.api.v1.openapi behind the service JWT, not by FastAPI unauthenticated.
        openapi_url=None,
    )
    app.state.settings = settings
    app.state.jwt_verifier = ServiceJwtVerifier.from_settings(settings)
    app.state.model_state = STARTING
    app.add_middleware(RequestContextMiddleware)
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(v1.router)
    app.include_router(v1.auth_only_router)
    return app


_app: FastAPI | None = None


def __getattr__(name: str) -> FastAPI:
    """`app.main:app` for uvicorn/gunicorn, built on first access (PEP 562)."""
    global _app
    if name != "app":
        raise AttributeError(name)
    if _app is None:
        _app = create_app()
    return _app
