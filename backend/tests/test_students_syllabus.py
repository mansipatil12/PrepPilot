from datetime import timedelta

from tests.conftest import register
from tests.helpers import TODAY, import_sample, onboard, subject, topics_of


def test_profile_lifecycle(client):
    register(client, "asha@example.com")
    me = client.get("/students/me").json()
    assert me["profile"] is None and me["onboarding_completed"] is False

    created = client.post(
        "/students", json={"academic_level": "Class 11", "timezone": "Asia/Kolkata"}
    )
    assert created.status_code == 201
    assert client.post("/students", json={}).status_code == 409

    res = client.patch("/students/me", json={"board": "CBSE", "onboarding_completed": True})
    body = res.json()
    assert body["profile"]["board"] == "CBSE"
    assert body["profile"]["academic_level"] == "Class 11"
    assert body["onboarding_completed"] is True


def test_profile_rejects_unknown_timezone(client):
    register(client, "asha@example.com")
    assert client.post("/students", json={"timezone": "Mars/Base"}).status_code == 422


def test_sample_import_builds_hierarchy_with_questions_and_prerequisites(client):
    onboard(client)
    res = client.post("/syllabus/import-sample").json()
    assert res == {
        "subjects_created": 3,
        "topics_created": 14,
        "questions_created": 42,
        "skipped_subjects": [],
    }
    syllabus = client.get("/syllabus").json()
    physics = subject(syllabus, "Physics")
    topics = {t["name"]: t for t in topics_of(physics)}
    assert topics["Friction"]["weightage"] is None  # unknown weightage preserved
    assert topics["Friction"]["prerequisite_ids"] == [topics["Newton's laws of motion"]["id"]]
    assert all(t["question_count"] == 3 for t in topics.values())
    assert all(
        t["mastery"] is None and t["mastery_band"] == "not_assessed" for t in topics.values()
    )

    # Importing again doesn't duplicate.
    again = client.post("/syllabus/import-sample").json()
    assert again["subjects_created"] == 0
    assert set(again["skipped_subjects"]) == {"Physics", "Maths", "Chemistry"}


def test_manual_syllabus_crud(client):
    onboard(client)
    subj = client.post("/subjects", json={"name": "Biology"}).json()
    assert client.post("/subjects", json={"name": "Biology"}).status_code == 409
    chapter = client.post("/chapters", json={"subject_id": subj["id"], "name": "Cells"}).json()
    topic = client.post(
        "/topics",
        json={
            "chapter_id": chapter["id"],
            "name": "Cell organelles",
            "weightage": 12,
            "self_rating": 4,
        },
    ).json()
    assert topic["self_rating"] == 4
    assert topic["mastery"] is None  # self-rating never becomes mastery
    assert topic["mastery_band"] == "not_assessed"

    updated = client.patch(f"/topics/{topic['id']}", json={"weightage": None, "difficulty": 3})
    assert updated.json()["weightage"] is None
    assert updated.json()["difficulty"] == 3

    assert client.delete(f"/subjects/{subj['id']}").status_code == 204
    assert client.get(f"/topics/{topic['id']}").status_code == 404


def test_prerequisite_cycles_are_rejected(client):
    onboard(client)
    subj = client.post("/subjects", json={"name": "Maths"}).json()
    ch = client.post("/chapters", json={"subject_id": subj["id"], "name": "Algebra"}).json()
    a, b, c = (
        client.post("/topics", json={"chapter_id": ch["id"], "name": n}).json() for n in "ABC"
    )
    assert (
        client.put(
            f"/topics/{b['id']}/prerequisites", json={"prerequisite_ids": [a["id"]]}
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/topics/{c['id']}/prerequisites", json={"prerequisite_ids": [b["id"]]}
        ).status_code
        == 200
    )

    res = client.put(f"/topics/{a['id']}/prerequisites", json={"prerequisite_ids": [c["id"]]})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "prerequisite_cycle"
    self_ref = client.put(f"/topics/{a['id']}/prerequisites", json={"prerequisite_ids": [a["id"]]})
    assert self_ref.status_code == 422


def test_exams_crud_and_validation(client):
    onboard(client)
    syllabus = import_sample(client)
    physics_id = subject(syllabus, "Physics")["id"]
    past = client.post(
        "/exams",
        json={
            "subject_id": physics_id,
            "name": "Old",
            "exam_date": (TODAY - timedelta(days=1)).isoformat(),
        },
    )
    assert past.status_code == 422
    exam = client.post(
        "/exams",
        json={
            "subject_id": physics_id,
            "name": "Final",
            "exam_date": (TODAY + timedelta(days=9)).isoformat(),
        },
    ).json()
    assert [e["id"] for e in client.get("/exams").json()] == [exam["id"]]
    assert subject(client.get("/syllabus").json(), "Physics")["next_exam"]["id"] == exam["id"]
    moved = client.patch(
        f"/exams/{exam['id']}", json={"exam_date": (TODAY + timedelta(days=20)).isoformat()}
    )
    assert moved.json()["exam_date"] == (TODAY + timedelta(days=20)).isoformat()


def test_availability_replace_and_capacity_preview(client):
    onboard(client)
    body = {
        "budget": {
            "weekday_minutes": 90,
            "weekend_minutes": 200,
            "max_daily_minutes": 150,
            "session_minutes": 40,
            "break_minutes": 10,
        },
        "windows": [{"weekday": 0, "start_time": "17:00", "end_time": "19:00"}],
        "commitments": [
            {"title": "Coaching", "weekday": 0, "start_time": "18:00", "end_time": "18:30"}
        ],
        "exceptions": [
            {
                "date": (TODAY + timedelta(days=1)).isoformat(),
                "available_minutes": 0,
                "reason": "Family event",
            }
        ],
    }
    res = client.put("/students/me/availability", json=body)
    assert res.status_code == 200, res.text
    days = {d["date"]: d for d in res.json()["next_days"]}
    assert days[TODAY.isoformat()]["study_minutes"] == 90  # Monday: 120 min window − 30 commitment
    assert days[(TODAY + timedelta(days=1)).isoformat()]["study_minutes"] == 0
    assert days[(TODAY + timedelta(days=5)).isoformat()]["study_minutes"] == 150  # Sat, capped
    assert client.get("/students/me").json()["profile"]["session_minutes"] == 40

    bad = {**body, "windows": [{"weekday": 0, "start_time": "19:00", "end_time": "17:00"}]}
    assert client.put("/students/me/availability", json=bad).status_code == 422
