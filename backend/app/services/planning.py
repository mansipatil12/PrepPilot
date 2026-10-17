"""Bridges the database and the pure planning engine (app/planning)."""

import uuid
from collections import defaultdict
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    AvailabilityException,
    AvailabilityWindow,
    Commitment,
    PlanVersion,
    StudentProfile,
    StudyActivityEvent,
    StudyPlan,
    StudyTask,
    Topic,
)
from app.models.enums import ActivityEventType, TaskStatus, TopicStatus
from app.planning.availability import AvailabilityConfig, DayLoad, TimeRange, day_capacity
from app.planning.priority import TopicInput
from app.planning.scheduler import PlanInput, PlanResult, generate_plan
from app.schemas.planning import (
    SCREEN_FREE,
    Feasibility,
    PlanDay,
    PlanOut,
    ShortfallOut,
    TaskOut,
    priority_level,
)
from app.services.syllabus import SyllabusIndex


def availability_config(db: Session, profile: StudentProfile) -> AvailabilityConfig:
    uid = profile.user_id
    windows: dict[int, list[TimeRange]] = defaultdict(list)
    for w in db.scalars(select(AvailabilityWindow).where(AvailabilityWindow.user_id == uid)):
        windows[w.weekday].append(TimeRange(w.start_time, w.end_time))
    commitments: dict[int, list[TimeRange]] = defaultdict(list)
    for c in db.scalars(select(Commitment).where(Commitment.user_id == uid)):
        commitments[c.weekday].append(TimeRange(c.start_time, c.end_time))
    exceptions = {
        e.date: e.available_minutes
        for e in db.scalars(
            select(AvailabilityException).where(AvailabilityException.user_id == uid)
        )
    }
    return AvailabilityConfig(
        weekday_minutes=profile.weekday_minutes,
        weekend_minutes=profile.weekend_minutes,
        max_daily_minutes=profile.max_daily_minutes,
        session_minutes=profile.session_minutes,
        break_minutes=profile.break_minutes,
        windows=dict(windows),
        commitments=dict(commitments),
        exceptions=exceptions,
    )


def build_plan_input(db: Session, profile: StudentProfile, today: date) -> PlanInput:
    index = SyllabusIndex(db, profile.user_id)
    topics = []
    for t in index.topics:
        state = index.states.get(t.id)
        topics.append(
            TopicInput(
                id=str(t.id),
                name=t.name,
                subject_id=str(index.chapter_subject[t.chapter_id]),
                subject_name=index.subject_names[index.chapter_subject[t.chapter_id]],
                difficulty=t.difficulty,
                weightage=t.weightage,
                estimated_minutes=t.estimated_minutes,
                mastery=state.mastery if state else None,
                status=t.status.value,
                prerequisite_ids=[str(p) for p in index.prereqs.get(t.id, [])],
            )
        )
    exams: dict[str, date] = {}
    for e in index.exams:  # ordered by date: keep each subject's next exam
        if e.exam_date > today:
            exams.setdefault(str(e.subject_id), e.exam_date)
    return PlanInput(
        today=today,
        topics=topics,
        exams=exams,
        availability=availability_config(db, profile),
        subject_names={str(k): v for k, v in index.subject_names.items()},
    )


def current_version(db: Session, user_id: uuid.UUID) -> PlanVersion | None:
    return db.scalar(
        select(PlanVersion)
        .where(PlanVersion.user_id == user_id)
        .order_by(PlanVersion.version.desc())
        .limit(1)
    )


def _feasibility_message(result: PlanResult) -> str:
    if result.feasible:
        return "Everything fits in your available time before each exam."
    parts = [
        f"{s.subject_name}: about {round(s.unscheduled_minutes / 60, 1):g} h "
        f"({len(s.topics)} topic{'s' * (len(s.topics) != 1)}) won't fit before {s.exam_date:%d %b}"
        for s in result.shortfalls
    ]
    return (
        "Not everything fits in the time you have. "
        + "; ".join(parts)
        + ". The plan covers the highest-priority work first. You can add study time "
        "or adjust the syllabus; recovery planning is coming in a later update."
    )


def _changes(previous: PlanVersion | None, result: PlanResult, db: Session) -> str | None:
    if previous is None:
        return None
    old_topics = set(
        db.scalars(
            select(StudyTask.topic_id).where(
                StudyTask.plan_version_id == previous.id,
                StudyTask.status == TaskStatus.PENDING,
                StudyTask.scheduled_date >= result.start_date,
                StudyTask.topic_id.is_not(None),
            )
        )
    )
    new_topics = {uuid.UUID(t.topic_id) for t in result.tasks if t.topic_id}
    added, removed = len(new_topics - old_topics), len(old_topics - new_topics)
    if not added and not removed:
        return "Same topics as before; timing and priorities were recalculated."
    return (
        f"{added} topic{'s' * (added != 1)} added to and {removed} removed from the "
        "upcoming schedule."
    )


