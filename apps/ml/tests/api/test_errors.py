"""API-G-12 for the ML service: every error uses the snake_case envelope.

ERROR_HANDLING §4.4, MODEL_SERVING SV-5.

No stack traces, exception messages or request values reach the response body.
"""

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict

from tests.conftest import LogCapture

LEAKY_DETAIL = "internal-detail-that-must-not-leak"
SUBMITTED_VALUE = "submitted-value-that-must-not-echo"


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    count: int


@pytest.fixture
def probe_client(app: FastAPI) -> Iterator[TestClient]:
    """The real app plus two test-only routes: one that crashes, one with a strict body."""

    async def crash() -> None:
        raise RuntimeError(LEAKY_DETAIL)

    async def echo(body: Body) -> Body:
        return body

    app.add_api_route("/test-only/crash", crash, methods=["GET"])
    app.add_api_route("/test-only/body", echo, methods=["POST"])
    with TestClient(app) as test_client:
        yield test_client


def _error(response_json: dict[str, object]) -> dict[str, object]:
    error = response_json["error"]
    assert isinstance(error, dict)
    return error


def test_unknown_route_is_404_not_found(client: TestClient) -> None:
    response = client.get("/v1/does-not-exist")
    assert response.status_code == 404
    error = _error(response.json())
    assert error == {
        "code": "NOT_FOUND",
        "message": "Not found.",
        "retryable": False,
        "request_id": response.headers["X-Request-Id"],
    }


def test_wrong_method_is_also_404_not_found(client: TestClient) -> None:
    response = client.post("/healthz")
    assert response.status_code == 404
    assert _error(response.json())["code"] == "NOT_FOUND"


def test_unhandled_exception_is_500_internal_without_details(
    probe_client: TestClient, logs: LogCapture
) -> None:
    response = probe_client.get("/test-only/crash")
    assert response.status_code == 500
    error = _error(response.json())
    assert error["code"] == "INTERNAL"
    assert error["retryable"] is True
    assert error["request_id"] == response.headers["X-Request-Id"]
    assert LEAKY_DETAIL not in response.text
    [crash] = logs.events("unhandled_exception")
    assert crash["level"] == "error"
    assert crash["err"]["type"] == "RuntimeError"
    assert "crash" in crash["err"]["stack"]
    assert LEAKY_DETAIL not in logs.text


def test_malformed_json_is_400_malformed_json(probe_client: TestClient) -> None:
    response = probe_client.post(
        "/test-only/body", content=b"{not json", headers={"content-type": "application/json"}
    )
    assert response.status_code == 400
    assert _error(response.json())["code"] == "MALFORMED_JSON"


def test_schema_failure_is_400_with_field_paths_and_no_echo(probe_client: TestClient) -> None:
    response = probe_client.post(
        "/test-only/body", json={"count": SUBMITTED_VALUE, "extra": SUBMITTED_VALUE}
    )
    assert response.status_code == 400
    error = _error(response.json())
    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"] == {
        "fields": [
            {"path": "count", "issue": "int_parsing"},
            {"path": "extra", "issue": "extra_forbidden"},
        ]
    }
    assert SUBMITTED_VALUE not in response.text
