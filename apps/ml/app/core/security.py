"""Service JWT verification (AUTHENTICATION_FLOW §5.1, MODEL_SERVING §6, NFR-SEC-03).

The Gateway signs HS256 tokens with iss=codesentinel-gateway, aud=codesentinel-ml and a
lifetime of at most 60 s. The ML service accepts the current key and, during rotation, the
previous one (ENVIRONMENT_CONFIGURATION §5). Every failure is 401 UNAUTHENTICATED.

Dev helper: `uv run python -m app.core.security --dev-token` prints a token signed with
ML_SERVICE_JWT_KEY (refused when APP_ENV is staging or prod).
"""

import argparse
import sys
import time
from collections.abc import Mapping, Sequence
from typing import Any

import jwt
import structlog
from fastapi import Request

from app.core.config import Settings, load_settings
from app.core.errors import MLError

ALGORITHM = "HS256"
AUDIENCE = "codesentinel-ml"
ISSUER = "codesentinel-gateway"
MAX_LIFETIME_S = 60
LEEWAY_S = 10
REQUIRED_CLAIMS = ("exp", "iat", "iss", "aud", "sub")

log = structlog.get_logger()


def unauthenticated() -> MLError:
    return MLError("UNAUTHENTICATED", 401, "Invalid service token.")


class ServiceJwtVerifier:
    def __init__(self, keys: Sequence[str]) -> None:
        if not keys:
            raise ValueError("at least one verification key is required")
        self._keys = tuple(keys)

    @classmethod
    def from_settings(cls, settings: Settings) -> "ServiceJwtVerifier":
        keys = [settings.ml_service_jwt_key.get_secret_value()]
        if settings.ml_service_jwt_key_prev is not None:
            keys.append(settings.ml_service_jwt_key_prev.get_secret_value())
        return cls(keys)

    def verify(self, token: str) -> Mapping[str, Any]:
        """Returns the claims, or raises MLError(UNAUTHENTICATED)."""
        for key in self._keys:
            try:
                claims: dict[str, Any] = jwt.decode(
                    token,
                    key,
                    algorithms=[ALGORITHM],
                    audience=AUDIENCE,
                    issuer=ISSUER,
                    leeway=LEEWAY_S,
                    options={"require": list(REQUIRED_CLAIMS)},
                )
            except jwt.InvalidSignatureError:
                continue
            except jwt.PyJWTError as exc:
                raise self._reject(type(exc).__name__) from None
            if claims["exp"] - claims["iat"] > MAX_LIFETIME_S:
                raise self._reject("lifetime_too_long")
            return claims
        raise self._reject("bad_signature")

    @staticmethod
    def _reject(reason: str) -> MLError:
        log.warning("auth_failed", reason=reason)
        return unauthenticated()


def bearer_token(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token:
        log.warning("auth_failed", reason="missing_bearer")
        raise unauthenticated()
    return token


async def require_service_jwt(request: Request) -> None:
    """Router dependency for every /v1 route."""
    verifier: ServiceJwtVerifier = request.app.state.jwt_verifier
    verifier.verify(bearer_token(request))


def mint_service_token(
    key: str,
    *,
    subject: str = "gateway-api",
    lifetime_s: int = MAX_LIFETIME_S,
    now: float | None = None,
    **extra_claims: Any,
) -> str:
    """Signs a token the way the Gateway does; for tests and local runs only."""
    issued = int(time.time() if now is None else now)
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": subject,
        "iat": issued,
        "exp": issued + lifetime_s,
        **extra_claims,
    }
    return jwt.encode(claims, key, algorithm=ALGORITHM)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.core.security")
    parser.add_argument("--dev-token", action="store_true", help="print a 60 s service token")
    args = parser.parse_args(argv)
    if not args.dev_token:
        parser.print_help()
        return 2
    settings = load_settings()
    if settings.app_env in ("staging", "prod"):
        print("refusing to mint a dev token when APP_ENV is staging or prod", file=sys.stderr)
        return 1
    print(mint_service_token(settings.ml_service_jwt_key.get_secret_value()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
