import json
import uuid
from collections import defaultdict
from datetime import date
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.assessment.calibration import calibrate
from app.assessment.mastery import MIN_CONFIDENT_EVIDENCE, MasteryEstimate, band_for
from app.core.errors import AppError
from app.models import (
    AnswerOption,
    Chapter,
    Exam,
    MasterySnapshot,
    PlanVersion,
    PrioritySnapshot,
    Question,
    StudentTopicState,
    Subject,
    Topic,
    TopicPrerequisite,
)
from app.models.enums import QuestionSource
from app.providers.questions import QuestionProvider
from app.schemas.syllabus import (
    CalibrationOut,
    ChapterOut,
    ExamOut,
    SampleImportOut,
    SubjectOut,
    SyllabusOut,
    TopicOut,
)

SAMPLE_SYLLABUS_PATH = Path(__file__).resolve().parent.parent / "seed" / "sample_syllabus.json"


def ensure_state(db: Session, topic: Topic) -> StudentTopicState:
    state = db.scalar(select(StudentTopicState).where(StudentTopicState.topic_id == topic.id))
    if state is None:
        state = StudentTopicState(user_id=topic.user_id, topic_id=topic.id, evidence_count=0)
        db.add(state)
        db.flush()
    return state


def next_position(db: Session, model, **filters) -> int:
    query = select(func.coalesce(func.max(model.position), -1))
    for key, value in filters.items():
        query = query.where(getattr(model, key) == value)
    return db.scalar(query) + 1


def _topic_out(
    topic: Topic,
    subject_id: uuid.UUID,
    state: StudentTopicState | None,
    prereqs: list[uuid.UUID],
    question_count: int,
    extras: dict,
) -> TopicOut:
    mastery = state.mastery if state else None
    evidence = state.evidence_count if state else 0
    estimate = MasteryEstimate(
        value=mastery,
        evidence_count=evidence,
        band=band_for(mastery),
        provisional=evidence < MIN_CONFIDENT_EVIDENCE,
    )
    calibration = calibrate(extras.get("claimed"), estimate)
    snapshot = extras.get("snapshot")
    priority = extras.get("priority")
    return TopicOut(
        id=topic.id,
        chapter_id=topic.chapter_id,
        subject_id=subject_id,
        name=topic.name,
        description=topic.description,
        difficulty=topic.difficulty,
        weightage=topic.weightage,
        weightage_source=topic.weightage_source,
        estimated_minutes=topic.estimated_minutes,
        status=topic.status,
        position=topic.position,
        prerequisite_ids=prereqs,
        question_count=question_count,
        self_rating=state.self_rating if state else None,
        mastery=mastery,
        mastery_band=estimate.band,
        mastery_provisional=estimate.provisional,
        evidence_count=evidence,
        last_assessed_at=state.last_assessed_at if state else None,
        mastery_uncertainty=snapshot.uncertainty if snapshot else None,
        mastery_trend=snapshot.trend if snapshot else None,
        calibration=CalibrationOut(
            status=calibration.status,
            action=calibration.action,
            claimed=calibration.claimed,
            message=calibration.message,
        ),
        open_mistakes=extras.get("open_mistakes", 0),
        priority_score=priority.score if priority else None,
        priority_bucket=priority.bucket if priority else None,
    )


