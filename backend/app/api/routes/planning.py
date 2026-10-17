import uuid
from datetime import date

from fastapi import APIRouter, Response, status
from sqlalchemy import delete, select

from app.api.deps import CurrentUser, DbSession, Now, RequiredProfile, Today, get_owned_or_404
from app.core.errors import AppError
from app.models import PlanVersion, SchedulingWeights, StudyTask, Topic
from app.planning.priority import PriorityWeights
from app.schemas.planning import (
    CompleteTaskIn,
    PlanOut,
    PlanVersionSummary,
    RescheduleTaskIn,
    SchedulingWeightsIO,
    SchedulingWeightsOut,
    SkipTaskIn,
    TaskOut,
    TopicPriorityOut,
)
from app.services import planning as svc
from app.services.syllabus import SyllabusIndex

router = APIRouter(tags=["study plan"])


@router.post("/study-plans/generate", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
def generate(db: DbSession, profile: RequiredProfile, today: Today) -> PlanOut:
    """Re-plan from today. Completed tasks and earlier versions are kept."""
    version = svc.generate_and_save(db, profile, today, trigger="manual")
    return svc.plan_out(db, profile, version)


@router.get("/study-plans/current", response_model=PlanOut)
def current(
    db: DbSession,
    profile: RequiredProfile,
    start: date | None = None,
    end: date | None = None,
) -> PlanOut:
    version = svc.current_version(db, profile.user_id)
    if version is None:
        raise AppError(404, "no_plan", "No study plan yet")
    return svc.plan_out(db, profile, version, start, end)


@router.get("/study-plans/versions", response_model=list[PlanVersionSummary])
def versions(user: CurrentUser, db: DbSession, limit: int = 20):
    rows = db.scalars(
        select(PlanVersion)
        .where(PlanVersion.user_id == user.id)
        .order_by(PlanVersion.version.desc())
        .limit(min(max(limit, 1), 100))
    ).all()
    return [
        PlanVersionSummary(
            version=v.version,
            trigger=v.trigger,
            created_at=v.created_at,
            replan_from=v.summary.get("replan_from"),
            feasible=v.summary.get("feasible", True),
            changes=v.summary.get("changes"),
        )
        for v in rows
    ]


@router.get("/priorities", response_model=list[TopicPriorityOut])
def priorities(user: CurrentUser, db: DbSession):
    """Every topic's priority in the current plan, with the factors behind it."""
    version = svc.current_version(db, user.id)
    return svc.priorities_out(db, version) if version else []


@router.get("/topics/{topic_id}/priority", response_model=TopicPriorityOut)
def topic_priority(topic_id: uuid.UUID, user: CurrentUser, db: DbSession):
    """Why this topic has the priority it has."""
    get_owned_or_404(db, Topic, topic_id, user)
    version = svc.current_version(db, user.id)
    found = next(
        (
            p
            for p in (svc.priorities_out(db, version) if version else [])
            if p["topic_id"] == topic_id
        ),
        None,
    )
    if found is None:
        raise AppError(404, "not_found", "This topic isn't in the current plan")
    return found


# --- Scheduling weights ---------------------------------------------------------------------


def _weights_out(row: SchedulingWeights | None) -> SchedulingWeightsOut:
    defaults = PriorityWeights().as_dict()
    values = {k: getattr(row, k) for k in defaults} if row else defaults
    return SchedulingWeightsOut(
        **values, is_default=row is None, defaults=SchedulingWeightsIO(**defaults)
    )


@router.get("/students/me/scheduling-weights", response_model=SchedulingWeightsOut)
def get_weights(user: CurrentUser, db: DbSession):
    return _weights_out(
        db.scalar(select(SchedulingWeights).where(SchedulingWeights.user_id == user.id))
    )


@router.put("/students/me/scheduling-weights", response_model=SchedulingWeightsOut)
def put_weights(body: SchedulingWeightsIO, user: CurrentUser, db: DbSession):
    """Set how much each factor counts. Takes effect the next time the plan is built."""
    if sum(body.model_dump().values()) <= 0:
        raise AppError(422, "invalid_weights", "At least one weight must be above zero")
    row = db.scalar(select(SchedulingWeights).where(SchedulingWeights.user_id == user.id))
    if row is None:
        row = SchedulingWeights(user_id=user.id, **body.model_dump())
        db.add(row)
    else:
        for key, value in body.model_dump().items():
            setattr(row, key, value)
    db.commit()
    return _weights_out(row)


@router.delete("/students/me/scheduling-weights", status_code=status.HTTP_204_NO_CONTENT)
def reset_weights(user: CurrentUser, db: DbSession):
    db.execute(delete(SchedulingWeights).where(SchedulingWeights.user_id == user.id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Tasks ----------------------------------------------------------------------------------


def _task_response(db: DbSession, task: StudyTask) -> TaskOut:
    db.refresh(task)
    return svc.task_out(task, SyllabusIndex(db, task.user_id).subject_names)


@router.post("/study-tasks/{task_id}/complete", response_model=TaskOut)
def complete(
    task_id: uuid.UUID,
    body: CompleteTaskIn,
    user: CurrentUser,
    db: DbSession,
    now: Now,
    today: Today,
):
    task = get_owned_or_404(db, StudyTask, task_id, user)
    svc.complete_task(db, task, now, body.actual_minutes, today)
    return _task_response(db, task)


@router.post("/study-tasks/{task_id}/skip", response_model=TaskOut)
def skip(
    task_id: uuid.UUID,
    body: SkipTaskIn,
    user: CurrentUser,
    db: DbSession,
    profile: RequiredProfile,
    today: Today,
):
    """Skip a task. Its work is rescheduled from tomorrow in a new plan version."""
    task = get_owned_or_404(db, StudyTask, task_id, user)
    svc.skip_task(db, task, profile, today, body.reason)
    return _task_response(db, task)


@router.post("/study-tasks/{task_id}/reschedule", response_model=TaskOut)
def reschedule(
    task_id: uuid.UUID,
    body: RescheduleTaskIn,
    user: CurrentUser,
    db: DbSession,
    profile: RequiredProfile,
    today: Today,
):
    task = get_owned_or_404(db, StudyTask, task_id, user)
    svc.reschedule_task(db, task, profile, body.date, today)
    return _task_response(db, task)
