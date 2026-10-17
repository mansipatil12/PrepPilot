from abc import ABC, abstractmethod
from datetime import datetime

from pydantic import BaseModel, Field

from app.providers.base import Provenance


class VideoSearchQuery(BaseModel):
    topic: str
    subject: str | None = None
    academic_level: str | None = None
    language: str = "en"
    max_results: int = Field(default=5, ge=1, le=25)


class VideoCandidate(BaseModel):
    # `video_id` and `url` are None for mock placeholders: we never invent real-looking URLs.
    video_id: str | None
    url: str | None
    title: str
    channel: str | None = None
    description: str | None = None
    duration_seconds: int | None = None
    published_at: datetime | None = None
    language: str | None = None
    view_count: int | None = None
    live: bool = False
    provenance: Provenance


class VideoSearchResult(BaseModel):
    provider: str
    provenance: Provenance
    candidates: list[VideoCandidate]
    # Human-readable caveat shown alongside results (e.g. "mock data", "ranked on metadata only").
    notice: str | None = None


class VideoSearchProvider(ABC):
    name: str
    is_mock: bool

    @abstractmethod
    def search(self, query: VideoSearchQuery) -> VideoSearchResult: ...


class MockVideoSearchProvider(VideoSearchProvider):
    name = "mock-video-search"
    is_mock = True

    def search(self, query: VideoSearchQuery) -> VideoSearchResult:
        count = min(query.max_results, 3)
        candidates = [
            VideoCandidate(
                video_id=None,
                url=None,
                title=f"[Mock placeholder {i}] {query.topic}",
                channel=None,
                description="Placeholder result. No real search was performed.",
                provenance=Provenance.MOCK,
            )
            for i in range(1, count + 1)
        ]
        return VideoSearchResult(
            provider=self.name,
            provenance=Provenance.MOCK,
            candidates=candidates,
            notice=(
                "Video search is not configured, so these are placeholders, not real videos. "
                "Set VIDEO_SEARCH_PROVIDER=youtube and YOUTUBE_API_KEY to enable real search."
            ),
        )
