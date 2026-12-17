"""Task acceptance "requests without a valid service JWT get 401" (AUTH-24, NFR-SEC-03, AUTH-22)."""

import time
from collections.abc import Callable

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.security import ALGORITHM, AUDIENCE, ISSUER, mint_service_token
from tests.conftest import FAKE_KEY, FAKE_PREV_KEY, LogCapture

WRONG_KEY = "fake-test-key-not-known-to-the-service-0000"


def _claims_without(claim: str) -> str:
    now = int(time.time())
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": "gateway-api", "iat": now, "exp": now + 60}
    del claims[claim]
    return jwt.encode(claims, FAKE_KEY, algorithm=ALGORITHM)


def _unsigned() -> str:
    now = int(time.time())
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": "gateway-api", "iat": now, "exp": now + 60}
    return jwt.encode(claims, key=None, algorithm="none")


def _string_times() -> str:
    # Correctly signed, but iat/exp are numeric strings: PyJWT accepts them; the lifetime
    # check must answer 401, not crash.
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "gateway-api",
        "iat": str(now),
        "exp": str(now + 30),
    }
    return jwt.encode(claims, FAKE_KEY, algorithm=ALGORITHM)


BAD_AUTHORIZATION: dict[str, Callable[[], str | None]] = {
    "missing header": lambda: None,
    "not a bearer scheme": lambda: f"Basic {mint_service_token(FAKE_KEY)}",
    "empty bearer": lambda: "Bearer ",
    "not a JWT": lambda: "Bearer not-a-jwt",
    "unknown key": lambda: f"Bearer {mint_service_token(WRONG_KEY)}",
    "wrong audience": lambda: f"Bearer {mint_service_token(FAKE_KEY, aud='ml')}",
    "wrong issuer": lambda: f"Bearer {mint_service_token(FAKE_KEY, iss='someone-else')}",
    "expired beyond leeway": lambda: (
        f"Bearer {mint_service_token(FAKE_KEY, now=time.time() - 120)}"
    ),
    "lifetime over 60 s": lambda: f"Bearer {mint_service_token(FAKE_KEY, lifetime_s=3600)}",
    "alg none": lambda: f"Bearer {_unsigned()}",
    "other HMAC algorithm": lambda: (
        "Bearer "
        + jwt.encode(
            {"iss": ISSUER, "aud": AUDIENCE, "sub": "x", "iat": 1, "exp": 2**31},
            FAKE_KEY,
            algorithm="HS512",
        )
    ),
    "missing sub": lambda: f"Bearer {_claims_without('sub')}",
    "missing iat": lambda: f"Bearer {_claims_without('iat')}",
    "missing exp": lambda: f"Bearer {_claims_without('exp')}",
    "unknown subject": lambda: f"Bearer {mint_service_token(FAKE_KEY, subject='someone')}",
    "string iat and exp": lambda: f"Bearer {_string_times()}",
}


# The HS512 case signs with a key shorter than SHA-512 wants; PyJWT warns, which is expected here.
@pytest.mark.filterwarnings("ignore::jwt.warnings.InsecureKeyLengthWarning")
@pytest.mark.parametrize("case", list(BAD_AUTHORIZATION))
def test_auth_24_invalid_service_jwt_gets_401(
    client: TestClient, logs: LogCapture, case: str
) -> None:
    value = BAD_AUTHORIZATION[case]()
    headers = {} if value is None else {"Authorization": value}
    response = client.get("/v1/models", headers=headers)
    assert response.status_code == 401
    error = response.json()["error"]
    assert error["code"] == "UNAUTHENTICATED"
    assert error["retryable"] is False
    assert error["request_id"] == response.headers["X-Request-Id"]
    assert logs.events("auth_failed")


def test_auth_24_valid_service_jwt_passes_auth(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    # Past auth, the route answers MODELS_NOT_READY until a model set exists (T-MLS-004).
    response = client.get("/v1/models", headers=auth_headers)
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "MODELS_NOT_READY"
    assert error["retryable"] is True
    assert error["details"] == {"reason": "no_model_set"}


def test_auth_22_token_signed_with_previous_key_is_accepted_during_rotation(
    client: TestClient,
) -> None:
    headers = {
        "Authorization": f"Bearer {mint_service_token(FAKE_PREV_KEY, subject='gateway-worker')}"
    }
    assert client.get("/v1/models", headers=headers).status_code == 503


def test_expiry_within_the_10_s_leeway_is_accepted(client: TestClient) -> None:
    token = mint_service_token(FAKE_KEY, now=time.time() - 65)
    response = client.get("/v1/models", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 503


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("unknown key", "bad_sig"),
        ("wrong audience", "wrong_aud"),
        ("wrong issuer", "wrong_iss"),
        ("expired beyond leeway", "expired"),
        ("missing sub", "missing_claim"),
        ("lifetime over 60 s", "lifetime_too_long"),
        ("unknown subject", "bad_subject"),
        ("string iat and exp", "bad_claims"),
        ("missing header", "missing_bearer"),
    ],
)
def test_auth_failed_reasons_use_the_logging_vocabulary(
    client: TestClient, logs: LogCapture, case: str, reason: str
) -> None:
    value = BAD_AUTHORIZATION[case]()
    client.get("/v1/models", headers={} if value is None else {"Authorization": value})
    assert [line["reason"] for line in logs.events("auth_failed")] == [reason]


def test_auth_24_openapi_document_requires_the_service_jwt(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    assert client.get("/v1/openapi.json").status_code == 401
    response = client.get("/v1/openapi.json", headers=auth_headers)
    assert response.status_code == 200
    assert "/v1/openapi.json" in response.json()["paths"]


def test_probes_need_no_token(client: TestClient) -> None:
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 503
