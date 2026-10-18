"""Chooses provider implementations from settings, falling back to mock/seeded ones.

A fallback is never silent: it is logged at startup and reported by `GET /providers/status`.
"""

import logging
from dataclasses import dataclass
from functools import lru_cache

from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.providers.llm import (
    AnthropicLLMProvider,
    LLMProvider,
    MockLLMProvider,
    OpenRouterLLMProvider,
)
from app.providers.questions import QuestionProvider, SeededQuestionProvider
from app.providers.video_search import MockVideoSearchProvider, VideoSearchProvider
from app.providers.youtube import YouTubeSearchProvider

logger = logging.getLogger("app.providers")


class ProviderStatus(BaseModel):
    kind: str  # "llm" | "video_search" | "questions"
    requested: str
    active: str
    is_mock: bool
    fallback_reason: str | None = None


@dataclass(frozen=True)
class Providers:
    llm: LLMProvider
    video_search: VideoSearchProvider
    questions: QuestionProvider
    statuses: list[ProviderStatus]


def build_providers(settings: Settings) -> Providers:
    statuses: list[ProviderStatus] = []

    def record(kind: str, requested: str, provider, reason: str | None) -> None:
        status = ProviderStatus(
            kind=kind,
            requested=requested,
            active=provider.name,
            is_mock=provider.is_mock,
            fallback_reason=reason,
        )
        if reason:
            logger.warning("provider fallback", extra=status.model_dump())
        statuses.append(status)

    # LLM
    llm: LLMProvider = MockLLMProvider()
    llm_reason = None
    if settings.llm_provider == "openrouter":
        if settings.openrouter_api_key:
            llm = OpenRouterLLMProvider(
                settings.openrouter_api_key, settings.llm_model, settings.llm_timeout_seconds
            )
        else:
            llm_reason = "OPENROUTER_API_KEY is not set"
    elif settings.llm_provider == "anthropic":
        if settings.anthropic_api_key:
            llm = AnthropicLLMProvider(
                settings.anthropic_api_key, settings.llm_model, settings.llm_timeout_seconds
            )
        else:
            llm_reason = "ANTHROPIC_API_KEY is not set"
    record("llm", settings.llm_provider, llm, llm_reason)

    # Video search
    video: VideoSearchProvider = MockVideoSearchProvider()
    video_reason = None
    if settings.video_search_provider == "youtube":
        if settings.youtube_api_key:
            video = YouTubeSearchProvider(
                settings.youtube_api_key, settings.provider_timeout_seconds
            )
        else:
            video_reason = "YOUTUBE_API_KEY is not set"
    record("video_search", settings.video_search_provider, video, video_reason)

    # Questions
    questions: QuestionProvider = SeededQuestionProvider()
    q_reason = None
    if settings.question_provider == "llm" and llm.is_mock:
        q_reason = "LLM question generation needs a configured LLM provider; using the seeded bank"
    record("questions", settings.question_provider, questions, q_reason)

    return Providers(llm=llm, video_search=video, questions=questions, statuses=statuses)


@lru_cache
def get_providers() -> Providers:
    return build_providers(get_settings())
