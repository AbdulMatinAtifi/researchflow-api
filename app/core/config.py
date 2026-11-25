"""Environment-based application settings."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings loaded from environment variables and an optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="RESEARCHFLOW_",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "ResearchFlow API"
    app_version: str = "1.0.0"
    environment: str = "development"
    app_env: str | None = Field(default=None, validation_alias="APP_ENV")
    debug: bool = False
    database_url: str = "sqlite:///./researchflow.db"
    test_database_url: str | None = None
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Return a cached settings instance for the current process."""
    return Settings()
