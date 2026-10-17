"""Rules-based behaviour metrics and SWOT analysis (SPEC §5).

Everything here is computed from recorded study events, assessments and the plan, with the
evidence attached to each observation. It describes study behaviour only: no inferences about
health, personality or ability are made. Thresholds are constants so they can be tuned/tested.
"""

import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessment.calibration import CalibrationStatus
from app.assessment.mastery import MIN_CONFIDENT_EVIDENCE, STRONG_FROM, WEAK_BELOW
from app.models import (
    Assessment,
    MasterySnapshot,
    StudentProfile,
    StudyActivityEvent,
    StudyTask,
)
from app.models.enums import ActivityEventType, AssessmentStatus, TaskStatus, TopicStatus
from app.planning.availability import day_capacity
from app.services import mistakes as mistakes_svc
from app.services import planning as planning_svc
from app.services.mastery import TopicKnowledge
from app.services.syllabus import SyllabusIndex

WINDOW_DAYS = 28
GOOD_COMPLETION = 0.8
LOW_COMPLETION = 0.6
MIN_PLANNED_FOR_RATE = 5
RECENT_MISSES = 3
SPARE_MINUTES = 60
EXAM_SOON_DAYS = 7
UNPREPARED_SHARE = 0.4
MIN_WEAK_EVIDENCE = 3

ACTIVITY_NAMES = {
    "watch_video": "video",
    "read": "reading",
    "handwritten_notes": "note-writing",
    "active_recall": "active recall",
    "practice_questions": "practice",
    "revise": "revision",
    "quiz": "quiz",
    "review_mistakes": "mistake review",
}


def _task_events(db: Session, user_id: uuid.UUID, start: date, end: date) -> list:
    events = db.scalars(
        select(StudyActivityEvent).where(
            StudyActivityEvent.user_id == user_id,
            StudyActivityEvent.event_type.in_(
                [
                    ActivityEventType.TASK_COMPLETED,
                    ActivityEventType.TASK_SKIPPED,
                    ActivityEventType.TASK_MISSED,
                ]
            ),
        )
    ).all()
    out = []
    for e in events:
        day = date.fromisoformat(e.payload.get("scheduled_date", e.created_at.date().isoformat()))
        if start <= day <= end:
            out.append((day, e))
    return out


def behavior(db: Session, profile: StudentProfile, today: date, days: int = WINDOW_DAYS) -> dict:
    """Planned vs completed work, skips/misses, time per activity, quiz and mastery trends."""
    uid = profile.user_id
    start = today - timedelta(days=days - 1)
    events = _task_events(db, uid, start, today)

    daily = {start + timedelta(days=i): {"planned": 0, "completed": 0} for i in range(days)}
    minutes_by_activity: dict[str, int] = defaultdict(int)
    counts = {"completed": 0, "skipped": 0, "missed": 0}
    skipped_by_activity: dict[str, int] = defaultdict(int)
    planned_by_activity: dict[str, int] = defaultdict(int)
    for day, e in events:
        planned = int(e.payload.get("planned_minutes") or 0)
        activity = e.payload.get("activity_type", "other")
        daily[day]["planned"] += planned
        planned_by_activity[activity] += 1
        if e.event_type == ActivityEventType.TASK_COMPLETED:
            counts["completed"] += 1
            spent = int(e.payload.get("actual_minutes") or planned)
            daily[day]["completed"] += spent
            minutes_by_activity[activity] += spent
        elif e.event_type == ActivityEventType.TASK_SKIPPED:
            counts["skipped"] += 1
            skipped_by_activity[activity] += 1
        else:
            counts["missed"] += 1
    planned_total = sum(counts.values())
    rescheduled = len(
        db.scalars(
            select(StudyActivityEvent.id).where(
                StudyActivityEvent.user_id == uid,
                StudyActivityEvent.event_type == ActivityEventType.TASK_RESCHEDULED,
                StudyActivityEvent.created_at >= datetime.combine(start, datetime.min.time()),
            )
        ).all()
    )

    assessments = db.scalars(
        select(Assessment)
        .where(Assessment.user_id == uid, Assessment.status == AssessmentStatus.SUBMITTED)
        .order_by(Assessment.submitted_at)
    ).all()

    return {
        "window_days": days,
        "start_date": start,
        "end_date": today,
        "tasks_planned": planned_total,
        "tasks_completed": counts["completed"],
        "tasks_skipped": counts["skipped"],
        "tasks_missed": counts["missed"],
        "tasks_rescheduled": rescheduled,
        "completion_rate": (counts["completed"] / planned_total) if planned_total else None,
        "minutes_planned": sum(d["planned"] for d in daily.values()),
        "minutes_completed": sum(d["completed"] for d in daily.values()),
        "minutes_by_activity": dict(minutes_by_activity),
        "skip_rate_by_activity": {
            k: skipped_by_activity[k] / planned_by_activity[k]
            for k in planned_by_activity
            if planned_by_activity[k] >= 2
        },
        "daily": [
            {"date": d, "planned_minutes": v["planned"], "completed_minutes": v["completed"]}
            for d, v in sorted(daily.items())
        ],
        "assessment_scores": [
            {
                "date": a.submitted_at.date(),
                "title": a.title,
                "score": (a.correct_count or 0) / a.total_count if a.total_count else 0.0,
            }
            for a in assessments
        ],
        "mastery_trend": _mastery_trend(db, uid),
    }


