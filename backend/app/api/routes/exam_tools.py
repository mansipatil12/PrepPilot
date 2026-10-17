"""Past papers, timed mock tests, weekly review and accountability sharing (SPEC §24, §26)."""

import uuid
from datetime import date, datetime

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import (
    CurrentUser,
    DbSession,
    Now,
    Profile,
    RequiredProfile,
    Today,
    get_owned_or_404,
)
from app.core.clock import local_today
from app.core.errors import AppError
from app.core.security import hash_session_token
from app.models import (
    AccountabilityShare,
    Assessment,
    AssessmentResponse,
    Question,
    StudentProfile,
    Subject,
    Topic,
)
from app.models.enums import AssessmentKind, AssessmentStatus, QuestionSource
from app.schemas.assessment import AssessmentOut, SubmitIn
from app.services import assessment as assessment_svc
from app.services import exam_tools as svc
from app.services import planning as planning_svc
from app.services import weekly as weekly_svc

router = APIRouter(tags=["exam practice"])


# --- Past papers ----------------------------------------------------------------------------


class PastPaperIn(BaseModel):
    topic_id: uuid.UUID
    stem: str = Field(min_length=1, max_length=5000)
    options: list[str] = Field(min_length=2, max_length=6)
    correct_index: int = Field(ge=0)
    explanation: str | None = Field(default=None, max_length=5000)
    difficulty: int = Field(default=2, ge=1, le=3)
    exam_year: int = Field(ge=1950, le=2100)
    source_name: str = Field(
        min_length=2, max_length=200, description="e.g. 'CBSE Class 11 Physics'"
    )
    paper_reference: str | None = Field(
        default=None, max_length=200, description="e.g. 'Q14, Set B'"
    )
    question_format: str | None = Field(default="mcq", max_length=40)


class PastPaperOut(BaseModel):
    id: uuid.UUID
    topic_id: uuid.UUID
    topic_name: str
    stem: str
    difficulty: int
    source: QuestionSource
    source_label: str
    exam_year: int | None
    source_name: str | None
    paper_reference: str | None
    question_format: str | None


class TopicFrequency(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    total: int
    by_year: dict[str, int]


class PastPaperStatsOut(BaseModel):
    topics: list[TopicFrequency]
    years: list[str]
    note: str


class PracticeIn(BaseModel):
    topic_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)
    count: int = Field(default=5, ge=1, le=30)


@router.post("/past-papers", response_model=PastPaperOut, status_code=status.HTTP_201_CREATED)
def add_past_paper(body: PastPaperIn, user: CurrentUser, db: DbSession):
    """Add a question from a past paper you have. It's labelled as entered by you — the app
    can't verify it — and keeps its year and source."""
    topic = get_owned_or_404(db, Topic, body.topic_id, user)
    try:
        q = svc.add_past_paper_question(db, topic, body)
    except ValueError as exc:
        raise AppError(422, "invalid_question", str(exc)) from None
    return next(p for p in svc.list_past_papers(db, user.id, topic.id, None) if p["id"] == q.id)


@router.get("/past-papers", response_model=list[PastPaperOut])
def list_past_papers(
    user: CurrentUser, db: DbSession, topic_id: uuid.UUID | None = None, year: int | None = None
):
    return svc.list_past_papers(db, user.id, topic_id, year)


@router.get("/past-papers/stats", response_model=PastPaperStatsOut)
def past_paper_stats(user: CurrentUser, db: DbSession):
    """How often each topic appears in your past-paper questions, by year."""
    return svc.past_paper_stats(db, user.id)


@router.post(
    "/past-papers/practice", response_model=AssessmentOut, status_code=status.HTTP_201_CREATED
)
def past_paper_practice(body: PracticeIn, user: CurrentUser, db: DbSession):
    """Topic-wise practice from past-paper questions only."""
    for tid in body.topic_ids:
        get_owned_or_404(db, Topic, tid, user)
    questions = db.scalars(
        select(Question)
        .where(Question.topic_id.in_(body.topic_ids), Question.source.in_(svc.PAST_PAPER_SOURCES))
        .order_by(Question.exam_year.desc(), Question.difficulty)
        .limit(body.count)
    ).all()
    if not questions:
        raise AppError(422, "no_questions", "No past-paper questions for these topics yet.")
    a = Assessment(
        user_id=user.id,
        kind=AssessmentKind.QUIZ,
        title="Past-paper practice",
        total_count=len(questions),
        responses=[
            AssessmentResponse(question_id=q.id, position=i) for i, q in enumerate(questions)
        ],
    )
    db.add(a)
    db.commit()
    return assessment_svc.assessment_out(db, assessment_svc.load_assessment(db, a.id, user.id))


