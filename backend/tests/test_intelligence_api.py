"""Milestone 3 API behaviour: spaced revision, readiness/risk, recovery, rescue, prerequisites."""

from datetime import timedelta

import pytest

from app.core.clock import get_now
from app.main import app
from tests.conftest import FIXED_NOW
from tests.helpers import (
    TODAY,
    answer_all,
    answer_key,
    onboard,
    ready_student,
    subject,
    topics_of,
)


@pytest.fixture
def clock():
    def set_offset(**delta):
        app.dependency_overrides[get_now] = lambda: FIXED_NOW + timedelta(**delta)

    return set_offset


def _submit(client, assessment, correct_topics):
    answers = answer_all(client, assessment, set(correct_topics), key=answer_key(assessment["id"]))
    res = client.post(f"/assessments/{assessment['id']}/submit", json={"answers": answers})
    assert res.status_code == 200, res.text
    return res.json()


def _diagnostic(client, syllabus, name="Physics", correct=(), topic_ids=None):
    body = {"subject_id": subject(syllabus, name)["id"]}
    if topic_ids:
        body["topic_ids"] = topic_ids
    return _submit(client, client.post("/assessments/diagnostic", json=body).json(), correct)


def _revision(client, topic_id):
    return next(r for r in client.get("/revision").json() if r["topic_id"] == topic_id)


# --- Spaced revision -----------------------------------------------------------------------


def test_assessed_topics_enter_revision_and_poor_recall_brings_them_back_sooner(client, clock):
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    _diagnostic(client, syllabus, correct={topic["id"]}, topic_ids=[topic["id"]])
    first = _revision(client, topic["id"])
    assert first["due_date"] > TODAY.isoformat()

    client.post("/study-plans/generate")
    clock(days=3)
    quiz = client.post(f"/revision/{topic['id']}/quiz").json()
    assert quiz["kind"] == "recall" and quiz["total_count"] == 3
    result = _submit(client, quiz, correct_topics=())  # forgot everything
    after_fail = _revision(client, topic["id"])
    assert after_fail["last_result"] == "forgotten"
    assert after_fail["due_date"] == (TODAY + timedelta(days=4)).isoformat()  # back tomorrow
    assert after_fail["forgetting_risk"] == 1.0
    # The plan picked up the follow-up and the topic's mistakes.
    assert result["plan_update"]["replan_from"] == (TODAY + timedelta(days=4)).isoformat()
    plan = client.get("/study-plans/current").json()
    tomorrow = [t for d in plan["days"] if d["date"] == after_fail["due_date"] for t in d["tasks"]]
    assert any(t["title"] == f"Spaced revision: {topic['name']}" for t in tomorrow)
    assert client.get("/mistakes").json()


def test_good_recall_spaces_revision_further_apart(client, clock):
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    _diagnostic(client, syllabus, correct={topic["id"]}, topic_ids=[topic["id"]])
    clock(days=3)
    _submit(client, client.post(f"/revision/{topic['id']}/quiz").json(), {topic["id"]})
    r1 = _revision(client, topic["id"])
    clock(days=3 + int(r1["interval_days"]))
    _submit(client, client.post(f"/revision/{topic['id']}/quiz").json(), {topic["id"]})
    r2 = _revision(client, topic["id"])
    assert r2["interval_days"] > r1["interval_days"]
    assert r2["successes"] == 2 and r2["last_result"] == "recalled"


def test_self_check_moves_revision_but_not_mastery(client):
    syllabus = ready_student(client)
    physics = subject(syllabus, "Physics")
    new = client.post(
        "/topics", json={"chapter_id": physics["chapters"][0]["id"], "name": "Vectors"}
    ).json()
    client.patch(f"/topics/{new['id']}", json={"status": "completed"})
    res = client.post(f"/revision/{new['id']}/self-check", json={"recalled": False})
    assert res.status_code == 200 and res.json()["last_result"] == "forgotten"
    assert client.get(f"/topics/{new['id']}").json()["mastery"] is None
    assert client.post(f"/revision/{new['id']}/quiz").json()["error"]["code"] == "no_questions"


# --- Readiness and risk --------------------------------------------------------------------


def test_readiness_keeps_coverage_mastery_and_readiness_separate(client, clock):
    syllabus = ready_student(client)
    physics = topics_of(subject(syllabus, "Physics"))
    for t in physics[:3]:
        client.patch(f"/topics/{t['id']}", json={"status": "completed"})
    overview = client.get("/readiness").json()
    phy = next(s for s in overview["subjects"] if s["subject_name"] == "Physics")
    assert phy["coverage"] > 0 and phy["mastery"] is None and phy["readiness"] == 0
    assert phy["provisional"] is True
    assert "not a probability" in overview["note"]

    _diagnostic(client, syllabus, correct={t["id"] for t in physics})
    phy = next(
        s for s in client.get("/readiness").json()["subjects"] if s["subject_name"] == "Physics"
    )
    assert phy["mastery"] > 0.6 and 0 < phy["readiness"] <= phy["mastery"]
    assert phy["trend"] == []  # one day of data → no trend yet
    clock(days=1)
    phy = next(
        s for s in client.get("/readiness").json()["subjects"] if s["subject_name"] == "Physics"
    )
    assert len(phy["trend"]) == 2


