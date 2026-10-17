import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import ActivityType, TaskStatus

SCREEN_FREE = {
    ActivityType.READ,
    ActivityType.HANDWRITTEN_NOTES,
    ActivityType.ACTIVE_RECALL,
    ActivityType.PRACTICE_QUESTIONS,
    ActivityType.REVISE,
}


def priority_level(score: float) -> Literal["high", "medium", "low"]:
    if score >= 0.55:
        return "high"
    if score >= 0.4:
        return "medium"
    return "low"


class TaskOut(BaseModel):
    id: uuid.UUID
    date: date
    sequence: int
    subject_id: uuid.UUID | None
    subject_name: str | None
    topic_id: uuid.UUID | None
    title: str
    activity_type: ActivityType
    screen_free: bool
    duration_minutes: int
    priority_score: float
    priority_level: Literal["high", "medium", "low"]
    status: TaskStatus
    reason: str
    expected_outcome: str
    completed_at: datetime | None
    actual_minutes: int | None
    original_date: date | None


class PlanDay(BaseModel):
    date: date
    capacity_minutes: int
    planned_minutes: int
    note: str | None
    tasks: list[TaskOut]


class ShortfallOut(BaseModel):
    subject_id: uuid.UUID
    subject_name: str
    exam_date: date
    unscheduled_minutes: int
    topics: list[dict]


class Feasibility(BaseModel):
    feasible: bool
    required_minutes: int
    capacity_minutes: int
    shortfalls: list[ShortfallOut]
    warnings: list[str]
    message: str


class PlanOut(BaseModel):
    version_id: uuid.UUID
    version: int
    trigger: str
    created_at: datetime
    start_date: date
    end_date: date
    feasibility: Feasibility
    changes: str | None
    days: list[PlanDay]


class CompleteTaskIn(BaseModel):
    actual_minutes: int | None = Field(default=None, ge=1, le=600)


class SkipTaskIn(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class RescheduleTaskIn(BaseModel):
    date: date
