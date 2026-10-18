"""Mistake notebook (SPEC §18).

Lifecycle of an entry (one per question):
- OPEN when a question is answered wrongly in a submitted assessment (re-opened if it was
  reviewed/resolved and is answered wrongly again; `wrong_count` tracks repeats).
- REVIEWED when the student marks it reviewed (optionally choosing an error category — the
  category is never inferred automatically).
- RESOLVED only when it has been reviewed AND there's later evidence: a correct answer at
  least RESOLVE_AFTER after the last wrong answer, in an assessment or a retry. Retrying straight
  after reading the explanation therefore doesn't resolve it.
"""

import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.models import (
    Assessment,
    AssessmentResponse,
    Chapter,
    MistakeEntry,
    MistakeReview,
    Question,
    Topic,
)
from app.models.enums import AssessmentStatus, ErrorCategory, MistakeEventType, MistakeStatus

RESOLVE_AFTER = timedelta(hours=24)
UNRESOLVED = (MistakeStatus.OPEN, MistakeStatus.REVIEWED)


def _log(db: Session, entry: MistakeEntry, event: MistakeEventType, **detail) -> None:
    db.add(
        MistakeReview(
            user_id=entry.user_id,
            mistake_id=entry.id,
            event=event,
            detail={k: str(v) if isinstance(v, uuid.UUID) else v for k, v in detail.items()},
        )
    )


def _has_later_correct(db: Session, entry: MistakeEntry) -> bool:
    cutoff = entry.last_wrong_at + RESOLVE_AFTER
    events = db.scalars(
        select(MistakeReview).where(
            MistakeReview.mistake_id == entry.id,
            MistakeReview.event.in_(
                [MistakeEventType.ASSESSMENT_CORRECT, MistakeEventType.RETRY_CORRECT]
            ),
        )
    ).all()
    return any(datetime.fromisoformat(e.detail["at"]) >= cutoff for e in events)


def _maybe_resolve(db: Session, entry: MistakeEntry, now: datetime) -> None:
    if entry.status == MistakeStatus.REVIEWED and _has_later_correct(db, entry):
        entry.status = MistakeStatus.RESOLVED
        entry.resolved_at = now
        _log(db, entry, MistakeEventType.RESOLVED, at=now.isoformat())


def record_assessment(db: Session, assessment: Assessment, now: datetime) -> None:
    """Update the notebook from a just-graded assessment."""
    question_ids = [r.question_id for r in assessment.responses if r.selected_option_id]
    entries = {
        e.question_id: e
        for e in db.scalars(
            select(MistakeEntry).where(
                MistakeEntry.user_id == assessment.user_id,
                MistakeEntry.question_id.in_(question_ids),
            )
        )
    }
    for r in assessment.responses:
        if r.selected_option_id is None:
            continue
        answered_at = r.answered_at or now
        entry = entries.get(r.question_id)
        if r.is_correct:
            if entry is not None:
                db.flush()
                _log(db, entry, MistakeEventType.ASSESSMENT_CORRECT, at=answered_at.isoformat())
                db.flush()
                _maybe_resolve(db, entry, now)
            continue
        if entry is None:
            entry = MistakeEntry(
                user_id=assessment.user_id,
                topic_id=r.question.topic_id,
                question_id=r.question_id,
                last_selected_option_id=r.selected_option_id,
                status=MistakeStatus.OPEN,
                wrong_count=1,
                first_wrong_at=answered_at,
                last_wrong_at=answered_at,
            )
            db.add(entry)
            db.flush()
            entries[r.question_id] = entry
        else:
            if entry.status != MistakeStatus.OPEN:
                _log(db, entry, MistakeEventType.REOPENED, at=answered_at.isoformat())
            entry.status = MistakeStatus.OPEN
            entry.wrong_count += 1
            entry.last_wrong_at = answered_at
            entry.last_selected_option_id = r.selected_option_id
            entry.resolved_at = None
        _log(
            db,
            entry,
            MistakeEventType.ASSESSMENT_WRONG,
            at=answered_at.isoformat(),
            assessment_id=assessment.id,
            selected_option_id=r.selected_option_id,
        )


def review(
    db: Session,
    entry: MistakeEntry,
    now: datetime,
    category: ErrorCategory | None,
    note: str | None,
    set_category: bool,
) -> None:
    if set_category and category != entry.error_category:
        entry.error_category = category
        _log(db, entry, MistakeEventType.CATEGORIZED, category=category.value if category else None)
    if note is not None:
        entry.note = note or None
    if entry.status == MistakeStatus.OPEN:
        entry.status = MistakeStatus.REVIEWED
        entry.reviewed_at = now
        _log(db, entry, MistakeEventType.REVIEWED, at=now.isoformat())
        db.flush()
        _maybe_resolve(db, entry, now)
    db.commit()


def retry(db: Session, entry: MistakeEntry, option_id: uuid.UUID, now: datetime) -> dict:
    """Re-answer a notebook question. Not used as mastery evidence (the explanation was seen)."""
    question = db.scalar(
        select(Question)
        .where(Question.id == entry.question_id)
        .options(selectinload(Question.options))
    )
    if option_id not in {o.id for o in question.options}:
        raise AppError(422, "invalid_option", "That option doesn't belong to this question")
    correct_id = next(o.id for o in question.options if o.is_correct)
    correct = option_id == correct_id
    _log(
        db,
        entry,
        MistakeEventType.RETRY_CORRECT if correct else MistakeEventType.RETRY_WRONG,
        at=now.isoformat(),
        selected_option_id=option_id,
    )
    if not correct:
        entry.wrong_count += 1
        entry.last_wrong_at = now
        if entry.status == MistakeStatus.RESOLVED:
            entry.status = MistakeStatus.REVIEWED
            entry.resolved_at = None
            _log(db, entry, MistakeEventType.REOPENED, at=now.isoformat())
    db.flush()
    _maybe_resolve(db, entry, now)
    db.commit()
    return {
        "correct": correct,
        "correct_option_id": correct_id,
        "explanation": question.explanation,
        "status": entry.status,
        "resolves_after": entry.last_wrong_at + RESOLVE_AFTER,
    }