def test_exam_soon_with_unprepared_syllabus_is_high_risk(client):
    onboard(client)
    client.post("/syllabus/import-sample")
    syllabus = client.get("/syllabus").json()
    client.post(
        "/exams",
        json={
            "subject_id": subject(syllabus, "Physics")["id"],
            "name": "Final",
            "exam_date": (TODAY + timedelta(days=4)).isoformat(),
        },
    )
    risk = client.get("/readiness").json()["risk"]
    assert risk["level"] == "high" and risk["recovery_recommended"]
    assert any(s["key"] == "exam_unprepared" for s in risk["signals"])


# --- Recovery ------------------------------------------------------------------------------


def _tight_student(client):
    onboard(client, weekday_minutes=45, weekend_minutes=45)
    client.post("/syllabus/import-sample")
    syllabus = client.get("/syllabus").json()
    for name, days in {"Physics": 5, "Maths": 6}.items():
        client.post(
            "/exams",
            json={
                "subject_id": subject(syllabus, name)["id"],
                "name": "Final",
                "exam_date": (TODAY + timedelta(days=days)).isoformat(),
            },
        )
    return client.post("/study-plans/generate").json()


@pytest.mark.parametrize("mode", ["balanced", "max_attainable"])
def test_recovery_is_previewed_then_applied_within_limits(client, mode):
    normal = _tight_student(client)
    status = client.get("/study-plans/recovery").json()
    assert status["recommended"] is True
    assert {m["mode"] for m in status["modes"]} == {"balanced", "max_attainable"}

    proposal = client.post("/study-plans/recovery", json={"mode": mode}).json()
    preview = proposal["preview"]
    assert proposal["status"] == "proposed"
    assert len(client.get("/study-plans/versions").json()) == 1  # not applied yet
    assert {s["subject_name"] for s in preview["subjects"] if s["minutes_after"]} == {
        "Physics",
        "Maths",
    }
    assert preview["deferred"] and preview["trade_offs"]

    plan = client.post(f"/study-plans/recovery/{proposal['id']}/accept").json()
    assert plan["trigger"] == f"recovery:{mode}"
    assert all(d["planned_minutes"] <= min(45, d["capacity_minutes"]) for d in plan["days"])
    normal_quizzes = sum(
        1 for d in normal["days"] for t in d["tasks"] if t["activity_type"] == "quiz"
    )
    rescue_quizzes = sum(
        1 for d in plan["days"] for t in d["tasks"] if t["activity_type"] == "quiz"
    )
    assert rescue_quizzes >= normal_quizzes


def test_recovery_can_be_rejected_and_is_private(client, make_client):
    _tight_student(client)
    proposal = client.post("/study-plans/recovery", json={"mode": "balanced"}).json()
    other = make_client()
    ready_student(other, "bob@example.com")
    assert other.post(f"/study-plans/recovery/{proposal['id']}/accept").status_code == 404
    assert client.post(f"/study-plans/recovery/{proposal['id']}/reject").status_code == 204
    assert client.post(f"/study-plans/recovery/{proposal['id']}/accept").status_code == 409


# --- Rescue sessions -----------------------------------------------------------------------


@pytest.mark.parametrize("minutes", [15, 30])
def test_rescue_session_fits_the_requested_time(client, minutes):
    syllabus = ready_student(client)
    _diagnostic(client, syllabus, correct=())  # creates mistakes and weak topics
    session = client.post("/rescue-sessions", json={"minutes": minutes}).json()
    assert session["planned_minutes"] <= minutes
    kinds = [i["kind"] for i in session["items"]]
    assert "mistake" in kinds and "questions" in kinds
    quiz_id = next(i["assessment_id"] for i in session["items"] if i["kind"] == "questions")
    quiz = client.get(f"/assessments/{quiz_id}").json()
    assert quiz["kind"] == "rescue" and quiz["result"] is None

    done = client.post(
        f"/rescue-sessions/{session['id']}/complete", json={"helpful": True, "items_done": [0]}
    ).json()
    assert done["completed_at"] and done["outcome"]["helpful"] is True
    assert client.post(f"/rescue-sessions/{session['id']}/complete", json={}).status_code == 409


# --- Prerequisites -------------------------------------------------------------------------


def test_weak_prerequisites_add_targeted_revision_and_show_in_graph(client):
    syllabus = ready_student(client)
    physics = topics_of(subject(syllabus, "Physics"))
    by_name = {t["name"]: t for t in physics}
    eom = by_name["Equations of motion"]
    graphs = by_name["Position–time and velocity–time graphs"]
    # Weak on the prerequisite (graphs), the dependent (equations of motion) unassessed.
    _diagnostic(client, syllabus, topic_ids=[graphs["id"]])

    graph = client.get("/syllabus/graph").json()
    depth = {n["id"]: n["depth"] for n in graph["nodes"]}
    assert depth[eom["id"]] == depth[graphs["id"]] + 1
    weak = [e for e in graph["edges"] if e["weak"]]
    assert {(e["prerequisite_id"], e["topic_id"]) for e in weak} >= {(graphs["id"], eom["id"])}
    assert any(r["topic_id"] == eom["id"] for r in graph["recommendations"])

    plan = client.post("/study-plans/generate").json()
    titles = [t["title"] for d in plan["days"] for t in d["tasks"]]
    assert f"Revise prerequisite: {graphs['name']} (for {eom['name']})" in titles
    # Not a hard block: the dependent topic is still scheduled.
    assert any(t.endswith(f": {eom['name']}") and "prerequisite" not in t for t in titles)
