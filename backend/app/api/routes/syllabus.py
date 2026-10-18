import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession, Now, Today, get_owned_or_404
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Chapter, Subject, Topic
from app.models.enums import ConfidenceKind
from app.providers.registry import Providers, get_providers
from app.schemas.syllabus import (
    ChapterCreate,
    ChapterSummary,
    ChapterUpdate,
    ConfidenceIn,
    CsvImportOut,
    MasteryDetailOut,
    PrerequisitesIn,
    SampleImportOut,
    SubjectCreate,
    SubjectSummary,
    SubjectUpdate,
    SyllabusOut,
    TopicCreate,
    TopicOut,
    TopicUpdate,
)
from app.services.mastery import mastery_detail, record_confidence
from app.services.syllabus import (
    SyllabusIndex,
    ensure_state,
    import_sample_syllabus,
    next_position,
    set_prerequisites,
    topic_out,
)
from app.services.syllabus_csv import import_syllabus_csv

router = APIRouter(tags=["syllabus"])


def _commit_unique(db: DbSession, message: str) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "duplicate", message) from None


# --- Whole syllabus ------------------------------------------------------------------------


@router.get("/syllabus", response_model=SyllabusOut)
def get_syllabus(user: CurrentUser, db: DbSession, today: Today) -> SyllabusOut:
    """Subjects → chapters → topics, with self-ratings and assessed mastery side by side."""
    return SyllabusIndex(db, user.id).tree(today)


@router.post("/syllabus/import-sample", response_model=SampleImportOut)
def import_sample(
    user: CurrentUser,
    db: DbSession,
    providers: Annotated[Providers, Depends(get_providers)],
) -> SampleImportOut:
    """Load the demo syllabus and its curated question bank (no AI needed)."""
    return import_sample_syllabus(db, user.id, providers.questions)


@router.post("/syllabus/import-csv", response_model=CsvImportOut)
def import_csv(
    user: CurrentUser,
    db: DbSession,
    file: Annotated[
        UploadFile, File(description="A .csv with subject, chapter and topic columns.")
    ],
    providers: Annotated[Providers, Depends(get_providers)],
    estimate_weightage: Annotated[bool, Form()] = True,
) -> CsvImportOut:
    """Build the syllabus from a CSV (one topic per row). All-or-nothing: if any row is invalid,
    nothing is saved and the problems are listed by line number. Topics with no weightage get an
    estimate (AI per chapter, or an even split if AI is unavailable), labelled as an estimate."""
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise AppError(413, "too_large", f"The file can be up to {get_settings().max_upload_mb} MB")
    return import_syllabus_csv(db, user.id, data, providers.llm, estimate_weightage)


# --- Subjects ------------------------------------------------------------------------------


@router.get("/subjects", response_model=list[SubjectSummary])
def list_subjects(user: CurrentUser, db: DbSession):
    return SyllabusIndex(db, user.id).subjects


@router.post("/subjects", response_model=SubjectSummary, status_code=status.HTTP_201_CREATED)
def create_subject(body: SubjectCreate, user: CurrentUser, db: DbSession):
    position = body.position
    if position is None:
        position = next_position(db, Subject, user_id=user.id)
    subject = Subject(user_id=user.id, name=body.name, position=position)
    db.add(subject)
    _commit_unique(db, "You already have a subject with that name")
    return subject


@router.patch("/subjects/{subject_id}", response_model=SubjectSummary)
def update_subject(subject_id: uuid.UUID, body: SubjectUpdate, user: CurrentUser, db: DbSession):
    subject = get_owned_or_404(db, Subject, subject_id, user)
    for key, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(subject, key, value)
    _commit_unique(db, "You already have a subject with that name")
    return subject


