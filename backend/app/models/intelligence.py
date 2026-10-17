"""Models for learning intelligence: spaced revision, readiness, risk, recovery and rescue
sessions (SPEC §10, §17, §22, §23, §27)."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import DecisionStatus, RecoveryMode, RiskLevel, str_enum


class RevisionSchedule(Base):
    __tablename__ = "revision_schedules"
    __table_args__ = (
        UniqueConstraint("topic_id"),
        CheckConstraint("interval_days >= 1", name="interval_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"))
    interval_days: Mapped[float] = mapped_column(Float)
    ease: Mapped[float] = mapped_column(Float)
    due_date: Mapped[date] = mapped_column(Date, index=True)
    successes: Mapped[int] = mapped_column(Integer, default=0)
    failures: Mapped[int] = mapped_column(Integer, default=0)
    last_success: Mapped[date | None] = mapped_column(Date)
    last_result: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class RecallAttempt(Base):
    __tablename__ = "recall_attempts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True
    )
    assessment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("assessments.id", ondelete="SET NULL")
    )
    source: Mapped[str] = mapped_column(String(20))  # "recall_quiz" | "self_check"
    score: Mapped[float] = mapped_column(Float)
    outcome: Mapped[str] = mapped_column(String(16))  # recalled | shaky | forgotten
    interval_before: Mapped[float] = mapped_column(Float)
    interval_after: Mapped[float] = mapped_column(Float)
    due_after: Mapped[date] = mapped_column(Date)
    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )


class ReadinessSnapshot(Base):
    """One readiness estimate per subject per day, for trends."""

    __tablename__ = "readiness_snapshots"
    __table_args__ = (UniqueConstraint("subject_id", "day"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), index=True
    )
    day: Mapped[date] = mapped_column(Date)
    coverage: Mapped[float] = mapped_column(Float)
    mastery: Mapped[float | None] = mapped_column(Float)
    readiness: Mapped[float] = mapped_column(Float)
    assessed_share: Mapped[float] = mapped_column(Float)
    provisional: Mapped[bool]
    evidence: Mapped[dict] = mapped_column(JSONB, default=dict)


class RiskEvent(Base):
    """Logged when the overall preparation-risk level changes."""

    __tablename__ = "risk_events"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    level: Mapped[RiskLevel] = mapped_column(str_enum(RiskLevel))
    signals: Mapped[list] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )


class RecoveryDecision(Base):
    """A proposed recovery (or backlog) plan, and whether the student accepted it."""

    __tablename__ = "recovery_decisions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(20))  # "recovery" | "backlog"
    mode: Mapped[RecoveryMode] = mapped_column(str_enum(RecoveryMode))
    status: Mapped[DecisionStatus] = mapped_column(
        str_enum(DecisionStatus), default=DecisionStatus.PROPOSED
    )
    base_version: Mapped[int | None] = mapped_column(Integer)
    signals: Mapped[list] = mapped_column(JSONB, default=list)
    preview: Mapped[dict] = mapped_column(JSONB, default=dict)
    plan_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("plan_versions.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RescueSession(Base):
    """A short bounded session for low-time/low-energy days (SPEC §23)."""

    __tablename__ = "rescue_sessions"
    __table_args__ = (CheckConstraint("minutes BETWEEN 5 AND 60", name="minutes_range"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    minutes: Mapped[int] = mapped_column(Integer)
    items: Mapped[list] = mapped_column(JSONB, default=list)
    assessment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("assessments.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[dict] = mapped_column(JSONB, default=dict)