class SyllabusIndex:
    """All of a student's syllabus rows, loaded in a handful of queries."""

    def __init__(self, db: Session, user_id: uuid.UUID):
        self.subjects = db.scalars(
            select(Subject)
            .where(Subject.user_id == user_id)
            .order_by(Subject.position, Subject.name)
        ).all()
        self.chapters = db.scalars(
            select(Chapter)
            .where(Chapter.user_id == user_id)
            .order_by(Chapter.position, Chapter.name)
        ).all()
        self.topics = db.scalars(
            select(Topic).where(Topic.user_id == user_id).order_by(Topic.position, Topic.name)
        ).all()
        self.states = {
            s.topic_id: s
            for s in db.scalars(
                select(StudentTopicState).where(StudentTopicState.user_id == user_id)
            )
        }
        self.prereqs: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
        for edge in db.scalars(
            select(TopicPrerequisite).where(TopicPrerequisite.user_id == user_id)
        ):
            self.prereqs[edge.topic_id].append(edge.prerequisite_id)
        self.question_counts = dict(
            db.execute(
                select(Question.topic_id, func.count())
                .where(Question.user_id == user_id)
                .group_by(Question.topic_id)
            ).all()
        )
        self.exams = db.scalars(
            select(Exam).where(Exam.user_id == user_id).order_by(Exam.exam_date)
        ).all()
        self.chapter_subject = {c.id: c.subject_id for c in self.chapters}
        self.subject_names = {s.id: s.name for s in self.subjects}
        self._db = db
        self._user_id = user_id
        self._extras: dict[uuid.UUID, dict] | None = None

    def _load_extras(self) -> dict[uuid.UUID, dict]:
        """Calibration, latest mastery snapshot, mistakes and priority — loaded on first use."""
        # Imported here: these services import this module.
        from app.services.mastery import latest_claims
        from app.services.mistakes import unresolved_counts

        db, uid = self._db, self._user_id
        extras: dict[uuid.UUID, dict] = defaultdict(dict)
        for tid, value in latest_claims(db, uid).items():
            extras[tid]["claimed"] = value
        for tid, n in unresolved_counts(db, uid).items():
            extras[tid]["open_mistakes"] = n
        for snap in db.scalars(
            select(MasterySnapshot)
            .where(MasterySnapshot.user_id == uid)
            .order_by(MasterySnapshot.computed_at)
        ):
            extras[snap.topic_id]["snapshot"] = snap
        version_id = db.scalar(
            select(PlanVersion.id)
            .where(PlanVersion.user_id == uid)
            .order_by(PlanVersion.version.desc())
            .limit(1)
        )
        if version_id is not None:
            for p in db.scalars(
                select(PrioritySnapshot).where(PrioritySnapshot.plan_version_id == version_id)
            ):
                extras[p.topic_id]["priority"] = p
        return extras

    def topic_out(self, topic: Topic) -> TopicOut:
        if self._extras is None:
            self._extras = self._load_extras()
        return _topic_out(
            topic,
            self.chapter_subject[topic.chapter_id],
            self.states.get(topic.id),
            self.prereqs.get(topic.id, []),
            self.question_counts.get(topic.id, 0),
            self._extras.get(topic.id, {}),
        )

    def next_exam(self, subject_id: uuid.UUID, today: date) -> Exam | None:
        return next(
            (e for e in self.exams if e.subject_id == subject_id and e.exam_date >= today), None
        )

    def tree(self, today: date) -> SyllabusOut:
        topics_by_chapter: dict[uuid.UUID, list[TopicOut]] = defaultdict(list)
        for t in self.topics:
            topics_by_chapter[t.chapter_id].append(self.topic_out(t))
        chapters_by_subject: dict[uuid.UUID, list[ChapterOut]] = defaultdict(list)
        for c in self.chapters:
            chapters_by_subject[c.subject_id].append(
                ChapterOut(
                    id=c.id,
                    subject_id=c.subject_id,
                    name=c.name,
                    position=c.position,
                    topics=topics_by_chapter[c.id],
                )
            )
        subjects = []
        for s in self.subjects:
            exam = self.next_exam(s.id, today)
            subjects.append(
                SubjectOut(
                    id=s.id,
                    name=s.name,
                    position=s.position,
                    next_exam=ExamOut.model_validate(exam) if exam else None,
                    chapters=chapters_by_subject[s.id],
                )
            )
        return SyllabusOut(subjects=subjects)


def topic_out(db: Session, topic: Topic) -> TopicOut:
    return SyllabusIndex(db, topic.user_id).topic_out(topic)


