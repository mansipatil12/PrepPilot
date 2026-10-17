"""Milestone 5: past papers, timed mock tests, weekly review, accountability sharing."""

from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.clock import get_now
from app.db.session import SessionLocal
from app.main import app
from app.models import Question
from app.models.enums import QuestionSource
from tests.conftest import FIXED_NOW
from tests.helpers import TODAY, answer_key, ready_student, subject, topics_of


@pytest.fixture
def clock():
    def set_offset(**delta):
        app.dependency_overrides[get_now] = lambda: FIXED_NOW + timedelta(**delta)

    return set_offset


def _past_paper(topic_id, year=2024, **extra):
    return {
        "topic_id": topic_id,
        "stem": f"Past paper question {year}?",
        "options": ["A", "B", "C", "D"],
        "correct_index": 1,
        "explanation": "Because B.",
        "exam_year": year,
        "source_name": "CBSE Class 11 Physics",
        "paper_reference": "Q12, Set A",
        **extra,
    }


# --- Past papers ---------------------------------------------------------------------------


def test_past_paper_questions_keep_provenance_and_honest_labels(client):
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    missing = client.post(
        "/past-papers", json={k: v for k, v in _past_paper(topic["id"]).items() if k != "exam_year"}
    )
    assert missing.status_code == 422

    q = client.post("/past-papers", json=_past_paper(topic["id"])).json()
    assert q["source"] == "past_paper" and q["exam_year"] == 2024
    assert "not independently verified" in q["source_label"]
    client.post("/past-papers", json=_past_paper(topic["id"], year=2023))

    listed = client.get("/past-papers", params={"year": 2023}).json()
    assert [p["exam_year"] for p in listed] == [2023]
    stats = client.get("/past-papers/stats").json()
    assert stats["topics"][0]["by_year"] == {"2023": 1, "2024": 1}
    assert "doesn't guarantee" in stats["note"]

    practice = client.post("/past-papers/practice", json={"topic_ids": [topic["id"]]}).json()
    assert practice["total_count"] == 2 and {x["source"] for x in practice["questions"]} == {
        "past_paper"
    }


def test_generated_questions_can_never_be_labelled_verified_past_papers(client):
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    with SessionLocal() as db:
        q = db.scalar(select(Question).where(Question.topic_id == topic["id"]))
        q.source = QuestionSource.GENERATED
        db.commit()
        q.source = QuestionSource.VERIFIED_PYQ  # relabel without year/source → rejected
        with pytest.raises(IntegrityError):
            db.commit()
    # And generated/seeded questions never appear in past-paper listings or practice.
    assert client.get("/past-papers").json() == []
    res = client.post("/past-papers/practice", json={"topic_ids": [topic["id"]]})
    assert res.status_code == 422


# --- Mock tests ----------------------------------------------------------------------------


def test_mock_test_is_timed_weighted_and_reports_timing(client, clock):
    syllabus = ready_student(client)
    physics = subject(syllabus, "Physics")
    mock = client.post("/mock-tests", json={"subject_id": physics["id"], "minutes": 20}).json()
    assert mock["kind"] == "mock" and mock["time_limit_seconds"] == 1200
    assert mock["seconds_left"] == 1200 and mock["total_count"] == 10
    by_topic = {}
    for q in mock["questions"]:
        by_topic[q["topic_name"]] = by_topic.get(q["topic_name"], 0) + 1
    weights = {t["name"]: t["weightage"] for t in topics_of(physics)}
    assert by_topic.get("Newton's laws of motion", 0) >= by_topic.get(
        "Significant figures and errors", 0
    )
    assert set(by_topic) <= set(weights)

    key = answer_key(mock["id"])
    qs = mock["questions"]
    # Q1: right, slow. Q2: wrong, rushed. Others: right at a normal pace.
    plan = [(qs[0], key[qs[0]["question_id"]], 400)]
    wrong = next(o["id"] for o in qs[1]["options"] if o["id"] != key[qs[1]["question_id"]])
    plan.append((qs[1], wrong, 5))
    plan += [(q, key[q["question_id"]], 60) for q in qs[2:8]]
    for q, option, seconds in plan:
        res = client.put(
            f"/assessments/{mock['id']}/answers",
            json={
                "question_id": q["question_id"],
                "option_id": option,
                "time_spent_seconds": seconds,
            },
        )
        assert res.status_code == 200

    clock(minutes=10)
    report = client.post(f"/mock-tests/{mock['id']}/submit", json={"answers": []}).json()
    assert report["correct"] == 7 and report["answered"] == 8 and report["total"] == 10
    assert report["time_used_seconds"] == 600 and report["submitted_late"] is False
    assert [s["position"] for s in report["slow_questions"]] == [1]
    assert [r["position"] for r in report["rushed_questions"]] == [2]
    assert any("unanswered" in t for t in report["timing_issues"])
    assert any("under 15 seconds" in t for t in report["timing_issues"])
    assert report["follow_ups"] and "not a prediction" in report["note"]
    assert client.get(f"/mock-tests/{mock['id']}/report").json()["correct"] == 7


