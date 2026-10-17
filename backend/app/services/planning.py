"""Bridges the database and the pure planning engine (app/planning), and runs the adaptive loop.

Adaptive loop (SPEC §9, §20):
- Every plan change creates a new PlanVersion; older versions are left untouched for history.
- A new version keeps every completed task and everything dated before `replan_from`, and
  regenerates only from `replan_from` onwards. Work already done (or kept) is not scheduled
  again, and kept tasks on regenerated days count against those days' capacity.
- Triggers and when they re-plan:
  * assessment submitted → from tomorrow, only if some topic's mastery band changed or moved
    by ≥ MASTERY_REPLAN_DELTA (today's commitments stay stable);
  * task skipped → from tomorrow;
  * tasks missed (still pending after their day, detected by `sync`) → from today;
  * availability changed → from the first day whose capacity actually changed;
  * task completed → never (nothing about the remaining plan needs to move).
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.assessment.mastery import WEAK_BELOW, MasteryBand, band_for
from app.core.errors import AppError
from app.models import (
    AvailabilityException,
    AvailabilityWindow,
    Commitment,
    PlanVersion,
    PrioritySnapshot,
    SchedulingWeights,
    StudentProfile,
    StudyActivityEvent,
    StudyPlan,
    StudyTask,
    Topic,
)
from app.models.enums import ActivityEventType, ActivityType, TaskStatus, TopicStatus
from app.planning.availability import AvailabilityConfig, DayLoad, TimeRange, day_capacity
from app.planning.priority import (
    FACTOR_LABELS,
    PriorityWeights,
    TopicInput,
    bucket_for,
    explain,
)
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
from app.services import mistakes as mistakes_svc
from app.services import revision as revision_svc
from app.services.syllabus import SyllabusIndex

MASTERY_REPLAN_DELTA = 0.10
WEAK_PREREQ_MIN_EVIDENCE = 3
LEARNING_STATUSES_DONE = (TaskStatus.COMPLETED,)


# --- Inputs ---------------------------------------------------------------------------------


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


def load_weights(db: Session, user_id: uuid.UUID) -> PriorityWeights:
    row = db.scalar(select(SchedulingWeights).where(SchedulingWeights.user_id == user_id))
    if row is None:
        return PriorityWeights()
    return PriorityWeights(**{k: getattr(row, k) for k in PriorityWeights().as_dict()})


def build_plan_input(db: Session, profile: StudentProfile, today: date) -> PlanInput:
    index = SyllabusIndex(db, profile.user_id)
    open_mistakes = mistakes_svc.unresolved_counts(db, profile.user_id)
    risks = revision_svc.risks(db, profile.user_id, today)
    names = {t.id: t.name for t in index.topics}
    topics = []
    for t in index.topics:
        state = index.states.get(t.id)
        subject_id = index.chapter_subject[t.chapter_id]
        weak_prereqs = []
        if band_for(state.mastery if state else None) != MasteryBand.STRONG:
            for p in index.prereqs.get(t.id, []):
                ps = index.states.get(p)
                if (
                    ps is not None
                    and ps.mastery is not None
                    and ps.mastery < WEAK_BELOW
                    and ps.evidence_count >= WEAK_PREREQ_MIN_EVIDENCE
                ):
                    weak_prereqs.append((str(p), names.get(p, "a prerequisite")))
        topics.append(
            TopicInput(
                id=str(t.id),
                name=t.name,
                subject_id=str(subject_id),
                subject_name=index.subject_names[subject_id],
                difficulty=t.difficulty,
                weightage=t.weightage,
                estimated_minutes=t.estimated_minutes,
                mastery=state.mastery if state else None,
                status=t.status.value,
                prerequisite_ids=[str(p) for p in index.prereqs.get(t.id, [])],
                open_mistakes=open_mistakes.get(t.id, 0),
                forgetting_risk=risks.get(t.id),
                weak_prereqs=weak_prereqs,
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
        weights=load_weights(db, profile.user_id),
        revisions=revision_svc.revision_items(db, profile.user_id, today),
    )


def current_version(db: Session, user_id: uuid.UUID) -> PlanVersion | None:
    return db.scalar(
        select(PlanVersion)
        .where(PlanVersion.user_id == user_id)
        .order_by(PlanVersion.version.desc())
        .limit(1)
    )


# --- Building a version ---------------------------------------------------------------------


@dataclass
class ChangeContext:
    """Why a re-plan happened — used to explain the resulting changes."""

    mastery: dict[str, tuple[float | None, float | None]] = field(default_factory=dict)
    skipped_topics: set[str] = field(default_factory=set)
    missed_topics: set[str] = field(default_factory=set)
    availability_changed: bool = False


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


def _topic_reason(tid: str, more: bool, ctx: ChangeContext) -> str:
    if tid in ctx.mastery:
        before, after = ctx.mastery[tid]
        b = "not assessed" if before is None else f"{before:.0%}"
        a = "not assessed" if after is None else f"{after:.0%}"
        direction = "more practice" if more else "less time needed"
        return f"mastery {b} → {a} after your quiz, so {direction}"
    if tid in ctx.skipped_topics:
        return "work you skipped was rescheduled"
    if tid in ctx.missed_topics:
        return "work you missed was rescheduled"
    if ctx.availability_changed:
        return "your available study time changed"
    return "rebalanced around the other changes"


def _diff(
    db: Session,
    previous: PlanVersion | None,
    result: PlanResult,
    replan_from: date,
    ctx: ChangeContext,
    names: dict[str, str],
) -> tuple[str | None, list[dict]]:
    if previous is None:
        return None, []
    before: dict[str, int] = defaultdict(int)
    for tid, minutes in db.execute(
        select(StudyTask.topic_id, StudyTask.duration_minutes).where(
            StudyTask.plan_version_id == previous.id,
            StudyTask.status == TaskStatus.PENDING,
            StudyTask.scheduled_date >= replan_from,
            StudyTask.topic_id.is_not(None),
        )
    ):
        before[str(tid)] += minutes
    after: dict[str, int] = defaultdict(int)
    for t in result.tasks:
        if t.topic_id:
            after[t.topic_id] += t.minutes
    details = []
    for tid in sorted(set(before) | set(after), key=lambda k: names.get(k, k)):
        b, a = before.get(tid, 0), after.get(tid, 0)
        if b == a:
            continue
        details.append(
            {
                "topic_id": tid,
                "topic_name": names.get(tid, "A topic"),
                "before_minutes": b,
                "after_minutes": a,
                "reason": _topic_reason(tid, a > b, ctx),
            }
        )
    if not details:
        return "No change to the remaining schedule.", []
    more = sum(d["after_minutes"] > d["before_minutes"] for d in details)
    less = len(details) - more
    summary = (
        f"From {replan_from:%a %d %b}: {more} topic{'s' * (more != 1)} got more time and "
        f"{less} got less."
    )
    return summary, details


@dataclass
class PlanPreview:
    """A plan computed but not saved — used to preview recovery proposals."""

    result: PlanResult
    inp: PlanInput
    previous: PlanVersion | None
    replan_from: date
    changes: str | None
    change_details: list[dict]


def create_version(
    db: Session,
    profile: StudentProfile,
    today: date,
    trigger: str,
    replan_from: date | None = None,
    ctx: ChangeContext | None = None,
    mode: str = "normal",
    min_coverage: float = 0.0,
    persist: bool = True,
):
    """Create a new plan version regenerated from `replan_from` (default: today).

    With `persist=False`, returns a PlanPreview instead and writes nothing.
    """
    replan_from = replan_from or today
    ctx = ctx or ChangeContext()
    inp = build_plan_input(db, profile, replan_from)
    inp.mode = mode
    inp.min_coverage = min_coverage
    if not inp.exams:
        raise AppError(
            422, "no_upcoming_exams", "Add at least one upcoming exam date before generating a plan"
        )
    if not inp.topics:
        raise AppError(422, "no_topics", "Add syllabus topics before generating a plan")

    previous = current_version(db, profile.user_id)
    kept: list[StudyTask] = []
    if previous is not None:
        kept = db.scalars(select(StudyTask).where(StudyTask.plan_version_id == previous.id)).all()
        kept = [
            t for t in kept if t.status in LEARNING_STATUSES_DONE or t.scheduled_date < replan_from
        ]
        # Work that's done, or still planned before replan_from, isn't scheduled again.
        for t in kept:
            if t.topic_id and t.status in (TaskStatus.COMPLETED, TaskStatus.PENDING):
                inp.done_activities.setdefault(str(t.topic_id), []).append(t.activity_type.value)
            if t.scheduled_date >= replan_from:
                minutes, count = inp.day_usage.get(t.scheduled_date, (0, 0))
                inp.day_usage[t.scheduled_date] = (minutes + t.duration_minutes, count + 1)

    result = generate_plan(inp)
    names = {t.id: t.name for t in inp.topics}
    changes, change_details = _diff(db, previous, result, replan_from, ctx, names)
    if not persist:
        return PlanPreview(result, inp, previous, replan_from, changes, change_details)

    plan = db.scalar(select(StudyPlan).where(StudyPlan.user_id == profile.user_id))
    if plan is None:
        plan = StudyPlan(user_id=profile.user_id)
        db.add(plan)
        db.flush()
    version_no = (
        db.scalar(select(func.max(PlanVersion.version)).where(PlanVersion.plan_id == plan.id)) or 0
    ) + 1
    shortfall_topics = {t["id"] for s in result.shortfalls for t in s.topics}
    version = PlanVersion(
        user_id=profile.user_id,
        plan_id=plan.id,
        version=version_no,
        trigger=trigger,
        start_date=min([replan_from] + [t.scheduled_date for t in kept]),
        end_date=result.end_date,
        summary={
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
            "replan_from": replan_from.isoformat(),
            "changes": changes,
            "change_details": change_details,
            "weights": inp.weights.as_dict(),
            "mode": mode,
        },
    )
    db.add(version)
    db.flush()

    for t in kept:  # copy, so earlier versions remain intact snapshots
        db.add(
            StudyTask(
                user_id=t.user_id,
                plan_version_id=version.id,
                subject_id=t.subject_id,
                topic_id=t.topic_id,
                title=t.title,
                scheduled_date=t.scheduled_date,
                sequence=t.sequence,
                activity_type=t.activity_type,
                duration_minutes=t.duration_minutes,
                priority_score=t.priority_score,
                status=t.status,
                reason=t.reason,
                expected_outcome=t.expected_outcome,
                completed_at=t.completed_at,
                actual_minutes=t.actual_minutes,
                original_date=t.original_date,
            )
        )
    for t in result.tasks:
        usage = inp.day_usage.get(t.day, (0, 0))[1]
        db.add(
            StudyTask(
                user_id=profile.user_id,
                plan_version_id=version.id,
                subject_id=uuid.UUID(t.subject_id),
                topic_id=uuid.UUID(t.topic_id) if t.topic_id else None,
                title=t.title,
                scheduled_date=t.day,
                sequence=t.sequence + usage,
                activity_type=t.activity_type,
                duration_minutes=t.minutes,
                priority_score=t.priority_score,
                reason=t.reason,
                expected_outcome=t.expected_outcome,
            )
        )
    by_id = {t.id: t for t in inp.topics}
    for tid, p in result.priorities.items():
        topic = by_id[tid]
        db.add(
            PrioritySnapshot(
                user_id=profile.user_id,
                plan_version_id=version.id,
                topic_id=uuid.UUID(tid),
                score=p.score,
                bucket=bucket_for(topic, p, tid in shortfall_topics),
                factors={k: round(v, 4) for k, v in p.factors.items()},
                contributions={k: round(v, 4) for k, v in p.contributions.items()},
                weightage_unknown=p.weightage_unknown,
                explanation=explain(topic, p, inp.exams.get(topic.subject_id)),
            )
        )
    db.add(
        StudyActivityEvent(
            user_id=profile.user_id,
            event_type=(
                ActivityEventType.PLAN_GENERATED
                if trigger == "manual"
                else ActivityEventType.PLAN_ADAPTED
            ),
            payload={
                "version": version_no,
                "trigger": trigger,
                "replan_from": replan_from.isoformat(),
                "feasible": result.feasible,
                "changes": changes,
            },
        )
    )
    db.flush()
    return version


def generate_and_save(
    db: Session, profile: StudentProfile, today: date, trigger: str = "manual"
) -> PlanVersion:
    version = create_version(db, profile, today, trigger)
    db.commit()
    return version


def _adapt(
    db: Session, profile: StudentProfile, today: date, trigger: str, replan_from: date, ctx
) -> PlanVersion | None:
    """Re-plan if there's a plan and something left to plan; swallow 'nothing to plan' cases."""
    version = current_version(db, profile.user_id)
    if version is None or replan_from > version.end_date:
        return None
    try:
        return create_version(db, profile, today, trigger, replan_from, ctx)
    except AppError as exc:
        if exc.code in {"no_upcoming_exams", "no_topics"}:
            return None
        raise


