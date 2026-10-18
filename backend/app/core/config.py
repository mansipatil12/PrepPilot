from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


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
    llm_provider: Literal["mock", "openrouter", "anthropic"] = "mock"
    openrouter_api_key: str | None = None
    anthropic_api_key: str | None = None
    # Default suits OpenRouter; use e.g. "claude-opus-5-5" with LLM_PROVIDER=anthropic.
    llm_model: str = "nvidia/nemotron-3.5-super-vl:free"

    video_search_provider: Literal["mock", "youtube"] = "mock"
    youtube_api_key: str | None = None

    question_provider: Literal["seeded", "llm"] = "seeded"

    provider_timeout_seconds: float = 15.0
    llm_timeout_seconds: float = 120.0
    youtube_cache_ttl_hours: int = 168

    # Uploaded study materials (SPEC §25).
    materials_dir: str = "var/materials"
    max_upload_mb: int = 10
    max_generation_chars: int = 60_000

    # Tesseract OCR binary for reading photos of handwritten notes (syllabus Unit 3). If it isn't
    # installed, the endpoint returns `ocr_unavailable` instead of failing.
    tesseract_cmd: str = "tesseract"

    # Exam-rescue activation thresholds (SPEC §10) — any one signal recommends recovery mode.
    recovery_overdue_tasks: int = 5  # missed/skipped tasks in the last 7 days
    recovery_workload_ratio: float = 1.0  # required ÷ available minutes before exams
    recovery_exam_window_days: int = 7
    recovery_unprepared_share: float = 0.4  # weak/unassessed share of a subject in that window
    recovery_min_coverage: float = 0.3  # each subject's top topics guaranteed in recovery plans
    # Missed work above this is proposed as a backlog-recovery plan for review instead of
    # being re-planned automatically (SPEC §23).
    backlog_auto_replan_max_minutes: int = 90

    # Evaluation report written by the training pipeline (docs/AI_CONCEPTS_PLAN.md §5.2).
    ml_metrics_path: str = str(BACKEND_DIR / "ml" / "artifacts" / "metrics.json")

    @field_validator("cors_origins", "trusted_proxies", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
