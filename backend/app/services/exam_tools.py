"""Past-paper questions and timed mock tests (SPEC §24).

Provenance rules:
- `verified_pyq` is reserved for questions loaded from an authorised, verified dataset
  (`import_verified_dataset`). None ships with the app.
- `past_paper` is for questions a student enters from a paper they have; it's labelled
  "from a past paper (as entered, not independently verified)".
- AI-generated questions are `generated` and can never take either label: the API offers no
  way to relabel a question, and the database rejects a past-paper label without a year and
  source.

Mock tests:
- Questions are spread across topics in proportion to exam weightage (unknown → median),
  with mixed difficulty, preferring past-paper questions when asked to.
- The deadline is fixed when the test starts. Answers saved after the deadline (plus a short
  grace period for network delay) don't count, and the report says how many were dropped.
"""

import json
import statistics
import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    AnswerOption,
    Assessment,
    AssessmentResponse,
    Chapter,
    MistakeEntry,
    Question,
    Subject,
    Topic,
)
from app.models.enums import AssessmentKind, AssessmentStatus, QuestionSource
from app.providers.base import Provenance
from app.providers.questions import QuestionDraft

PAST_PAPER_SOURCES = (QuestionSource.VERIFIED_PYQ, QuestionSource.PAST_PAPER)
SECONDS_PER_QUESTION = 120
GRACE = timedelta(seconds=60)
SLOW_FACTOR = 2.0
SLOW_MIN_SECONDS = 90
RUSHED_SECONDS = 15
FREQUENCY_NOTE = (
    "How often a topic appeared in past papers doesn't guarantee it will appear in your exam."
)


def source_label(source: QuestionSource) -> str:
    return {
        QuestionSource.SEEDED: "Practice question (curated)",
        QuestionSource.GENERATED: "AI-generated practice question",
        QuestionSource.VERIFIED_PYQ: "Verified past-paper question",
        QuestionSource.PAST_PAPER: "From a past paper (as entered, not independently verified)",
    }[source]


def add_past_paper_question(db: Session, topic: Topic, data) -> Question:
    draft = QuestionDraft(
        topic_key=str(topic.id),
        stem=data.stem,
        options=data.options,
        correct_index=data.correct_index,
        explanation=data.explanation or "",
        difficulty=data.difficulty,
        provenance=Provenance.SEEDED,
    )
    q = Question(
        user_id=topic.user_id,
        topic_id=topic.id,
        stem=draft.stem,
        explanation=draft.explanation,
        difficulty=draft.difficulty,
        source=QuestionSource.PAST_PAPER,
        source_ref=data.paper_reference,
        exam_year=data.exam_year,
        source_name=data.source_name,
        question_format=data.question_format,
        options=[
            AnswerOption(position=i, text=t, is_correct=i == draft.correct_index)
            for i, t in enumerate(draft.options)
        ],
    )
    db.add(q)
    db.commit()
    return q


def import_verified_dataset(db: Session, user_id: uuid.UUID, path: Path) -> int:
    """Load an authorised past-paper dataset (JSON) for a student's topics, matched by the
    topics' seed keys. Every record must carry exam_year and source_name. Admin use only."""
    records = json.loads(path.read_text())["questions"]
    topics = {
        t.seed_key: t
        for t in db.scalars(
            select(Topic).where(Topic.user_id == user_id, Topic.seed_key.is_not(None))
        )
    }
    added = 0
    for r in records:
        topic = topics.get(r["topic_key"])
        if topic is None or not r.get("exam_year") or not r.get("source_name"):
            continue
        draft = QuestionDraft(
            **{k: r[k] for k in ("stem", "options", "correct_index", "difficulty")},
            explanation=r.get("explanation", ""),
            topic_key=r["topic_key"],
            provenance=Provenance.SEEDED,
        )
        db.add(
            Question(
                user_id=user_id,
                topic_id=topic.id,
                stem=draft.stem,
                explanation=draft.explanation,
                difficulty=draft.difficulty,
                source=QuestionSource.VERIFIED_PYQ,
                source_ref=r.get("source_ref"),
                exam_year=r["exam_year"],
                source_name=r["source_name"],
                question_format=r.get("question_format"),
                options=[
                    AnswerOption(position=i, text=t, is_correct=i == draft.correct_index)
                    for i, t in enumerate(draft.options)
                ],
            )
        )
        added += 1
    db.commit()
    return added