def _mastery_trend(db: Session, user_id: uuid.UUID) -> list[dict]:
    """Average assessed mastery per subject after each day that had new evidence."""
    index = SyllabusIndex(db, user_id)
    topic_subject = {t.id: index.chapter_subject[t.chapter_id] for t in index.topics}
    latest: dict[uuid.UUID, float] = {}
    series: dict[date, dict[str, float]] = {}
    for snap in db.scalars(
        select(MasterySnapshot)
        .where(MasterySnapshot.user_id == user_id)
        .order_by(MasterySnapshot.computed_at)
    ):
        if snap.topic_id not in topic_subject:
            continue
        if snap.mastery is not None:
            latest[snap.topic_id] = snap.mastery
        by_subject: dict[uuid.UUID, list[float]] = defaultdict(list)
        for tid, value in latest.items():
            by_subject[topic_subject[tid]].append(value)
        series[snap.computed_at.date()] = {
            index.subject_names[sid]: round(sum(v) / len(v), 4) for sid, v in by_subject.items()
        }
    return [{"date": d, "subjects": v} for d, v in sorted(series.items())]


def _obs(title: str, detail: str, evidence: list[str], topic_id=None) -> dict:
    return {"title": title, "detail": detail, "evidence": evidence, "topic_id": topic_id}


