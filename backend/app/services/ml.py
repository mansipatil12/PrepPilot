"""Model Lab: the training report and advisory per-topic predictions.

The trained models only *advise*: nothing here feeds the planner, which stays rule-based
(docs/AI_CONCEPTS_PLAN.md §5.4). Every prediction carries its main contributing factors.
"""

import json
import uuid
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.ml.predict import features_for_topic, predict_next_correct
from app.models import Chapter, Subject, Topic
from app.schemas.ml import FeatureValue, ModelReport, PredictionsOut, TopicPrediction

ADVISORY_NOTE = (
    "Advisory only: your plan is still made by the rule-based scheduler. These chances are "
    "for the next medium-difficulty question on each topic."
)
NOT_ENOUGH_DATA = "Not enough data yet: answer a few quiz questions on this topic first."
# Predictions are for a typical next question (CSV `question_difficulty` 1–3).
NEXT_QUESTION_DIFFICULTY = 2
TOP_CONTRIBUTIONS = 3


def load_report(path: str | Path) -> ModelReport:
    """Read the metrics file written by the training pipeline."""
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise AppError(
            404,
            "model_report_unavailable",
            "No model report yet. Train the models to generate one.",
        ) from exc
    try:
        return ModelReport.model_validate(json.loads(raw))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise AppError(
            404, "model_report_unavailable", "The model report couldn't be read."
        ) from exc


def _pct(value: float) -> str:
    return f"{round(value * 100)}%"


def _describe(feature: str, features: dict) -> str:
    """Plain-English name for a feature, with the student's own value where it helps."""
    value = features.get(feature)
    known = value is not None
    match feature:
        case "prior_accuracy_topic":
            return (
                f"your accuracy on this topic so far ({_pct(value)})"
                if known
                else "no past accuracy yet"
            )
        case "baseline_mastery":
            return f"your mastery estimate ({_pct(value)})" if known else "your mastery estimate"
        case "question_difficulty":
            label = {1: "easy", 2: "medium", 3: "hard"}.get(value, "typical")
            return f"the question's difficulty ({label})"
        case "days_since_last_practice":
            if not known:
                return "how long since you last practised"
            days = round(value)
            return f"{days} day{'s' if days != 1 else ''} since you last practised"
        case "prior_attempts_topic" | "attempt_index":
            answered = features.get("prior_attempts_topic", 0)
            return f"how many questions you've answered here ({answered})"
        case "self_rating":
            return f"your self-rating ({value}/5)" if known else "your self-rating"
        case "confidence":
            return "how sure you said you were last time"
        case "time_spent_seconds":
            return (
                f"time spent on your last answer ({value}s)" if known else "time spent per answer"
            )
    return feature.replace("_", " ")


def explain(
    probability: float, contributions: list[FeatureValue], features: dict, fallback: bool
) -> str:
    """One or two sentences built only from the top contributions."""
    ups = [_describe(c.feature, features) for c in contributions if c.value > 0]
    downs = [_describe(c.feature, features) for c in contributions if c.value < 0]
    parts = [f"About {_pct(probability)} chance you'll get the next question right."]
    if ups:
        parts.append(f"Raising it: {'; '.join(ups)}.")
    if downs:
        parts.append(f"Lowering it: {'; '.join(downs)}.")
    if not ups and not downs and contributions:
        parts.append(f"Based on {_describe(contributions[0].feature, features)}.")
    if fallback:
        parts.append("Worked out with the rule-based formula: no trained model is available.")
    return " ".join(parts)


def _top(contributions: list[dict]) -> list[FeatureValue]:
    items = [FeatureValue(feature=c["feature"], value=float(c["value"])) for c in contributions]
    return sorted(items, key=lambda c: abs(c.value), reverse=True)[:TOP_CONTRIBUTIONS]


def predictions(db: Session, user_id: uuid.UUID, now: datetime | None = None) -> PredictionsOut:
    rows = db.execute(
        select(Topic, Subject)
        .join(Chapter, Chapter.id == Topic.chapter_id)
        .join(Subject, Subject.id == Chapter.subject_id)
        .where(Topic.user_id == user_id)
        .order_by(Subject.position, Subject.name, Chapter.position, Topic.position, Topic.name)
    ).all()
    out: list[TopicPrediction] = []
    for topic, subject in rows:
        features = features_for_topic(
            db, user_id, topic.id, difficulty=NEXT_QUESTION_DIFFICULTY, now=now
        )
        graded = int(features.get("prior_attempts_topic") or 0)
        base = {
            "topic_id": topic.id,
            "topic_name": topic.name,
            "subject_id": subject.id,
            "subject_name": subject.name,
            "graded_answers": graded,
        }
        if graded == 0:
            out.append(
                TopicPrediction(
                    **base,
                    status="not_enough_data",
                    probability=None,
                    model_id=None,
                    model_name=None,
                    is_fallback=None,
                    contributions=[],
                    explanation=NOT_ENOUGH_DATA,
                )
            )
            continue
        result = predict_next_correct(features)
        # Features not known yet for the next question (e.g. its time or confidence) are imputed
        # by the model; they aren't the student's evidence, so they aren't given as reasons.
        known = [
            c for c in result.get("contributions", []) if features.get(c["feature"]) is not None
        ]
        contributions = _top(known)
        probability = float(result["probability"])
        out.append(
            TopicPrediction(
                **base,
                status="predicted",
                probability=round(probability, 4),
                model_id=result["model_id"],
                model_name=result["model_name"],
                is_fallback=bool(result["is_fallback"]),
                contributions=contributions,
                explanation=explain(probability, contributions, features, result["is_fallback"]),
            )
        )
    return PredictionsOut(topics=out, note=ADVISORY_NOTE)