def generate_and_save(
    db: Session, profile: StudentProfile, today: date, trigger: str = "manual"
) -> PlanVersion:
    inp = build_plan_input(db, profile, today)
    if not inp.exams:
        raise AppError(
            422, "no_upcoming_exams", "Add at least one upcoming exam date before generating a plan"
        )
    if not inp.topics:
        raise AppError(422, "no_topics", "Add syllabus topics before generating a plan")
    result = generate_plan(inp)

    plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == profile.user_id))
    if plan is None:
        plan = StudyPlan(user_id=profile.user_id)
        db.add(plan)
        db.flush()
    previous = current_version(db, profile.user_id)
    version_no = (
        db.scalar(select(func.max(PlanVersion.version)).where(PlanVersion.plan_id == plan.id)) or 0
    ) + 1

    summary = {
        "feasible": result.feasible,
        "required_minutes": result.required_minutes,
        "capacity_minutes": result.capacity_minutes,
        "shortfalls": [
            {
                "subject_id": s.subject_id,
                "subject_name": s.subject_name,
                "exam_date": s.exam_date.isoformat(),
                "unscheduled_minutes": s.unscheduled_minutes,
                "topics": s.topics,
            }
            for s in result.shortfalls
        ],
        "warnings": result.warnings,
        "message": _feasibility_message(result),
        "changes": _changes(previous, result, db),
        "weights": inp.weights.as_dict(),
        "priorities": {tid: p.score for tid, p in result.priorities.items()},
    }
    version = PlanVersion(
        user_id=profile.user_id,
        plan_id=plan.id,
        version=version_no,
        trigger=trigger,
        start_date=result.start_date,
        end_date=result.end_date,
        summary=summary,
    )
    db.add(version)
    db.flush()
    db.add_all(
        StudyTask(
            user_id=profile.user_id,
            plan_version_id=version.id,
            subject_id=uuid.UUID(t.subject_id),
            topic_id=uuid.UUID(t.topic_id) if t.topic_id else None,
            title=t.title,
            scheduled_date=t.day,
            sequence=t.sequence,
            activity_type=t.activity_type,
            duration_minutes=t.minutes,
            priority_score=t.priority_score,
            reason=t.reason,
            expected_outcome=t.expected_outcome,
        )
        for t in result.tasks
    )
    db.add(
        StudyActivityEvent(
            user_id=profile.user_id,
            event_type=ActivityEventType.PLAN_GENERATED,
            payload={"version": version_no, "trigger": trigger, "feasible": result.feasible},
        )
    )
    db.commit()
    return version


def task_out(task: StudyTask, subject_names: dict[uuid.UUID, str]) -> TaskOut:
    return TaskOut(
        id=task.id,
        date=task.scheduled_date,
        sequence=task.sequence,
        subject_id=task.subject_id,
        subject_name=subject_names.get(task.subject_id) if task.subject_id else None,
        topic_id=task.topic_id,
        title=task.title,
        activity_type=task.activity_type,
        screen_free=task.activity_type in SCREEN_FREE,
        duration_minutes=task.duration_minutes,
        priority_score=task.priority_score,
        priority_level=priority_level(task.priority_score),
        status=task.status,
        reason=task.reason,
        expected_outcome=task.expected_outcome,
        completed_at=task.completed_at,
        actual_minutes=task.actual_minutes,
        original_date=task.original_date,
    )


def plan_out(
    db: Session,
    profile: StudentProfile,
    version: PlanVersion,
    start: date | None = None,
    end: date | None = None,
) -> PlanOut:
    index = SyllabusIndex(db, profile.user_id)
    config = availability_config(db, profile)
    query = select(StudyTask).where(StudyTask.plan_version_id == version.id)
    if start:
        query = query.where(StudyTask.scheduled_date >= start)
    if end:
        query = query.where(StudyTask.scheduled_date <= end)
    tasks = db.scalars(query.order_by(StudyTask.scheduled_date, StudyTask.sequence)).all()

    by_day: dict[date, list[StudyTask]] = defaultdict(list)
    for t in tasks:
        by_day[t.scheduled_date].append(t)
    days = []
    for d in sorted(by_day):
        cap = day_capacity(config, d)
        days.append(
            PlanDay(
                date=d,
                capacity_minutes=cap.study_minutes,
                planned_minutes=sum(t.duration_minutes for t in by_day[d]),
                note=cap.note,
                tasks=[task_out(t, index.subject_names) for t in by_day[d]],
            )
        )
    s = version.summary
    return PlanOut(
        version_id=version.id,
        version=version.version,
        trigger=version.trigger,
        created_at=version.created_at,
        start_date=version.start_date,
        end_date=version.end_date,
        feasibility=Feasibility(
            feasible=s.get("feasible", True),
            required_minutes=s.get("required_minutes", 0),
            capacity_minutes=s.get("capacity_minutes", 0),
            shortfalls=[ShortfallOut(**x) for x in s.get("shortfalls", [])],
            warnings=s.get("warnings", []),
            message=s.get("message", ""),
        ),
        changes=s.get("changes"),
        days=days,
    )


