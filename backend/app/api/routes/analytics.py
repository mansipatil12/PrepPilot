import uuid
from datetime import date, datetime

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.api.deps import DbSession, Now, RequiredProfile, Today
from app.services import analytics as svc

router = APIRouter(prefix="/analytics", tags=["analytics"])


class Observation(BaseModel):
    title: str
    detail: str
    evidence: list[str]
    topic_id: uuid.UUID | None = None


class SwotOut(BaseModel):
    generated_at: datetime
    strengths: list[Observation]
    weaknesses: list[Observation]
    opportunities: list[Observation]
    threats: list[Observation]
    suggestions: list[Observation]
    note: str


class DailyPoint(BaseModel):
    date: date
    planned_minutes: int
    completed_minutes: int


class ScorePoint(BaseModel):
    date: date
    title: str
    score: float


class MasteryPoint(BaseModel):
    date: date
    subjects: dict[str, float]


class BehaviorOut(BaseModel):
    window_days: int
    start_date: date
    end_date: date
    tasks_planned: int
    tasks_completed: int
    tasks_skipped: int
    tasks_missed: int
    tasks_rescheduled: int
    completion_rate: float | None
    minutes_planned: int
    minutes_completed: int
    minutes_by_activity: dict[str, int]
    skip_rate_by_activity: dict[str, float]
    daily: list[DailyPoint]
    assessment_scores: list[ScorePoint]
    mastery_trend: list[MasteryPoint]


@router.get("/swot", response_model=SwotOut)
def get_swot(db: DbSession, profile: RequiredProfile, today: Today, now: Now):
    """Evidence-backed strengths, weaknesses, opportunities, threats and suggestions."""
    return svc.swot(db, profile, today, now)


@router.get("/behavior", response_model=BehaviorOut)
def get_behavior(
    db: DbSession, profile: RequiredProfile, today: Today, days: int = Query(28, ge=7, le=180)
):
    return svc.behavior(db, profile, today, days)
