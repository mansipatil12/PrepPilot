import uuid
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, DbSession, Profile, Today
from app.assessment.mastery import MasteryBand, band_for
from app.models import Assessment, StudyTask
from app.models.enums import AssessmentStatus, TopicStatus
from app.planning.priority import explain, score_topics
from app.schemas.assessment import AssessmentSummary
from app.schemas.planning import TaskOut
from app.services import assessment as assessment_svc
from app.services import planning as planning_svc
from app.services.syllabus import SyllabusIndex

router = APIRouter(tags=["dashboard"])


class ExamCountdown(BaseModel):
    id: uuid.UUID
    subject_id: uuid.UUID
    subject_name: str
    name: str
    exam_date: date
    days_left: int


class SubjectProgress(BaseModel):
    id: uuid.UUID
    name: str
    topics_total: int
    topics_completed: int
    topics_assessed: int
    average_mastery: float | None
    next_exam_date: date | None


class AttentionTopic(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    subject_name: str
    mastery: float | None
    mastery_band: MasteryBand
    priority_score: float
    reason: str


class PlanStatus(BaseModel):
    has_plan: bool
    version: int | None = None
    feasible: bool | None = None
    message: str | None = None


class SetupStatus(BaseModel):
    profile: bool
    onboarding_completed: bool
    subjects: bool
    exams: bool
    diagnostic: bool
    plan: bool


class DashboardOut(BaseModel):
    today: date
    setup: SetupStatus
    exams: list[ExamCountdown]
    today_tasks: list[TaskOut]
    subjects: list[SubjectProgress]
    attention: list[AttentionTopic]
    recent_assessments: list[AssessmentSummary]
    plan: PlanStatus


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(user: CurrentUser, db: DbSession, profile: Profile, today: Today) -> DashboardOut:
    index = SyllabusIndex(db, user.id)
    names = index.subject_names

    exams = [
        ExamCountdown(
            id=e.id,
            subject_id=e.subject_id,
            subject_name=names.get(e.subject_id, ""),
            name=e.name,
            exam_date=e.exam_date,
            days_left=(e.exam_date - today).days,
        )
        for e in index.exams
        if e.exam_date >= today
    ]

    subjects = []
    for s in index.subjects:
        topics = [t for t in index.topics if index.chapter_subject[t.chapter_id] == s.id]
        masteries = [
            st.mastery
            for t in topics
            if (st := index.states.get(t.id)) is not None and st.mastery is not None
        ]
        exam = index.next_exam(s.id, today)
        subjects.append(
            SubjectProgress(
                id=s.id,
                name=s.name,
                topics_total=len(topics),
                topics_completed=sum(t.status == TopicStatus.COMPLETED for t in topics),
                topics_assessed=len(masteries),
                average_mastery=round(sum(masteries) / len(masteries), 4) if masteries else None,
                next_exam_date=exam.exam_date if exam else None,
            )
        )

    recent = db.scalars(
        select(Assessment)
        .where(Assessment.user_id == user.id, Assessment.status == AssessmentStatus.SUBMITTED)
        .options(selectinload(Assessment.responses))
        .order_by(Assessment.submitted_at.desc())
        .limit(5)
    ).all()

    attention: list[AttentionTopic] = []
    today_tasks: list[TaskOut] = []
    plan_status = PlanStatus(has_plan=False)
    if profile is not None:
        inp = planning_svc.build_plan_input(db, profile, today)
        open_topics = [t for t in inp.topics if t.status != TopicStatus.COMPLETED.value]
        priorities = score_topics(open_topics, inp.exams, today)
        flagged = [
            t
            for t in open_topics
            if band_for(t.mastery) in (MasteryBand.WEAK, MasteryBand.NOT_ASSESSED)
        ]
        flagged.sort(key=lambda t: -priorities[t.id].score)
        for t in flagged[:5]:
            exam_date = inp.exams.get(t.subject_id)
            attention.append(
                AttentionTopic(
                    topic_id=uuid.UUID(t.id),
                    topic_name=t.name,
                    subject_name=t.subject_name,
                    mastery=t.mastery,
                    mastery_band=band_for(t.mastery),
                    priority_score=priorities[t.id].score,
                    reason=explain(t, priorities[t.id], exam_date),
                )
            )

        version = planning_svc.current_version(db, user.id)
        if version is not None:
            plan_status = PlanStatus(
                has_plan=True,
                version=version.version,
                feasible=version.summary.get("feasible"),
                message=version.summary.get("message"),
            )
            tasks = db.scalars(
                select(StudyTask)
                .where(StudyTask.plan_version_id == version.id, StudyTask.scheduled_date == today)
                .order_by(StudyTask.sequence)
            ).all()
            today_tasks = [planning_svc.task_out(t, names) for t in tasks]

    return DashboardOut(
        today=today,
        setup=SetupStatus(
            profile=profile is not None,
            onboarding_completed=bool(profile and profile.onboarding_completed_at),
            subjects=bool(index.subjects),
            exams=bool(exams),
            diagnostic=bool(recent),
            plan=plan_status.has_plan,
        ),
        exams=exams,
        today_tasks=today_tasks,
        subjects=subjects,
        attention=attention,
        recent_assessments=[assessment_svc.summary(a) for a in recent],
        plan=plan_status,
    )
