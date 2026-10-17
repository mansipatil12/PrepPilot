"""Create (or reset) a demo student with a realistic two weeks of history.

Usage (from backend/):  uv run python -m scripts.seed_demo
Log in as demo@example.com / demo-password-1

What it creates: profile and availability, the sample syllabus, exam dates 2–4 weeks out, two
diagnostics with mixed results (so mastery, calibration and the mistake notebook have data),
a generated plan with some completed and skipped tasks, a recall quiz, a past-paper question,
a mock test and a weekly goal. Everything goes through the same services the API uses.
Running it again deletes and recreates only the demo user.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select

from app.core.clock import local_today
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    Assessment,
    Exam,
    StudentProfile,
    StudyActivityEvent,
    StudyTask,
    Subject,
    Topic,
    User,
)
from app.models.enums import ActivityEventType, ConfidenceKind, TaskStatus
from app.providers.questions import SeededQuestionProvider
from app.schemas.assessment import AnswerIn
from app.services import assessment as assessment_svc
from app.services import exam_tools, planning, revision, syllabus, weekly
from app.services.mastery import record_confidence

EMAIL = "demo@example.com"
PASSWORD = "demo-password-1"


def _answer(db, assessment, correct_topics: set, now) -> None:
    """Answer every question: correctly for topics in `correct_topics`, wrongly otherwise."""
    answers = []
    for r in assessment.responses:
        right = next(o.id for o in r.question.options if o.is_correct)
        wrong = next(o.id for o in r.question.options if not o.is_correct)
        answers.append(
            AnswerIn(
                question_id=r.question_id,
                option_id=right if r.question.topic_id in correct_topics else wrong,
                confidence=3 if r.question.topic_id in correct_topics else 2,
                time_spent_seconds=60,
            )
        )
    assessment_svc.submit(db, assessment, answers, now, now.date())
    db.commit()


def main() -> None:
    now = datetime.now(UTC)
    with SessionLocal() as db:
        db.execute(delete(User).where(User.email == EMAIL))
        db.commit()

        user = User(email=EMAIL, password_hash=hash_password(PASSWORD), display_name="Demo Student")
        db.add(user)
        db.flush()
        profile = StudentProfile(
            user_id=user.id,
            academic_level="Class 11",
            board="CBSE",
            exam_type="Half-yearly exams",
            timezone="Asia/Kolkata",
            weekday_minutes=120,
            weekend_minutes=180,
            onboarding_completed_at=now - timedelta(days=14),
        )
        db.add(profile)
        db.commit()
        today = local_today(now, profile.timezone)

        syllabus.import_sample_syllabus(db, user.id, SeededQuestionProvider())
        subjects = {
            s.name: s for s in db.scalars(select(Subject).where(Subject.user_id == user.id))
        }
        for offset, name in ((16, "Physics"), (21, "Maths"), (27, "Chemistry")):
            db.add(
                Exam(
                    user_id=user.id,
                    subject_id=subjects[name].id,
                    name=f"{name} half-yearly",
                    exam_date=today + timedelta(days=offset),
                )
            )
        db.commit()

        topics = {t.seed_key: t for t in db.scalars(select(Topic).where(Topic.user_id == user.id))}
        # Self-ratings: confident about kinematics (but it'll turn out shaky), unsure about AP.
        for key, rating in (
            ("physics.kinematics.equations-of-motion", 5),
            ("physics.units.si-units", 4),
            ("maths.sequences.ap", 2),
        ):
            st = syllabus.ensure_state(db, topics[key])
            st.self_rating = rating
            record_confidence(db, user.id, topics[key].id, ConfidenceKind.SELF_RATING, rating, now)
        db.commit()

        # Diagnostics two weeks ago: Physics mixed, Maths mostly strong.
        earlier = now - timedelta(days=13)
        strong_physics = {
            topics[k].id for k in ("physics.units.si-units", "physics.kinematics.motion-graphs")
        }
        for name, correct in (
            ("Physics", strong_physics),
            (
                "Maths",
                {
                    topics[k].id
                    for k in ("maths.quadratics.roots", "maths.sequences.ap", "maths.sequences.gp")
                },
            ),
        ):
            a, _ = assessment_svc.create_diagnostic(db, user.id, subjects[name], None, 3)
            _answer(db, assessment_svc.load_assessment(db, a.id, user.id), correct, earlier)

        # Plan from a week ago, with a few days of history.
        planning.create_version(db, profile, today - timedelta(days=6), trigger="manual")
        db.commit()
        version = planning.current_version(db, user.id)
        past = db.scalars(
            select(StudyTask)
            .where(StudyTask.plan_version_id == version.id, StudyTask.scheduled_date < today)
            .order_by(StudyTask.scheduled_date, StudyTask.sequence)
        ).all()
        # Complete most past tasks and skip every fifth. Skips are recorded directly (no
        # re-plan per skip); the final generate below re-plans once from today.
        for i, task in enumerate(past):
            if i % 5 == 4:
                task.status = TaskStatus.SKIPPED
                db.add(
                    StudyActivityEvent(
                        user_id=user.id,
                        event_type=ActivityEventType.TASK_SKIPPED,
                        task_id=task.id,
                        topic_id=task.topic_id,
                        note="Busy with school work",
                        payload={
                            "scheduled_date": task.scheduled_date.isoformat(),
                            "activity_type": task.activity_type.value,
                            "planned_minutes": task.duration_minutes,
                        },
                    )
                )
                db.commit()
            else:
                done_at = datetime.combine(task.scheduled_date, datetime.min.time(), UTC)
                planning.complete_task(
                    db, task, done_at, task.duration_minutes, task.scheduled_date
                )

        # A recall quiz on a revision topic, and a past-paper question.
        for key in ("physics.units.si-units",):
            revision.ensure_schedule(db, topics[key], today - timedelta(days=4))
            quiz = revision.create_recall_quiz(db, topics[key])
            _answer(
                db,
                assessment_svc.load_assessment(db, quiz.id, user.id),
                {topics[key].id},
                now - timedelta(days=2),
            )

        class PastPaper:  # minimal stand-in for the API payload
            stem = "A body starts from rest with acceleration 3 m/s². Distance covered in 4 s?"
            options = ["24 m", "12 m", "48 m", "6 m"]
            correct_index = 0
            explanation = "s = ½at² = ½ × 3 × 16 = 24 m."
            difficulty = 2
            exam_year = 2024
            source_name = "Demo school half-yearly paper (example)"
            paper_reference = "Q7"
            question_format = "mcq"

        exam_tools.add_past_paper_question(
            db, topics["physics.kinematics.equations-of-motion"], PastPaper
        )

        # A finished mock test yesterday.
        mock = exam_tools.create_mock(
            db, user.id, subjects["Physics"].id, 20, True, now - timedelta(days=1)
        )
        _answer(
            db,
            assessment_svc.load_assessment(db, mock.id, user.id),
            strong_physics,
            now - timedelta(days=1, minutes=-15),
        )

        weekly.set_goal(
            db,
            user.id,
            weekly.week_start(today),
            600,
            [topics["physics.laws.friction"].id],
            "Get friction solid",
        )
        planning.generate_and_save(db, profile, today)

        n_assessments = len(
            db.scalars(select(Assessment).where(Assessment.user_id == user.id)).all()
        )
        n_done = len(
            db.scalars(
                select(StudyTask).where(
                    StudyTask.user_id == user.id, StudyTask.status == TaskStatus.COMPLETED
                )
            ).all()
        )
    print(f"Demo student ready: {EMAIL} / {PASSWORD}")
    print(f"  {n_assessments} assessments, completed tasks across plan versions: {n_done}")


if __name__ == "__main__":
    main()