# --- Task actions ---------------------------------------------------------------------------


def _require_pending(task: StudyTask) -> None:
    if task.status != TaskStatus.PENDING:
        raise AppError(409, "task_not_pending", f"This task is already {task.status.value}")


def _log(db: Session, task: StudyTask, event: ActivityEventType, payload: dict, note=None) -> None:
    db.add(
        StudyActivityEvent(
            user_id=task.user_id,
            event_type=event,
            task_id=task.id,
            topic_id=task.topic_id,
            payload=payload,
            note=note,
        )
    )


def complete_task(db: Session, task: StudyTask, now: datetime, actual_minutes: int | None) -> None:
    _require_pending(task)
    task.status = TaskStatus.COMPLETED
    task.completed_at = now
    task.actual_minutes = actual_minutes
    _log(
        db,
        task,
        ActivityEventType.TASK_COMPLETED,
        {
            "activity_type": task.activity_type.value,
            "planned_minutes": task.duration_minutes,
            "actual_minutes": actual_minutes,
            "scheduled_date": task.scheduled_date.isoformat(),
        },
    )
    db.flush()
    _update_topic_status(db, task)
    db.commit()


def _update_topic_status(db: Session, task: StudyTask) -> None:
    """In progress after the first completed task; completed when its learning tasks are done."""
    if task.topic_id is None:
        return
    topic = db.get(Topic, task.topic_id)
    if topic is None or topic.status == TopicStatus.COMPLETED:
        return
    statuses = db.scalars(
        select(StudyTask.status).where(
            StudyTask.plan_version_id == task.plan_version_id,
            StudyTask.topic_id == task.topic_id,
            StudyTask.activity_type != "revise",
        )
    ).all()
    if statuses and all(s == TaskStatus.COMPLETED for s in statuses):
        topic.status = TopicStatus.COMPLETED
    else:
        topic.status = TopicStatus.IN_PROGRESS


def skip_task(db: Session, task: StudyTask, reason: str | None) -> None:
    _require_pending(task)
    task.status = TaskStatus.SKIPPED
    _log(
        db,
        task,
        ActivityEventType.TASK_SKIPPED,
        {"scheduled_date": task.scheduled_date.isoformat()},
        note=reason,
    )
    db.commit()


def reschedule_task(
    db: Session, task: StudyTask, profile: StudentProfile, new_date: date, today: date
) -> None:
    _require_pending(task)
    if new_date < today:
        raise AppError(422, "date_in_past", "Choose today or a later date")
    if new_date == task.scheduled_date:
        return
    if task.subject_id is not None:
        exam = SyllabusIndex(db, profile.user_id).next_exam(task.subject_id, today)
        if exam and new_date >= exam.exam_date:
            raise AppError(
                422,
                "after_exam",
                f"That's on or after the exam ({exam.exam_date:%d %b}); pick an earlier day",
            )
    load = DayLoad(day_capacity(availability_config(db, profile), new_date), profile.break_minutes)
    others = db.scalars(
        select(StudyTask).where(
            StudyTask.plan_version_id == task.plan_version_id,
            StudyTask.scheduled_date == new_date,
            StudyTask.status != TaskStatus.SKIPPED,
            StudyTask.id != task.id,
        )
    ).all()
    for other in others:
        load.add(other.duration_minutes)
    if not load.fits(task.duration_minutes):
        raise AppError(
            409,
            "day_full",
            f"That day only has {max(load.remaining, 0)} of {load.capacity.study_minutes} "
            "study minutes free. Pick another day or shorten other tasks.",
        )
    _log(
        db,
        task,
        ActivityEventType.TASK_RESCHEDULED,
        {"from": task.scheduled_date.isoformat(), "to": new_date.isoformat()},
    )
    task.original_date = task.original_date or task.scheduled_date
    task.scheduled_date = new_date
    task.sequence = max((o.sequence for o in others), default=-1) + 1
    db.commit()
