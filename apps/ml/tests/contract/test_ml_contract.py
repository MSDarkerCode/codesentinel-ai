"""AC-F11-4 for the ML service: every route is documented in ml.yaml and responses match it."""

from typing import get_args

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.security import mint_service_token
from app.schemas.common import ErrorCode
from tests.conftest import FAKE_KEY
from tests.contract.ml_contract import (
    component_errors,
    documented_operations,
    load_contract,
    response_errors,
)


def test_ac_f11_4_no_undocumented_route(app: FastAPI) -> None:
    implemented = {
        (method, path) for path, item in app.openapi()["paths"].items() for method in item
    }
    assert implemented, "the app exposes no routes"
    assert implemented <= documented_operations()


def test_error_codes_match_the_contract() -> None:
    contract_codes = load_contract()["components"]["schemas"]["ErrorCode"]["enum"]
    assert sorted(get_args(ErrorCode)) == sorted(contract_codes)


VALID = "valid"
ANONYMOUS = "anonymous"


@pytest.mark.parametrize(
    ("method", "path", "auth", "status"),
    [
        ("get", "/healthz", ANONYMOUS, 200),
        ("get", "/readyz", ANONYMOUS, 503),
        ("get", "/v1/models", ANONYMOUS, 401),
        ("get", "/v1/models", VALID, 503),
        ("get", "/v1/openapi.json", ANONYMOUS, 401),
        ("get", "/v1/openapi.json", VALID, 200),
    ],
)
def test_responses_match_ml_yaml(
    client: TestClient, method: str, path: str, auth: str, status: int
) -> None:
    headers = {"Authorization": f"Bearer {mint_service_token(FAKE_KEY)}"} if auth == VALID else {}
    response = client.request(method.upper(), path, headers=headers)
    assert response.status_code == status
    assert response_errors(method, path, status, response.json()) == []


def test_not_found_matches_the_error_envelope(client: TestClient) -> None:
    response = client.get("/v1/unknown")
    assert response.status_code == 404
    assert component_errors("ErrorEnvelope", response.json()) == []


def test_contract_check_rejects_a_wrong_body() -> None:
    assert response_errors("get", "/readyz", 503, {"status": "ready"})
    assert component_errors("ErrorEnvelope", {"error": {"code": "NOPE"}})