# --- Triggers -------------------------------------------------------------------------------


def on_assessment_submitted(
    db: Session,
    profile: StudentProfile,
    today: date,
    mastery_changes: dict[uuid.UUID, tuple[float | None, float | None]],
) -> PlanVersion | None:
    meaningful = {
        str(tid): (b, a)
        for tid, (b, a) in mastery_changes.items()
        if band_for(b) != band_for(a)
        or (b is not None and a is not None and abs(a - b) >= MASTERY_REPLAN_DELTA)
    }
    if not meaningful:
        return None
    return _adapt(
        db,
        profile,
        today,
        "assessment_submitted",
        today + timedelta(days=1),
        ChangeContext(mastery=meaningful),
    )


def on_revision_recorded(db: Session, profile: StudentProfile, today: date) -> PlanVersion | None:
    """A recall result moved a revision date: re-plan from tomorrow so it's scheduled."""
    return _adapt(
        db, profile, today, "revision_recorded", today + timedelta(days=1), ChangeContext()
    )


def on_task_skipped(
    db: Session, profile: StudentProfile, today: date, task: StudyTask
) -> PlanVersion | None:
    ctx = ChangeContext(skipped_topics={str(task.topic_id)} if task.topic_id else set())
    return _adapt(db, profile, today, "task_skipped", today + timedelta(days=1), ctx)


