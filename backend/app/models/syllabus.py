"""Syllabus hierarchy (Subject → Chapter → Topic), prerequisites, exams and per-topic knowledge.

Every row carries `user_id` so ownership checks are a single indexed lookup; service code
keeps a child's `user_id` equal to its parent's.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import TopicStatus, str_enum


class Subject(TimestampMixin, Base):
    __tablename__ = "subjects"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    position: Mapped[int] = mapped_column(Integer, default=0)

    chapters: Mapped[list["Chapter"]] = relationship(
        back_populates="subject",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Chapter.position",
    )
    exams: Mapped[list["Exam"]] = relationship(
        back_populates="subject", cascade="all, delete-orphan", passive_deletes=True
    )


class Chapter(TimestampMixin, Base):
    __tablename__ = "chapters"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(150))
    position: Mapped[int] = mapped_column(Integer, default=0)

    subject: Mapped[Subject] = relationship(back_populates="chapters")
    topics: Mapped[list["Topic"]] = relationship(
        back_populates="chapter",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Topic.position",
    )


class Topic(TimestampMixin, Base):
    __tablename__ = "topics"
    __table_args__ = (
        CheckConstraint("difficulty BETWEEN 1 AND 3", name="difficulty_range"),
        CheckConstraint(
            "weightage IS NULL OR (weightage >= 0 AND weightage <= 100)", name="weightage_range"
        ),
        CheckConstraint("estimated_minutes BETWEEN 15 AND 6000", name="estimated_minutes_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    chapter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("chapters.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    difficulty: Mapped[int] = mapped_column(SmallInteger, default=2)  # 1 easy … 3 hard
    # Percentage of exam marks. NULL means "unknown" — the planner uses a labelled fallback.
    weightage: Mapped[float | None] = mapped_column(Numeric(5, 2, asdecimal=False))
    # How `weightage` was set if not typed in: "ai_estimate" or "even_split". NULL otherwise.
    weightage_source: Mapped[str | None] = mapped_column(String(20))
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=60)
    status: Mapped[TopicStatus] = mapped_column(
        str_enum(TopicStatus), default=TopicStatus.NOT_STARTED
    )
    position: Mapped[int] = mapped_column(Integer, default=0)
    # Stable key linking sample-syllabus topics to the curated question bank.
    seed_key: Mapped[str | None] = mapped_column(String(120))

    chapter: Mapped[Chapter] = relationship(back_populates="topics")
    state: Mapped["StudentTopicState | None"] = relationship(
        back_populates="topic", cascade="all, delete-orphan", passive_deletes=True
    )


class TopicPrerequisite(Base):
    """Directed edge: `prerequisite_id` should be learned before `topic_id`."""

    __tablename__ = "topic_prerequisites"
    __table_args__ = (
        UniqueConstraint("topic_id", "prerequisite_id"),
        CheckConstraint("topic_id <> prerequisite_id", name="no_self_reference"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True
    )
    prerequisite_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"), index=True
    )


class Exam(TimestampMixin, Base):
    __tablename__ = "exams"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    subject_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("subjects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(150))
    exam_date: Mapped[date] = mapped_column(Date, index=True)
    notes: Mapped[str | None] = mapped_column(Text)

    subject: Mapped[Subject] = relationship(back_populates="exams")


class StudentTopicState(TimestampMixin, Base):
    """What we know about the student's grasp of a topic.

    Self-reported understanding and assessed mastery are deliberately separate columns:
    a self-rating never changes `mastery` (SPEC §1).
    """

    __tablename__ = "student_topic_states"
    __table_args__ = (
        UniqueConstraint("topic_id"),
        CheckConstraint("self_rating IS NULL OR self_rating BETWEEN 1 AND 5", name="self_rating"),
        CheckConstraint("mastery IS NULL OR (mastery >= 0 AND mastery <= 1)", name="mastery"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("topics.id", ondelete="CASCADE"))
    self_rating: Mapped[int | None] = mapped_column(SmallInteger)  # 1–5, student-reported
    self_rated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Derived from graded responses (see app/assessment/mastery.py); NULL = not assessed.
    mastery: Mapped[float | None] = mapped_column(Float)
    evidence_count: Mapped[int] = mapped_column(Integer, default=0)
    last_assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    topic: Mapped[Topic] = relationship(back_populates="state")
