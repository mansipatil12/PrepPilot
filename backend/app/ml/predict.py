# STUB: replaced by W1 at merge
"""Stand-in for W1's prediction API (docs/AI_CONCEPTS_PLAN.md §5.3).

Implements the documented signatures with the baseline formula only, so W2 (the Model Lab
and per-topic predictions) can be built and tested before the trained model exists. Every
prediction is `is_fallback=True`.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessment.mastery import Evidence, estimate_mastery
from app.models import Assessment, AssessmentResponse, Question, StudentTopicState
from app.models.enums import AssessmentStatus

BASELINE_ID = "baseline_formula"
BASELINE_NAME = "Rule-based formula (beta-recency-v2)"


def predict_next_correct(features: dict) -> dict:
    """features: the CSV feature columns (no label, ids or true_ability).
    Returns {"probability": float, "model_id": str, "model_name": str,
             "contributions": [{"feature": str, "value": float}], "is_fallback": bool}.
    Falls back to the baseline formula (is_fallback=True) if no trained model exists."""
    mastery = features.get("baseline_mastery")
    probability = 0.5 if mastery is None else float(mastery)
    return {
        "probability": round(probability, 4),
        "model_id": BASELINE_ID,
        "model_name": BASELINE_NAME,
        "contributions": [{"feature": "baseline_mastery", "value": round(probability - 0.5, 4)}],
        "is_fallback": True,
    }


def features_for_topic(db: Session, student_id, topic_id, difficulty: int = 2) -> dict:
    """Build the same features from the live database for the next question on a topic."""
    rows = db.execute(
        select(
            Question.difficulty,
            AssessmentResponse.is_correct,
            AssessmentResponse.answered_at,
            AssessmentResponse.confidence,
            AssessmentResponse.time_spent_seconds,
            Assessment.submitted_at,
        )
        .join(AssessmentResponse, AssessmentResponse.question_id == Question.id)
        .join(Assessment, Assessment.id == AssessmentResponse.assessment_id)
        .where(
            Question.topic_id == topic_id,
            Question.user_id == student_id,
            Assessment.status == AssessmentStatus.SUBMITTED,
            AssessmentResponse.selected_option_id.is_not(None),
        )
        .order_by(AssessmentResponse.answered_at)
    ).all()
    now = datetime.now(UTC)
    evidence = [
        Evidence(bool(r.is_correct), r.difficulty, r.answered_at or r.submitted_at) for r in rows
    ]
    estimate = estimate_mastery(evidence, now)
    last = rows[-1] if rows else None
    last_at = (last.answered_at or last.submitted_at) if last else None
    state = db.scalar(
        select(StudentTopicState).where(
            StudentTopicState.topic_id == topic_id, StudentTopicState.user_id == student_id
        )
    )
    accuracy = sum(e.correct for e in evidence) / len(evidence) if evidence else None
    days_since = round((now - last_at).total_seconds() / 86400, 2) if last_at else None
    return {
        "attempt_index": len(rows) + 1,
        "question_difficulty": difficulty,
        "prior_attempts_topic": len(rows),
        "prior_accuracy_topic": accuracy,
        "baseline_mastery": estimate.value if estimate.value is not None else 0.5,
        "days_since_last_practice": days_since,
        "self_rating": state.self_rating if state else None,
        "confidence": last.confidence if last else None,
        "time_spent_seconds": last.time_spent_seconds if last else None,
    }
