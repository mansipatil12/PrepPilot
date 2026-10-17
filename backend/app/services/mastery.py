"""Mastery recalculation, snapshots, confidence history and calibration (SPEC §16, §27)."""

import uuid
from collections import defaultdict
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessment.calibration import Calibration, calibrate
from app.assessment.mastery import (
    DIFFICULTY_WEIGHT,
    METHOD,
    PARAMETERS,
    Evidence,
    MasteryEstimate,
    estimate_mastery,
    recency_factor,
)
from app.models import (
    Assessment,
    AssessmentResponse,
    ConfidenceRecord,
    MasterySnapshot,
    Question,
    StudentTopicState,
    Topic,
)
from app.models.enums import AssessmentStatus, ConfidenceKind
from app.services.syllabus import ensure_state


def _evidence_rows(db: Session, topic_ids: set[uuid.UUID]):
    return db.execute(
        select(
            Question.topic_id,
            Question.difficulty,
            AssessmentResponse.is_correct,
            AssessmentResponse.answered_at,
            AssessmentResponse.confidence,
            Assessment.submitted_at,
            Assessment.title,
            Assessment.id,
            Question.stem,
        )
        .join(AssessmentResponse, AssessmentResponse.question_id == Question.id)
        .join(Assessment, Assessment.id == AssessmentResponse.assessment_id)
        .where(
            Question.topic_id.in_(topic_ids),
            Assessment.status == AssessmentStatus.SUBMITTED,
            AssessmentResponse.selected_option_id.is_not(None),
        )
        .order_by(AssessmentResponse.answered_at)
    ).all()


def evidence_for(db: Session, topic_ids: set[uuid.UUID]) -> dict[uuid.UUID, list[Evidence]]:
    evidence: dict[uuid.UUID, list[Evidence]] = defaultdict(list)
    for row in _evidence_rows(db, topic_ids):
        evidence[row.topic_id].append(
            Evidence(bool(row.is_correct), row.difficulty, row.answered_at or row.submitted_at)
        )
    return evidence


def recompute(
    db: Session, topic_ids: set[uuid.UUID], now: datetime, trigger: str
) -> dict[uuid.UUID, tuple[float | None, float | None]]:
    """Rebuild mastery from all graded answers and snapshot it; returns {topic: (before, after)}."""
    evidence = evidence_for(db, topic_ids)
    changes = {}
    for topic in db.scalars(select(Topic).where(Topic.id.in_(topic_ids))):
        est = estimate_mastery(evidence[topic.id], now)
        state = ensure_state(db, topic)
        changes[topic.id] = (state.mastery, est.value)
        state.mastery = est.value
        state.evidence_count = est.evidence_count
        if est.evidence_count:
            state.last_assessed_at = now
        db.add(
            MasterySnapshot(
                user_id=topic.user_id,
                topic_id=topic.id,
                mastery=est.value,
                evidence_count=est.evidence_count,
                uncertainty=est.uncertainty,
                band=est.band.value,
                provisional=est.provisional,
                trend=est.trend.value if est.trend else None,
                method=METHOD,
                parameters=PARAMETERS,
                trigger=trigger,
                computed_at=now,
            )
        )
    return changes


def record_confidence(
    db: Session,
    user_id: uuid.UUID,
    topic_id: uuid.UUID,
    kind: ConfidenceKind,
    value: int,
    now: datetime,
    source_ref: str | None = None,
) -> None:
    db.add(
        ConfidenceRecord(
            user_id=user_id,
            topic_id=topic_id,
            kind=kind,
            value=value,
            source_ref=source_ref,
            recorded_at=now,
        )
    )


def latest_claims(db: Session, user_id: uuid.UUID) -> dict[uuid.UUID, int]:
    """Most recent confidence reading per topic (answer confidence or self-rating)."""
    claims: dict[uuid.UUID, int] = {}
    for record in db.scalars(
        select(ConfidenceRecord)
        .where(ConfidenceRecord.user_id == user_id)
        .order_by(ConfidenceRecord.recorded_at)
    ):
        claims[record.topic_id] = record.value
    # Self-ratings entered before history existed still count.
    for state in db.scalars(
        select(StudentTopicState).where(
            StudentTopicState.user_id == user_id, StudentTopicState.self_rating.is_not(None)
        )
    ):
        claims.setdefault(state.topic_id, state.self_rating)
    return claims


class TopicKnowledge:
    """Current estimates and calibration for all of a student's topics."""

    def __init__(self, db: Session, user_id: uuid.UUID, now: datetime):
        topic_ids = set(db.scalars(select(Topic.id).where(Topic.user_id == user_id)))
        evidence = evidence_for(db, topic_ids) if topic_ids else {}
        claims = latest_claims(db, user_id)
        self.estimates: dict[uuid.UUID, MasteryEstimate] = {}
        self.calibration: dict[uuid.UUID, Calibration] = {}
        for tid in topic_ids:
            est = estimate_mastery(evidence.get(tid, []), now)
            self.estimates[tid] = est
            self.calibration[tid] = calibrate(claims.get(tid), est)


def mastery_detail(db: Session, topic: Topic, now: datetime) -> dict:
    rows = _evidence_rows(db, {topic.id})
    evidence = [
        Evidence(bool(r.is_correct), r.difficulty, r.answered_at or r.submitted_at) for r in rows
    ]
    est = estimate_mastery(evidence, now)
    claims = latest_claims(db, topic.user_id)
    cal = calibrate(claims.get(topic.id), est)
    snapshots = db.scalars(
        select(MasterySnapshot)
        .where(MasterySnapshot.topic_id == topic.id)
        .order_by(MasterySnapshot.computed_at)
    ).all()
    confidence = db.scalars(
        select(ConfidenceRecord)
        .where(ConfidenceRecord.topic_id == topic.id)
        .order_by(ConfidenceRecord.recorded_at)
    ).all()
    return {
        "topic_id": topic.id,
        "topic_name": topic.name,
        "mastery": est.value,
        "band": est.band,
        "provisional": est.provisional,
        "uncertainty": est.uncertainty,
        "trend": est.trend,
        "evidence_count": est.evidence_count,
        "method": METHOD,
        "parameters": PARAMETERS,
        "calibration": cal,
        "evidence": [
            {
                "answered_at": r.answered_at or r.submitted_at,
                "assessment_id": r.id,
                "assessment_title": r.title,
                "question": r.stem,
                "difficulty": r.difficulty,
                "correct": bool(r.is_correct),
                "confidence": r.confidence,
                "weight": round(
                    DIFFICULTY_WEIGHT[r.difficulty]
                    * recency_factor(r.answered_at or r.submitted_at, now),
                    4,
                ),
            }
            for r in rows
        ],
        "history": [
            {
                "computed_at": s.computed_at,
                "mastery": s.mastery,
                "evidence_count": s.evidence_count,
                "uncertainty": s.uncertainty,
                "trigger": s.trigger,
            }
            for s in snapshots
        ],
        "confidence_history": [
            {"recorded_at": c.recorded_at, "kind": c.kind, "value": c.value} for c in confidence
        ],
    }
