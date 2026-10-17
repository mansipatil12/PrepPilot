"""Spaced-revision schedules and recall attempts (SPEC §17). Math lives in planning/revision.py."""

import uuid
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessment.mastery import WEAK_BELOW
from app.core.errors import AppError
from app.models import (
    Assessment,
    AssessmentResponse,
    Chapter,
    Exam,
    Question,
    RecallAttempt,
    RevisionSchedule,
    StudentTopicState,
    StudyActivityEvent,
    Topic,
)
from app.models.enums import ActivityEventType, AssessmentKind, TopicStatus
from app.planning import revision as rv
from app.planning.scheduler import RevisionItem

RECALL_QUESTIONS = 3


def _state(row: RevisionSchedule) -> rv.RevisionState:
    return rv.RevisionState(
        interval_days=row.interval_days,
        ease=row.ease,
        due=row.due_date,
        successes=row.successes,
        failures=row.failures,
        last_success=row.last_success,
    )


def _exam_for_topic(db: Session, topic: Topic, today: date) -> date | None:
    return db.scalar(
        select(Exam.exam_date)
        .join(Chapter, Chapter.subject_id == Exam.subject_id)
        .where(Chapter.id == topic.chapter_id, Exam.exam_date > today)
        .order_by(Exam.exam_date)
        .limit(1)
    )


def schedules(db: Session, user_id: uuid.UUID) -> dict[uuid.UUID, RevisionSchedule]:
    return {
        r.topic_id: r
        for r in db.scalars(select(RevisionSchedule).where(RevisionSchedule.user_id == user_id))
    }


def risks(db: Session, user_id: uuid.UUID, today: date) -> dict[uuid.UUID, float]:
    return {tid: rv.forgetting_risk(_state(r), today) for tid, r in schedules(db, user_id).items()}


def ensure_schedule(db: Session, topic: Topic, today: date) -> RevisionSchedule:
    """Start spaced revision for a topic (no-op if it already has a schedule)."""
    row = db.scalar(select(RevisionSchedule).where(RevisionSchedule.topic_id == topic.id))
    if row is None:
        st = rv.initial_state(topic.difficulty, today, _exam_for_topic(db, topic, today))
        row = RevisionSchedule(
            user_id=topic.user_id,
            topic_id=topic.id,
            interval_days=st.interval_days,
            ease=st.ease,
            due_date=st.due,
            successes=0,
            failures=0,
        )
        db.add(row)
        db.flush()
    return row


def enroll_learned_topics(db: Session, topic_ids: set[uuid.UUID], today: date) -> None:
    """Topics finished or assessed at developing or better enter the revision cycle."""
    states = {
        s.topic_id: s
        for s in db.scalars(
            select(StudentTopicState).where(StudentTopicState.topic_id.in_(topic_ids))
        )
    }
    for topic in db.scalars(select(Topic).where(Topic.id.in_(topic_ids))):
        st = states.get(topic.id)
        learned = topic.status == TopicStatus.COMPLETED or (
            st is not None and st.mastery is not None and st.mastery >= WEAK_BELOW
        )
        if learned:
            ensure_schedule(db, topic, today)


def record_attempt(
    db: Session,
    topic: Topic,
    score: float,
    source: str,
    today: date,
    now: datetime,
    assessment_id: uuid.UUID | None = None,
) -> RecallAttempt:
    row = ensure_schedule(db, topic, today)
    before = _state(row)
    after = rv.update(before, score, today, topic.difficulty, _exam_for_topic(db, topic, today))
    outcome = rv.outcome_for(score)
    row.interval_days = after.interval_days
    row.ease = after.ease
    row.due_date = after.due
    row.successes = after.successes
    row.failures = after.failures
    row.last_success = after.last_success
    row.last_result = outcome
    attempt = RecallAttempt(
        user_id=topic.user_id,
        topic_id=topic.id,
        assessment_id=assessment_id,
        source=source,
        score=score,
        outcome=outcome,
        interval_before=before.interval_days,
        interval_after=after.interval_days,
        due_after=after.due,
        attempted_at=now,
    )
    db.add(attempt)
    db.add(
        StudyActivityEvent(
            user_id=topic.user_id,
            event_type=ActivityEventType.REVISION_RECORDED,
            topic_id=topic.id,
            payload={"score": score, "outcome": outcome, "due_after": after.due.isoformat()},
        )
    )
    db.flush()
    return attempt


