"""GET /v1/models (API_SPECIFICATION §8.4).

Not reachable yet: the router's readiness dependency answers 503 MODELS_NOT_READY until the model
registry exists. T-MLS-004 replaces this body with the ModelsResponse from the loaded manifest.
"""

from fastapi import APIRouter

from app.core.errors import internal_error
from app.schemas.common import ErrorEnvelope

router = APIRouter(tags=["models"])


@router.get("/v1/models", responses={401: {"model": ErrorEnvelope}, 503: {"model": ErrorEnvelope}})
async def list_models() -> None:
    raise internal_error()
