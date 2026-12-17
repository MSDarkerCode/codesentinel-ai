"""Settings fail fast on bad configuration without printing secret values (MODEL_SERVING §8)."""

import pytest

from app.core.config import SettingsError, load_settings
from tests.conftest import FAKE_KEY


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("ML_SERVICE_JWT_KEY", "ML_SERVICE_JWT_KEY_PREV", "APP_ENV", "LOG_LEVEL"):
        monkeypatch.delenv(name, raising=False)


def test_missing_key_stops_startup_and_names_the_variable() -> None:
    with pytest.raises(SettingsError, match="ML_SERVICE_JWT_KEY: missing"):
        load_settings()


def test_short_key_is_rejected_without_echoing_it(monkeypatch: pytest.MonkeyPatch) -> None:
    short = "fake-short-key"
    monkeypatch.setenv("ML_SERVICE_JWT_KEY", short)
    with pytest.raises(SettingsError) as error:
        load_settings()
    assert "ML_SERVICE_JWT_KEY" in str(error.value)
    assert short not in str(error.value)
    assert error.value.__cause__ is None


def test_empty_previous_key_means_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ML_SERVICE_JWT_KEY", FAKE_KEY)
    monkeypatch.setenv("ML_SERVICE_JWT_KEY_PREV", "")
    settings = load_settings()
    assert settings.ml_service_jwt_key_prev is None
    assert settings.app_env == "local"
    assert FAKE_KEY not in repr(settings)


def test_previous_key_equal_to_current_key_is_rejected_without_echoing_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ML_SERVICE_JWT_KEY", FAKE_KEY)
    monkeypatch.setenv("ML_SERVICE_JWT_KEY_PREV", FAKE_KEY)
    with pytest.raises(SettingsError) as error:
        load_settings()
    assert FAKE_KEY not in str(error.value)


def test_unknown_app_env_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ML_SERVICE_JWT_KEY", FAKE_KEY)
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(SettingsError, match="APP_ENV"):
        load_settings()