# --- Mock tests -----------------------------------------------------------------------------


class MockIn(BaseModel):
    subject_id: uuid.UUID | None = None
    minutes: int = Field(default=30, ge=10, le=180)
    prefer_past_papers: bool = True


class MockOut(AssessmentOut):
    time_limit_seconds: int | None
    deadline_at: datetime | None
    seconds_left: int | None


class TimingItem(BaseModel):
    position: int
    topic_name: str
    seconds: int


class TopicLine(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    correct: int
    answered: int
    total: int
    accuracy: float | None
    seconds: int


class MockReportOut(BaseModel):
    assessment_id: uuid.UUID
    title: str
    score: float
    correct: int
    answered: int
    total: int
    time_limit_seconds: int | None
    time_used_seconds: int | None
    submitted_late: bool
    median_seconds_per_question: float | None
    per_topic: list[TopicLine]
    strengths: list[str]
    weak_topics: list[str]
    timing_issues: list[str]
    slow_questions: list[TimingItem]
    rushed_questions: list[TimingItem]
    error_categories: dict[str, int]
    follow_ups: list[str]
    sources: dict[str, int]
    note: str


def _mock_out(db, a: Assessment, user_id, now: datetime) -> MockOut:
    base = assessment_svc.assessment_out(db, assessment_svc.load_assessment(db, a.id, user_id))
    left = None
    if a.deadline_at and a.submitted_at is None:
        left = max(0, int((a.deadline_at - now).total_seconds()))
    return MockOut(
        **base.model_dump(),
        time_limit_seconds=a.time_limit_seconds,
        deadline_at=a.deadline_at,
        seconds_left=left,
    )


@router.post("/mock-tests", response_model=MockOut, status_code=status.HTTP_201_CREATED)
def create_mock(body: MockIn, user: CurrentUser, db: DbSession, now: Now):
    """Start a timed mock test. The clock starts now."""
    if body.subject_id:
        get_owned_or_404(db, Subject, body.subject_id, user)
    a = svc.create_mock(db, user.id, body.subject_id, body.minutes, body.prefer_past_papers, now)
    return _mock_out(db, a, user.id, now)


@router.get("/mock-tests", response_model=list[MockOut])
def list_mocks(user: CurrentUser, db: DbSession, now: Now):
    rows = db.scalars(
        select(Assessment)
        .where(Assessment.user_id == user.id, Assessment.kind == AssessmentKind.MOCK)
        .options(selectinload(Assessment.responses))
        .order_by(Assessment.started_at.desc())
        .limit(20)
    ).all()
    return [_mock_out(db, a, user.id, now) for a in rows]


@router.get("/mock-tests/{assessment_id}", response_model=MockOut)
def get_mock(assessment_id: uuid.UUID, user: CurrentUser, db: DbSession, now: Now):
    a = get_owned_or_404(db, Assessment, assessment_id, user)
    if a.kind != AssessmentKind.MOCK:
        raise AppError(404, "not_found", "Mock test not found")
    return _mock_out(db, a, user.id, now)


@router.post("/mock-tests/{assessment_id}/submit", response_model=MockReportOut)
def submit_mock(
    assessment_id: uuid.UUID,
    body: SubmitIn,
    user: CurrentUser,
    db: DbSession,
    now: Now,
    today: Today,
    profile: Profile,
):
    """Submit (or auto-submit at time-up). Answers saved after the deadline don't count."""
    a = assessment_svc.load_assessment(db, assessment_id, user.id)
    if a.kind != AssessmentKind.MOCK:
        raise AppError(404, "not_found", "Mock test not found")
    if a.status == AssessmentStatus.IN_PROGRESS:
        changes = assessment_svc.submit(db, a, body.answers, now, today)
        if profile is not None:
            planning_svc.on_assessment_submitted(db, profile, today, changes)
        db.commit()
    return svc.report(db, assessment_svc.load_assessment(db, assessment_id, user.id))


@router.get("/mock-tests/{assessment_id}/report", response_model=MockReportOut)
def mock_report(assessment_id: uuid.UUID, user: CurrentUser, db: DbSession):
    return svc.report(db, assessment_svc.load_assessment(db, assessment_id, user.id))


# --- Weekly review --------------------------------------------------------------------------


class GoalIn(BaseModel):
    target_minutes: int = Field(ge=0, le=10080)
    focus_topic_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)
    note: str | None = Field(default=None, max_length=1000)


