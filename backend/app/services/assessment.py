import uuid
from collections import defaultdict
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.assessment.calibration import confidence_to_rating
from app.assessment.mastery import MIN_CONFIDENT_EVIDENCE, band_for
from app.core.errors import AppError
from app.models import (
    Assessment,
    AssessmentResponse,
    Chapter,
    Question,
    StudentTopicState,
    StudyActivityEvent,
    Subject,
    Topic,
)
from app.models.enums import ActivityEventType, AssessmentKind, AssessmentStatus, ConfidenceKind
from app.schemas.assessment import (
    AnswerIn,
    AssessmentOut,
    AssessmentResult,
    AssessmentSummary,
    OptionOut,
    QuestionOut,
    QuestionReview,
    SkippedTopic,
    TopicResult,
)
from app.services import mastery as mastery_svc
from app.services import mistakes as mistakes_svc
from app.services import revision as revision_svc
from app.services.exam_tools import enforce_deadline, past_deadline

STRENGTH_ACCURACY = 0.75
WEAKNESS_ACCURACY = 0.5


def _pick_spread(questions: list[Question], count: int) -> list[Question]:
    """Choose `count` questions spread across difficulty levels (deterministic)."""
    ordered = sorted(questions, key=lambda q: (q.difficulty, str(q.id)))
    if len(ordered) <= count:
        return ordered
    step = len(ordered) / count
    return [ordered[int(i * step)] for i in range(count)]


def find_in_progress(db: Session, user_id: uuid.UUID, subject_id: uuid.UUID) -> Assessment | None:
    return db.scalar(
        select(Assessment).where(
            Assessment.user_id == user_id,
            Assessment.subject_id == subject_id,
            Assessment.kind == AssessmentKind.DIAGNOSTIC,
            Assessment.status == AssessmentStatus.IN_PROGRESS,
        )
    )


def create_diagnostic(
    db: Session,
    user_id: uuid.UUID,
    subject: Subject,
    topic_ids: list[uuid.UUID] | None,
    per_topic: int,
) -> tuple[Assessment, list[SkippedTopic]]:
    query = (
        select(Topic)
        .join(Chapter, Chapter.id == Topic.chapter_id)
        .where(Topic.user_id == user_id, Chapter.subject_id == subject.id)
        .order_by(Chapter.position, Topic.position)
    )
    if topic_ids is not None:
        query = query.where(Topic.id.in_(topic_ids))
    topics = db.scalars(query).all()
    if topic_ids is not None and len(topics) != len(set(topic_ids)):
        raise AppError(404, "not_found", "Some topics weren't found in this subject")
    if not topics:
        raise AppError(422, "no_topics", "Add topics to this subject before taking a diagnostic")

    questions_by_topic: dict[uuid.UUID, list[Question]] = defaultdict(list)
    for q in db.scalars(select(Question).where(Question.topic_id.in_([t.id for t in topics]))):
        questions_by_topic[q.topic_id].append(q)

    chosen: list[Question] = []
    skipped: list[SkippedTopic] = []
    for t in topics:
        picked = _pick_spread(questions_by_topic[t.id], per_topic)
        if picked:
            chosen.extend(picked)
        else:
            skipped.append(SkippedTopic(id=t.id, name=t.name))
    if not chosen:
        raise AppError(
            422,
            "no_questions",
            "None of these topics have questions yet, so a diagnostic can't be built.",
        )

    # Easier questions first, so the student warms up.
    topic_order = {t.id: i for i, t in enumerate(topics)}
    chosen.sort(key=lambda q: (q.difficulty, topic_order[q.topic_id]))
    assessment = Assessment(
        user_id=user_id,
        subject_id=subject.id,
        kind=AssessmentKind.DIAGNOSTIC,
        title=f"Diagnostic: {subject.name}",
        total_count=len(chosen),
        responses=[AssessmentResponse(question_id=q.id, position=i) for i, q in enumerate(chosen)],
    )
    db.add(assessment)
    db.commit()
    return assessment, skipped


def load_assessment(db: Session, assessment_id: uuid.UUID, user_id: uuid.UUID) -> Assessment:
    assessment = db.scalar(
        select(Assessment)
        .where(Assessment.id == assessment_id, Assessment.user_id == user_id)
        .options(
            selectinload(Assessment.responses)
            .selectinload(AssessmentResponse.question)
            .selectinload(Question.options)
        )
    )
    if assessment is None:
        raise AppError(404, "not_found", "Assessment not found")
    return assessment


