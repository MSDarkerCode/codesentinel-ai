"""Model-set readiness (MODEL_SERVING §2).

Until the registry lands (T-MLS-004) no model set can load, so the service reports
`failed / no_model_set`: `/readyz` answers 503 and every `/v1/*` route answers 503 MODELS_NOT_READY.
"""

from dataclasses import dataclass
from typing import Literal

from fastapi import Request

from app.core.errors import MLError


@dataclass(frozen=True)
class ModelState:
    status: Literal["loading", "failed"]
    reason: str


STARTING = ModelState("loading", "starting")
NO_MODEL_SET = ModelState("failed", "no_model_set")


def models_not_ready(state: ModelState) -> MLError:
    return MLError(
        "MODELS_NOT_READY",
        503,
        "Models are not loaded yet.",
        details={"reason": state.reason},
        retryable=True,
    )


async def require_models_ready(request: Request) -> None:
    """Router dependency for every /v1 route; runs after the service JWT check.

    Every ModelState is a not-ready state until T-MLS-004 adds `ready`, so this always answers 503.
    """
    state: ModelState = request.app.state.model_state
    raise models_not_ready(state)
