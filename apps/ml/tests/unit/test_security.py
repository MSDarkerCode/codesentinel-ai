"""ServiceJwtVerifier and the dev-token helper (AUTH-22, MODEL_SERVING §6)."""

import time

import jwt
import pytest

from app.core.errors import MLError
from app.core.security import (
    AUDIENCE,
    ISSUER,
    MAX_LIFETIME_S,
    ServiceJwtVerifier,
    main,
    mint_service_token,
)
from tests.conftest import FAKE_KEY, FAKE_PREV_KEY, make_settings


def test_minted_token_carries_the_gateway_claims() -> None:
    claims = ServiceJwtVerifier([FAKE_KEY]).verify(mint_service_token(FAKE_KEY, now=time.time()))
    assert claims["iss"] == ISSUER
    assert claims["aud"] == AUDIENCE
    assert claims["sub"] == "gateway-api"
    assert claims["exp"] - claims["iat"] == MAX_LIFETIME_S


def test_auth_22_previous_key_is_rejected_once_removed() -> None:
    token = mint_service_token(FAKE_PREV_KEY)
    assert ServiceJwtVerifier([FAKE_KEY, FAKE_PREV_KEY]).verify(token)["sub"] == "gateway-api"
    with pytest.raises(MLError) as rejected:
        ServiceJwtVerifier([FAKE_KEY]).verify(token)
    assert rejected.value.code == "UNAUTHENTICATED"


def test_verifier_from_settings_uses_the_previous_key_only_when_set() -> None:
    token = mint_service_token(FAKE_PREV_KEY)
    assert ServiceJwtVerifier.from_settings(make_settings()).verify(token)
    with pytest.raises(MLError):
        ServiceJwtVerifier.from_settings(make_settings(ml_service_jwt_key_prev=None)).verify(token)


def test_lifetime_of_exactly_60_s_is_accepted_and_61_s_rejected() -> None:
    verifier = ServiceJwtVerifier([FAKE_KEY])
    assert verifier.verify(mint_service_token(FAKE_KEY, lifetime_s=60))
    with pytest.raises(MLError):
        verifier.verify(mint_service_token(FAKE_KEY, lifetime_s=61))


def test_token_issued_in_the_future_beyond_leeway_is_rejected() -> None:
    with pytest.raises(MLError):
        ServiceJwtVerifier([FAKE_KEY]).verify(mint_service_token(FAKE_KEY, now=time.time() + 120))


def test_verifier_needs_a_key() -> None:
    with pytest.raises(ValueError, match="key"):
        ServiceJwtVerifier([])


def test_dev_token_cli_prints_a_valid_token(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ML_SERVICE_JWT_KEY", FAKE_KEY)
    monkeypatch.setenv("APP_ENV", "local")
    assert main(["--dev-token"]) == 0
    token = capsys.readouterr().out.strip()
    assert jwt.decode(token, FAKE_KEY, algorithms=["HS256"], audience=AUDIENCE)["iss"] == ISSUER


@pytest.mark.parametrize("env", ["preview", "staging", "prod"])
def test_dev_token_cli_refuses_outside_local_and_test(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], env: str
) -> None:
    monkeypatch.setenv("ML_SERVICE_JWT_KEY", FAKE_KEY)
    monkeypatch.setenv("APP_ENV", env)
    assert main(["--dev-token"]) == 1
    assert capsys.readouterr().out == ""
