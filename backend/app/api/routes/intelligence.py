"""Learning intelligence endpoints: spaced revision, readiness/risk, recovery, rescue sessions
and the prerequisite graph (SPEC §10, §17, §19, §22, §23)."""

import uuid
from datetime import date, datetime
from functools import cache
from typing import Literal

from fastapi import APIRouter, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, Now, RequiredProfile, Today, get_owned_or_404
from app.assessment.mastery import MIN_CONFIDENT_EVIDENCE, WEAK_BELOW, MasteryBand, band_for
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import RescueSession, Topic
from app.models.enums import RecoveryMode, RiskLevel
from app.schemas.assessment import AssessmentOut
from app.schemas.planning import PlanOut
from app.services import assessment as assessment_svc
from app.services import planning as planning_svc
from app.services import readiness as readiness_svc
from app.services import recovery as recovery_svc
from app.services import rescue as rescue_svc
from app.services import revision as revision_svc
from app.services.syllabus import SyllabusIndex

router = APIRouter(tags=["learning intelligence"])


# --- Spaced revision ------------------------------------------------------------------------


class RecallAttemptOut(BaseModel):
    attempted_at: datetime
    source: str
    score: float
    outcome: str
    due_after: date


class RevisionOut(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    due_date: date
    overdue_days: int
    is_due: bool
    interval_days: float
    ease: float
    successes: int
    failures: int
    last_result: str | None
    forgetting_risk: float | None
    attempts: list[RecallAttemptOut]


class SelfCheckIn(BaseModel):
    recalled: bool = Field(description="Could you recall the key ideas without notes?")


@router.get("/revision", response_model=list[RevisionOut])
def list_revision(user: CurrentUser, db: DbSession, today: Today):
    """Spaced-revision schedule: due dates, intervals and forgetting risk per topic."""
    return revision_svc.list_out(db, user.id, today)


@router.post(
    "/revision/{topic_id}/quiz", response_model=AssessmentOut, status_code=status.HTTP_201_CREATED
)
def start_recall_quiz(topic_id: uuid.UUID, user: CurrentUser, db: DbSession):
    """Start a short recall quiz. Submitting it (POST /assessments/{id}/submit) updates the
    revision schedule, mastery and mistake notebook, and re-plans from tomorrow."""
    topic = get_owned_or_404(db, Topic, topic_id, user)
    a = revision_svc.create_recall_quiz(db, topic)
    return assessment_svc.assessment_out(db, assessment_svc.load_assessment(db, a.id, user.id))


@router.post("/revision/{topic_id}/self-check", response_model=RevisionOut)
def self_check(
    topic_id: uuid.UUID,
    body: SelfCheckIn,
    user: CurrentUser,
    db: DbSession,
    profile: RequiredProfile,
    today: Today,
    now: Now,
):
    """Record a self-reported recall (for topics without questions). Moves the revision date
    but is never used as mastery evidence."""
    topic = get_owned_or_404(db, Topic, topic_id, user)
    revision_svc.record_attempt(db, topic, 1.0 if body.recalled else 0.0, "self_check", today, now)
    planning_svc.on_revision_recorded(db, profile, today)
    db.commit()
    return next(r for r in revision_svc.list_out(db, user.id, today) if r["topic_id"] == topic_id)


# --- Readiness and risk ---------------------------------------------------------------------


class Signal(BaseModel):
    key: str
    severity: Literal["medium", "high"]
    message: str
    subject_id: str | None = None


class ReadinessPoint(BaseModel):
    day: date
    readiness: float
    coverage: float


class SubjectReadinessOut(BaseModel):
    subject_id: uuid.UUID
    subject_name: str
    exam_date: date | None
    days_to_exam: int | None
    coverage: float = Field(description="Share of the syllabus (by weight) with learning done.")
    mastery: float | None = Field(description="Average assessed mastery of assessed topics.")
    readiness: float = Field(
        description="Demonstrated share of the syllabus. Not a probability of passing."
    )
    assessed_share: float
    provisional: bool
    evidence: list[str]
    limitations: list[str]
    trend: list[ReadinessPoint]


class RiskOut(BaseModel):
    level: RiskLevel
    signals: list[Signal]
    recovery_recommended: bool


class ReadinessOverviewOut(BaseModel):
    subjects: list[SubjectReadinessOut]
    risk: RiskOut
    note: str


@router.get("/readiness", response_model=ReadinessOverviewOut)
def get_readiness(db: DbSession, profile: RequiredProfile, today: Today):
    return readiness_svc.overview(db, profile, today)


# --- Recovery -------------------------------------------------------------------------------


class SubjectImpact(BaseModel):
    subject_id: str
    subject_name: str
    minutes_before: int
    minutes_after: int
    topics_fully_covered: int
    topics_open: int


class DeferredTopic(BaseModel):
    id: str
    name: str
    minutes: int
    subject_name: str
    exam_date: str


class RecoveryPreview(BaseModel):
    description: str
    feasible: bool
    replan_from: str
    required_minutes: int
    capacity_minutes: int
    subjects: list[SubjectImpact]
    deferred: list[DeferredTopic]
    trade_offs: list[str]
    warnings: list[str]
    task_count: int


class RecoveryDecisionOut(BaseModel):
    id: uuid.UUID
    kind: str
    mode: RecoveryMode
    status: str
    created_at: datetime
    signals: list[Signal]
    preview: RecoveryPreview


class ModeOut(BaseModel):
    mode: RecoveryMode
    description: str


class RecoveryStatusOut(BaseModel):
    recommended: bool
    level: RiskLevel
    signals: list[Signal]
    thresholds: dict[str, float]
    modes: list[ModeOut]
    pending: list[RecoveryDecisionOut]


class RecoveryIn(BaseModel):
    mode: RecoveryMode = RecoveryMode.BALANCED


@router.get("/study-plans/recovery", response_model=RecoveryStatusOut)
def recovery_status(db: DbSession, profile: RequiredProfile, today: Today):
    """Whether recovery mode is recommended (and why), plus any pending proposal."""
    return recovery_svc.status(db, profile, today)


@router.post(
    "/study-plans/recovery",
    response_model=RecoveryDecisionOut,
    status_code=status.HTTP_201_CREATED,
)
def propose_recovery(body: RecoveryIn, db: DbSession, profile: RequiredProfile, today: Today):
    """Preview a recovery plan. Nothing changes until the student accepts it."""
    if planning_svc.current_version(db, profile.user_id) is None:
        raise AppError(409, "no_plan", "Generate a study plan first")
    d = recovery_svc.propose(db, profile, today, body.mode)
    db.commit()
    return recovery_svc.decision_out(d)


@router.post("/study-plans/recovery/{decision_id}/accept", response_model=PlanOut)
def accept_recovery(
    decision_id: uuid.UUID, db: DbSession, profile: RequiredProfile, today: Today, now: Now
):
    version = recovery_svc.accept(db, profile, decision_id, today, now)
    return planning_svc.plan_out(db, profile, version)


@router.post("/study-plans/recovery/{decision_id}/reject", status_code=status.HTTP_204_NO_CONTENT)
def reject_recovery(decision_id: uuid.UUID, user: CurrentUser, db: DbSession, now: Now):
    recovery_svc.reject(db, user.id, decision_id, now)


class SyncOut(BaseModel):
    adapted: PlanOut | None = None
    missed_minutes: int = 0
    backlog: RecoveryDecisionOut | None = Field(
        default=None,
        description="Set when too much work was missed to re-plan automatically: review it.",
    )


@router.post("/study-plans/sync", response_model=SyncOut)
def sync(db: DbSession, profile: RequiredProfile, today: Today):
    """Mark overdue tasks as missed. Small backlogs are re-planned automatically; larger ones
    produce a backlog-recovery proposal to review. Call when the app opens."""
    result = planning_svc.sync(db, profile, today, get_settings().backlog_auto_replan_max_minutes)
    out = SyncOut(missed_minutes=result.missed_minutes)
    if result.adapted is not None:
        out.adapted = planning_svc.plan_out(db, profile, result.adapted)
    if result.needs_review:
        signals = [
            {
                "key": "backlog",
                "severity": "medium",
                "message": f"About {result.missed_minutes} minutes of planned work were missed.",
            }
        ]
        d = recovery_svc.propose(
            db, profile, today, RecoveryMode.BALANCED, kind="backlog", signals=signals
        )
        db.commit()
        out.backlog = RecoveryDecisionOut(**recovery_svc.decision_out(d))
    return out


# --- Rescue sessions ------------------------------------------------------------------------


class RescueIn(BaseModel):
    minutes: int = Field(default=15, ge=5, le=60)


class RescueItem(BaseModel):
    kind: Literal["recall", "mistake", "questions"]
    title: str
    minutes: int
    instructions: str
    topic_id: str | None = None
    mistake_id: str | None = None
    assessment_id: str | None = None


class RescueOut(BaseModel):
    id: uuid.UUID
    minutes: int
    planned_minutes: int
    items: list[RescueItem]
    assessment_id: uuid.UUID | None
    created_at: datetime
    completed_at: datetime | None
    outcome: dict


class RescueCompleteIn(BaseModel):
    helpful: bool | None = None
    items_done: list[int] = Field(default_factory=list, max_length=10)


@router.post("/rescue-sessions", response_model=RescueOut, status_code=status.HTTP_201_CREATED)
def create_rescue(body: RescueIn, db: DbSession, profile: RequiredProfile, today: Today):
    """A short, bounded session (e.g. 15 or 30 minutes) built from your current priorities."""
    return rescue_svc.session_out(rescue_svc.create(db, profile, body.minutes, today))


@router.get("/rescue-sessions", response_model=list[RescueOut])
def list_rescue(user: CurrentUser, db: DbSession):
    rows = db.scalars(
        select(RescueSession)
        .where(RescueSession.user_id == user.id)
        .order_by(RescueSession.created_at.desc())
        .limit(20)
    ).all()
    return [rescue_svc.session_out(s) for s in rows]


@router.post("/rescue-sessions/{session_id}/complete", response_model=RescueOut)
def complete_rescue(
    session_id: uuid.UUID, body: RescueCompleteIn, user: CurrentUser, db: DbSession, now: Now
):
    session = get_owned_or_404(db, RescueSession, session_id, user)
    return rescue_svc.session_out(
        rescue_svc.complete(db, session, now, body.helpful, body.items_done)
    )


# --- Prerequisite graph ---------------------------------------------------------------------


class GraphNode(BaseModel):
    id: uuid.UUID
    name: str
    subject_id: uuid.UUID
    subject_name: str
    chapter_name: str
    status: str
    mastery: float | None
    mastery_band: MasteryBand
    depth: int = Field(description="Longest chain of prerequisites leading to this topic.")


class GraphEdge(BaseModel):
    prerequisite_id: uuid.UUID
    topic_id: uuid.UUID
    weak: bool = Field(
        description="The prerequisite is assessed as weak and the topic isn't strong."
    )


class GraphRecommendation(BaseModel):
    topic_id: uuid.UUID
    prerequisite_id: uuid.UUID
    message: str


class GraphOut(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    recommendations: list[GraphRecommendation]


@router.get("/syllabus/graph", response_model=GraphOut)
def syllabus_graph(user: CurrentUser, db: DbSession):
    """How topics depend on each other, with weak foundations highlighted (SPEC §19)."""
    index = SyllabusIndex(db, user.id)
    chapters = {c.id: c for c in index.chapters}
    names = {t.id: t.name for t in index.topics}

    @cache
    def depth(tid: uuid.UUID) -> int:
        parents = index.prereqs.get(tid, [])
        return 1 + max((depth(p) for p in parents if p in names), default=-1)

    def mastery(tid):
        st = index.states.get(tid)
        return (st.mastery, st.evidence_count) if st else (None, 0)

    nodes, edges, recs = [], [], []
    for t in index.topics:
        m, _ = mastery(t.id)
        sid = chapters[t.chapter_id].subject_id
        nodes.append(
            GraphNode(
                id=t.id,
                name=t.name,
                subject_id=sid,
                subject_name=index.subject_names[sid],
                chapter_name=chapters[t.chapter_id].name,
                status=t.status.value,
                mastery=m,
                mastery_band=band_for(m),
                depth=depth(t.id),
            )
        )
        for p in index.prereqs.get(t.id, []):
            pm, pe = mastery(p)
            weak = (
                pm is not None and pm < WEAK_BELOW and pe >= 3 and band_for(m) != MasteryBand.STRONG
            )
            edges.append(GraphEdge(prerequisite_id=p, topic_id=t.id, weak=weak))
            if weak:
                note = "" if pe >= MIN_CONFIDENT_EVIDENCE else " (based on few answers)"
                recs.append(
                    GraphRecommendation(
                        topic_id=t.id,
                        prerequisite_id=p,
                        message=f"{t.name} builds on {names[p]}, which is still weak "
                        f"({pm:.0%}{note}). A short revision of {names[p]} is scheduled first; "
                        f"you can keep making progress on {t.name} alongside it.",
                    )
                )
    return GraphOut(nodes=nodes, edges=edges, recommendations=recs)
