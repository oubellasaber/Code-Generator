"""Centralized application configuration.

All values are read from environment variables (and the backend/.env file).
Nothing security-sensitive is hardcoded in the source code anymore.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"

logger = logging.getLogger(__name__)

# Values that must never be accepted as a real JWT signing key.
_INSECURE_SECRETS = {
    "",
    "changeme",
    "secret",
    "your-secret-key",
    "your-secret-key-here-change-in-production",
    "your-secret-key-for-jwt-change-this-in-production",
}

# Deterministic fallback so that development servers can restart without
# invalidating tokens. It is explicitly rejected in production.
_DEV_FALLBACK_SECRET = "dev-only-insecure-secret-key-change-me-now"


class Settings(BaseSettings):
    """Typed application settings loaded from the environment."""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---------------------------------------------------------------
    # Application
    # ---------------------------------------------------------------
    app_name: str = "AI Code Generator"
    app_env: Literal["development", "testing", "production"] = "development"
    app_version: str = "2.0.0"
    debug: bool = False

    # ---------------------------------------------------------------
    # Security
    # ---------------------------------------------------------------
    secret_key: str = ""
    algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    cors_origins: str = "http://localhost:3000"
    rate_limit_enabled: bool = True
    require_auth_for_tools: bool = False

    # ---------------------------------------------------------------
    # Email Verification & SMTP
    # ---------------------------------------------------------------
    require_email_verification: bool = True
    email_verification_expire_minutes: int = Field(default=15, ge=1, le=1440)
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = "noreply@codegen.local"
    smtp_tls: bool = True

    # ---------------------------------------------------------------
    # Database
    # ---------------------------------------------------------------
    database_url: str = ""
    db_host: str = "localhost"
    db_port: int = Field(default=3306, ge=1, le=65535)
    db_name: str = "codehistory"
    db_user: str = "root"
    db_password: str = ""
    db_echo: bool = False

    # ---------------------------------------------------------------
    # LLM provider
    # ---------------------------------------------------------------
    llm_provider: str = "nvidia"
    nvidia_api_key: str = ""
    nvidia_model: str = "poolside/laguna-xs-2.1"
    nvidia_fallback_models: str = "poolside/laguna-xs-2.1"
    nvidia_timeout_seconds: float = Field(default=25.0, gt=0, le=120)

    # ---------------------------------------------------------------
    # Input limits
    # ---------------------------------------------------------------
    max_prompt_chars: int = Field(default=4000, ge=1, le=50_000)
    max_code_chars: int = Field(default=20_000, ge=1, le=200_000)

    # ---------------------------------------------------------------
    # Runtime behaviour
    # ---------------------------------------------------------------
    validation_mode: Literal["static", "codebert"] = "static"
    auto_create_tables: bool = True

    # ---------------------------------------------------------------
    # Validators / computed values
    # ---------------------------------------------------------------
    @field_validator("secret_key")
    @classmethod
    def _validate_secret_key(cls, value: str, info) -> str:
        env = info.data.get("app_env", "development")
        value = (value or "").strip()

        if value in _INSECURE_SECRETS:
            if env == "production":
                raise ValueError(
                    "SECRET_KEY must be set to a strong, unique value in production."
                )
            logger.warning(
                "SECRET_KEY is missing or insecure; using a development-only fallback. "
                "Set a strong SECRET_KEY in backend/.env before deploying."
            )
            return _DEV_FALLBACK_SECRET

        if env == "production" and len(value) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters in production.")
        return value

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.cors_origins.split(",")]
        origins = [origin for origin in origins if origin]
        return origins or ["http://localhost:3000"]

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        user = quote_plus(self.db_user)
        password = quote_plus(self.db_password)
        return (
            f"mysql+pymysql://{user}:{password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )

    @property
    def nvidia_fallback_models_list(self) -> list[str]:
        models = [model.strip() for model in self.nvidia_fallback_models.split(",")]
        models = [model for model in models if model]
        if self.nvidia_model not in models:
            models.insert(0, self.nvidia_model)
        # Preserve order while removing duplicates.
        return list(dict.fromkeys(models))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings singleton."""
    return Settings()
