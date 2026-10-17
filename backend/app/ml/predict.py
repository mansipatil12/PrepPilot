"""Predict "will the student get the next question on this topic right?" (plan §5.3). Advisory.

- The trained best model is loaded lazily from backend/ml/artifacts/model.joblib and cached
  (reloaded if the file changes).
- If the file is missing or can't be loaded, the rule-based baseline is used instead
  (probability = baseline_mastery) and `is_fallback` is True. The planner never depends on this.
- **Contributions** explain one prediction. They come from the logistic regression saved next to
  the best model: for each feature, weight × standardised value (its push on the log-odds, plus
  the push of its "missing" flag when the value is blank). When the best model is the logistic
  regression this is exact; for the tree or MLP it is an approximation that shows which features
  push this student's chance up or down, not the other model's exact reasoning.
"""

import math
import uuid
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ml.baseline import baseline_probability
from app.ml.dataset import events_from_db
from app.ml.features import FEATURE_COLUMNS, NO_HISTORY_MASTERY, next_question_features
from app.ml.train import ARTIFACTS_DIR, transformed_names
from app.models import StudentTopicState

MODEL_PATH: Path = ARTIFACTS_DIR / "model.joblib"
FALLBACK_ID = "baseline_formula"
FALLBACK_NAME = "Rule-based mastery formula"


_cache: dict[str, tuple[float, dict]] = {}


def load_model(path: Path | None = None) -> dict | None:
    """The saved bundle, cached until the file changes. None if missing or unreadable."""
    path = Path(path or MODEL_PATH)
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return None
    cached = _cache.get(str(path))
    if cached and cached[0] == mtime:
        return cached[1]
    try:
        bundle = joblib.load(path)
    except Exception:  # corrupt or from an incompatible version → fall back
        return None
    _cache[str(path)] = (mtime, bundle)
    return bundle


def reset_cache() -> None:
    _cache.clear()


def _clean(value) -> float:
    if value is None:
        return math.nan
    try:
        return float(value)
    except (TypeError, ValueError):
        return math.nan


def _row(features: dict) -> pd.DataFrame:
    return pd.DataFrame(
        [[_clean(features.get(c)) for c in FEATURE_COLUMNS]], columns=FEATURE_COLUMNS
    )


def _contributions(explainer, X: pd.DataFrame) -> list[dict]:
    imputed = explainer.named_steps["impute"].transform(X)
    scaled = explainer.named_steps["scale"].transform(imputed)[0]
    coefs = explainer.named_steps["model"].coef_[0]
    totals: dict[str, float] = dict.fromkeys(FEATURE_COLUMNS, 0.0)
    for name, coef, value in zip(transformed_names(explainer), coefs, scaled, strict=True):
        base = name.removesuffix("_missing")
        totals[base] = totals.get(base, 0.0) + float(coef * value)
    items = [{"feature": f, "value": round(v, 4)} for f, v in totals.items()]
    return sorted(items, key=lambda d: abs(d["value"]), reverse=True)


def _fallback(features: dict) -> dict:
    p = baseline_probability(features.get("baseline_mastery"))
    return {
        "probability": round(p, 4),
        "model_id": FALLBACK_ID,
        "model_name": FALLBACK_NAME,
        # The formula uses only mastery: its push is how far it sits from the 50% prior.
        "contributions": [
            {"feature": "baseline_mastery", "value": round(p - NO_HISTORY_MASTERY, 4)}
        ],
        "is_fallback": True,
    }


def predict_next_correct(features: dict) -> dict:
    """features: the CSV feature columns (no label, ids or true_ability).
    Returns {"probability": float, "model_id": str, "model_name": str,
             "contributions": [{"feature": str, "value": float}], "is_fallback": bool}.
    Falls back to the baseline formula (is_fallback=True) if no trained model exists."""
    bundle = load_model()
    if bundle is None:
        return _fallback(features)
    try:
        X = _row(features)
        probability = float(bundle["estimator"].predict_proba(X)[0, 1])
        contributions = _contributions(bundle["explainer"], X)
    except Exception:
        return _fallback(features)
    if not np.isfinite(probability):
        return _fallback(features)
    return {
        "probability": round(probability, 4),
        "model_id": bundle["model_id"],
        "model_name": bundle["model_name"],
        "contributions": contributions,
        "is_fallback": False,
    }


def features_for_topic(
    db: Session,
    student_id: uuid.UUID,
    topic_id: uuid.UUID,
    difficulty: int = 2,
    now: datetime | None = None,
) -> dict:
    """Build the same features from the live database for the next question on a topic.

    `student_id` is the user id that owns the topic. `now` defaults to the current UTC time;
    pass the request clock so tests and the API agree.
    """
    now = now or datetime.now(UTC)
    history = [
        e
        for e in events_from_db(db, user_ids={student_id}, topic_ids={topic_id})
        if e.answered_at <= now
    ]
    rating = db.scalar(
        select(StudentTopicState.self_rating).where(
            StudentTopicState.user_id == student_id, StudentTopicState.topic_id == topic_id
        )
    )
    return next_question_features(history, now, difficulty, self_rating=rating)
