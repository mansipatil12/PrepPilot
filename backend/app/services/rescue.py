"""Short rescue sessions for low-time / low-energy days (SPEC §23).

A bounded list of high-value items that fits the requested minutes, chosen in this order:
1. the most at-risk spaced revision that's due (quick recall, 5 min),
2. the most-repeated unresolved mistake (5 min),
3. a few targeted questions on the weakest high-priority topic (~2 min each).
If nothing qualifies, it falls back to active recall on the top-priority topic. Rescue sessions
supplement the plan; they're tracked but never treated as a substitute for it.
"""

import math
import uuid
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    Assessment,
    AssessmentResponse,
    Chapter,
    MistakeEntry,
    Question,
    RescueSession,
    StudentProfile,
    StudentTopicState,
    StudyActivityEvent,
    Topic,
)
from app.models.enums import ActivityEventType, AssessmentKind, AssessmentStatus
from app.planning.priority import score_topics
from app.services import planning as planning_svc
from app.services import revision as revision_svc
from app.services.mistakes import UNRESOLVED

RECALL_MINUTES = 5
MISTAKE_MINUTES = 5
MINUTES_PER_QUESTION = 2
MAX_QUESTIONS = 5


def create(db: Session, profile: StudentProfile, minutes: int, today: date) -> RescueSession:
    uid = profile.user_id
    left = minutes
    items: list[dict] = []

    due = sorted(
        (r for r in revision_svc.revision_items(db, uid, today) if r.due <= today),
        key=lambda r: -r.forgetting_risk,
    )
    if due and left >= RECALL_MINUTES:
        r = due[0]
        items.append(
            {
                "kind": "recall",
                "topic_id": r.topic_id,
                "title": f"Quick recall: {r.topic_name}",
                "minutes": RECALL_MINUTES,
                "instructions": "Without notes, write down the key ideas and formulas you "
                "remember. Then check against your notes and circle what you missed.",
            }
        )
        left -= RECALL_MINUTES

    mistake = db.execute(
        select(MistakeEntry, Topic.name)
        .join(Topic, Topic.id == MistakeEntry.topic_id)
        .where(MistakeEntry.user_id == uid, MistakeEntry.status.in_(UNRESOLVED))
        .order_by(MistakeEntry.wrong_count.desc(), MistakeEntry.last_wrong_at.desc())
        .limit(1)
    ).first()
    if mistake and left >= MISTAKE_MINUTES:
        entry, topic_name = mistake
        items.append(
            {
                "kind": "mistake",
                "mistake_id": str(entry.id),
                "topic_id": str(entry.topic_id),
                "title": f"Fix a recurring mistake: {topic_name}",
                "minutes": MISTAKE_MINUTES,
                "instructions": "Open it in your mistake notebook, rework it on paper, and note "
                "why it went wrong.",
            }
        )
        left -= MISTAKE_MINUTES

    assessment_id = None
    n_questions = min(MAX_QUESTIONS, left // MINUTES_PER_QUESTION)
    topic = _weakest_priority_topic(db, profile, today) if n_questions >= 2 else None
    if topic is not None:
        questions = db.scalars(
            select(Question).where(Question.topic_id == topic.id).order_by(Question.difficulty)
        ).all()[:n_questions]
        if questions:
            assessment = Assessment(
                user_id=uid,
                subject_id=db.scalar(
                    select(Chapter.subject_id).where(Chapter.id == topic.chapter_id)
                ),
                kind=AssessmentKind.RESCUE,
                title=f"Quick questions: {topic.name}",
                total_count=len(questions),
                responses=[
                    AssessmentResponse(question_id=q.id, position=i)
                    for i, q in enumerate(questions)
                ],
            )
            db.add(assessment)
            db.flush()
            assessment_id = assessment.id
            spent = math.ceil(len(questions) * MINUTES_PER_QUESTION)
            items.append(
                {
                    "kind": "questions",
                    "topic_id": str(topic.id),
                    "assessment_id": str(assessment.id),
                    "title": assessment.title,
                    "minutes": spent,
                    "instructions": "Answer these targeted questions; results update your "
                    "mastery like any quiz.",
                }
            )
            left -= spent

    if not items:
        top = _weakest_priority_topic(db, profile, today)
        if top is None:
            raise AppError(422, "nothing_to_do", "Add syllabus topics and exam dates first.")
        items.append(
            {
                "kind": "recall",
                "topic_id": str(top.id),
                "title": f"Active recall: {top.name}",
                "minutes": minutes,
                "instructions": "Write down everything you know about this topic from memory, "
                "then check your notes.",
            }
        )

    session = RescueSession(user_id=uid, minutes=minutes, items=items, assessment_id=assessment_id)
    db.add(session)
    db.commit()
    return session


def _weakest_priority_topic(db: Session, profile: StudentProfile, today: date) -> Topic | None:
    inp = planning_svc.build_plan_input(db, profile, today)
    open_topics = [t for t in inp.topics if t.status != "completed" and t.subject_id in inp.exams]
    if not open_topics:
        open_topics = [t for t in inp.topics if t.subject_id in inp.exams]
    if not open_topics:
        return None
    scores = score_topics(open_topics, inp.exams, today, inp.weights)
    with_questions = set(
        db.scalars(
            select(Question.topic_id).where(
                Question.topic_id.in_([uuid.UUID(t.id) for t in open_topics])
            )
        )
    )
    ranked = sorted(
        open_topics,
        key=lambda t: (uuid.UUID(t.id) not in with_questions, -scores[t.id].score, t.name),
    )
    return db.get(Topic, uuid.UUID(ranked[0].id))


def complete(
    db: Session, session: RescueSession, now: datetime, helpful: bool | None, done: list[int]
) -> RescueSession:
    if session.completed_at is not None:
        raise AppError(409, "already_completed", "This session is already finished")
    quiz_score = None
    if session.assessment_id:
        a = db.get(Assessment, session.assessment_id)
        if a and a.status == AssessmentStatus.SUBMITTED and a.total_count:
            quiz_score = (a.correct_count or 0) / a.total_count
    topic_ids = {uuid.UUID(i["topic_id"]) for i in session.items if i.get("topic_id")}
    mastery_now = {
        str(s.topic_id): s.mastery
        for s in db.scalars(
            select(StudentTopicState).where(StudentTopicState.topic_id.in_(topic_ids))
        )
    }
    session.completed_at = now
    session.outcome = {
        "helpful": helpful,
        "items_done": done,
        "quiz_score": quiz_score,
        "mastery_at_completion": mastery_now,
    }
    db.add(
        StudyActivityEvent(
            user_id=session.user_id,
            event_type=ActivityEventType.RESCUE_COMPLETED,
            payload={"minutes": session.minutes, "items_done": len(done), "helpful": helpful},
        )
    )
    db.commit()
    return session


def session_out(s: RescueSession) -> dict:
    return {
        "id": s.id,
        "minutes": s.minutes,
        "planned_minutes": sum(i["minutes"] for i in s.items),
        "items": s.items,
        "assessment_id": s.assessment_id,
        "created_at": s.created_at,
        "completed_at": s.completed_at,
        "outcome": s.outcome,
    }
