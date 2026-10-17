"""Learning resources (YouTube), video learning sessions and uploaded study materials
(SPEC §7, §8, §25)."""

import uuid
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import (
    CurrentUser,
    DbSession,
    Now,
    Profile,
    Today,
    get_owned_or_404,
)
from app.core.errors import AppError
from app.models import (
    GeneratedContent,
    LearningSession,
    StudyMaterial,
    Topic,
    TopicResource,
)
from app.providers.base import Provenance
from app.providers.registry import Providers, get_providers
from app.providers.video_search import VideoCandidate
from app.schemas.assessment import AnswerIn, AssessmentOut, PlanUpdate
from app.services import assessment as assessment_svc
from app.services import materials as materials_svc
from app.services import planning as planning_svc
from app.services import resources as resources_svc
from app.services import sessions as sessions_svc

router = APIRouter(tags=["learning resources"])
ProvidersDep = Annotated[Providers, Depends(get_providers)]


# --- Resources ------------------------------------------------------------------------------


class CandidateOut(VideoCandidate):
    score: float
    reasons: list[str]


class SearchOut(BaseModel):
    provider: str
    is_mock: bool
    cached: bool
    error: str | None
    notice: str
    candidates: list[CandidateOut]
    learning_sequence: list[str]


class ResourceOut(BaseModel):
    id: uuid.UUID
    link_id: uuid.UUID | None
    provider: str
    video_id: str
    url: str
    embed_url: str
    title: str
    channel: str | None
    duration_seconds: int | None
    published_at: datetime | None
    language: str | None
    rank_score: float | None
    rank_reasons: list[str]


class SelectIn(BaseModel):
    candidate: VideoCandidate
    score: float | None = None
    reasons: list[str] = Field(default_factory=list, max_length=10)


@router.get("/resources/search", response_model=SearchOut)
def search_resources(
    topic_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    profile: Profile,
    providers: ProvidersDep,
    now: Now,
):
    """Find and rank videos for a topic. Results are cached to respect API quotas."""
    topic = get_owned_or_404(db, Topic, topic_id, user)
    return resources_svc.search(db, providers, profile, topic, now)


@router.get("/topics/{topic_id}/resources", response_model=list[ResourceOut])
def list_topic_resources(topic_id: uuid.UUID, user: CurrentUser, db: DbSession):
    get_owned_or_404(db, Topic, topic_id, user)
    return resources_svc.topic_resources(db, topic_id)


@router.post(
    "/topics/{topic_id}/resources", response_model=ResourceOut, status_code=status.HTTP_201_CREATED
)
def select_resource(topic_id: uuid.UUID, body: SelectIn, user: CurrentUser, db: DbSession):
    """Attach a search result to a topic (stores the URL and metadata, never the video)."""
    topic = get_owned_or_404(db, Topic, topic_id, user)
    if body.candidate.provenance != Provenance.EXTERNAL:
        raise AppError(422, "not_a_real_video", "Placeholder results can't be saved")
    link = resources_svc.select_resource(db, topic, body.candidate, body.score, body.reasons)
    return next(r for r in resources_svc.topic_resources(db, topic_id) if r["link_id"] == link.id)


