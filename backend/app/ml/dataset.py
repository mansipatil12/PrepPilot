"""Load answer histories (simulated or from the live database) and write the dataset CSV.

Real data rules:
- Only graded answers count: the assessment is submitted and an option was selected (the same
  rule the mastery service uses).
- A student is exported only as `R` + the first 12 hex digits of SHA-256(salt + user id). No
  names, emails or user ids leave the database. Use a fixed, secret salt to get stable ids
  across exports; without one, a random salt is used and ids change every run.
- The answer's 1–3 "how sure?" is mapped to the 1–5 scale with `confidence_to_rating`.
- `self_rating` is the latest topic self-rating recorded at or before the answer.
"""

import bisect
import hashlib
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessment.calibration import confidence_to_rating
from app.ml.features import CSV_COLUMNS, AnswerEvent, build_rows
from app.models import (
    Assessment,
    AssessmentResponse,
    Chapter,
    ConfidenceRecord,
    Question,
    StudentTopicState,
    Subject,
    Topic,
)
from app.models.enums import AssessmentStatus, ConfidenceKind

ML_DIR = Path(__file__).resolve().parents[2] / "ml"
DATA_PATH = ML_DIR / "data" / "responses.csv"


def anonymise(user_id: uuid.UUID | str, salt: str) -> str:
    return "R" + hashlib.sha256(f"{salt}:{user_id}".encode()).hexdigest()[:12]


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _self_ratings(
    db: Session, user_ids: set[uuid.UUID] | None, topic_ids: set[uuid.UUID] | None
) -> dict[uuid.UUID, list[tuple[datetime, int]]]:
    """Per topic: (time, rating) pairs in time order."""
    query = select(ConfidenceRecord).where(ConfidenceRecord.kind == ConfidenceKind.SELF_RATING)
    if user_ids is not None:
        query = query.where(ConfidenceRecord.user_id.in_(user_ids))
    if topic_ids is not None:
        query = query.where(ConfidenceRecord.topic_id.in_(topic_ids))
    ratings: dict[uuid.UUID, list[tuple[datetime, int]]] = defaultdict(list)
    for r in db.scalars(query.order_by(ConfidenceRecord.recorded_at)):
        ratings[r.topic_id].append((_aware(r.recorded_at), r.value))
    # Ratings saved before the history table existed.
    states = select(StudentTopicState).where(StudentTopicState.self_rating.is_not(None))
    if user_ids is not None:
        states = states.where(StudentTopicState.user_id.in_(user_ids))
    if topic_ids is not None:
        states = states.where(StudentTopicState.topic_id.in_(topic_ids))
    for st in db.scalars(states):
        if not ratings[st.topic_id] and st.self_rated_at is not None:
            ratings[st.topic_id].append((_aware(st.self_rated_at), st.self_rating))
    return ratings


def rating_at(ratings: list[tuple[datetime, int]], moment: datetime) -> int | None:
    """Latest rating recorded at or before `moment`."""
    i = bisect.bisect_right([t for t, _ in ratings], moment)
    return ratings[i - 1][1] if i else None


def events_from_db(
    db: Session,
    user_ids: set[uuid.UUID] | None = None,
    topic_ids: set[uuid.UUID] | None = None,
    salt: str | None = None,
) -> list[AnswerEvent]:
    """Graded answers as AnswerEvents. `salt` set → anonymised ids; else the raw user id."""
    query = (
        select(
            Assessment.user_id,
            Subject.name.label("subject"),
            Topic.id.label("topic_id"),
            Topic.name.label("topic"),
            Question.difficulty,
            AssessmentResponse.is_correct,
            AssessmentResponse.answered_at,
            Assessment.submitted_at,
            AssessmentResponse.confidence,
            AssessmentResponse.time_spent_seconds,
        )
        .join(AssessmentResponse, AssessmentResponse.assessment_id == Assessment.id)
        .join(Question, Question.id == AssessmentResponse.question_id)
        .join(Topic, Topic.id == Question.topic_id)
        .join(Chapter, Chapter.id == Topic.chapter_id)
        .join(Subject, Subject.id == Chapter.subject_id)
        .where(
            Assessment.status == AssessmentStatus.SUBMITTED,
            AssessmentResponse.selected_option_id.is_not(None),
            AssessmentResponse.is_correct.is_not(None),
        )
    )
    if user_ids is not None:
        query = query.where(Assessment.user_id.in_(user_ids))
    if topic_ids is not None:
        query = query.where(Question.topic_id.in_(topic_ids))
    rows = db.execute(query).all()
    ratings = _self_ratings(db, user_ids, topic_ids)
    events = []
    for r in rows:
        moment = _aware(r.answered_at or r.submitted_at)
        events.append(
            AnswerEvent(
                student_id=anonymise(r.user_id, salt) if salt else str(r.user_id),
                subject=r.subject,
                topic=r.topic,
                answered_at=moment,
                difficulty=r.difficulty,
                correct=bool(r.is_correct),
                confidence=confidence_to_rating(r.confidence) if r.confidence else None,
                self_rating=rating_at(ratings.get(r.topic_id, []), moment),
                time_spent_seconds=r.time_spent_seconds,
                true_ability=None,
                source="real",
            )
        )
    return events


def to_frame(rows: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(rows, columns=CSV_COLUMNS)
    for col in ("self_rating", "confidence", "time_spent_seconds"):
        frame[col] = frame[col].astype("Int64")
    return frame


def build_dataset(synthetic: list[AnswerEvent], real: list[AnswerEvent] = ()) -> pd.DataFrame:
    return to_frame(build_rows(synthetic) + build_rows(real))


def write_csv(frame: pd.DataFrame, path: Path = DATA_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    return path


def read_csv(path: Path = DATA_PATH) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"student_id": str})
