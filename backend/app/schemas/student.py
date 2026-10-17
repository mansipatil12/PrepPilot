import uuid
from datetime import date, datetime, time
from typing import Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.auth import UserOut
from app.schemas.common import Name100, ShortText


def _check_timezone(value: str | None) -> str | None:
    if value is None:
        return value
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Unknown timezone") from None
    return value


class StudyBudget(BaseModel):
    weekday_minutes: int = Field(default=120, ge=0, le=1440)
    weekend_minutes: int = Field(default=240, ge=0, le=1440)
    max_daily_minutes: int = Field(default=300, ge=15, le=1440)
    session_minutes: int = Field(default=45, ge=15, le=240)
    break_minutes: int = Field(default=10, ge=0, le=60)


class ProfileFields(BaseModel):
    academic_level: ShortText | None = None
    board: ShortText | None = None
    exam_type: ShortText | None = None
    preferred_language: str = Field(default="en", min_length=2, max_length=35)
    timezone: str = "UTC"

    _tz = field_validator("timezone")(_check_timezone)


class ProfileCreate(ProfileFields, StudyBudget):
    pass


class ProfileUpdate(BaseModel):
    """All fields optional; only fields present in the request are changed."""

    academic_level: ShortText | None = None
    board: ShortText | None = None
    exam_type: ShortText | None = None
    preferred_language: str | None = Field(default=None, min_length=2, max_length=35)
    timezone: str | None = None
    weekday_minutes: int | None = Field(default=None, ge=0, le=1440)
    weekend_minutes: int | None = Field(default=None, ge=0, le=1440)
    max_daily_minutes: int | None = Field(default=None, ge=15, le=1440)
    session_minutes: int | None = Field(default=None, ge=15, le=240)
    break_minutes: int | None = Field(default=None, ge=0, le=60)
    onboarding_completed: bool | None = None

    _tz = field_validator("timezone")(_check_timezone)


class ProfileOut(ProfileFields, StudyBudget):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    onboarding_completed_at: datetime | None


class StudentOut(BaseModel):
    user: UserOut
    profile: ProfileOut | None
    onboarding_completed: bool


class WindowIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weekday: int = Field(ge=0, le=6, description="0 = Monday … 6 = Sunday")
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def _order(self) -> Self:
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class CommitmentIn(WindowIn):
    title: Name100


class ExceptionIn(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: date
    available_minutes: int = Field(default=0, ge=0, le=1440)
    reason: str | None = Field(default=None, max_length=200)


class AvailabilityIn(BaseModel):
    budget: StudyBudget
    windows: list[WindowIn] = Field(default_factory=list, max_length=50)
    commitments: list[CommitmentIn] = Field(default_factory=list, max_length=50)
    exceptions: list[ExceptionIn] = Field(default_factory=list, max_length=366)

    @model_validator(mode="after")
    def _unique_dates(self) -> Self:
        dates = [e.date for e in self.exceptions]
        if len(dates) != len(set(dates)):
            raise ValueError("Each exception date may appear only once")
        return self


class DayCapacityOut(BaseModel):
    date: date
    study_minutes: int
    note: str | None = None


class AvailabilityOut(AvailabilityIn):
    next_days: list[DayCapacityOut] = Field(
        description="Study minutes available on each of the next 14 days."
    )
