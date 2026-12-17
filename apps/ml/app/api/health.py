"""Liveness and readiness probes (FR-SYS-01, MODEL_SERVING §7). No auth; no dependency calls."""

from fastapi import APIRouter, Request

from app.models.state import ModelState
from app.schemas.common import HealthResponse, NotReadyResponse

router = APIRouter(tags=["probes"])


@router.get("/healthz", response_model=HealthResponse)
async def healthz() -> HealthResponse:
    """200 while the process and its event loop respond (DOCKER_ARCHITECTURE DK-8 uses this)."""
    return HealthResponse()


@router.get("/readyz", response_model=NotReadyResponse, status_code=503)
async def readyz(request: Request) -> NotReadyResponse:
    """503 until a model set is loaded; T-MLS-004 adds the 200 ready body."""
    state: ModelState = request.app.state.model_state
    return NotReadyResponse(status=state.status, reason=state.reason)
