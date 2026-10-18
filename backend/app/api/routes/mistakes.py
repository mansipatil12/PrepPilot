import uuid
from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.deps import CurrentUser, DbSession, Now, get_owned_or_404
from app.core.errors import AppError
from app.models import MistakeEntry
from app.models.enums import ErrorCategory, MistakeStatus
from app.services import mistakes as svc

router = APIRouter(prefix="/mistakes", tags=["mistake notebook"])


class OptionOut(BaseModel):
    id: uuid.UUID
    text: str


class LaterAccuracy(BaseModel):
    answered: int
    correct: int


class MistakeOut(BaseModel):
    id: uuid.UUID
    status: MistakeStatus
    topic_id: uuid.UUID
    topic_name: str
    chapter_id: uuid.UUID
    chapter_name: str
    subject_id: uuid.UUID
    question_id: uuid.UUID
    stem: str
    difficulty: int
    options: list[OptionOut]
    your_answer_id: uuid.UUID | None
    correct_option_id: uuid.UUID
    explanation: str
    error_category: ErrorCategory | None
    note: str | None
    wrong_count: int
    first_wrong_at: datetime
    last_wrong_at: datetime
    reviewed_at: datetime | None
    resolved_at: datetime | None
    later_topic_accuracy: LaterAccuracy | None = Field(
        description="Answers to other questions on this topic since the mistake."
    )


class ReviewIn(BaseModel):
    error_category: ErrorCategory | None = Field(
        default=None, description="Your own diagnosis of the mistake. Leave out if unsure."
    )
    note: str | None = Field(default=None, max_length=2000)


class RetryIn(BaseModel):
    option_id: uuid.UUID


class RetryOut(BaseModel):
    correct: bool
    correct_option_id: uuid.UUID
    explanation: str
    status: MistakeStatus
    resolves_after: datetime = Field(
        description="A correct answer after this time (with the mistake reviewed) resolves it."
    )


class TopicCount(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    unresolved: int


class PatternsOut(BaseModel):
    total: int
    unresolved: int
    resolved: int
    recurring_topics: list[TopicCount]
    repeated_questions: int
    categories: dict[str, int]
    uncategorized: int


@router.get("", response_model=list[MistakeOut])
def list_mistakes(
    user: CurrentUser,
    db: DbSession,
    status: MistakeStatus | None = None,
    topic_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
):
    return svc.list_entries(db, user.id, status, topic_id, subject_id)


@router.get("/patterns", response_model=PatternsOut)
def get_patterns(user: CurrentUser, db: DbSession):
    """Recurring difficulties: topics with several unresolved mistakes, repeats, categories."""
    return svc.patterns(db, user.id)


def _one(db: DbSession, user, mistake_id: uuid.UUID) -> dict:
    entry = next((m for m in svc.list_entries(db, user.id) if m["id"] == mistake_id), None)
    if entry is None:
        raise AppError(404, "not_found", "Mistake not found")
    return entry


@router.post("/{mistake_id}/review", response_model=MistakeOut)
def review(mistake_id: uuid.UUID, body: ReviewIn, user: CurrentUser, db: DbSession, now: Now):
    """Mark as reviewed, optionally with your own error category and a note."""
    entry = get_owned_or_404(db, MistakeEntry, mistake_id, user)
    svc.review(
        db,
        entry,
        now,
        body.error_category,
        body.note,
        set_category="error_category" in body.model_fields_set,
    )
    return _one(db, user, mistake_id)


@router.post("/{mistake_id}/retry", response_model=RetryOut)
def retry(mistake_id: uuid.UUID, body: RetryIn, user: CurrentUser, db: DbSession, now: Now):
    entry = get_owned_or_404(db, MistakeEntry, mistake_id, user)
    return svc.retry(db, entry, body.option_id, now)