def list_past_papers(
    db: Session, user_id: uuid.UUID, topic_id: uuid.UUID | None, year: int | None
) -> list[dict]:
    query = (
        select(Question, Topic.name)
        .join(Topic, Topic.id == Question.topic_id)
        .where(Question.user_id == user_id, Question.source.in_(PAST_PAPER_SOURCES))
        .order_by(Question.exam_year.desc(), Topic.name)
    )
    if topic_id:
        query = query.where(Question.topic_id == topic_id)
    if year:
        query = query.where(Question.exam_year == year)
    return [
        {
            "id": q.id,
            "topic_id": q.topic_id,
            "topic_name": name,
            "stem": q.stem,
            "difficulty": q.difficulty,
            "source": q.source,
            "source_label": source_label(q.source),
            "exam_year": q.exam_year,
            "source_name": q.source_name,
            "paper_reference": q.source_ref,
            "question_format": q.question_format,
        }
        for q, name in db.execute(query)
    ]


def past_paper_stats(db: Session, user_id: uuid.UUID) -> dict:
    rows = db.execute(
        select(Topic.id, Topic.name, Question.exam_year, func.count())
        .join(Topic, Topic.id == Question.topic_id)
        .where(Question.user_id == user_id, Question.source.in_(PAST_PAPER_SOURCES))
        .group_by(Topic.id, Topic.name, Question.exam_year)
    ).all()
    by_topic: dict[uuid.UUID, dict] = {}
    for tid, name, year, n in rows:
        entry = by_topic.setdefault(
            tid, {"topic_id": tid, "topic_name": name, "total": 0, "by_year": {}}
        )
        entry["total"] += n
        entry["by_year"][str(year)] = n
    return {
        "topics": sorted(by_topic.values(), key=lambda e: -e["total"]),
        "years": sorted({str(r[2]) for r in rows}),
        "note": FREQUENCY_NOTE,
    }


def _subject_topics(db: Session, user_id: uuid.UUID, subject_id: uuid.UUID | None) -> list[Topic]:
    query = (
        select(Topic)
        .join(Chapter, Chapter.id == Topic.chapter_id)
        .where(Topic.user_id == user_id)
        .order_by(Chapter.position, Topic.position)
    )
    if subject_id:
        query = query.where(Chapter.subject_id == subject_id)
    return db.scalars(query).all()


def _allocate(topics: list[Topic], total: int, available: dict[uuid.UUID, int]) -> dict:
    """Split `total` questions across topics by weightage (largest remainder), never asking a
    topic for more questions than it has."""
    pool = [t for t in topics if available.get(t.id)]
    if not pool:
        return {}
    known = [t.weightage for t in pool if t.weightage]
    fallback = statistics.median(known) if known else 1.0
    weight = {t.id: (t.weightage or fallback) for t in pool}
    total = min(total, sum(available[t.id] for t in pool))
    exact = {tid: total * w / sum(weight.values()) for tid, w in weight.items()}
    alloc = {tid: min(int(v), available[tid]) for tid, v in exact.items()}
    order = sorted(pool, key=lambda t: (-(exact[t.id] % 1), -weight[t.id], str(t.id)))
    while sum(alloc.values()) < total:
        open_topics = [t for t in order if alloc[t.id] < available[t.id]]
        for t in open_topics[: total - sum(alloc.values())]:
            alloc[t.id] += 1
    return {tid: n for tid, n in alloc.items() if n}