class GoalOut(BaseModel):
    target_minutes: int
    focus_topic_ids: list[str]
    focus_topics: list[str]
    note: str | None
    progress: float | None


class WeeklyReviewOut(BaseModel):
    week_start: date
    week_end: date
    finished: bool
    frozen: bool
    planned_tasks: int
    completed_tasks: int
    skipped_or_missed: int
    planned_minutes: int
    completed_minutes: int
    completion_rate: float | None
    days_studied: int
    minutes_by_day: list[dict]
    missed: list[dict]
    improved: list[dict]
    declined: list[dict]
    still_weak: list[dict]
    assessments: list[dict]
    goal: GoalOut | None
    trend: list[dict]
    next_week: list[str]


@router.get("/weekly-review", response_model=WeeklyReviewOut)
def weekly_review(
    db: DbSession, profile: RequiredProfile, today: Today, week_start: date | None = None
):
    """What happened this week (or a past week), what improved, what's still weak and what to
    change next week. Finished weeks are frozen so history doesn't shift."""
    return weekly_svc.review(db, profile, week_start or today, today)


@router.put("/weekly-goals/{week_start}", response_model=WeeklyReviewOut)
def put_goal(
    week_start: date,
    body: GoalIn,
    user: CurrentUser,
    db: DbSession,
    profile: RequiredProfile,
    today: Today,
):
    weekly_svc.set_goal(
        db, user.id, week_start, body.target_minutes, body.focus_topic_ids, body.note
    )
    return weekly_svc.review(db, profile, week_start, today)


# --- Accountability sharing -----------------------------------------------------------------


class ShareIn(BaseModel):
    partner_label: str = Field(
        min_length=1, max_length=100, description="Who it's for, e.g. 'Riya'"
    )
    include_scores: bool = False


class ShareOut(BaseModel):
    id: uuid.UUID
    partner_label: str
    include_scores: bool
    created_at: datetime
    revoked_at: datetime | None
    last_viewed_at: datetime | None


class ShareCreatedOut(ShareOut):
    token: str = Field(description="Shown once. Build the link as /shared/<token>.")


class SharedViewOut(BaseModel):
    student: str
    week_start: date
    planned_minutes: int
    completed_minutes: int
    completion_rate: float | None
    days_studied: int
    goal_progress: float | None
    trend: list[dict]
    scores_shared: bool
    assessments: list[dict] | None
    note: str


@router.get("/sharing", response_model=list[ShareOut])
def list_shares(user: CurrentUser, db: DbSession):
    """Sharing is off unless you create a link. Nothing is ever public or ranked."""
    return db.scalars(
        select(AccountabilityShare)
        .where(AccountabilityShare.user_id == user.id)
        .order_by(AccountabilityShare.created_at.desc())
    ).all()


@router.post("/sharing", response_model=ShareCreatedOut, status_code=status.HTTP_201_CREATED)
def create_share(body: ShareIn, user: CurrentUser, db: DbSession, profile: RequiredProfile):
    share, token = weekly_svc.create_share(db, user.id, body.partner_label, body.include_scores)
    return ShareCreatedOut(
        **ShareOut.model_validate(share, from_attributes=True).model_dump(), token=token
    )


@router.delete("/sharing/{share_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_share(share_id: uuid.UUID, user: CurrentUser, db: DbSession, now: Now):
    share = get_owned_or_404(db, AccountabilityShare, share_id, user)
    share.revoked_at = share.revoked_at or now
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/shared/{token}", response_model=SharedViewOut)
def shared_view(token: str, db: DbSession, now: Now):
    """Public, read-only view for a study partner holding the link (no login)."""
    share_user = db.scalar(
        select(StudentProfile.timezone)
        .join(AccountabilityShare, AccountabilityShare.user_id == StudentProfile.user_id)
        .where(AccountabilityShare.token_hash == hash_session_token(token))
    )
    return weekly_svc.shared_view(db, token, local_today(now, share_user), now)
