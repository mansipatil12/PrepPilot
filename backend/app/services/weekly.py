"""Weekly progress review, weekly goals and opt-in accountability sharing (SPEC §26).

Everything is about the student's own trend — there are no rankings or comparisons with other
students, and no streaks to lose. Finished weeks are frozen as WeeklySummary rows.
"""

import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_session_token, new_session_token
from app.models import (
    AccountabilityShare,
    Assessment,
    MasterySnapshot,
    StudentProfile,
    StudyActivityEvent,
    Topic,
    User,
    WeeklyGoal,
    WeeklySummary,
)
from app.models.enums import ActivityEventType, AssessmentStatus, PriorityBucket
from app.services import planning as planning_svc
from app.services import revision as revision_svc
from app.services.analytics import ACTIVITY_NAMES

TREND_WEEKS = 6
LOW_COMPLETION = 0.6
HIGH_COMPLETION = 0.9
IMPROVED_DELTA = 0.1


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _task_events(db: Session, user_id: uuid.UUID, start: date, end: date):
    out = []
    for e in db.scalars(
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
    ):
        d = date.fromisoformat(e.payload.get("scheduled_date", e.created_at.date().isoformat()))
        if start <= d < end:
            out.append((d, e))
    return out


def _completion(events) -> tuple[int, int, int, int]:
    """(planned tasks, completed tasks, planned minutes, completed minutes)."""
    planned = len(events)
    done = [e for _, e in events if e.event_type == ActivityEventType.TASK_COMPLETED]
    planned_min = sum(int(e.payload.get("planned_minutes") or 0) for _, e in events)
    done_min = sum(
        int(e.payload.get("actual_minutes") or e.payload.get("planned_minutes") or 0) for e in done
    )
    return planned, len(done), planned_min, done_min


def review(db: Session, profile: StudentProfile, start: date, today: date) -> dict:
    uid = profile.user_id
    start = week_start(start)
    end = start + timedelta(days=7)
    finished = end <= today
    if finished:
        frozen = db.scalar(
            select(WeeklySummary).where(
                WeeklySummary.user_id == uid, WeeklySummary.week_start == start
            )
        )
        if frozen is not None:
            return {**frozen.data, "frozen": True}

    events = _task_events(db, uid, start, end)
    planned, done, planned_min, done_min = _completion(events)
    by_day = defaultdict(int)
    for d, e in events:
        if e.event_type == ActivityEventType.TASK_COMPLETED:
            by_day[d] += int(
                e.payload.get("actual_minutes") or e.payload.get("planned_minutes") or 0
            )
    missed = [
        {
            "date": d,
            "activity": ACTIVITY_NAMES.get(e.payload.get("activity_type", ""), "task"),
            "minutes": int(e.payload.get("planned_minutes") or 0),
            "kind": "skipped" if e.event_type == ActivityEventType.TASK_SKIPPED else "missed",
            "reason": e.note,
        }
        for d, e in sorted(events, key=lambda x: x[0])
        if e.event_type != ActivityEventType.TASK_COMPLETED
    ]

    # Mastery change during the week: last snapshot before the week vs last one in it.
    names = dict(db.execute(select(Topic.id, Topic.name).where(Topic.user_id == uid)).all())
    before, during = {}, {}
    start_dt = datetime.combine(start, datetime.min.time()).astimezone()
    end_dt = datetime.combine(end, datetime.min.time()).astimezone()
    for snap in db.scalars(
        select(MasterySnapshot)
        .where(MasterySnapshot.user_id == uid, MasterySnapshot.computed_at < end_dt)
        .order_by(MasterySnapshot.computed_at)
    ):
        (during if snap.computed_at >= start_dt else before)[snap.topic_id] = snap.mastery
    improved, declined = [], []
    for tid, after in during.items():
        if tid not in names or after is None:
            continue
        b = before.get(tid)
        entry = {"topic_id": tid, "topic_name": names[tid], "before": b, "after": after}
        if b is None or after - b >= IMPROVED_DELTA:
            improved.append(entry)
        elif b - after >= IMPROVED_DELTA:
            declined.append(entry)

    assessments = [
        {
            "title": a.title,
            "date": a.submitted_at.date(),
            "score": (a.correct_count or 0) / a.total_count if a.total_count else 0.0,
        }
        for a in db.scalars(
            select(Assessment)
            .where(
                Assessment.user_id == uid,
                Assessment.status == AssessmentStatus.SUBMITTED,
                Assessment.submitted_at >= start_dt,
                Assessment.submitted_at < end_dt,
            )
            .order_by(Assessment.submitted_at)
        )
    ]

    weak_now = []
    version = planning_svc.current_version(db, uid)
    priorities = planning_svc.priorities_out(db, version) if version else []
    for p in priorities:
        if p["bucket"] == PriorityBucket.NEEDS_ATTENTION and len(weak_now) < 5:
            weak_now.append({"topic_id": p["topic_id"], "topic_name": p["topic_name"]})

    goal = db.scalar(
        select(WeeklyGoal).where(WeeklyGoal.user_id == uid, WeeklyGoal.week_start == start)
    )
    trend = []
    for i in range(TREND_WEEKS - 1, -1, -1):
        ws = start - timedelta(weeks=i)
        p, c, pm, cm = _completion(_task_events(db, uid, ws, ws + timedelta(days=7)))
        trend.append(
            {
                "week_start": ws,
                "planned_tasks": p,
                "completed_tasks": c,
                "completed_minutes": cm,
                "completion_rate": c / p if p else None,
            }
        )

    rate = done / planned if planned else None
    next_week = []
    if rate is not None and planned >= 3 and rate < LOW_COMPLETION:
        next_week.append(
            "You finished under 60% of planned work. Consider lowering daily study time or "
            "session length in Settings so the plan matches your week."
        )
    elif rate is not None and planned >= 3 and rate >= HIGH_COMPLETION:
        next_week.append("You kept up with almost everything — you could add a little more time.")
    if weak_now:
        next_week.append("Focus on: " + ", ".join(w["topic_name"] for w in weak_now[:3]) + ".")
    due_revision = [
        r for r in revision_svc.list_out(db, uid, today) if r["due_date"] < end + timedelta(days=7)
    ]
    if due_revision:
        next_week.append(f"{len(due_revision)} topics are due for spaced revision soon.")
    if declined:
        next_week.append(
            "Revisit " + ", ".join(d["topic_name"] for d in declined[:3]) + " — results slipped."
        )
    if not next_week:
        next_week.append("Keep following your plan.")

    data = {
        "week_start": start,
        "week_end": end - timedelta(days=1),
        "finished": finished,
        "frozen": False,
        "planned_tasks": planned,
        "completed_tasks": done,
        "skipped_or_missed": len(missed),
        "planned_minutes": planned_min,
        "completed_minutes": done_min,
        "completion_rate": rate,
        "days_studied": sum(1 for v in by_day.values() if v > 0),
        "minutes_by_day": [
            {"date": start + timedelta(days=i), "minutes": by_day.get(start + timedelta(days=i), 0)}
            for i in range(7)
        ],
        "missed": missed,
        "improved": improved,
        "declined": declined,
        "still_weak": weak_now,
        "assessments": assessments,
        "goal": {
            "target_minutes": goal.target_minutes,
            "focus_topic_ids": goal.focus_topic_ids,
            "focus_topics": [names.get(uuid.UUID(t), "") for t in goal.focus_topic_ids],
            "note": goal.note,
            "progress": min(1.0, done_min / goal.target_minutes) if goal.target_minutes else None,
        }
        if goal
        else None,
        "trend": trend,
        "next_week": next_week,
    }
    if finished:
        db.add(WeeklySummary(user_id=uid, week_start=start, data=_jsonable(data)))
        db.commit()
    return data