def create_mock(
    db: Session,
    user_id: uuid.UUID,
    subject_id: uuid.UUID | None,
    minutes: int,
    prefer_past_papers: bool,
    now: datetime,
) -> Assessment:
    topics = _subject_topics(db, user_id, subject_id)
    questions = db.scalars(
        select(Question).where(Question.topic_id.in_([t.id for t in topics]))
    ).all()
    if not questions:
        raise AppError(422, "no_questions", "There are no questions for these topics yet.")
    by_topic: dict[uuid.UUID, list[Question]] = defaultdict(list)
    for q in questions:
        by_topic[q.topic_id].append(q)
    want = max(3, minutes * 60 // SECONDS_PER_QUESTION)
    alloc = _allocate(topics, want, {tid: len(qs) for tid, qs in by_topic.items()})

    chosen: list[Question] = []
    for tid, n in alloc.items():
        qs = sorted(
            by_topic[tid],
            key=lambda q: (
                prefer_past_papers and q.source not in PAST_PAPER_SOURCES,
                q.difficulty,
                str(q.id),
            ),
        )
        # Spread across difficulties: take evenly spaced items from the sorted list.
        step = len(qs) / n
        chosen.extend(qs[int(i * step)] for i in range(n))
    order = {t.id: i for i, t in enumerate(topics)}
    chosen.sort(key=lambda q: (order[q.topic_id], q.difficulty))
    title = "Mock test"
    if subject_id:
        title += f": {db.get(Subject, subject_id).name}"
    assessment = Assessment(
        user_id=user_id,
        subject_id=subject_id,
        kind=AssessmentKind.MOCK,
        title=title,
        total_count=len(chosen),
        started_at=now,
        time_limit_seconds=minutes * 60,
        deadline_at=now + timedelta(minutes=minutes),
        responses=[AssessmentResponse(question_id=q.id, position=i) for i, q in enumerate(chosen)],
    )
    db.add(assessment)
    db.commit()
    return assessment


def past_deadline(assessment: Assessment, now: datetime) -> bool:
    return (
        assessment.kind == AssessmentKind.MOCK
        and assessment.deadline_at is not None
        and now > assessment.deadline_at + GRACE
    )


def enforce_deadline(assessment: Assessment, now: datetime) -> int:
    """Before grading a mock: drop answers saved after the deadline. Returns how many."""
    if assessment.kind != AssessmentKind.MOCK or assessment.deadline_at is None:
        return 0
    cutoff = assessment.deadline_at + GRACE
    dropped = 0
    for r in assessment.responses:
        if r.answered_at is not None and r.answered_at > cutoff:
            r.selected_option_id = None
            r.answered_at = None
            dropped += 1
    assessment.submitted_late = now > cutoff
    return dropped


def report(db: Session, a: Assessment) -> dict:
    if a.kind != AssessmentKind.MOCK:
        raise AppError(404, "not_found", "Not a mock test")
    if a.status != AssessmentStatus.SUBMITTED:
        raise AppError(409, "not_submitted", "Finish the test to see the report")
    topics = {
        t.id: t
        for t in db.scalars(
            select(Topic).where(Topic.id.in_({r.question.topic_id for r in a.responses}))
        )
    }
    categories = {
        m.question_id: m.error_category
        for m in db.scalars(
            select(MistakeEntry).where(
                MistakeEntry.question_id.in_([r.question_id for r in a.responses])
            )
        )
    }
    stats: dict[uuid.UUID, dict] = defaultdict(
        lambda: {"total": 0, "correct": 0, "answered": 0, "seconds": 0}
    )
    times = [r.time_spent_seconds for r in a.responses if r.time_spent_seconds]
    median_time = statistics.median(times) if times else None
    slow, rushed, unanswered = [], [], 0
    error_counts: dict[str, int] = defaultdict(int)
    for r in a.responses:
        s = stats[r.question.topic_id]
        s["total"] += 1
        s["seconds"] += r.time_spent_seconds or 0
        if r.selected_option_id is None:
            unanswered += 1
            continue
        s["answered"] += 1
        s["correct"] += bool(r.is_correct)
        t = r.time_spent_seconds or 0
        topic_name = topics[r.question.topic_id].name
        if median_time and t > SLOW_FACTOR * median_time and t >= SLOW_MIN_SECONDS:
            slow.append({"position": r.position + 1, "topic_name": topic_name, "seconds": t})
        if t and t < RUSHED_SECONDS and not r.is_correct:
            rushed.append({"position": r.position + 1, "topic_name": topic_name, "seconds": t})
        if not r.is_correct:
            cat = categories.get(r.question_id)
            error_counts[cat.value if cat else "uncategorised"] += 1

    per_topic = []
    strengths, weak = [], []
    for tid, s in stats.items():
        acc = s["correct"] / s["answered"] if s["answered"] else None
        name = topics[tid].name
        per_topic.append(
            {
                "topic_id": tid,
                "topic_name": name,
                "correct": s["correct"],
                "answered": s["answered"],
                "total": s["total"],
                "accuracy": acc,
                "seconds": s["seconds"],
            }
        )
        if acc is not None and s["answered"] >= 2:
            if acc >= 0.75:
                strengths.append(name)
            elif acc < 0.5:
                weak.append(name)

    used = None
    if a.submitted_at and a.started_at:
        used = int((a.submitted_at - a.started_at).total_seconds())
    limit = a.time_limit_seconds or 0
    timing = []
    if used is not None and limit:
        if a.submitted_late:
            timing.append("You went past the time limit; late answers weren't counted.")
        elif used < 0.5 * limit and unanswered == 0:
            timing.append("You finished in under half the time — use spare time to check answers.")
    if unanswered:
        timing.append(f"{unanswered} question{'s' * (unanswered != 1)} left unanswered.")
    if slow:
        timing.append(
            f"{len(slow)} question{'s' * (len(slow) != 1)} took much longer than your usual pace."
        )
    if rushed:
        timing.append(
            f"{len(rushed)} wrong answer{'s' * (len(rushed) != 1)} came in under {RUSHED_SECONDS} "
            "seconds — slow down and read carefully."
        )

    follow_ups = [f"Practise {name}: targeted questions and a short recall quiz." for name in weak]
    if error_counts:
        follow_ups.append("Review this test's mistakes in your mistake notebook.")
    if slow or (a.submitted_late and limit):
        follow_ups.append("Do another timed practice to work on pacing.")
    if not follow_ups:
        follow_ups.append("Keep revising — your plan already includes spaced revision.")

    answered = sum(s["answered"] for s in stats.values())
    correct = a.correct_count or 0
    return {
        "assessment_id": a.id,
        "title": a.title,
        "score": correct / a.total_count if a.total_count else 0.0,
        "correct": correct,
        "answered": answered,
        "total": a.total_count,
        "time_limit_seconds": limit or None,
        "time_used_seconds": used,
        "submitted_late": bool(a.submitted_late),
        "median_seconds_per_question": median_time,
        "per_topic": sorted(per_topic, key=lambda t: (t["accuracy"] is None, t["accuracy"] or 0)),
        "strengths": strengths,
        "weak_topics": weak,
        "timing_issues": timing,
        "slow_questions": slow,
        "rushed_questions": rushed,
        "error_categories": dict(error_counts),
        "follow_ups": follow_ups,
        "sources": dict(
            db.execute(
                select(Question.source, func.count())
                .join(AssessmentResponse, AssessmentResponse.question_id == Question.id)
                .where(AssessmentResponse.assessment_id == a.id)
                .group_by(Question.source)
            ).all()
        ),
        "note": "A practice score, not a prediction of your exam result.",
    }
