"""Study streaks: which calendar days the student studied, and how many in a row.

A day counts as studied if the student did any of: completed a plan task, answered a quiz or
diagnostic question, did a revision recall, or finished a learning session. Days are in the
student's own timezone. The current streak is the run of studied days ending today; if today has
no study yet it ends yesterday, so the streak isn't lost until a whole day has passed.
"""

import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Assessment,
    AssessmentResponse,
    LearningSession,
    RecallAttempt,
    StudyTask,
)
from app.models.enums import TaskStatus

WINDOW_DAYS = 400  # enough for a year of calendar browsing


def studied_days(db: Session, user_id: uuid.UUID, today: date, timezone: str | None) -> set[date]:
    tz = ZoneInfo(timezone or "UTC")
    since = datetime.combine(today - timedelta(days=WINDOW_DAYS), datetime.min.time(), tz)
    queries = [
        select(StudyTask.completed_at).where(
            StudyTask.user_id == user_id,
            StudyTask.status == TaskStatus.COMPLETED,
            StudyTask.completed_at >= since,
        ),
        select(AssessmentResponse.answered_at)
        .join(Assessment, Assessment.id == AssessmentResponse.assessment_id)
        .where(Assessment.user_id == user_id, AssessmentResponse.answered_at >= since),
        select(RecallAttempt.attempted_at).where(
            RecallAttempt.user_id == user_id, RecallAttempt.attempted_at >= since
        ),
        select(LearningSession.completed_at).where(
            LearningSession.user_id == user_id, LearningSession.completed_at >= since
        ),
    ]
    days: set[date] = set()
    for query in queries:
        for moment in db.scalars(query):
            if moment is not None:
                days.add(moment.astimezone(tz).date())
    return days


def streaks(days: set[date], today: date) -> tuple[int, int]:
    """(current, longest) run of consecutive studied days."""
    current = 0
    day = today if today in days else today - timedelta(days=1)
    while day in days:
        current += 1
        day -= timedelta(days=1)
    longest = run = 0
    previous: date | None = None
    for day in sorted(days):
        run = run + 1 if previous is not None and day - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = day
    return current, longest
