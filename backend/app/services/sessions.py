"""Video learning sessions (SPEC §8).

Flow: watch (with checkpoints for long videos) → comprehension quiz → screen-free reading and
problem-solving → follow-up recall quiz. Watching is self-reported; learning is measured only by
the quizzes, which update mastery like any assessment.
"""

import math
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.core.errors import AppError
from app.models import (
    Assessment,
    AssessmentResponse,
    Chapter,
    LearningResource,
    LearningSession,
    Question,
    StudentProfile,
    Topic,
    TopicResource,
)
from app.models.enums import AssessmentKind, AssessmentStatus
from app.providers.registry import Providers
from app.services import question_gen
from app.services.resources import LEARNING_SEQUENCE, resource_out

LONG_VIDEO_SECONDS = 20 * 60
SEGMENT_SECONDS = 12 * 60
MAX_CHECKPOINTS = 3


def plan_stages(duration_seconds: int | None) -> list[dict]:
    stages: list[dict] = []
    if duration_seconds and duration_seconds > LONG_VIDEO_SECONDS:
        n = min(MAX_CHECKPOINTS, math.ceil(duration_seconds / SEGMENT_SECONDS) - 1)
        segment = duration_seconds / (n + 1)
        for i in range(n):
            stages.append(
                {
                    "stage": f"checkpoint-{i + 1}",
                    "kind": AssessmentKind.CHECKPOINT.value,
                    "at_seconds": round(segment * (i + 1)),
                    "questions": 2,
                }
            )
    stages.append(
        {
            "stage": "video-quiz",
            "kind": AssessmentKind.QUIZ.value,
            "at_seconds": duration_seconds,
            "questions": 3,
        }
    )
    stages.append(
        {
            "stage": "follow-up",
            "kind": AssessmentKind.FOLLOWUP.value,
            "at_seconds": None,
            "questions": 3,
        }
    )
    for s in stages:
        s.update({"assessment_id": None, "submitted": False, "score": None})
    return stages


def create(db: Session, topic: Topic, resource_id: uuid.UUID | None) -> LearningSession:
    resource = None
    if resource_id is not None:
        linked = db.scalar(
            select(TopicResource).where(
                TopicResource.topic_id == topic.id, TopicResource.resource_id == resource_id
            )
        )
        if linked is None:
            raise AppError(404, "not_found", "That video isn't attached to this topic")
        resource = db.get(LearningResource, resource_id)
    session = LearningSession(
        user_id=topic.user_id,
        topic_id=topic.id,
        resource_id=resource.id if resource else None,
        stages=plan_stages(resource.duration_seconds if resource else None),
    )
    db.add(session)
    db.commit()
    return session


def _stage(session: LearningSession, name: str) -> dict:
    stage = next((s for s in session.stages if s["stage"] == name), None)
    if stage is None:
        raise AppError(404, "not_found", "No such stage in this session")
    return stage


