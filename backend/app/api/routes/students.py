from datetime import timedelta

from fastapi import APIRouter, status
from sqlalchemy import delete, select

from app.api.deps import CurrentUser, DbSession, Now, Profile, RequiredProfile, Today
from app.core.errors import AppError
from app.models import (
    AvailabilityException,
    AvailabilityWindow,
    Commitment,
    StudentProfile,
    StudyActivityEvent,
)
from app.models.enums import ActivityEventType
from app.planning.availability import day_capacity
from app.schemas.auth import UserOut
from app.schemas.student import (
    AvailabilityIn,
    AvailabilityOut,
    CommitmentIn,
    DayCapacityOut,
    ExceptionIn,
    ProfileCreate,
    ProfileOut,
    ProfileUpdate,
    StudentOut,
    StudyBudget,
    WindowIn,
)
from app.services.planning import availability_config, on_availability_changed

router = APIRouter(prefix="/students", tags=["students"])

BUDGET_FIELDS = tuple(StudyBudget.model_fields)


def _student_out(user, profile: StudentProfile | None) -> StudentOut:
    return StudentOut(
        user=UserOut.model_validate(user),
        profile=ProfileOut.model_validate(profile) if profile else None,
        onboarding_completed=bool(profile and profile.onboarding_completed_at),
    )


@router.post("", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def create_profile(body: ProfileCreate, user: CurrentUser, db: DbSession, profile: Profile):
    if profile is not None:
        raise AppError(409, "profile_exists", "A profile already exists; use PATCH /students/me")
    profile = StudentProfile(user_id=user.id, **body.model_dump())
    db.add(profile)
    db.commit()
    return _student_out(user, profile)


@router.get("/me", response_model=StudentOut)
def get_me(user: CurrentUser, profile: Profile) -> StudentOut:
    return _student_out(user, profile)


@router.patch("/me", response_model=StudentOut)
def update_me(
    body: ProfileUpdate, user: CurrentUser, db: DbSession, profile: RequiredProfile, now: Now
) -> StudentOut:
    changes = body.model_dump(exclude_unset=True)
    completed = changes.pop("onboarding_completed", None)
    for key, value in changes.items():
        if value is None and key not in {"academic_level", "board", "exam_type"}:
            continue  # required columns: ignore explicit nulls
        setattr(profile, key, value)
    if completed is True and profile.onboarding_completed_at is None:
        profile.onboarding_completed_at = now
    elif completed is False:
        profile.onboarding_completed_at = None
    db.commit()
    return _student_out(user, profile)


def _availability_out(db: DbSession, profile: StudentProfile, today) -> AvailabilityOut:
    uid = profile.user_id
    windows = db.scalars(
        select(AvailabilityWindow)
        .where(AvailabilityWindow.user_id == uid)
        .order_by(AvailabilityWindow.weekday, AvailabilityWindow.start_time)
    ).all()
    commitments = db.scalars(
        select(Commitment)
        .where(Commitment.user_id == uid)
        .order_by(Commitment.weekday, Commitment.start_time)
    ).all()
    exceptions = db.scalars(
        select(AvailabilityException)
        .where(AvailabilityException.user_id == uid)
        .order_by(AvailabilityException.date)
    ).all()
    config = availability_config(db, profile)
    next_days = []
    for offset in range(14):
        cap = day_capacity(config, today + timedelta(days=offset))
        next_days.append(
            DayCapacityOut(date=cap.day, study_minutes=cap.study_minutes, note=cap.note)
        )
    return AvailabilityOut(
        budget=StudyBudget(**{f: getattr(profile, f) for f in BUDGET_FIELDS}),
        windows=[WindowIn.model_validate(w) for w in windows],
        commitments=[CommitmentIn.model_validate(c) for c in commitments],
        exceptions=[ExceptionIn.model_validate(e) for e in exceptions],
        next_days=next_days,
    )


@router.get("/me/availability", response_model=AvailabilityOut)
def get_availability(db: DbSession, profile: RequiredProfile, today: Today) -> AvailabilityOut:
    return _availability_out(db, profile, today)


@router.put("/me/availability", response_model=AvailabilityOut)
def put_availability(
    body: AvailabilityIn, db: DbSession, profile: RequiredProfile, today: Today
) -> AvailabilityOut:
    """Replace the student's budget, study windows, commitments and date exceptions.

    If this changes capacity on any planned day, the plan is regenerated from that day only.
    """
    uid = profile.user_id
    old_config = availability_config(db, profile)
    for field in BUDGET_FIELDS:
        setattr(profile, field, getattr(body.budget, field))
    if profile.max_daily_minutes < 15:
        raise AppError(
            422, "invalid_budget", "Maximum daily study time must be at least 15 minutes"
        )
    for model in (AvailabilityWindow, Commitment, AvailabilityException):
        db.execute(delete(model).where(model.user_id == uid))
    db.add_all(AvailabilityWindow(user_id=uid, **w.model_dump()) for w in body.windows)
    db.add_all(Commitment(user_id=uid, **c.model_dump()) for c in body.commitments)
    db.add_all(AvailabilityException(user_id=uid, **e.model_dump()) for e in body.exceptions)
    db.add(
        StudyActivityEvent(
            user_id=uid,
            event_type=ActivityEventType.AVAILABILITY_CHANGED,
            payload=body.budget.model_dump(),
        )
    )
    db.flush()
    on_availability_changed(db, profile, today, old_config)
    db.commit()
    return _availability_out(db, profile, today)
