import os
from typing import Literal
from functools import lru_cache

from pathlib import Path
from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=None,
        extra="forbid",
        hide_input_in_errors=True
)

    app_env: Literal["development", "testing", "production"]
    jwt_secret_key: SecretStr = Field(..., min_length=64)
    access_token_expire_minutes: int = Field(..., gt=0)
    database_url: SecretStr = Field(..., min_length=1)
    gemini_api_key: SecretStr=Field(..., min_length=1)
    gemini_model: str = Field(..., min_length=1)
    cors_origins: list[str] = Field(..., min_length=1)

    log_level: Literal[
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    ] = "INFO"



    debug: bool = False

    @model_validator(mode="after")
    def prevent_debug_in_production(self) -> "Settings":
        if self.app_env == "production" and self.debug:
            raise ValueError("Debug mode cannot be enabled in a production environment.")
        return self

    @model_validator(mode="after")
    def validate_testing_database(self) -> "Settings":
        if self.app_env == "testing":
            try:
                url = make_url(self.database_url.get_secret_value())
            except (ArgumentError, ValueError):
                raise ValueError("Invalid testing database URL.") from None

            if url.get_backend_name() != "postgresql":
                raise ValueError(
                    "Testing environment requires PostgreSQL."
                )

            if url.host != "127.0.0.1":
                raise ValueError("Testing database must be hosted locally.")

            if url.port != 5432:
                raise ValueError("Testing database must use port 5432.")

            if url.database != "spendwise_test":
                raise ValueError("Testing database must use spendwise_test database")

            if url.username != "spendwise_test_user":
                raise ValueError("Testing database must use spendwise_test_user as a user")

            if url.query:
                raise ValueError("Testing database URL must not contain query parameters.")

        return self

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    env = os.getenv("APP_ENV")

    if env == "development":
        return Settings(_env_file=BASE_DIR /".env")
    elif env == "testing":
        return Settings(_env_file=BASE_DIR /".env.test")
    elif env == "production":
        return Settings(_env_file=None)  # Disables dotenv loading
    else:
        raise ValueError(
            f"Invalid or missing APP_ENV: {env!r}. "
            "Expected 'development', 'testing', or 'production'."
        )