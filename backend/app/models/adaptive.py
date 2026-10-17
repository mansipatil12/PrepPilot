"""Models for the adaptive engine: confidence history, mastery snapshots, priority weights and
snapshots, and the mistake notebook (SPEC §16, §18, §21, §27)."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import (
    ConfidenceKind,
    ErrorCategory,
    MistakeEventType,
    MistakeStatus,
    PriorityBucket,
    str_enum,
)


def _now_column() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class ConfidenceRecord(Base):
    """Every self-rating or confidence reading, so calibration history can be inspected."""

    __tablename__ = "confidence_history"
    __table_args__ = (CheckConstraint("value BETWEEN 1 AND 5", name="value_range"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[ConfidenceKind] = mapped_column(str_enum(ConfidenceKind))
    value: Mapped[int] = mapped_column(SmallInteger)
    source_ref: Mapped[str | None] = mapped_column(String(100))  # e.g. "assessment:<id>"
    recorded_at: Mapped[datetime] = _now_column()


class MasterySnapshot(Base):
    """A mastery estimate as computed at a point in time, with the method and parameters used.

    Graded responses remain the source of truth; snapshots exist for trends and auditability.
    """

    __tablename__ = "mastery_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True
    )
    mastery: Mapped[float | None] = mapped_column(Float)
    evidence_count: Mapped[int] = mapped_column(Integer)
    uncertainty: Mapped[float | None] = mapped_column(Float)
    band: Mapped[str] = mapped_column(String(32))
    provisional: Mapped[bool] = mapped_column(Boolean)
    trend: Mapped[str | None] = mapped_column(String(16))
    method: Mapped[str] = mapped_column(String(40))
    parameters: Mapped[dict] = mapped_column(JSONB, default=dict)
    trigger: Mapped[str] = mapped_column(String(100))  # e.g. "assessment:<id>"
    computed_at: Mapped[datetime] = _now_column()


class SchedulingWeights(Base):
    """Per-student overrides for the topic-priority weights (defaults live in code)."""

    __tablename__ = "scheduling_weights"
    __table_args__ = tuple(
        CheckConstraint(f"{c} >= 0 AND {c} <= 1", name=f"{c}_range")
        for c in (
            "weightage",
            "knowledge_gap",
            "urgency",
            "difficulty",
            "prerequisite",
            "time_needed",
            "mistakes",
            "forgetting_risk",
        )
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    weightage: Mapped[float] = mapped_column(Float)
    knowledge_gap: Mapped[float] = mapped_column(Float)
    urgency: Mapped[float] = mapped_column(Float)
    difficulty: Mapped[float] = mapped_column(Float)
    prerequisite: Mapped[float] = mapped_column(Float)
    time_needed: Mapped[float] = mapped_column(Float)
    mistakes: Mapped[float] = mapped_column(Float)
    forgetting_risk: Mapped[float] = mapped_column(Float, server_default="0.05")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class PrioritySnapshot(Base):
    """How each topic was prioritised for a plan version — the answer to "why this topic?"."""

    __tablename__ = "priority_snapshots"
    __table_args__ = (UniqueConstraint("plan_version_id", "topic_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    plan_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("plan_versions.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True
    )
    score: Mapped[float] = mapped_column(Float)
    bucket: Mapped[PriorityBucket] = mapped_column(str_enum(PriorityBucket))
    factors: Mapped[dict] = mapped_column(JSONB)
    contributions: Mapped[dict] = mapped_column(JSONB)
    weightage_unknown: Mapped[bool] = mapped_column(Boolean)
    explanation: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = _now_column()


class MistakeEntry(Base):
    """One notebook entry per question the student has got wrong."""

    __tablename__ = "mistake_entries"
    __table_args__ = (UniqueConstraint("user_id", "question_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), index=True
    )
    last_selected_option_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("answer_options.id", ondelete="SET NULL")
    )
    status: Mapped[MistakeStatus] = mapped_column(
        str_enum(MistakeStatus), default=MistakeStatus.OPEN, index=True
    )
    # Only ever set by the student; never inferred automatically (SPEC §18).
    error_category: Mapped[ErrorCategory | None] = mapped_column(str_enum(ErrorCategory))
    note: Mapped[str | None] = mapped_column(Text)
    wrong_count: Mapped[int] = mapped_column(Integer, default=1)
    first_wrong_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_wrong_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MistakeReview(Base):
    """History of what happened to a notebook entry."""

    __tablename__ = "mistake_reviews"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    mistake_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mistake_entries.id", ondelete="CASCADE"), index=True
    )
    event: Mapped[MistakeEventType] = mapped_column(str_enum(MistakeEventType))
    detail: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = _now_column()
