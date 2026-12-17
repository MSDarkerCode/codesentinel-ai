"""The /v1 router. Every route behind it requires the service JWT, then a loaded model set.

Routes declare their full `/v1/...` path and no router sets a prefix: FastAPI reports a route's own
path in the request scope, and the request log uses it as the route template.
"""

from fastapi import APIRouter, Depends

from app.api.v1 import models
from app.core.security import require_service_jwt
from app.models.state import require_models_ready

router = APIRouter(dependencies=[Depends(require_service_jwt), Depends(require_models_ready)])
router.include_router(models.router)
