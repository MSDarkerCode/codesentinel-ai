"""GET /v1/openapi.json: the service's generated OpenAPI document (MODEL_SERVING §2).

Like every /v1 route it requires the service JWT (MODEL_SERVING §6); it does not wait for models,
so contract checks can read it while the service is loading. Documented in ml.yaml.
"""

from typing import Any

from fastapi import APIRouter, Depends, Request

from app.core.security import require_service_jwt

router = APIRouter(dependencies=[Depends(require_service_jwt)])


@router.get("/v1/openapi.json", tags=["operational"])
async def openapi_document(request: Request) -> dict[str, Any]:
    document: dict[str, Any] = request.app.openapi()
    return document
