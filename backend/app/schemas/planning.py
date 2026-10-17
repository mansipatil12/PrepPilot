import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import ActivityType, PriorityBucket, TaskStatus

SCREEN_FREE = {
    ActivityType.READ,
    ActivityType.HANDWRITTEN_NOTES,
    ActivityType.ACTIVE_RECALL,
    ActivityType.PRACTICE_QUESTIONS,
    ActivityType.REVISE,
    ActivityType.REVIEW_MISTAKES,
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


class PlanChange(BaseModel):
    topic_id: str
    topic_name: str
    before_minutes: int
    after_minutes: int
    reason: str


class PlanOut(BaseModel):
    version_id: uuid.UUID
    version: int
    trigger: str
    created_at: datetime
    start_date: date
    end_date: date
    feasibility: Feasibility
    replan_from: date | None = None
    changes: str | None
    change_details: list[PlanChange] = []
    days: list[PlanDay]


class PlanVersionSummary(BaseModel):
    version: int
    trigger: str
    created_at: datetime
    replan_from: date | None
    feasible: bool
    changes: str | None


class PriorityFactorOut(BaseModel):
    key: str
    label: str
    value: float
    contribution: float


class TopicPriorityOut(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    subject_id: uuid.UUID
    subject_name: str
    score: float
    bucket: PriorityBucket
    weightage_unknown: bool
    explanation: str
    factors: list[PriorityFactorOut]
    plan_version: int


class SchedulingWeightsIO(BaseModel):
    weightage: float = Field(ge=0, le=1)
    knowledge_gap: float = Field(ge=0, le=1)
    urgency: float = Field(ge=0, le=1)
    difficulty: float = Field(ge=0, le=1)
    prerequisite: float = Field(ge=0, le=1)
    time_needed: float = Field(ge=0, le=1)
    mistakes: float = Field(ge=0, le=1)
    forgetting_risk: float = Field(default=0.05, ge=0, le=1)


class SchedulingWeightsOut(SchedulingWeightsIO):
    is_default: bool
    defaults: SchedulingWeightsIO


class CompleteTaskIn(BaseModel):
    actual_minutes: int | None = Field(default=None, ge=1, le=600)


class SkipTaskIn(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class RescheduleTaskIn(BaseModel):
    date: date
