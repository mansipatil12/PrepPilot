import uuid
from datetime import date

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession, Now, RequiredProfile, Today, get_owned_or_404
from app.core.errors import AppError
from app.models import StudyTask
from app.schemas.planning import CompleteTaskIn, PlanOut, RescheduleTaskIn, SkipTaskIn, TaskOut
from app.services import planning as svc
from app.services.syllabus import SyllabusIndex

router = APIRouter(tags=["study plan"])


@router.post("/study-plans/generate", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
def generate(db: DbSession, profile: RequiredProfile, today: Today) -> PlanOut:
    """Build a new plan version from today. Earlier versions and completed tasks are kept."""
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


def _task_response(db: DbSession, task: StudyTask) -> TaskOut:
    db.refresh(task)
    return svc.task_out(task, SyllabusIndex(db, task.user_id).subject_names)


@router.post("/study-tasks/{task_id}/complete", response_model=TaskOut)
def complete(task_id: uuid.UUID, body: CompleteTaskIn, user: CurrentUser, db: DbSession, now: Now):
    task = get_owned_or_404(db, StudyTask, task_id, user)
    svc.complete_task(db, task, now, body.actual_minutes)
    return _task_response(db, task)


@router.post("/study-tasks/{task_id}/skip", response_model=TaskOut)
def skip(task_id: uuid.UUID, body: SkipTaskIn, user: CurrentUser, db: DbSession):
    task = get_owned_or_404(db, StudyTask, task_id, user)
    svc.skip_task(db, task, body.reason)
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
