"""Service settings from the environment (MODEL_SERVING §8).

The app refuses to start on invalid values.
"""

from typing import Literal

from pydantic import Field, SecretStr, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# HS256 keys shorter than the hash output weaken the signature (RFC 7518 §3.2).
MIN_KEY_LENGTH = 32


class Settings(BaseSettings):
    """Environment variables only; no .env file is read."""

    model_config = SettingsConfigDict(frozen=True, extra="ignore")

    app_env: Literal["local", "test", "preview", "staging", "prod"] = "local"
    log_level: Literal["debug", "info", "warn", "error"] = "info"
    ml_service_jwt_key: SecretStr = Field(min_length=MIN_KEY_LENGTH)
    ml_service_jwt_key_prev: SecretStr | None = Field(default=None, min_length=MIN_KEY_LENGTH)

    @field_validator("ml_service_jwt_key_prev", mode="before")
    @classmethod
    def _empty_is_unset(cls, value: object) -> object:
        return None if value == "" else value

    @model_validator(mode="after")
    def _previous_key_differs(self) -> "Settings":
        previous = self.ml_service_jwt_key_prev
        if previous is not None and previous.get_secret_value() == (
            self.ml_service_jwt_key.get_secret_value()
        ):
            # A rotation mistake: the "previous" key would add nothing.
            raise ValueError("ML_SERVICE_JWT_KEY_PREV must differ from ML_SERVICE_JWT_KEY")
        return self


class SettingsError(RuntimeError):
    """Invalid configuration. The message names fields and problems, never the values."""


def load_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        problems = ", ".join(
            f"{'.'.join(str(part) for part in err['loc']).upper()}: {err['type']}"
            for err in exc.errors(include_input=False, include_url=False)
        )
        raise SettingsError(f"Invalid ML service configuration ({problems})") from None