def _jsonable(value):
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    if isinstance(value, (date, datetime, uuid.UUID)):
        return str(value)
    return value


def set_goal(
    db: Session,
    user_id: uuid.UUID,
    start: date,
    target_minutes: int,
    focus_topic_ids: list[uuid.UUID],
    note: str | None,
) -> WeeklyGoal:
    if start.weekday() != 0:
        raise AppError(422, "not_monday", "Weeks start on Monday")
    if focus_topic_ids:
        owned = set(
            db.scalars(
                select(Topic.id).where(Topic.user_id == user_id, Topic.id.in_(focus_topic_ids))
            )
        )
        if len(owned) != len(set(focus_topic_ids)):
            raise AppError(404, "not_found", "Topic not found")
    goal = db.scalar(
        select(WeeklyGoal).where(WeeklyGoal.user_id == user_id, WeeklyGoal.week_start == start)
    )
    if goal is None:
        goal = WeeklyGoal(user_id=user_id, week_start=start)
        db.add(goal)
    goal.target_minutes = target_minutes
    goal.focus_topic_ids = [str(t) for t in dict.fromkeys(focus_topic_ids)]
    goal.note = note or None
    db.commit()
    return goal


# --- Accountability sharing -----------------------------------------------------------------


def create_share(
    db: Session, user_id: uuid.UUID, label: str, include_scores: bool
) -> tuple[AccountabilityShare, str]:
    token = new_session_token()
    share = AccountabilityShare(
        user_id=user_id,
        token_hash=hash_session_token(token),
        partner_label=label,
        include_scores=include_scores,
    )
    db.add(share)
    db.commit()
    return share, token


def shared_view(db: Session, token: str, today: date, now: datetime) -> dict:
    """What a study partner sees: effort and consistency, never other students' data, and
    scores only if the student opted in."""
    share = db.scalar(
        select(AccountabilityShare).where(
            AccountabilityShare.token_hash == hash_session_token(token)
        )
    )
    if share is None or share.revoked_at is not None:
        raise AppError(404, "not_found", "This link isn't active")
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == share.user_id))
    user = db.get(User, share.user_id)
    if profile is None:
        raise AppError(404, "not_found", "This link isn't active")
    week = review(db, profile, week_start(today), today)
    share.last_viewed_at = now
    db.commit()
    view = {
        "student": user.display_name.split()[0] if user.display_name else "Your study partner",
        "week_start": week["week_start"],
        "planned_minutes": week["planned_minutes"],
        "completed_minutes": week["completed_minutes"],
        "completion_rate": week["completion_rate"],
        "days_studied": week["days_studied"],
        "goal_progress": week["goal"]["progress"] if week["goal"] else None,
        "trend": [
            {"week_start": t["week_start"], "completion_rate": t["completion_rate"]}
            for t in week["trend"]
        ],
        "scores_shared": share.include_scores,
        "assessments": week["assessments"] if share.include_scores else None,
        "note": "Shared privately by the student. It shows effort and consistency"
        + (" and quiz scores." if share.include_scores else "; scores are kept private."),
    }
    return view