def summary(a: Assessment) -> AssessmentSummary:
    return AssessmentSummary(
        id=a.id,
        kind=a.kind,
        status=a.status,
        title=a.title,
        subject_id=a.subject_id,
        started_at=a.started_at,
        submitted_at=a.submitted_at,
        answered_count=sum(1 for r in a.responses if r.selected_option_id is not None),
        total_count=a.total_count,
        correct_count=a.correct_count,
    )


def apply_answer(assessment: Assessment, answer: AnswerIn, now: datetime) -> None:
    response = next((r for r in assessment.responses if r.question_id == answer.question_id), None)
    if response is None:
        raise AppError(404, "not_found", "That question isn't part of this assessment")
    if answer.option_id is not None and answer.option_id not in {
        o.id for o in response.question.options
    }:
        raise AppError(422, "invalid_option", "That option doesn't belong to this question")
    response.selected_option_id = answer.option_id
    response.answered_at = now if answer.option_id else None
    if answer.time_spent_seconds is not None:
        response.time_spent_seconds = min(3600, answer.time_spent_seconds)
    if answer.confidence is not None or answer.option_id is None:
        response.confidence = answer.confidence


def save_answer(db: Session, assessment: Assessment, answer: AnswerIn, now: datetime) -> None:
    if assessment.status != AssessmentStatus.IN_PROGRESS:
        raise AppError(409, "already_submitted", "This assessment has already been submitted")
    if past_deadline(assessment, now):
        raise AppError(409, "time_up", "Time's up for this mock test — submit to see your report")
    apply_answer(assessment, answer, now)
    db.commit()


def submit(
    db: Session,
    assessment: Assessment,
    answers: list[AnswerIn],
    now: datetime,
    today: date | None = None,
) -> dict[uuid.UUID, tuple[float | None, float | None]]:
    """Grade, update mastery, confidence history and the mistake notebook.

    Returns {topic_id: (mastery_before, mastery_after)}. Does not commit, so the caller can run
    the adaptive re-plan in the same transaction.
    """
    if assessment.status != AssessmentStatus.IN_PROGRESS:
        raise AppError(409, "already_submitted", "This assessment has already been submitted")
    for answer in answers:
        apply_answer(assessment, answer, now)
    enforce_deadline(assessment, now)  # mock tests: late answers don't count
    if assessment.kind != AssessmentKind.MOCK and not any(
        r.selected_option_id for r in assessment.responses
    ):
        raise AppError(422, "no_answers", "Answer at least one question before submitting")

    correct_count = 0
    for r in assessment.responses:
        correct_option = next(o.id for o in r.question.options if o.is_correct)
        r.is_correct = r.selected_option_id == correct_option
        correct_count += r.is_correct
    assessment.status = AssessmentStatus.SUBMITTED
    assessment.submitted_at = now
    assessment.correct_count = correct_count
    db.flush()

    topic_ids = {r.question.topic_id for r in assessment.responses}
    changes = mastery_svc.recompute(db, topic_ids, now, trigger=f"assessment:{assessment.id}")

    # Per-question "how sure?" → one confidence reading per topic (1–5 scale).
    confidences: dict[uuid.UUID, list[int]] = defaultdict(list)
    for r in assessment.responses:
        if r.confidence and r.selected_option_id:
            confidences[r.question.topic_id].append(confidence_to_rating(r.confidence))
    for topic_id, values in confidences.items():
        mastery_svc.record_confidence(
            db,
            assessment.user_id,
            topic_id,
            ConfidenceKind.ANSWER_CONFIDENCE,
            round(sum(values) / len(values)),
            now,
            source_ref=f"assessment:{assessment.id}",
        )

    mistakes_svc.record_assessment(db, assessment, now)
    today = today or now.date()
    if assessment.kind == AssessmentKind.RECALL:
        revision_svc.record_recall_assessment(db, assessment, today, now)
    else:
        revision_svc.enroll_learned_topics(db, topic_ids, today)
    db.add(
        StudyActivityEvent(
            user_id=assessment.user_id,
            event_type=ActivityEventType.ASSESSMENT_SUBMITTED,
            payload={
                "assessment_id": str(assessment.id),
                "correct": correct_count,
                "total": assessment.total_count,
                "mastery_before": {str(k): b for k, (b, _) in changes.items()},
                "mastery_after": {str(k): a for k, (_, a) in changes.items()},
            },
        )
    )
    db.flush()
    return changes