def on_availability_changed(
    db: Session, profile: StudentProfile, today: date, old: AvailabilityConfig
) -> PlanVersion | None:
    version = current_version(db, profile.user_id)
    if version is None:
        return None
    new = availability_config(db, profile)
    day = today
    while day <= version.end_date:
        if day_capacity(old, day).study_minutes != day_capacity(new, day).study_minutes or (
            old.session_minutes != new.session_minutes or old.break_minutes != new.break_minutes
        ):
            return _adapt(
                db,
                profile,
                today,
                "availability_changed",
                day,
                ChangeContext(availability_changed=True),
            )
        day += timedelta(days=1)
    return None


@dataclass
class SyncResult:
    adapted: PlanVersion | None = None
    missed_minutes: int = 0
    needs_review: bool = False  # too much missed work to re-plan without the student's say


def sync(
    db: Session, profile: StudentProfile, today: date, auto_replan_max_minutes: int | None = None
) -> SyncResult:
    """Mark overdue pending tasks as missed. Small amounts of missed work are re-planned
    automatically; above `auto_replan_max_minutes` the caller should propose a backlog-recovery
    plan for the student to review instead (SPEC §23)."""
    version = current_version(db, profile.user_id)
    if version is None:
        return SyncResult()
    overdue = db.scalars(
        select(StudyTask).where(
            StudyTask.plan_version_id == version.id,
            StudyTask.status == TaskStatus.PENDING,
            StudyTask.scheduled_date < today,
        )
    ).all()
    if not overdue:
        return SyncResult()
    for t in overdue:
        t.status = TaskStatus.MISSED
        db.add(
            StudyActivityEvent(
                user_id=t.user_id,
                event_type=ActivityEventType.TASK_MISSED,
                task_id=t.id,
                topic_id=t.topic_id,
                payload={
                    "scheduled_date": t.scheduled_date.isoformat(),
                    "activity_type": t.activity_type.value,
                    "planned_minutes": t.duration_minutes,
                },
            )
        )
    db.flush()
    missed = sum(t.duration_minutes for t in overdue)
    if auto_replan_max_minutes is not None and missed > auto_replan_max_minutes:
        db.commit()
        return SyncResult(missed_minutes=missed, needs_review=True)
    ctx = ChangeContext(missed_topics={str(t.topic_id) for t in overdue if t.topic_id})
    adapted = _adapt(db, profile, today, "missed_tasks", today, ctx)
    db.commit()
    return SyncResult(adapted=adapted, missed_minutes=missed)