def test_answers_after_time_up_do_not_count(client, clock):
    syllabus = ready_student(client)
    mock = client.post(
        "/mock-tests", json={"subject_id": subject(syllabus, "Maths")["id"], "minutes": 10}
    ).json()
    key = answer_key(mock["id"])
    q0, q1 = mock["questions"][0], mock["questions"][1]
    client.put(
        f"/assessments/{mock['id']}/answers",
        json={"question_id": q0["question_id"], "option_id": key[q0["question_id"]]},
    )

    clock(minutes=15)  # past the 10-minute limit and the grace period
    late = client.put(
        f"/assessments/{mock['id']}/answers",
        json={"question_id": q1["question_id"], "option_id": key[q1["question_id"]]},
    )
    assert late.status_code == 409 and late.json()["error"]["code"] == "time_up"
    report = client.post(
        f"/mock-tests/{mock['id']}/submit",
        json={"answers": [{"question_id": q1["question_id"], "option_id": key[q1["question_id"]]}]},
    ).json()
    assert report["submitted_late"] is True and report["correct"] == 1
    assert any("time limit" in t for t in report["timing_issues"])


def test_empty_mock_submission_is_recorded(client, clock):
    syllabus = ready_student(client)
    mock = client.post(
        "/mock-tests", json={"subject_id": subject(syllabus, "Maths")["id"], "minutes": 10}
    ).json()
    clock(minutes=30)
    report = client.post(f"/mock-tests/{mock['id']}/submit", json={}).json()
    assert report["answered"] == 0 and report["score"] == 0


# --- Weekly review and goals ---------------------------------------------------------------


def test_weekly_review_goal_and_freezing(client, clock):
    syllabus = ready_student(client)
    plan = client.post("/study-plans/generate").json()
    today_tasks = next(d for d in plan["days"] if d["date"] == TODAY.isoformat())["tasks"]
    client.post(f"/study-tasks/{today_tasks[0]['id']}/complete", json={"actual_minutes": 40})
    client.post(f"/study-tasks/{today_tasks[1]['id']}/skip", json={"reason": "Ran out of time"})

    topic = topics_of(subject(syllabus, "Physics"))[0]
    week = TODAY.isoformat()  # FIXED_NOW is a Monday
    assert client.put("/weekly-goals/2026-11-03", json={"target_minutes": 300}).status_code == 422
    review = client.put(
        f"/weekly-goals/{week}", json={"target_minutes": 400, "focus_topic_ids": [topic["id"]]}
    ).json()
    assert review["completed_tasks"] == 1 and review["skipped_or_missed"] == 1
    assert review["completed_minutes"] == 40 and review["days_studied"] == 1
    assert review["goal"]["progress"] == 0.1 and review["goal"]["focus_topics"] == [topic["name"]]
    assert review["missed"][0]["reason"] == "Ran out of time"
    assert len(review["trend"]) == 6 and review["next_week"]
    assert review["finished"] is False

    clock(days=8)
    past = client.get("/weekly-review", params={"week_start": week}).json()
    assert past["finished"] is True and past["frozen"] is False
    again = client.get("/weekly-review", params={"week_start": week}).json()
    assert again["frozen"] is True and again["completed_minutes"] == 40


# --- Accountability sharing ----------------------------------------------------------------


def test_sharing_is_private_by_default_scoped_and_revocable(client, make_client):
    syllabus = ready_student(client)
    assert client.get("/sharing").json() == []
    a = client.post(
        "/assessments/diagnostic", json={"subject_id": subject(syllabus, "Physics")["id"]}
    ).json()
    client.post(
        f"/assessments/{a['id']}/submit",
        json={
            "answers": [
                {"question_id": q["question_id"], "option_id": q["options"][0]["id"]}
                for q in a["questions"]
            ]
        },
    )

    share = client.post("/sharing", json={"partner_label": "Riya"}).json()
    partner = make_client()  # not logged in
    view = partner.get(f"/shared/{share['token']}").json()
    assert view["scores_shared"] is False and view["assessments"] is None
    assert "scores are kept private" in view["note"] and view["student"] == "Test"

    with_scores = client.post(
        "/sharing", json={"partner_label": "Mentor", "include_scores": True}
    ).json()
    assert partner.get(f"/shared/{with_scores['token']}").json()["assessments"]

    stranger = make_client()
    ready_student(stranger, "bob@example.com")
    assert stranger.delete(f"/sharing/{share['id']}").status_code == 404
    assert client.delete(f"/sharing/{share['id']}").status_code == 204
    assert partner.get(f"/shared/{share['token']}").status_code == 404
    assert partner.get("/shared/not-a-real-token").status_code == 404
    assert "token" not in client.get("/sharing").json()[0]