@router.delete("/subjects/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subject(subject_id: uuid.UUID, user: CurrentUser, db: DbSession):
    db.delete(get_owned_or_404(db, Subject, subject_id, user))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Chapters ------------------------------------------------------------------------------


@router.post("/chapters", response_model=ChapterSummary, status_code=status.HTTP_201_CREATED)
def create_chapter(body: ChapterCreate, user: CurrentUser, db: DbSession):
    subject = get_owned_or_404(db, Subject, body.subject_id, user)
    position = body.position
    if position is None:
        position = next_position(db, Chapter, subject_id=subject.id)
    chapter = Chapter(user_id=user.id, subject_id=subject.id, name=body.name, position=position)
    db.add(chapter)
    db.commit()
    return chapter


@router.patch("/chapters/{chapter_id}", response_model=ChapterSummary)
def update_chapter(chapter_id: uuid.UUID, body: ChapterUpdate, user: CurrentUser, db: DbSession):
    chapter = get_owned_or_404(db, Chapter, chapter_id, user)
    for key, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(chapter, key, value)
    db.commit()
    return chapter


@router.delete("/chapters/{chapter_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chapter(chapter_id: uuid.UUID, user: CurrentUser, db: DbSession):
    db.delete(get_owned_or_404(db, Chapter, chapter_id, user))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Topics --------------------------------------------------------------------------------


@router.post("/topics", response_model=TopicOut, status_code=status.HTTP_201_CREATED)
def create_topic(body: TopicCreate, user: CurrentUser, db: DbSession, now: Now):
    chapter = get_owned_or_404(db, Chapter, body.chapter_id, user)
    position = body.position
    if position is None:
        position = next_position(db, Topic, chapter_id=chapter.id)
    data = body.model_dump(exclude={"chapter_id", "position", "self_rating"})
    topic = Topic(user_id=user.id, chapter_id=chapter.id, position=position, **data)
    db.add(topic)
    db.flush()
    if body.self_rating is not None:
        state = ensure_state(db, topic)
        state.self_rating = body.self_rating
        state.self_rated_at = now
        record_confidence(db, user.id, topic.id, ConfidenceKind.SELF_RATING, body.self_rating, now)
    db.commit()
    return topic_out(db, topic)


@router.get("/topics/{topic_id}", response_model=TopicOut)
def get_topic(topic_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return topic_out(db, get_owned_or_404(db, Topic, topic_id, user))


@router.patch("/topics/{topic_id}", response_model=TopicOut)
def update_topic(
    topic_id: uuid.UUID, body: TopicUpdate, user: CurrentUser, db: DbSession, now: Now
):
    topic = get_owned_or_404(db, Topic, topic_id, user)
    changes = body.model_dump(exclude_unset=True)
    if "self_rating" in changes:
        # Self-rating is stored separately from assessed mastery and never changes it.
        state = ensure_state(db, topic)
        state.self_rating = changes.pop("self_rating")
        state.self_rated_at = now if state.self_rating is not None else None
        if state.self_rating is not None:
            record_confidence(
                db, user.id, topic.id, ConfidenceKind.SELF_RATING, state.self_rating, now
            )
    if "weightage" in changes and changes["weightage"] != topic.weightage:
        topic.weightage_source = None  # the student set it, so it is no longer an estimate
    for key, value in changes.items():
        if value is None and key not in {"weightage", "description"}:
            continue  # only weightage (→ unknown) and description may be cleared
        setattr(topic, key, value)
    db.commit()
    return topic_out(db, topic)


@router.post("/topics/{topic_id}/confidence", response_model=TopicOut)
def post_confidence(
    topic_id: uuid.UUID, body: ConfidenceIn, user: CurrentUser, db: DbSession, now: Now
):
    """Record how confident the student feels about a topic (kept separate from mastery)."""
    topic = get_owned_or_404(db, Topic, topic_id, user)
    record_confidence(db, user.id, topic.id, body.kind, body.value, now)
    if body.kind == ConfidenceKind.SELF_RATING:
        state = ensure_state(db, topic)
        state.self_rating = body.value
        state.self_rated_at = now
    db.commit()
    return topic_out(db, topic)


@router.get("/topics/{topic_id}/mastery", response_model=MasteryDetailOut)
def get_mastery(topic_id: uuid.UUID, user: CurrentUser, db: DbSession, now: Now):
    """Assessed mastery with the evidence, calculation method, history and calibration."""
    return mastery_detail(db, get_owned_or_404(db, Topic, topic_id, user), now)


@router.put("/topics/{topic_id}/prerequisites", response_model=TopicOut)
def put_prerequisites(topic_id: uuid.UUID, body: PrerequisitesIn, user: CurrentUser, db: DbSession):
    topic = get_owned_or_404(db, Topic, topic_id, user)
    set_prerequisites(db, topic, body.prerequisite_ids)
    db.commit()
    return topic_out(db, topic)


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_topic(topic_id: uuid.UUID, user: CurrentUser, db: DbSession):
    db.delete(get_owned_or_404(db, Topic, topic_id, user))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