# --- Output ---------------------------------------------------------------------------------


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
                planned_minutes=sum(
                    t.duration_minutes for t in by_day[d] if t.status != TaskStatus.SKIPPED
                ),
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
        change_details=s.get("change_details", []),
        replan_from=s.get("replan_from"),
        days=days,
    )


def priorities_out(db: Session, version: PlanVersion) -> list[dict]:
    index = SyllabusIndex(db, version.user_id)
    topics = {t.id: t for t in index.topics}
    rows = db.scalars(
        select(PrioritySnapshot)
        .where(PrioritySnapshot.plan_version_id == version.id)
        .order_by(PrioritySnapshot.score.desc())
    ).all()
    out = []
    for r in rows:
        topic = topics.get(r.topic_id)
        if topic is None:
            continue
        top = sorted(r.contributions.items(), key=lambda kv: kv[1], reverse=True)
        out.append(
            {
                "topic_id": r.topic_id,
                "topic_name": topic.name,
                "subject_id": index.chapter_subject[topic.chapter_id],
                "subject_name": index.subject_names[index.chapter_subject[topic.chapter_id]],
                "score": r.score,
                "bucket": r.bucket,
                "weightage_unknown": r.weightage_unknown,
                "explanation": r.explanation,
                "factors": [
                    {
                        "key": k,
                        "label": FACTOR_LABELS[k],
                        "value": r.factors[k],
                        "contribution": v,
                    }
                    for k, v in top
                ],
                "plan_version": version.version,
            }
        )
    return out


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