@router.delete("/topics/{topic_id}/resources/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_resource(topic_id: uuid.UUID, link_id: uuid.UUID, user: CurrentUser, db: DbSession):
    get_owned_or_404(db, Topic, topic_id, user)
    link = get_owned_or_404(db, TopicResource, link_id, user)
    db.delete(link)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Learning sessions ----------------------------------------------------------------------


class SessionCreate(BaseModel):
    topic_id: uuid.UUID
    resource_id: uuid.UUID | None = None


class StageOut(BaseModel):
    stage: str
    label: str
    kind: str
    at_seconds: int | None
    questions: int
    assessment_id: str | None
    submitted: bool
    score: float | None


class StepOut(BaseModel):
    step: str
    done: bool


class LearningSessionOut(BaseModel):
    id: uuid.UUID
    topic_id: uuid.UUID
    topic_name: str
    topic_description: str | None
    resource: ResourceOut | None
    stages: list[StageOut]
    steps: list[StepOut]
    started_at: datetime
    video_completed_at: datetime | None
    screen_free_completed_at: datetime | None
    completed_at: datetime | None
    notes: str | None
    note: str


class StageSubmitIn(BaseModel):
    stage: str
    answers: list[AnswerIn] = Field(default_factory=list, max_length=20)


class NotesIn(BaseModel):
    notes: str = Field(max_length=5000)


def _session(db, user, session_id) -> LearningSession:
    return get_owned_or_404(db, LearningSession, session_id, user)


@router.post(
    "/learning-sessions", response_model=LearningSessionOut, status_code=status.HTTP_201_CREATED
)
def create_session(body: SessionCreate, user: CurrentUser, db: DbSession):
    topic = get_owned_or_404(db, Topic, body.topic_id, user)
    return sessions_svc.session_out(db, sessions_svc.create(db, topic, body.resource_id))


@router.get("/learning-sessions/{session_id}", response_model=LearningSessionOut)
def get_session(session_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return sessions_svc.session_out(db, _session(db, user, session_id))


@router.post("/learning-sessions/{session_id}/stages/{stage}/quiz", response_model=AssessmentOut)
def start_stage_quiz(
    session_id: uuid.UUID,
    stage: str,
    user: CurrentUser,
    db: DbSession,
    profile: Profile,
    providers: ProvidersDep,
):
    """Get (or create) the quiz for a checkpoint, the end of the video, or the follow-up."""
    session = _session(db, user, session_id)
    a = sessions_svc.start_quiz(db, providers, profile, session, stage)
    return assessment_svc.assessment_out(db, assessment_svc.load_assessment(db, a.id, user.id))


@router.post("/learning-sessions/{session_id}/submit-quiz", response_model=AssessmentOut)
def submit_stage_quiz(
    session_id: uuid.UUID,
    body: StageSubmitIn,
    user: CurrentUser,
    db: DbSession,
    profile: Profile,
    now: Now,
    today: Today,
):
    """Submit a stage quiz: scores it, updates mastery and mistakes, and adapts the plan."""
    session = _session(db, user, session_id)
    stage = next((s for s in session.stages if s["stage"] == body.stage), None)
    if stage is None or not stage["assessment_id"]:
        raise AppError(409, "quiz_not_started", "Start this stage's quiz first")
    assessment = assessment_svc.load_assessment(db, uuid.UUID(stage["assessment_id"]), user.id)
    changes = assessment_svc.submit(db, assessment, body.answers, now, today)
    adapted = planning_svc.on_assessment_submitted(db, profile, today, changes) if profile else None
    db.flush()
    sessions_svc.record_submission(db, session, body.stage, now)
    db.commit()
    out = assessment_svc.assessment_out(
        db, assessment_svc.load_assessment(db, assessment.id, user.id)
    )
    if adapted is not None:
        out.plan_update = PlanUpdate(
            version=adapted.version,
            replan_from=adapted.summary.get("replan_from"),
            changes=adapted.summary.get("changes"),
            change_details=adapted.summary.get("change_details", []),
        )
    return out


@router.post("/learning-sessions/{session_id}/video-complete", response_model=LearningSessionOut)
def video_complete(session_id: uuid.UUID, user: CurrentUser, db: DbSession, now: Now):
    """Self-reported; it doesn't change mastery."""
    session = _session(db, user, session_id)
    session.video_completed_at = session.video_completed_at or now
    db.commit()
    return sessions_svc.session_out(db, session)


@router.post(
    "/learning-sessions/{session_id}/screen-free-complete", response_model=LearningSessionOut
)
def screen_free_complete(session_id: uuid.UUID, user: CurrentUser, db: DbSession, now: Now):
    session = _session(db, user, session_id)
    session.screen_free_completed_at = session.screen_free_completed_at or now
    db.commit()
    return sessions_svc.session_out(db, session)


@router.put("/learning-sessions/{session_id}/notes", response_model=LearningSessionOut)
def save_notes(session_id: uuid.UUID, body: NotesIn, user: CurrentUser, db: DbSession):
    session = _session(db, user, session_id)
    session.notes = body.notes or None
    db.commit()
    return sessions_svc.session_out(db, session)


# --- Study materials ------------------------------------------------------------------------


class GeneratedOut(BaseModel):
    id: uuid.UUID
    provenance: str = Field(description='"generated" (AI) or "extractive" (rule-based, no AI)')
    provider: str
    model: str | None
    content: dict
    limitations: list[str]
    questions_saved: int
    created_at: datetime


class MaterialOut(BaseModel):
    id: uuid.UUID
    topic_id: uuid.UUID | None
    filename: str
    content_type: str
    size_bytes: int
    extraction_status: str
    extraction_error: str | None
    extracted_chars: int
    page_count: int
    created_at: datetime
    generated: list[GeneratedOut]


class GenerateIn(BaseModel):
    question_count: int = Field(default=5, ge=0, le=15)


def _generated(db, material_id) -> list[GeneratedContent]:
    return db.scalars(
        select(GeneratedContent)
        .where(GeneratedContent.material_id == material_id)
        .order_by(GeneratedContent.created_at.desc())
    ).all()


@router.post("/materials", response_model=MaterialOut, status_code=status.HTTP_201_CREATED)
async def upload_material(
    user: CurrentUser,
    db: DbSession,
    file: Annotated[UploadFile, File()],
    topic_id: Annotated[uuid.UUID | None, Form()] = None,
):
    """Upload a PDF, .txt or .md file. The original is always kept, even if text can't be read."""
    topic = get_owned_or_404(db, Topic, topic_id, user) if topic_id else None
    data = await file.read()
    # Text extraction (and OCR of scanned pages) is blocking work, so keep it off the event loop.
    material = await run_in_threadpool(
        materials_svc.upload, db, user.id, file.filename or "upload", data, topic
    )
    return materials_svc.material_out(material)


@router.get("/materials", response_model=list[MaterialOut])
def list_materials(user: CurrentUser, db: DbSession):
    rows = db.scalars(
        select(StudyMaterial)
        .where(StudyMaterial.user_id == user.id)
        .order_by(StudyMaterial.created_at.desc())
    ).all()
    return [materials_svc.material_out(m, _generated(db, m.id)) for m in rows]


@router.get("/materials/{material_id}", response_model=MaterialOut)
def get_material(material_id: uuid.UUID, user: CurrentUser, db: DbSession):
    m = get_owned_or_404(db, StudyMaterial, material_id, user)
    return materials_svc.material_out(m, _generated(db, m.id))


@router.get("/materials/{material_id}/file")
def download_material(material_id: uuid.UUID, user: CurrentUser, db: DbSession):
    m = get_owned_or_404(db, StudyMaterial, material_id, user)
    return FileResponse(m.storage_path, media_type=m.content_type, filename=m.filename)


@router.post(
    "/materials/{material_id}/generate",
    response_model=GeneratedOut,
    status_code=status.HTTP_201_CREATED,
)
def generate_from_material(
    material_id: uuid.UUID,
    body: GenerateIn,
    user: CurrentUser,
    db: DbSession,
    profile: Profile,
    providers: ProvidersDep,
):
    """Make revision notes, flashcards, key terms, formulas, recall prompts (and, with AI and a
    linked topic, practice questions). Always labelled AI-generated or rule-based."""
    m = get_owned_or_404(db, StudyMaterial, material_id, user)
    g = materials_svc.generate(
        db, providers.llm, m, profile.academic_level if profile else None, body.question_count
    )
    return materials_svc.material_out(m, [g])["generated"][0]


@router.delete("/materials/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_material(material_id: uuid.UUID, user: CurrentUser, db: DbSession):
    m = get_owned_or_404(db, StudyMaterial, material_id, user)
    Path(m.storage_path).unlink(missing_ok=True)
    db.delete(m)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