def record_recall_assessment(db: Session, assessment: Assessment, today: date, now: datetime):
    """Turn a graded recall quiz into a recall attempt per topic."""
    by_topic: dict[uuid.UUID, list[bool]] = {}
    for r in assessment.responses:
        if r.selected_option_id is not None:
            by_topic.setdefault(r.question.topic_id, []).append(bool(r.is_correct))
    attempts = []
    for topic in db.scalars(select(Topic).where(Topic.id.in_(by_topic))):
        answers = by_topic[topic.id]
        attempts.append(
            record_attempt(
                db, topic, sum(answers) / len(answers), "recall_quiz", today, now, assessment.id
            )
        )
    return attempts


def create_recall_quiz(db: Session, topic: Topic) -> Assessment:
    """A short recall quiz, preferring the questions answered least recently."""
    last_seen = dict(
        db.execute(
            select(AssessmentResponse.question_id, AssessmentResponse.answered_at)
            .join(Question, Question.id == AssessmentResponse.question_id)
            .where(Question.topic_id == topic.id, AssessmentResponse.answered_at.is_not(None))
        ).all()
    )
    questions = db.scalars(select(Question).where(Question.topic_id == topic.id)).all()
    if not questions:
        raise AppError(
            422, "no_questions", "This topic has no questions yet — use a self-check instead."
        )
    questions = sorted(
        questions,
        key=lambda q: (
            last_seen.get(q.id) is not None,
            last_seen.get(q.id) or datetime.min,
            str(q.id),
        ),
    )[:RECALL_QUESTIONS]
    assessment = Assessment(
        user_id=topic.user_id,
        subject_id=db.scalar(select(Chapter.subject_id).where(Chapter.id == topic.chapter_id)),
        kind=AssessmentKind.RECALL,
        title=f"Recall: {topic.name}",
        total_count=len(questions),
        responses=[
            AssessmentResponse(question_id=q.id, position=i) for i, q in enumerate(questions)
        ],
    )
    db.add(assessment)
    db.commit()
    return assessment


def revision_items(db: Session, user_id: uuid.UUID, today: date) -> list[RevisionItem]:
    rows = schedules(db, user_id)
    if not rows:
        return []
    topics = {
        t.id: (t, sid)
        for t, sid in db.execute(
            select(Topic, Chapter.subject_id)
            .join(Chapter, Chapter.id == Topic.chapter_id)
            .where(Topic.id.in_(rows))
        )
    }
    items = []
    for tid, row in rows.items():
        if tid not in topics:
            continue
        topic, subject_id = topics[tid]
        risk = rv.forgetting_risk(_state(row), today) or 0.0
        items.append(
            RevisionItem(
                topic_id=str(tid),
                subject_id=str(subject_id),
                topic_name=topic.name,
                due=row.due_date,
                minutes=rv.REVISION_MINUTES[topic.difficulty],
                forgetting_risk=risk,
                priority_score=round(min(1.0, 0.4 + 0.6 * risk), 4),
            )
        )
    return items


def list_out(db: Session, user_id: uuid.UUID, today: date) -> list[dict]:
    rows = schedules(db, user_id)
    names = dict(db.execute(select(Topic.id, Topic.name).where(Topic.id.in_(rows))).all())
    attempts = {}
    for a in db.scalars(
        select(RecallAttempt)
        .where(RecallAttempt.user_id == user_id)
        .order_by(RecallAttempt.attempted_at)
    ):
        attempts.setdefault(a.topic_id, []).append(a)
    out = []
    for tid, row in sorted(rows.items(), key=lambda kv: kv[1].due_date):
        out.append(
            {
                "topic_id": tid,
                "topic_name": names.get(tid, ""),
                "due_date": row.due_date,
                "overdue_days": max(0, (today - row.due_date).days),
                "is_due": row.due_date <= today,
                "interval_days": row.interval_days,
                "ease": round(row.ease, 2),
                "successes": row.successes,
                "failures": row.failures,
                "last_result": row.last_result,
                "forgetting_risk": rv.forgetting_risk(_state(row), today),
                "attempts": [
                    {
                        "attempted_at": a.attempted_at,
                        "source": a.source,
                        "score": a.score,
                        "outcome": a.outcome,
                        "due_after": a.due_after,
                    }
                    for a in attempts.get(tid, [])
                ],
            }
        )
    return out
