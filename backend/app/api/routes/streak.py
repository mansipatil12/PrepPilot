from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.deps import CurrentUser, DbSession, Profile, Today
from app.services import streak as svc

router = APIRouter(tags=["streak"])


class StreakOut(BaseModel):
    current_streak: int
    longest_streak: int
    studied_today: bool
    days: list[date]


@router.get("/study-streak", response_model=StreakOut)
def study_streak(user: CurrentUser, db: DbSession, profile: Profile, today: Today) -> StreakOut:
    """Days the student studied (their timezone), the current streak and the longest streak."""
    days = svc.studied_days(db, user.id, today, profile.timezone if profile else None)
    current, longest = svc.streaks(days, today)
    return StreakOut(
        current_streak=current,
        longest_streak=longest,
        studied_today=today in days,
        days=sorted(days),
    )