def complete_task(
    db: Session,
    task: StudyTask,
    now: datetime,
    actual_minutes: int | None,
    today: date | None = None,
) -> None:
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
    _update_topic_status(db, task, today or now.date())
    db.commit()


def _update_topic_status(db: Session, task: StudyTask, today: date) -> None:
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
            StudyTask.activity_type.not_in([ActivityType.REVISE]),
        )
    ).all()
    if statuses and all(s == TaskStatus.COMPLETED for s in statuses):
        topic.status = TopicStatus.COMPLETED
        revision_svc.ensure_schedule(db, topic, today)  # finished topics start spaced revision
    else:
        topic.status = TopicStatus.IN_PROGRESS


def skip_task(
    db: Session, task: StudyTask, profile: StudentProfile, today: date, reason: str | None
) -> PlanVersion | None:
    _require_pending(task)
    task.status = TaskStatus.SKIPPED
    _log(
        db,
        task,
        ActivityEventType.TASK_SKIPPED,
        {
            "scheduled_date": task.scheduled_date.isoformat(),
            "activity_type": task.activity_type.value,
            "planned_minutes": task.duration_minutes,
        },
        note=reason,
    )
    db.flush()
    adapted = on_task_skipped(db, profile, today, task)
    db.commit()
    return adapted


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
            StudyTask.status.not_in([TaskStatus.SKIPPED, TaskStatus.MISSED]),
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
