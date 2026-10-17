"""Subject readiness and rule-based preparation risk (SPEC §10, §22)."""

import uuid
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessment.mastery import WEAK_BELOW
from app.core.config import get_settings
from app.models import ReadinessSnapshot, RiskEvent, StudentProfile, StudyActivityEvent
from app.models.enums import ActivityEventType, RiskLevel, TopicStatus
from app.planning.readiness import TopicReadinessInput, subject_readiness
from app.services import planning as planning_svc
from app.services import revision as revision_svc
from app.services.syllabus import SyllabusIndex


def readiness(db: Session, profile: StudentProfile, today: date) -> list[dict]:
    """Per-subject coverage, mastery and readiness (kept separate), with a daily snapshot."""
    uid = profile.user_id
    index = SyllabusIndex(db, uid)
    risks = revision_svc.risks(db, uid, today)
    out = []
    for subject in index.subjects:
        topics = [t for t in index.topics if index.chapter_subject[t.chapter_id] == subject.id]
        inputs = []
        for t in topics:
            st = index.states.get(t.id)
            inputs.append(
                TopicReadinessInput(
                    id=str(t.id),
                    name=t.name,
                    weightage=t.weightage,
                    completed=t.status == TopicStatus.COMPLETED,
                    mastery=st.mastery if st else None,
                    evidence_count=st.evidence_count if st else 0,
                    forgetting_risk=risks.get(t.id),
                )
            )
        r = subject_readiness(inputs)
        exam = index.next_exam(subject.id, today)
        _snapshot(db, uid, subject.id, today, r)
        history = db.scalars(
            select(ReadinessSnapshot)
            .where(ReadinessSnapshot.subject_id == subject.id)
            .order_by(ReadinessSnapshot.day)
        ).all()
        out.append(
            {
                "subject_id": subject.id,
                "subject_name": subject.name,
                "exam_date": exam.exam_date if exam else None,
                "days_to_exam": (exam.exam_date - today).days if exam else None,
                "coverage": r.coverage,
                "mastery": r.mastery,
                "readiness": r.readiness,
                "assessed_share": r.assessed_share,
                "provisional": r.provisional,
                "evidence": r.evidence,
                "limitations": r.limitations,
                # Only show a trend once there are at least two days of estimates.
                "trend": [
                    {"day": h.day, "readiness": h.readiness, "coverage": h.coverage}
                    for h in history
                ]
                if len(history) >= 2
                else [],
            }
        )
    db.commit()
    return out


def _snapshot(db: Session, user_id: uuid.UUID, subject_id: uuid.UUID, day: date, r) -> None:
    row = db.scalar(
        select(ReadinessSnapshot).where(
            ReadinessSnapshot.subject_id == subject_id, ReadinessSnapshot.day == day
        )
    )
    if row is None:
        row = ReadinessSnapshot(user_id=user_id, subject_id=subject_id, day=day)
        db.add(row)
    row.coverage, row.mastery, row.readiness = r.coverage, r.mastery, r.readiness
    row.assessed_share, row.provisional = r.assessed_share, r.provisional
    row.evidence = {"evidence": r.evidence, "limitations": r.limitations}
    db.flush()  # the session doesn't autoflush; the history query below must see this row


def risk_signals(
    db: Session, profile: StudentProfile, today: date, subjects: list[dict] | None = None
) -> list[dict]:
    """Explicit, threshold-based signals. Each has a severity, a reason and the numbers used."""
    settings = get_settings()
    uid = profile.user_id
    signals: list[dict] = []
    subjects = subjects if subjects is not None else readiness(db, profile, today)

    recent = db.scalars(
        select(StudyActivityEvent).where(
            StudyActivityEvent.user_id == uid,
            StudyActivityEvent.event_type.in_(
                [ActivityEventType.TASK_MISSED, ActivityEventType.TASK_SKIPPED]
            ),
        )
    ).all()
    week_ago = today - timedelta(days=7)
    misses = [
        e
        for e in recent
        if date.fromisoformat(e.payload.get("scheduled_date", today.isoformat())) >= week_ago
    ]
    if len(misses) >= settings.recovery_overdue_tasks:
        signals.append(
            {
                "key": "overdue_tasks",
                "severity": "medium",
                "message": f"{len(misses)} tasks were skipped or missed in the last 7 days.",
            }
        )

    version = planning_svc.current_version(db, uid)
    if version is not None:
        summary = version.summary
        cap = summary.get("capacity_minutes") or 0
        req = summary.get("required_minutes") or 0
        if cap and req / cap >= settings.recovery_workload_ratio:
            signals.append(
                {
                    "key": "workload",
                    "severity": "high",
                    "message": f"The remaining work needs about {req // 60} h but only "
                    f"{cap // 60} h is available before the exams.",
                }
            )
        elif not summary.get("feasible", True):
            signals.append(
                {"key": "infeasible", "severity": "high", "message": summary.get("message", "")}
            )

    index = SyllabusIndex(db, uid)
    for s in subjects:
        days = s["days_to_exam"]
        if days is None or days > settings.recovery_exam_window_days:
            continue
        topics = [t for t in index.topics if index.chapter_subject[t.chapter_id] == s["subject_id"]]
        unprepared = [
            t
            for t in topics
            if (st := index.states.get(t.id)) is None
            or st.mastery is None
            or st.mastery < WEAK_BELOW
        ]
        if topics and len(unprepared) / len(topics) >= settings.recovery_unprepared_share:
            signals.append(
                {
                    "key": "exam_unprepared",
                    "severity": "high",
                    "subject_id": str(s["subject_id"]),
                    "message": f"{s['subject_name']} exam in {days} days with {len(unprepared)} "
                    f"of {len(topics)} topics weak or not yet assessed.",
                }
            )
    return signals


def risk_level(signals: list[dict]) -> RiskLevel:
    if any(s["severity"] == "high" for s in signals):
        return RiskLevel.HIGH
    if signals:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


def overview(db: Session, profile: StudentProfile, today: date) -> dict:
    subjects = readiness(db, profile, today)
    signals = risk_signals(db, profile, today, subjects)
    level = risk_level(signals)
    last = db.scalar(
        select(RiskEvent)
        .where(RiskEvent.user_id == profile.user_id)
        .order_by(RiskEvent.created_at.desc())
        .limit(1)
    )
    if last is None or last.level != level:
        db.add(RiskEvent(user_id=profile.user_id, level=level, signals=signals))
        db.commit()
    return {
        "subjects": subjects,
        "risk": {
            "level": level,
            "signals": signals,
            "recovery_recommended": level == RiskLevel.HIGH
            or any(s["key"] == "overdue_tasks" for s in signals),
        },
        "note": (
            "Readiness is the share of the syllabus you've demonstrated in assessments, "
            "discounted for topics due for revision. It is not a probability of passing or a "
            "predicted score."
        ),
    }
