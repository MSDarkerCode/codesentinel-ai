"""Response models shared by every route (packages/contracts/ml.yaml, snake_case)."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

ErrorCode = Literal[
    "VALIDATION_ERROR",
    "MALFORMED_JSON",
    "UNAUTHENTICATED",
    "NOT_FOUND",
    "PAYLOAD_TOO_LARGE",
    "UNSUPPORTED_LANGUAGE",
    "LANGUAGE_AMBIGUOUS",
    "PARSE_ERROR",
    "INTERNAL",
    "MODELS_NOT_READY",
    "ML_OVERLOADED",
]


class ErrorBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ErrorCode
    message: str
    details: dict[str, Any] | None = None
    retryable: bool
    request_id: str


class ErrorEnvelope(BaseModel):
    """ERROR_HANDLING §2 envelope with the ML service's snake_case request_id (SV-5)."""

    model_config = ConfigDict(extra="forbid")

    error: ErrorBody


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"


class NotReadyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["loading", "failed"]
    reason: str