def swot(db: Session, profile: StudentProfile, today: date, now: datetime) -> dict:
    uid = profile.user_id
    index = SyllabusIndex(db, uid)
    knowledge = TopicKnowledge(db, uid, now)
    metrics = behavior(db, profile, today)
    mistake_counts = mistakes_svc.unresolved_counts(db, uid)
    version = planning_svc.current_version(db, uid)
    subject_of = {t.id: index.chapter_subject[t.chapter_id] for t in index.topics}
    names = index.subject_names
    strengths, weaknesses, opportunities, threats, suggestions = [], [], [], [], []

    def state(tid):
        return index.states.get(tid)

    def mastery_line(tid) -> str:
        s = state(tid)
        return f"Mastery {s.mastery:.0%} from {s.evidence_count} graded answers"

    # --- Topic-level strengths and weaknesses --------------------------------------------
    for t in index.topics:
        s = state(t.id)
        if s is None or s.mastery is None:
            continue
        subject = names[subject_of[t.id]]
        if s.mastery >= STRONG_FROM and s.evidence_count >= MIN_CONFIDENT_EVIDENCE:
            strengths.append(
                _obs(
                    f"{t.name} ({subject})",
                    "Consistently strong results.",
                    [mastery_line(t.id)],
                    t.id,
                )
            )
        elif s.mastery < WEAK_BELOW and s.evidence_count >= MIN_WEAK_EVIDENCE:
            weaknesses.append(
                _obs(
                    f"{t.name} ({subject})",
                    "Low scores in assessments.",
                    [mastery_line(t.id)],
                    t.id,
                )
            )
        trend = knowledge.estimates[t.id].trend
        if trend and trend.value == "improving":
            strengths.append(
                _obs(
                    f"Improving: {t.name}",
                    "Recent answers are better than earlier ones.",
                    [mastery_line(t.id)],
                    t.id,
                )
            )
        elif trend and trend.value == "declining":
            weaknesses.append(
                _obs(
                    f"Slipping: {t.name}",
                    "Recent answers are worse than earlier ones.",
                    [mastery_line(t.id)],
                    t.id,
                )
            )

    # Subjects with good demonstrated mastery.
    by_subject: dict[uuid.UUID, list[float]] = defaultdict(list)
    for t in index.topics:
        s = state(t.id)
        if s and s.mastery is not None and s.evidence_count >= MIN_WEAK_EVIDENCE:
            by_subject[subject_of[t.id]].append(s.mastery)
    for sid, values in by_subject.items():
        if len(values) >= 2 and sum(values) / len(values) >= STRONG_FROM:
            strengths.append(
                _obs(
                    f"{names[sid]} overall",
                    "Good demonstrated mastery across topics.",
                    [f"Average mastery {sum(values) / len(values):.0%} over {len(values)} topics"],
                )
            )

    # Repeated errors and weak foundations.
    topic_names = {t.id: t.name for t in index.topics}
    for tid, n in mistake_counts.items():
        if n >= 2 and tid in topic_names:
            weaknesses.append(
                _obs(
                    f"Repeated mistakes: {topic_names[tid]}",
                    "Several unresolved notebook entries.",
                    [f"{n} unresolved mistakes"],
                    tid,
                )
            )
    for t in index.topics:
        if t.status == TopicStatus.COMPLETED:
            continue
        for p in index.prereqs.get(t.id, []):
            ps = state(p)
            if (
                ps
                and ps.mastery is not None
                and ps.mastery < WEAK_BELOW
                and ps.evidence_count >= MIN_WEAK_EVIDENCE
            ):
                weaknesses.append(
                    _obs(
                        f"Weak foundation for {t.name}",
                        f"{topic_names[p]} is a prerequisite and is still weak.",
                        [f"{topic_names[p]}: {mastery_line(p)}"],
                        t.id,
                    )
                )

    # Study pattern.
    rate = metrics["completion_rate"]
    if rate is not None and metrics["tasks_planned"] >= MIN_PLANNED_FOR_RATE:
        evidence = [
            f"{metrics['tasks_completed']} of {metrics['tasks_planned']} planned tasks completed "
            f"in the last {metrics['window_days']} days"
        ]
        if rate >= GOOD_COMPLETION:
            strengths.append(
                _obs("Consistent follow-through", "You complete most planned work.", evidence)
            )
        elif rate < LOW_COMPLETION:
            suggestions.append(
                _obs(
                    "Make the plan lighter",
                    "Completing under 60% of tasks suggests the plan is more than your "
                    "schedule allows. Try lowering daily study time or shortening sessions in "
                    "Settings — a plan you finish beats a perfect one you don't.",
                    evidence,
                )
            )

    # --- Opportunities ---------------------------------------------------------------------
    exams = {}
    for e in index.exams:
        if e.exam_date >= today:
            exams.setdefault(e.subject_id, e.exam_date)
    known = [t.weightage for t in index.topics if t.weightage is not None]
    high_bar = median(known) if known else None
    for t in index.topics:
        exam = exams.get(subject_of[t.id])
        s = state(t.id)
        mastery = s.mastery if s else None
        if (
            high_bar is not None
            and t.weightage is not None
            and t.weightage > high_bar
            and (mastery is None or mastery < STRONG_FROM)
            and exam is not None
            and (exam - today).days >= 3
            and t.status != TopicStatus.COMPLETED
        ):
            m = "not assessed yet" if mastery is None else f"mastery {mastery:.0%}"
            opportunities.append(
                _obs(
                    f"High-value topic: {t.name}",
                    "Above-median weightage with room to improve, and time before the exam.",
                    [f"Weightage {t.weightage:g}%, {m}", f"Exam in {(exam - today).days} days"],
                    t.id,
                )
            )
        cal = knowledge.calibration[t.id]
        if cal.status == CalibrationStatus.UNDERCONFIDENT:
            opportunities.append(
                _obs(
                    f"Quick win: {t.name}",
                    "You're doing better than you think — a short check could "
                    "free up revision time.",
                    [cal.message],
                    t.id,
                )
            )
        elif cal.status == CalibrationStatus.OVERCONFIDENT:
            threats.append(
                _obs(
                    f"Blind spot: {t.name}",
                    "Your confidence is higher than your results.",
                    [cal.message],
                    t.id,
                )
            )

    config = planning_svc.availability_config(db, profile)
    if version is not None:
        planned_next = defaultdict(int)
        for t in db.scalars(
            select(StudyTask).where(
                StudyTask.plan_version_id == version.id,
                StudyTask.scheduled_date >= today,
                StudyTask.scheduled_date < today + timedelta(days=7),
                StudyTask.status == TaskStatus.PENDING,
            )
        ):
            planned_next[t.scheduled_date] += t.duration_minutes
        spare = sum(
            max(
                0,
                day_capacity(config, today + timedelta(days=i)).study_minutes
                - planned_next[today + timedelta(days=i)],
            )
            for i in range(7)
            if today + timedelta(days=i) <= version.end_date
        )
        if spare >= SPARE_MINUTES:
            opportunities.append(
                _obs(
                    "Unused study time",
                    "Your plan leaves free time in the next week.",
                    [f"About {spare // 60} h {spare % 60} min unscheduled in the next 7 days"],
                )
            )

    # --- Threats -------------------------------------------------------------------------
    for sid, exam in exams.items():
        days_left = (exam - today).days
        topics = [t for t in index.topics if subject_of[t.id] == sid]
        if not topics or days_left > EXAM_SOON_DAYS:
            continue
        unprepared = [
            t
            for t in topics
            if t.status != TopicStatus.COMPLETED
            and ((s := state(t.id)) is None or s.mastery is None or s.mastery < WEAK_BELOW)
        ]
        if len(unprepared) / len(topics) >= UNPREPARED_SHARE:
            threats.append(
                _obs(
                    f"{names[sid]} exam soon",
                    "A large share of the syllabus is weak or unassessed.",
                    [
                        f"Exam in {days_left} days",
                        f"{len(unprepared)} of {len(topics)} topics weak or not yet assessed",
                    ],
                )
            )
    if version is not None and not version.summary.get("feasible", True):
        threats.append(
            _obs(
                "Not enough time before exams",
                version.summary.get("message", ""),
                [
                    s["subject_name"] + f": {s['unscheduled_minutes']} min won't fit"
                    for s in version.summary.get("shortfalls", [])
                ],
            )
        )
    recent = _task_events(db, uid, today - timedelta(days=6), today)
    misses = [
        e
        for _, e in recent
        if e.event_type in (ActivityEventType.TASK_MISSED, ActivityEventType.TASK_SKIPPED)
    ]
    if len(misses) >= RECENT_MISSES:
        threats.append(
            _obs(
                "Sessions being missed",
                "Several planned sessions were skipped or missed this week.",
                [f"{len(misses)} skipped or missed in the last 7 days"],
            )
        )

    # --- Suggestions -----------------------------------------------------------------------
    for activity, skip_rate in metrics["skip_rate_by_activity"].items():
        if skip_rate >= 0.5:
            suggestions.append(
                _obs(
                    f"Rethink {ACTIVITY_NAMES.get(activity, activity)} sessions",
                    "You skip these more than half the time. Try doing them earlier in the "
                    "day or in shorter blocks.",
                    [f"{skip_rate:.0%} of these sessions skipped"],
                )
            )
    total_open = sum(mistake_counts.values())
    if total_open >= 3:
        suggestions.append(
            _obs(
                "Work through your mistake notebook",
                "Reviewing why answers went wrong is one of the fastest ways to improve.",
                [f"{total_open} unresolved mistakes"],
            )
        )
    for sid in exams:
        assessed = [
            t
            for t in index.topics
            if subject_of[t.id] == sid and (s := state(t.id)) is not None and s.mastery is not None
        ]
        if not assessed:
            suggestions.append(
                _obs(
                    f"Take the {names[sid]} diagnostic",
                    "The plan is guessing until it sees some results.",
                    ["No topics assessed in this subject"],
                )
            )

    return {
        "generated_at": now,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "opportunities": opportunities,
        "threats": threats,
        "suggestions": suggestions,
        "note": (
            "Based only on your study records, assessments and plan. It describes study patterns, "
            "not you as a person."
        ),
    }