def set_prerequisites(db: Session, topic: Topic, prerequisite_ids: list[uuid.UUID]) -> None:
    """Replace a topic's prerequisites, rejecting unknown topics and cycles."""
    wanted = list(dict.fromkeys(prerequisite_ids))
    if topic.id in wanted:
        raise AppError(422, "invalid_prerequisite", "A topic can't be its own prerequisite")
    if wanted:
        owned = set(
            db.scalars(select(Topic.id).where(Topic.user_id == topic.user_id, Topic.id.in_(wanted)))
        )
        if missing := [str(i) for i in wanted if i not in owned]:
            raise AppError(404, "not_found", "Prerequisite topic not found", {"ids": missing})

    graph: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    for edge in db.scalars(
        select(TopicPrerequisite).where(TopicPrerequisite.user_id == topic.user_id)
    ):
        graph[edge.topic_id].add(edge.prerequisite_id)
    graph[topic.id] = set(wanted)

    # A cycle exists if the topic is reachable from any of its new prerequisites.
    stack, seen = list(wanted), set()
    while stack:
        node = stack.pop()
        if node == topic.id:
            raise AppError(
                422,
                "prerequisite_cycle",
                "That would create a circular dependency between topics",
            )
        if node in seen:
            continue
        seen.add(node)
        stack.extend(graph.get(node, ()))

    for edge in db.scalars(select(TopicPrerequisite).where(TopicPrerequisite.topic_id == topic.id)):
        db.delete(edge)
    db.flush()
    for prerequisite_id in wanted:
        db.add(
            TopicPrerequisite(
                user_id=topic.user_id, topic_id=topic.id, prerequisite_id=prerequisite_id
            )
        )


def import_sample_syllabus(
    db: Session, user_id: uuid.UUID, questions: QuestionProvider
) -> SampleImportOut:
    data = json.loads(SAMPLE_SYLLABUS_PATH.read_text())
    existing = set(db.scalars(select(Subject.name).where(Subject.user_id == user_id)))
    position = next_position(db, Subject, user_id=user_id)
    topics_by_key: dict[str, Topic] = {}
    prereq_keys: dict[str, list[str]] = {}
    skipped: list[str] = []
    subjects_created = questions_created = 0

    for subject_data in data["subjects"]:
        if subject_data["name"] in existing:
            skipped.append(subject_data["name"])
            continue
        subject = Subject(user_id=user_id, name=subject_data["name"], position=position)
        position += 1
        subjects_created += 1
        db.add(subject)
        db.flush()
        for ci, chapter_data in enumerate(subject_data["chapters"]):
            chapter = Chapter(
                user_id=user_id, subject_id=subject.id, name=chapter_data["name"], position=ci
            )
            db.add(chapter)
            db.flush()
            for ti, t in enumerate(chapter_data["topics"]):
                topic = Topic(
                    user_id=user_id,
                    chapter_id=chapter.id,
                    name=t["name"],
                    description=t.get("description"),
                    difficulty=t["difficulty"],
                    weightage=t.get("weightage"),
                    estimated_minutes=t["estimated_minutes"],
                    position=ti,
                    seed_key=t["key"],
                )
                db.add(topic)
                db.flush()
                topics_by_key[t["key"]] = topic
                prereq_keys[t["key"]] = t.get("prerequisites", [])
                for draft in questions.get_questions(t["key"], count=10):
                    db.add(
                        Question(
                            user_id=user_id,
                            topic_id=topic.id,
                            stem=draft.stem,
                            explanation=draft.explanation,
                            difficulty=draft.difficulty,
                            source=QuestionSource.SEEDED,
                            source_ref=f"seed:{t['key']}",
                            options=[
                                AnswerOption(
                                    position=i, text=text, is_correct=i == draft.correct_index
                                )
                                for i, text in enumerate(draft.options)
                            ],
                        )
                    )
                    questions_created += 1

    for key, prereqs in prereq_keys.items():
        for p in prereqs:
            if p in topics_by_key:
                db.add(
                    TopicPrerequisite(
                        user_id=user_id,
                        topic_id=topics_by_key[key].id,
                        prerequisite_id=topics_by_key[p].id,
                    )
                )
    db.commit()
    return SampleImportOut(
        subjects_created=subjects_created,
        topics_created=len(topics_by_key),
        questions_created=questions_created,
        skipped_subjects=skipped,
    )