def start_quiz(
    db: Session,
    providers: Providers,
    profile: StudentProfile | None,
    session: LearningSession,
    name: str,
) -> Assessment:
    stage = _stage(session, name)
    if stage["kind"] == AssessmentKind.FOLLOWUP.value and session.screen_free_completed_at is None:
        raise AppError(
            409,
            "screen_free_first",
            "Do the screen-free reading and problem-solving first, then the follow-up quiz.",
        )
    if stage["assessment_id"]:
        return db.get(Assessment, uuid.UUID(stage["assessment_id"]))
    topic = db.get(Topic, session.topic_id)
    used = {
        r.question_id
        for s in session.stages
        if s["assessment_id"]
        for r in db.scalars(
            select(AssessmentResponse).where(
                AssessmentResponse.assessment_id == uuid.UUID(s["assessment_id"])
            )
        )
    }
    last_seen = dict(
        db.execute(
            select(AssessmentResponse.question_id, AssessmentResponse.answered_at)
            .join(Question, Question.id == AssessmentResponse.question_id)
            .where(Question.topic_id == topic.id, AssessmentResponse.answered_at.is_not(None))
        ).all()
    )
    pool = [q for q in db.scalars(select(Question).where(Question.topic_id == topic.id))]
    fresh = [q for q in pool if q.id not in used]
    if len(fresh) < stage["questions"]:
        level = profile.academic_level if profile else None
        fresh += question_gen.generate_for_topic(
            db, providers.llm, topic, stage["questions"] - len(fresh) + 2, level
        )
    if not fresh:
        fresh = pool  # better a repeated question than no check at all
    if not fresh:
        raise AppError(
            422,
            "no_questions",
            "This topic has no questions yet and no AI question generator is configured.",
        )
    chosen = sorted(
        fresh, key=lambda q: (q.id in last_seen, last_seen.get(q.id) or datetime.min, str(q.id))
    )[: stage["questions"]]
    assessment = Assessment(
        user_id=topic.user_id,
        subject_id=db.scalar(select(Chapter.subject_id).where(Chapter.id == topic.chapter_id)),
        kind=AssessmentKind(stage["kind"]),
        title=f"{_stage_label(name)}: {topic.name}",
        total_count=len(chosen),
        responses=[AssessmentResponse(question_id=q.id, position=i) for i, q in enumerate(chosen)],
    )
    db.add(assessment)
    db.flush()
    stage["assessment_id"] = str(assessment.id)
    flag_modified(session, "stages")
    db.commit()
    return assessment


def record_submission(db: Session, session: LearningSession, name: str, now: datetime) -> None:
    stage = _stage(session, name)
    a = db.get(Assessment, uuid.UUID(stage["assessment_id"]))
    if a is None or a.status != AssessmentStatus.SUBMITTED:
        return
    stage["submitted"] = True
    stage["score"] = (a.correct_count or 0) / a.total_count if a.total_count else None
    if name == "video-quiz" and session.video_completed_at is None:
        session.video_completed_at = now
    if stage["kind"] == AssessmentKind.FOLLOWUP.value:
        session.completed_at = now
    flag_modified(session, "stages")


def _stage_label(name: str) -> str:
    if name.startswith("checkpoint-"):
        return f"Checkpoint {name.split('-')[1]}"
    return {"video-quiz": "Video quiz", "follow-up": "Follow-up recall"}[name]


def session_out(db: Session, s: LearningSession) -> dict:
    topic = db.get(Topic, s.topic_id)
    resource = db.get(LearningResource, s.resource_id) if s.resource_id else None
    stage_by_name = {st["stage"]: st for st in s.stages}
    steps = [
        {"step": LEARNING_SEQUENCE[0], "done": True},
        {"step": LEARNING_SEQUENCE[1], "done": s.video_completed_at is not None},
        {"step": LEARNING_SEQUENCE[2], "done": stage_by_name["video-quiz"]["submitted"]},
        {"step": LEARNING_SEQUENCE[3], "done": s.screen_free_completed_at is not None},
        {"step": LEARNING_SEQUENCE[4], "done": s.screen_free_completed_at is not None},
        {"step": LEARNING_SEQUENCE[5], "done": stage_by_name["follow-up"]["submitted"]},
        {"step": LEARNING_SEQUENCE[6], "done": bool(s.notes)},
    ]
    return {
        "id": s.id,
        "topic_id": s.topic_id,
        "topic_name": topic.name,
        "topic_description": topic.description,
        "resource": resource_out(resource) if resource else None,
        "stages": [{**st, "label": _stage_label(st["stage"])} for st in s.stages],
        "steps": steps,
        "started_at": s.started_at,
        "video_completed_at": s.video_completed_at,
        "screen_free_completed_at": s.screen_free_completed_at,
        "completed_at": s.completed_at,
        "notes": s.notes,
        "note": "Watching is self-reported. Only the quizzes count towards your mastery.",
    }
