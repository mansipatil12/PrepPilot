"""Learning resources, video learning sessions, uploaded materials and generated content
(SPEC §7, §8, §25, §27)."""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class ResourceSearchCache(Base):
    """Cached raw search results, to respect API quotas."""

    __tablename__ = "resource_search_cache"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    query_key: Mapped[str] = mapped_column(String(64), unique=True)  # sha256 of provider+query
    provider: Mapped[str] = mapped_column(String(40))
    query: Mapped[dict] = mapped_column(JSONB)
    payload: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _created()


class LearningResource(Base):
    """A video's URL and metadata (never a copy of the video itself)."""

    __tablename__ = "learning_resources"
    __table_args__ = (UniqueConstraint("user_id", "provider", "external_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    provider: Mapped[str] = mapped_column(String(40))
    external_id: Mapped[str] = mapped_column(String(64))
    url: Mapped[str] = mapped_column(String(500))
    title: Mapped[str] = mapped_column(String(300))
    channel: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    language: Mapped[str | None] = mapped_column(String(35))
    provenance: Mapped[str] = mapped_column(String(20))
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = _created()


class TopicResource(Base):
    """A resource the student chose for a topic, with the ranking evidence at the time."""

    __tablename__ = "topic_resources"
    __table_args__ = (UniqueConstraint("topic_id", "resource_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True
    )
    resource_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("learning_resources.id", ondelete="CASCADE")
    )
    rank_score: Mapped[float | None] = mapped_column(Float)
    rank_reasons: Mapped[list] = mapped_column(JSONB, default=list)
    selected_at: Mapped[datetime] = _created()


class LearningSession(Base):
    """Video → checkpoints/quiz → screen-free work → follow-up assessment (SPEC §8)."""

    __tablename__ = "learning_sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True
    )
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("learning_resources.id", ondelete="SET NULL")
    )
    # [{"stage": "checkpoint-1", "start_seconds", "end_seconds", "questions", "assessment_id"}]
    stages: Mapped[list] = mapped_column(JSONB, default=list)
    started_at: Mapped[datetime] = _created()
    video_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    screen_free_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)


class StudyMaterial(Base):
    __tablename__ = "study_materials"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("topics.id", ondelete="SET NULL"), index=True
    )
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_path: Mapped[str] = mapped_column(String(500))
    extraction_status: Mapped[str] = mapped_column(String(20))  # ok | empty | failed
    extraction_error: Mapped[str | None] = mapped_column(Text)
    extracted_text: Mapped[str | None] = mapped_column(Text)
    pages: Mapped[list] = mapped_column(JSONB, default=list)  # [{"page", "start", "end"}]
    created_at: Mapped[datetime] = _created()


class GeneratedContent(Base):
    """Notes, flashcards, key terms, formulas, recall prompts and questions made from a material.

    `provenance` is "generated" (by an LLM) or "extractive" (rule-based, no AI) and is always
    shown to the student.
    """

    __tablename__ = "generated_content"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("study_materials.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("topics.id", ondelete="SET NULL"))
    provenance: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str] = mapped_column(String(60))
    model: Mapped[str | None] = mapped_column(String(60))
    content: Mapped[dict] = mapped_column(JSONB)
    limitations: Mapped[list] = mapped_column(JSONB, default=list)
    questions_saved: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = _created()