def unresolved_counts(db: Session, user_id: uuid.UUID) -> dict[uuid.UUID, int]:
    counts: dict[uuid.UUID, int] = defaultdict(int)
    for topic_id in db.scalars(
        select(MistakeEntry.topic_id).where(
            MistakeEntry.user_id == user_id, MistakeEntry.status.in_(UNRESOLVED)
        )
    ):
        counts[topic_id] += 1
    return dict(counts)


def list_entries(
    db: Session,
    user_id: uuid.UUID,
    status: MistakeStatus | None = None,
    topic_id: uuid.UUID | None = None,
    subject_id: uuid.UUID | None = None,
) -> list[dict]:
    query = (
        select(MistakeEntry, Topic, Chapter)
        .join(Topic, Topic.id == MistakeEntry.topic_id)
        .join(Chapter, Chapter.id == Topic.chapter_id)
        .where(MistakeEntry.user_id == user_id)
        .order_by(MistakeEntry.last_wrong_at.desc())
    )
    if status:
        query = query.where(MistakeEntry.status == status)
    if topic_id:
        query = query.where(MistakeEntry.topic_id == topic_id)
    if subject_id:
        query = query.where(Chapter.subject_id == subject_id)
    rows = db.execute(query).all()
    if not rows:
        return []
    questions = {
        q.id: q
        for q in db.scalars(
            select(Question)
            .where(Question.id.in_([e.question_id for e, _, _ in rows]))
            .options(selectinload(Question.options))
        )
    }
    later = _later_topic_accuracy(db, user_id, rows)
    out = []
    for entry, topic, chapter in rows:
        q = questions[entry.question_id]
        out.append(
            {
                "id": entry.id,
                "status": entry.status,
                "topic_id": topic.id,
                "topic_name": topic.name,
                "chapter_id": chapter.id,
                "chapter_name": chapter.name,
                "subject_id": chapter.subject_id,
                "question_id": q.id,
                "stem": q.stem,
                "difficulty": q.difficulty,
                "options": [{"id": o.id, "text": o.text} for o in q.options],
                "your_answer_id": entry.last_selected_option_id,
                "correct_option_id": next(o.id for o in q.options if o.is_correct),
                "explanation": q.explanation,
                "error_category": entry.error_category,
                "note": entry.note,
                "wrong_count": entry.wrong_count,
                "first_wrong_at": entry.first_wrong_at,
                "last_wrong_at": entry.last_wrong_at,
                "reviewed_at": entry.reviewed_at,
                "resolved_at": entry.resolved_at,
                "later_topic_accuracy": later.get(entry.id),
            }
        )
    return out


def _later_topic_accuracy(db: Session, user_id: uuid.UUID, rows) -> dict[uuid.UUID, dict]:
    """Performance on *other* questions from the same topic since each mistake."""
    topic_ids = {e.topic_id for e, _, _ in rows}
    answers = db.execute(
        select(
            Question.topic_id,
            Question.id,
            AssessmentResponse.is_correct,
            AssessmentResponse.answered_at,
        )
        .join(AssessmentResponse, AssessmentResponse.question_id == Question.id)
        .join(Assessment, Assessment.id == AssessmentResponse.assessment_id)
        .where(
            Assessment.user_id == user_id,
            Assessment.status == AssessmentStatus.SUBMITTED,
            Question.topic_id.in_(topic_ids),
            AssessmentResponse.selected_option_id.is_not(None),
        )
    ).all()
    result = {}
    for entry, _, _ in rows:
        later = [
            a
            for a in answers
            if a.topic_id == entry.topic_id
            and a.id != entry.question_id
            and a.answered_at
            and a.answered_at > entry.last_wrong_at
        ]
        if later:
            result[entry.id] = {
                "answered": len(later),
                "correct": sum(bool(a.is_correct) for a in later),
            }
    return result


def patterns(db: Session, user_id: uuid.UUID) -> dict:
    entries = db.execute(
        select(MistakeEntry, Topic)
        .join(Topic, Topic.id == MistakeEntry.topic_id)
        .where(MistakeEntry.user_id == user_id)
    ).all()
    unresolved = [(e, t) for e, t in entries if e.status in UNRESOLVED]
    by_topic = Counter(t.id for _, t in unresolved)
    names = {t.id: t.name for _, t in entries}
    categories = Counter(e.error_category.value for e, _ in entries if e.error_category)
    return {
        "total": len(entries),
        "unresolved": len(unresolved),
        "resolved": sum(e.status == MistakeStatus.RESOLVED for e, _ in entries),
        "recurring_topics": [
            {"topic_id": tid, "topic_name": names[tid], "unresolved": n}
            for tid, n in by_topic.most_common()
            if n >= 2
        ],
        "repeated_questions": sum(e.wrong_count >= 2 for e, _ in entries),
        "categories": dict(categories),
        "uncategorized": sum(e.error_category is None for e, _ in entries),
    }
