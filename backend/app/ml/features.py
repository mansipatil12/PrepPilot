"""Turn an ordered answer history into model features (plan §5.1). No leakage.

One `AnswerEvent` is one graded answer. The simulator and the live database both produce
lists of these, and both go through `build_rows`, so synthetic and real rows are computed by
exactly the same code.

For the answer at position i on a topic, every feature uses only answers 0 … i-1 on that topic
(the student's history *before* this answer):

- `attempt_index`            = i + 1 (1-based)
- `prior_attempts_topic`     = i
- `prior_accuracy_topic`     = correct answers so far / i; blank when i = 0
- `baseline_mastery`         = the existing rule-based estimate (`app.assessment.mastery`,
                               "beta-recency-v2") computed from answers 0 … i-1 at the moment of
                               answer i. With no history it is the Beta(1, 1) prior mean, 0.5.
- `days_since_last_practice` = days between answer i-1 and answer i; blank when i = 0
- `self_rating`              = the latest 1–5 topic self-rating given *before* answer i; blank if
                               the student never rated the topic
- `confidence`               = the "how sure?" given while answering, on the 1–5 scale; blank if
                               skipped. (The app asks 1–3 per question; `confidence_to_rating`
                               maps it to 1, 3, 5.)
- `time_spent_seconds`       = seconds spent on this question; blank if not reported

`confidence` and `time_spent_seconds` are recorded while the student answers, before it is graded,
so they never contain the result. The label `correct` is never used to build a feature of the same
row.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from app.assessment.mastery import PRIOR_CORRECT, PRIOR_WRONG, Evidence, estimate_mastery

# Column order of backend/ml/data/responses.csv (plan §5.1).
CSV_COLUMNS = [
    "student_id",
    "source",
    "subject",
    "topic",
    "attempt_index",
    "question_difficulty",
    "prior_attempts_topic",
    "prior_accuracy_topic",
    "baseline_mastery",
    "days_since_last_practice",
    "self_rating",
    "confidence",
    "time_spent_seconds",
    "true_ability",
    "correct",
]

# What the models see. `attempt_index` is left out because it is always
# prior_attempts_topic + 1 (it would add nothing); ids, names, true_ability and the label are
# never model inputs.
FEATURE_COLUMNS = [
    "question_difficulty",
    "prior_attempts_topic",
    "prior_accuracy_topic",
    "baseline_mastery",
    "days_since_last_practice",
    "self_rating",
    "confidence",
    "time_spent_seconds",
]

LABEL = "correct"
NO_HISTORY_MASTERY = PRIOR_CORRECT / (PRIOR_CORRECT + PRIOR_WRONG)  # 0.5


@dataclass(frozen=True)
class AnswerEvent:
    student_id: str
    subject: str
    topic: str
    answered_at: datetime
    difficulty: int  # 1–3
    correct: bool
    confidence: int | None = None  # 1–5
    self_rating: int | None = None  # latest 1–5 rating given before this answer
    time_spent_seconds: int | None = None
    true_ability: float | None = None  # synthetic only (logit θ)
    source: str = "synthetic"


def history_features(
    history: list[AnswerEvent], answered_at: datetime, difficulty: int
) -> dict[str, float | int | None]:
    """Features describing `history` (earlier answers on one topic) for a question at `answered_at`.

    The answer's own confidence, self-rating and time spent are added by the caller.
    """
    n = len(history)
    if n:
        estimate = estimate_mastery(
            [Evidence(e.correct, e.difficulty, e.answered_at) for e in history], now=answered_at
        )
        baseline = estimate.value
        accuracy = round(sum(e.correct for e in history) / n, 4)
        gap = (answered_at - history[-1].answered_at).total_seconds() / 86400
        days = round(max(0.0, gap), 4)
    else:
        baseline, accuracy, days = NO_HISTORY_MASTERY, None, None
    return {
        "attempt_index": n + 1,
        "question_difficulty": difficulty,
        "prior_attempts_topic": n,
        "prior_accuracy_topic": accuracy,
        "baseline_mastery": baseline,
        "days_since_last_practice": days,
    }


def build_rows(events: Iterable[AnswerEvent]) -> list[dict]:
    """One CSV row (plan §5.1) per event, ordered by student, topic and time."""
    by_topic: dict[tuple[str, str, str], list[AnswerEvent]] = defaultdict(list)
    for e in events:
        by_topic[(e.student_id, e.subject, e.topic)].append(e)
    rows: list[dict] = []
    for key in sorted(by_topic):
        ordered = sorted(by_topic[key], key=lambda e: e.answered_at)
        for i, e in enumerate(ordered):
            rows.append(
                {
                    "student_id": e.student_id,
                    "source": e.source,
                    "subject": e.subject,
                    "topic": e.topic,
                    **history_features(ordered[:i], e.answered_at, e.difficulty),
                    "self_rating": e.self_rating,
                    "confidence": e.confidence,
                    "time_spent_seconds": e.time_spent_seconds,
                    "true_ability": e.true_ability,
                    "correct": int(e.correct),
                }
            )
    return [{c: r[c] for c in CSV_COLUMNS} for r in rows]


def next_question_features(
    history: list[AnswerEvent],
    now: datetime,
    difficulty: int = 2,
    self_rating: int | None = None,
) -> dict[str, float | int | None]:
    """Features for a question not answered yet. Confidence and time spent are unknown (blank)."""
    ordered = sorted(history, key=lambda e: e.answered_at)
    return {
        **history_features(ordered, now, difficulty),
        "self_rating": self_rating,
        "confidence": None,
        "time_spent_seconds": None,
    }