def assessment_out(
    db: Session, a: Assessment, skipped: list[SkippedTopic] | None = None, resumed: bool = False
) -> AssessmentOut:
    topic_ids = {r.question.topic_id for r in a.responses}
    topics = {t.id: t for t in db.scalars(select(Topic).where(Topic.id.in_(topic_ids)))}
    states = {
        s.topic_id: s
        for s in db.scalars(
            select(StudentTopicState).where(StudentTopicState.topic_id.in_(topic_ids))
        )
    }
    questions = [
        QuestionOut(
            question_id=r.question_id,
            position=r.position,
            topic_id=r.question.topic_id,
            topic_name=topics[r.question.topic_id].name,
            difficulty=r.question.difficulty,
            source=r.question.source,
            stem=r.question.stem,
            options=[OptionOut(id=o.id, text=o.text) for o in r.question.options],
            selected_option_id=r.selected_option_id,
            confidence=r.confidence,
        )
        for r in a.responses
    ]
    result = None
    if a.status == AssessmentStatus.SUBMITTED:
        result = _result(db, a, topics, states)
    return AssessmentOut(
        **summary(a).model_dump(),
        questions=questions,
        skipped_topics=skipped or [],
        resumed=resumed,
        result=result,
    )


def _result(db: Session, a: Assessment, topics, states) -> AssessmentResult:
    before = _mastery_before(db, a)
    per_topic: dict[uuid.UUID, dict[str, int]] = defaultdict(
        lambda: {"answered": 0, "correct": 0, "total": 0}
    )
    review = []
    for r in a.responses:
        stats = per_topic[r.question.topic_id]
        stats["total"] += 1
        if r.selected_option_id is not None:
            stats["answered"] += 1
            stats["correct"] += bool(r.is_correct)
        review.append(
            QuestionReview(
                question_id=r.question_id,
                selected_option_id=r.selected_option_id,
                correct_option_id=next(o.id for o in r.question.options if o.is_correct),
                is_correct=bool(r.is_correct),
                explanation=r.question.explanation,
            )
        )

    topic_results = []
    strengths, weaknesses = [], []
    for topic_id, stats in per_topic.items():
        state = states.get(topic_id)
        accuracy = stats["correct"] / stats["answered"] if stats["answered"] else None
        name = topics[topic_id].name
        mastery = state.mastery if state else None
        evidence = state.evidence_count if state else 0
        topic_results.append(
            TopicResult(
                topic_id=topic_id,
                topic_name=name,
                answered=stats["answered"],
                correct=stats["correct"],
                total=stats["total"],
                accuracy=accuracy,
                self_rating=state.self_rating if state else None,
                mastery_before=before.get(str(topic_id)),
                mastery_after=mastery,
                mastery_band=band_for(mastery),
                mastery_provisional=evidence < MIN_CONFIDENT_EVIDENCE,
            )
        )
        # Need at least two answers before calling something a strength or weakness.
        if accuracy is not None and stats["answered"] >= 2:
            if accuracy >= STRENGTH_ACCURACY:
                strengths.append(name)
            elif accuracy < WEAKNESS_ACCURACY:
                weaknesses.append(name)

    answered = sum(s["answered"] for s in per_topic.values())
    correct = a.correct_count or 0
    return AssessmentResult(
        correct=correct,
        answered=answered,
        total=a.total_count,
        score=correct / a.total_count if a.total_count else 0.0,
        accuracy=correct / answered if answered else None,
        topics=topic_results,
        strengths=strengths,
        weaknesses=weaknesses,
        review=review,
    )


def _mastery_before(db: Session, a: Assessment) -> dict[str, float | None]:
    event = db.scalar(
        select(StudyActivityEvent)
        .where(
            StudyActivityEvent.user_id == a.user_id,
            StudyActivityEvent.event_type == ActivityEventType.ASSESSMENT_SUBMITTED,
            StudyActivityEvent.payload["assessment_id"].astext == str(a.id),
        )
        .limit(1)
    )
    return event.payload.get("mastery_before", {}) if event else {}
