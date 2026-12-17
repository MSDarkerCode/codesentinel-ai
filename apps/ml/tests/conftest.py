"""Shared fixtures. Keys are obviously fake test values; no environment or .env file is read."""

import io
import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.core.logging import configure_logging
from app.core.security import mint_service_token
from app.main import create_app

FAKE_KEY = "fake-test-key-ml-service-current-000000000"
FAKE_PREV_KEY = "fake-test-key-ml-service-previous-00000000"


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "app_env": "test",
        "log_level": "debug",
        "ml_service_jwt_key": SecretStr(FAKE_KEY),
        "ml_service_jwt_key_prev": SecretStr(FAKE_PREV_KEY),
        **overrides,
    }
    return Settings(**values)


class LogCapture:
    def __init__(self) -> None:
        self.buffer = io.StringIO()

    @property
    def text(self) -> str:
        return self.buffer.getvalue()

    def records(self) -> list[dict[str, Any]]:
        return [json.loads(line) for line in self.text.splitlines() if line.strip()]

    def events(self, msg: str) -> list[dict[str, Any]]:
        return [record for record in self.records() if record.get("msg") == msg]


@pytest.fixture
def settings() -> Settings:
    return make_settings()


@pytest.fixture
def logs(settings: Settings) -> LogCapture:
    capture = LogCapture()
    configure_logging(settings, stream=capture.buffer)
    return capture


@pytest.fixture
def app(settings: Settings, logs: LogCapture) -> FastAPI:
    application = create_app(settings)
    # create_app configures stdout logging; send it back to the capture buffer.
    configure_logging(settings, stream=logs.buffer)
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {mint_service_token(FAKE_KEY)}"}
