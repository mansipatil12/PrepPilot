import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, DbSession, Now, Profile, Today, get_owned_or_404
from app.core.errors import AppError
from app.models import Assessment, Subject
from app.models.enums import AssessmentKind, AssessmentStatus
from app.schemas.assessment import (
    AnswerIn,
    AssessmentOut,
    AssessmentSummary,
    DiagnosticCreate,
    PlanUpdate,
    SubmitIn,
)
from app.services import assessment as svc
from app.services import planning as planning_svc

router = APIRouter(prefix="/assessments", tags=["assessments"])


@router.post("/diagnostic", response_model=AssessmentOut, status_code=status.HTTP_201_CREATED)
def start_diagnostic(body: DiagnosticCreate, user: CurrentUser, db: DbSession, response: Response):
    """Start a diagnostic for a subject, or resume the one already in progress."""
    subject = get_owned_or_404(db, Subject, body.subject_id, user)
    existing = svc.find_in_progress(db, user.id, subject.id)
    if existing is not None:
        response.status_code = status.HTTP_200_OK
        return svc.assessment_out(db, svc.load_assessment(db, existing.id, user.id), resumed=True)
    created, skipped = svc.create_diagnostic(
        db, user.id, subject, body.topic_ids, body.questions_per_topic
    )
    return svc.assessment_out(db, svc.load_assessment(db, created.id, user.id), skipped)


@router.get("", response_model=list[AssessmentSummary])
def list_assessments(user: CurrentUser, db: DbSession, limit: int = 20):
    rows = db.scalars(
        select(Assessment)
        .where(Assessment.user_id == user.id)
        .options(selectinload(Assessment.responses))
        .order_by(Assessment.started_at.desc())
        .limit(min(max(limit, 1), 100))
    ).all()
    return [svc.summary(a) for a in rows]


@router.get("/{assessment_id}", response_model=AssessmentOut)
def get_assessment(assessment_id: uuid.UUID, user: CurrentUser, db: DbSession):
    """Answer key and explanations are included only after submission."""
    return svc.assessment_out(db, svc.load_assessment(db, assessment_id, user.id))


@router.put("/{assessment_id}/answers", response_model=AssessmentSummary)
def save_answer(
    assessment_id: uuid.UUID, body: AnswerIn, user: CurrentUser, db: DbSession, now: Now
):
    """Save one answer so the assessment can be resumed later."""
    assessment = svc.load_assessment(db, assessment_id, user.id)
    svc.save_answer(db, assessment, body, now)
    return svc.summary(assessment)


@router.post("/{assessment_id}/submit", response_model=AssessmentOut)
def submit_assessment(
    assessment_id: uuid.UUID,
    body: SubmitIn,
    user: CurrentUser,
    db: DbSession,
    now: Now,
    profile: Profile,
    today: Today,
):
    """Grade the assessment, update mastery and the mistake notebook, and adapt the plan if
    the results meaningfully change what should be studied (from tomorrow onwards)."""
    assessment = svc.load_assessment(db, assessment_id, user.id)
    changes = svc.submit(db, assessment, body.answers, now, today)
    adapted = None
    if profile is not None:
        if assessment.kind == AssessmentKind.RECALL:
            adapted = planning_svc.on_revision_recorded(db, profile, today)
        else:
            adapted = planning_svc.on_assessment_submitted(db, profile, today, changes)
    db.commit()
    out = svc.assessment_out(db, svc.load_assessment(db, assessment_id, user.id))
    if adapted is not None:
        out.plan_update = PlanUpdate(
            version=adapted.version,
            replan_from=adapted.summary.get("replan_from"),
            changes=adapted.summary.get("changes"),
            change_details=adapted.summary.get("change_details", []),
        )
    return out


@router.delete("/{assessment_id}", status_code=status.HTTP_204_NO_CONTENT)
def discard_assessment(assessment_id: uuid.UUID, user: CurrentUser, db: DbSession):
    """Discard an in-progress assessment. Submitted assessments are kept as evidence."""
    assessment = get_owned_or_404(db, Assessment, assessment_id, user)
    if assessment.status != AssessmentStatus.IN_PROGRESS:
        raise AppError(409, "already_submitted", "Submitted assessments can't be deleted")
    db.delete(assessment)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
