"""Finding, ranking, caching and attaching learning videos (SPEC §7)."""

import hashlib
import json
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import (
    Chapter,
    LearningResource,
    ResourceSearchCache,
    StudentProfile,
    Subject,
    Topic,
    TopicResource,
)
from app.providers.base import Provenance, ProviderError, guarded_call
from app.providers.registry import Providers
from app.providers.video_search import VideoCandidate, VideoSearchQuery, VideoSearchResult
from app.resources.ranking import NOTICE, rank

LEARNING_SEQUENCE = [
    "Briefly review the prerequisites and what this topic should let you do.",
    "Watch the selected video (pause to note anything unclear).",
    "Take the short comprehension quiz.",
    "Put the screen away and read the textbook section or your notes.",
    "Write a summary or solve problems on paper, without looking anything up.",
    "Take a short recall quiz.",
    "Write down any doubts or mistakes to follow up on.",
]


def _query_key(provider: str, query: VideoSearchQuery) -> str:
    raw = json.dumps({"p": provider, **query.model_dump()}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def search(
    db: Session,
    providers: Providers,
    profile: StudentProfile | None,
    topic: Topic,
    now: datetime,
    limit: int = 5,
) -> dict:
    chapter = db.get(Chapter, topic.chapter_id)
    subject = db.get(Subject, chapter.subject_id)
    level = profile.academic_level if profile else None
    query = VideoSearchQuery(
        topic=topic.name,
        subject=subject.name,
        academic_level=level,
        language=profile.preferred_language if profile else "en",
        max_results=limit,
    )
    provider = providers.video_search
    settings = get_settings()
    cache_hit = False
    error = None
    result: VideoSearchResult | None = None

    if not provider.is_mock:
        key = _query_key(provider.name, query)
        cached = db.scalar(select(ResourceSearchCache).where(ResourceSearchCache.query_key == key))
        fresh = cached and cached.created_at > now - timedelta(
            hours=settings.youtube_cache_ttl_hours
        )
        if fresh:
            result = VideoSearchResult.model_validate(cached.payload)
            cache_hit = True
        else:
            try:
                result = guarded_call(
                    provider.name,
                    "search",
                    lambda: provider.search(query),
                    settings.provider_timeout_seconds,
                )
            except ProviderError as exc:
                error = exc.reason
                if cached:  # stale results beat nothing, and are labelled as cached
                    result = VideoSearchResult.model_validate(cached.payload)
                    cache_hit = True
            if result is not None and not cache_hit:
                if cached is None:
                    cached = ResourceSearchCache(query_key=key, provider=provider.name)
                    db.add(cached)
                cached.query = query.model_dump()
                cached.payload = result.model_dump(mode="json")
                cached.created_at = now
                db.commit()
    else:
        result = provider.search(query)

    if result is None:
        return {
            "provider": provider.name,
            "is_mock": provider.is_mock,
            "cached": False,
            "error": error,
            "notice": "Video search failed, so there are no results right now. "
            f"Nothing was made up in their place. (Reason: {error})",
            "candidates": [],
            "learning_sequence": LEARNING_SEQUENCE,
        }
    session_minutes = profile.session_minutes if profile else 45
    ranked = rank(
        result.candidates, topic.name, subject.name, level, query.language, session_minutes, limit
    )
    notices = [NOTICE]
    if result.notice:
        notices.insert(0, result.notice)
    if cache_hit:
        notices.append("Showing saved search results to stay within the video API's quota.")
    return {
        "provider": provider.name,
        "is_mock": provider.is_mock,
        "cached": cache_hit,
        "error": error,
        "notice": " ".join(notices),
        "candidates": [
            {**r.candidate.model_dump(), "score": r.score, "reasons": r.reasons} for r in ranked
        ],
        "learning_sequence": LEARNING_SEQUENCE,
    }


def select_resource(
    db: Session, topic: Topic, candidate: VideoCandidate, score, reasons
) -> TopicResource:
    if candidate.provenance != Provenance.EXTERNAL or not candidate.video_id or not candidate.url:
        raise AppError(
            422,
            "not_a_real_video",
            "Placeholder results can't be saved. Configure video search to find real videos.",
        )
    resource = db.scalar(
        select(LearningResource).where(
            LearningResource.user_id == topic.user_id,
            LearningResource.provider == "youtube",
            LearningResource.external_id == candidate.video_id,
        )
    )
    if resource is None:
        resource = LearningResource(
            user_id=topic.user_id,
            provider="youtube",
            external_id=candidate.video_id,
            url=candidate.url,
            title=candidate.title[:300],
            channel=candidate.channel,
            description=candidate.description,
            duration_seconds=candidate.duration_seconds,
            published_at=candidate.published_at,
            language=candidate.language,
            provenance=candidate.provenance.value,
            meta={"view_count": candidate.view_count},
        )
        db.add(resource)
        db.flush()
    link = db.scalar(
        select(TopicResource).where(
            TopicResource.topic_id == topic.id, TopicResource.resource_id == resource.id
        )
    )
    if link is None:
        link = TopicResource(
            user_id=topic.user_id,
            topic_id=topic.id,
            resource_id=resource.id,
            rank_score=score,
            rank_reasons=reasons or [],
        )
        db.add(link)
    db.commit()
    return link


def topic_resources(db: Session, topic_id: uuid.UUID) -> list[dict]:
    rows = db.execute(
        select(TopicResource, LearningResource)
        .join(LearningResource, LearningResource.id == TopicResource.resource_id)
        .where(TopicResource.topic_id == topic_id)
        .order_by(TopicResource.selected_at)
    ).all()
    return [resource_out(r, link) for link, r in rows]


def resource_out(r: LearningResource, link: TopicResource | None = None) -> dict:
    return {
        "id": r.id,
        "link_id": link.id if link else None,
        "provider": r.provider,
        "video_id": r.external_id,
        "url": r.url,
        "embed_url": f"https://www.youtube-nocookie.com/embed/{r.external_id}",
        "title": r.title,
        "channel": r.channel,
        "duration_seconds": r.duration_seconds,
        "published_at": r.published_at,
        "language": r.language,
        "rank_score": link.rank_score if link else None,
        "rank_reasons": link.rank_reasons if link else [],
    }
