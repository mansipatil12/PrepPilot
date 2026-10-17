"""Exam rescue / backlog recovery proposals (SPEC §10, §23).

A proposal is computed with the normal scheduler (same constraints, same daily limits) in a
recovery mode, saved as a RecoveryDecision with a preview, and only applied when the student
accepts it. Accepting re-computes it (deterministic) and creates a new plan version.
"""

import uuid
from collections import defaultdict
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import RecoveryDecision, StudentProfile, StudyActivityEvent, StudyTask
from app.models.enums import (
    ActivityEventType,
    ActivityType,
    DecisionStatus,
    RecoveryMode,
    TaskStatus,
)
from app.services import planning as planning_svc
from app.services import readiness as readiness_svc

MODE_DESCRIPTIONS = {
    RecoveryMode.BALANCED: (
        "Balanced: trims each topic to reading, practice and a check, and spreads effort across "
        "all subjects, weak and important topics first."
    ),
    RecoveryMode.MAX_ATTAINABLE: (
        "Maximum attainable: goes after the topics where the time spent should gain the most "
        "(important and weak, not too long), while still covering each subject's top topics."
    ),
}


def _summarise(db: Session, preview: planning_svc.PlanPreview) -> dict:
    result, inp = preview.result, preview.inp
    names = inp.subject_names
    before: dict[str, int] = defaultdict(int)
    videos_before = 0
    if preview.previous is not None:
        for t in db.scalars(
            select(StudyTask).where(
                StudyTask.plan_version_id == preview.previous.id,
                StudyTask.status == TaskStatus.PENDING,
                StudyTask.scheduled_date >= preview.replan_from,
            )
        ):
            before[str(t.subject_id)] += t.duration_minutes
            videos_before += t.activity_type == ActivityType.WATCH_VIDEO
    after: dict[str, int] = defaultdict(int)
    covered: dict[str, set] = defaultdict(set)
    for t in result.tasks:
        after[t.subject_id] += t.minutes
        if t.activity_type == ActivityType.QUIZ and t.topic_id:
            covered[t.subject_id].add(t.topic_id)
    totals = defaultdict(int)
    for t in inp.topics:
        if t.subject_id in inp.exams and t.status != "completed":
            totals[t.subject_id] += 1
    subjects = [
        {
            "subject_id": sid,
            "subject_name": names.get(sid, ""),
            "minutes_before": before.get(sid, 0),
            "minutes_after": after.get(sid, 0),
            "topics_fully_covered": len(covered[sid]),
            "topics_open": totals[sid],
        }
        for sid in sorted(set(before) | set(after) | set(totals), key=lambda k: names.get(k, k))
        if sid in names
    ]
    deferred = [
        {"subject_name": s.subject_name, "exam_date": s.exam_date.isoformat(), **t}
        for s in result.shortfalls
        for t in s.topics
    ]
    videos_after = sum(t.activity_type == ActivityType.WATCH_VIDEO for t in result.tasks)
    trade_offs = []
    if videos_before > videos_after:
        trade_offs.append(
            f"{videos_before - videos_after} video sessions replaced by reading and practice."
        )
    if deferred:
        trade_offs.append(
            f"{len(deferred)} topic{'s' * (len(deferred) != 1)} may not fit before the exam "
            "(listed below) — you can still study them if time frees up."
        )
    trade_offs.append("Revision before each exam and every daily study limit are kept.")
    return {
        "feasible": result.feasible,
        "replan_from": preview.replan_from.isoformat(),
        "required_minutes": result.required_minutes,
        "capacity_minutes": result.capacity_minutes,
        "subjects": subjects,
        "deferred": deferred,
        "trade_offs": trade_offs,
        "warnings": result.warnings,
        "task_count": len(result.tasks),
    }


def status(db: Session, profile: StudentProfile, today: date) -> dict:
    signals = readiness_svc.risk_signals(db, profile, today)
    level = readiness_svc.risk_level(signals)
    settings = get_settings()
    return {
        "recommended": level.value == "high" or any(s["key"] == "overdue_tasks" for s in signals),
        "level": level,
        "signals": signals,
        "thresholds": {
            "overdue_tasks": settings.recovery_overdue_tasks,
            "workload_ratio": settings.recovery_workload_ratio,
            "exam_window_days": settings.recovery_exam_window_days,
            "unprepared_share": settings.recovery_unprepared_share,
            "min_coverage": settings.recovery_min_coverage,
        },
        "modes": [{"mode": m, "description": d} for m, d in MODE_DESCRIPTIONS.items()],
        "pending": [
            decision_out(d)
            for d in db.scalars(
                select(RecoveryDecision).where(
                    RecoveryDecision.user_id == profile.user_id,
                    RecoveryDecision.status == DecisionStatus.PROPOSED,
                )
            )
        ],
    }


def propose(
    db: Session,
    profile: StudentProfile,
    today: date,
    mode: RecoveryMode,
    kind: str = "recovery",
    signals: list[dict] | None = None,
) -> RecoveryDecision:
    preview = planning_svc.create_version(
        db,
        profile,
        today,
        trigger=f"{kind}:{mode.value}",
        mode=mode.value,
        min_coverage=get_settings().recovery_min_coverage,
        persist=False,
    )
    for old in db.scalars(
        select(RecoveryDecision).where(
            RecoveryDecision.user_id == profile.user_id,
            RecoveryDecision.status == DecisionStatus.PROPOSED,
        )
    ):
        old.status = DecisionStatus.SUPERSEDED
    decision = RecoveryDecision(
        user_id=profile.user_id,
        kind=kind,
        mode=mode,
        base_version=preview.previous.version if preview.previous else None,
        signals=signals if signals is not None else readiness_svc.risk_signals(db, profile, today),
        preview={"description": MODE_DESCRIPTIONS[mode], **_summarise(db, preview)},
    )
    db.add(decision)
    db.flush()
    return decision


def _get(db: Session, decision_id: uuid.UUID, user_id: uuid.UUID) -> RecoveryDecision:
    d = db.scalar(
        select(RecoveryDecision).where(
            RecoveryDecision.id == decision_id, RecoveryDecision.user_id == user_id
        )
    )
    if d is None:
        raise AppError(404, "not_found", "Recovery proposal not found")
    if d.status != DecisionStatus.PROPOSED:
        raise AppError(409, "not_pending", f"This proposal was already {d.status.value}")
    return d


def accept(
    db: Session, profile: StudentProfile, decision_id: uuid.UUID, today: date, now: datetime
):
    d = _get(db, decision_id, profile.user_id)
    version = planning_svc.create_version(
        db,
        profile,
        today,
        trigger=f"{d.kind}:{d.mode.value}",
        mode=d.mode.value,
        min_coverage=get_settings().recovery_min_coverage,
    )
    d.status = DecisionStatus.ACCEPTED
    d.decided_at = now
    d.plan_version_id = version.id
    db.add(
        StudyActivityEvent(
            user_id=profile.user_id,
            event_type=ActivityEventType.RECOVERY_ACCEPTED,
            payload={"decision_id": str(d.id), "mode": d.mode.value, "version": version.version},
        )
    )
    db.commit()
    return version


def reject(db: Session, user_id: uuid.UUID, decision_id: uuid.UUID, now: datetime) -> None:
    d = _get(db, decision_id, user_id)
    d.status = DecisionStatus.REJECTED
    d.decided_at = now
    db.commit()


def decision_out(d: RecoveryDecision) -> dict:
    return {
        "id": d.id,
        "kind": d.kind,
        "mode": d.mode,
        "status": d.status,
        "created_at": d.created_at,
        "signals": d.signals,
        "preview": d.preview,
    }
