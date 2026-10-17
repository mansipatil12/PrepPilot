import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class StudentProfile(TimestampMixin, Base):
    """Academic context and study-time budget for a student (1:1 with users)."""

    __tablename__ = "student_profiles"
    __table_args__ = (
        CheckConstraint("weekday_minutes BETWEEN 0 AND 1440", name="weekday_minutes_range"),
        CheckConstraint("weekend_minutes BETWEEN 0 AND 1440", name="weekend_minutes_range"),
        CheckConstraint("max_daily_minutes BETWEEN 15 AND 1440", name="max_daily_minutes_range"),
        CheckConstraint("session_minutes BETWEEN 15 AND 240", name="session_minutes_range"),
        CheckConstraint("break_minutes BETWEEN 0 AND 60", name="break_minutes_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    academic_level: Mapped[str | None] = mapped_column(String(100))
    board: Mapped[str | None] = mapped_column(String(100))
    exam_type: Mapped[str | None] = mapped_column(String(100))
    preferred_language: Mapped[str] = mapped_column(String(35), default="en")
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")

    # Study-time budget. Daily capacity = min(weekday/weekend budget, max_daily_minutes),
    # further limited by study windows minus commitments.
    weekday_minutes: Mapped[int] = mapped_column(Integer, default=120)
    weekend_minutes: Mapped[int] = mapped_column(Integer, default=240)
    max_daily_minutes: Mapped[int] = mapped_column(Integer, default=300)
    session_minutes: Mapped[int] = mapped_column(Integer, default=45)
    break_minutes: Mapped[int] = mapped_column(Integer, default=10)

    onboarding_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AvailabilityWindow(Base):
    """A preferred study window on a weekday (0 = Monday)."""

    __tablename__ = "availability_windows"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        CheckConstraint("end_time > start_time", name="window_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    weekday: Mapped[int] = mapped_column(SmallInteger)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)


class Commitment(Base):
    """A recurring weekly commitment (school, coaching, work...) that blocks study time."""

    __tablename__ = "commitments"
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        CheckConstraint("end_time > start_time", name="commitment_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(100))
    weekday: Mapped[int] = mapped_column(SmallInteger)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)


class AvailabilityException(Base):
    """Overrides the study budget for one date (0 minutes = unavailable)."""

    __tablename__ = "availability_exceptions"
    __table_args__ = (
        UniqueConstraint("user_id", "date"),
        CheckConstraint("available_minutes BETWEEN 0 AND 1440", name="minutes_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    date: Mapped[date] = mapped_column(Date)
    available_minutes: Mapped[int] = mapped_column(Integer, default=0)
    reason: Mapped[str | None] = mapped_column(String(200))
