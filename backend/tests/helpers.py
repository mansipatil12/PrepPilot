"""Shared setup for API tests: an onboarded student with the sample syllabus and exams."""

from datetime import date, timedelta

from tests.conftest import FIXED_NOW, register

TODAY: date = FIXED_NOW.date()


def onboard(client, email="asha@example.com", **profile):
    register(client, email)
    body = {"timezone": "UTC", "weekday_minutes": 120, "weekend_minutes": 180, **profile}
    res = client.post("/students", json=body)
    assert res.status_code == 201, res.text
    return res.json()


def import_sample(client):
    res = client.post("/syllabus/import-sample")
    assert res.status_code == 200, res.text
    return client.get("/syllabus").json()


def subject(syllabus, name):
    return next(s for s in syllabus["subjects"] if s["name"] == name)


def topics_of(subject_data):
    return [t for c in subject_data["chapters"] for t in c["topics"]]


def add_exams(client, syllabus, days=None):
    days = days or {"Physics": 10, "Maths": 14, "Chemistry": 18}
    for name, offset in days.items():
        res = client.post(
            "/exams",
            json={
                "subject_id": subject(syllabus, name)["id"],
                "name": f"{name} final",
                "exam_date": (TODAY + timedelta(days=offset)).isoformat(),
            },
        )
        assert res.status_code == 201, res.text


def ready_student(client, email="asha@example.com"):
    onboard(client, email)
    syllabus = import_sample(client)
    add_exams(client, syllabus)
    return client.get("/syllabus").json()


def answer_all(client, assessment, correct_topics=(), key=None):
    """Answer every question: correctly for topics in `correct_topics`, wrongly otherwise.

    `key` maps question_id → correct option id (taken from a submitted twin assessment or the DB).
    """
    answers = []
    for q in assessment["questions"]:
        right = key[q["question_id"]]
        wrong = next(o["id"] for o in q["options"] if o["id"] != right)
        answers.append(
            {
                "question_id": q["question_id"],
                "option_id": right if q["topic_id"] in correct_topics else wrong,
            }
        )
    return answers


def answer_key(assessment_id):
    from sqlalchemy import select

    from app.db.session import SessionLocal
    from app.models import AnswerOption, AssessmentResponse

    with SessionLocal() as db:
        rows = db.execute(
            select(AssessmentResponse.question_id, AnswerOption.id)
            .join(AnswerOption, AnswerOption.question_id == AssessmentResponse.question_id)
            .where(AssessmentResponse.assessment_id == assessment_id, AnswerOption.is_correct)
        ).all()
    return {str(q): str(o) for q, o in rows}
