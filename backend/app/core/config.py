from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables (and `.env` in development)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://localhost:5432/adaptive_study_os"

    # Comma-separated list of origins allowed to call the API directly from a browser.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    # Session cookie
    session_cookie_name: str = "aso_session"
    session_ttl_hours: int = 24 * 14
    session_cookie_secure: bool = False

    # Rate limiting for auth endpoints (per client IP, fixed window)
    auth_rate_limit_attempts: int = 10
    auth_rate_limit_window_seconds: int = 60

    # Proxies (e.g. the Next.js server) whose X-Forwarded-For header is trusted to identify the
    # real client. Comma-separated IPs or CIDR ranges.
    trusted_proxies: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["127.0.0.1/32", "::1/128"]
    )

    # External providers. "mock" is always available; others need credentials.
    llm_provider: Literal["mock", "anthropic"] = "mock"
    anthropic_api_key: str | None = None
    llm_model: str = "claude-sonnet-5-5"

    video_search_provider: Literal["mock", "youtube"] = "mock"
    youtube_api_key: str | None = None

    question_provider: Literal["seeded", "llm"] = "seeded"

    provider_timeout_seconds: float = 15.0

    @field_validator("cors_origins", "trusted_proxies", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
