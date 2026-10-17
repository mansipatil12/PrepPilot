"""Milestone 2: the adaptive loop, calibration, mistake notebook, priorities and analytics."""

from collections import defaultdict
from datetime import timedelta

import pytest

from app.core.clock import get_now
from app.main import app
from tests.conftest import FIXED_NOW
from tests.helpers import TODAY, answer_all, answer_key, ready_student, subject, topics_of

TOMORROW = TODAY + timedelta(days=1)


@pytest.fixture
def clock():
    """Move the API clock: clock(days=2) → now is FIXED_NOW + 2 days."""

    def set_offset(**delta):
        app.dependency_overrides[get_now] = lambda: FIXED_NOW + timedelta(**delta)

    return set_offset


def _diagnostic(client, syllabus, name="Physics", correct=(), topic_ids=None, confidence=None):
    body = {"subject_id": subject(syllabus, name)["id"]}
    if topic_ids:
        body["topic_ids"] = topic_ids
    a = client.post("/assessments/diagnostic", json=body).json()
    answers = answer_all(client, a, correct_topics=set(correct), key=answer_key(a["id"]))
    if confidence:
        for ans in answers:
            ans["confidence"] = confidence
    res = client.post(f"/assessments/{a['id']}/submit", json={"answers": answers})
    assert res.status_code == 200, res.text
    return res.json()


def _tasks(plan, day=None):
    return [
        t for d in plan["days"] for t in d["tasks"] if day is None or d["date"] == day.isoformat()
    ]


def _minutes_by_topic(plan, since):
    """Pending *learning* minutes per topic (spaced-revision sessions counted separately)."""
    out = defaultdict(int)
    for d in plan["days"]:
        if d["date"] >= since.isoformat():
            for t in d["tasks"]:
                if (
                    t["topic_id"]
                    and t["status"] == "pending"
                    and not t["title"].startswith("Spaced revision")
                ):
                    out[t["topic_id"]] += t["duration_minutes"]
    return out


# --- P1 checkpoint -------------------------------------------------------------------------


def test_quiz_result_changes_mastery_priorities_and_tomorrows_plan_and_explains_why(client):
    syllabus = ready_student(client)
    physics = topics_of(subject(syllabus, "Physics"))
    before = client.post("/study-plans/generate").json()
    priorities_before = {p["topic_id"]: p["score"] for p in client.get("/priorities").json()}

    known = {t["id"] for t in physics[:3]}
    result = _diagnostic(client, syllabus, correct=known)

    # The plan adapted from tomorrow, and says so.
    update = result["plan_update"]
    assert update["version"] == 2
    assert update["replan_from"] == TOMORROW.isoformat()
    assert update["changes"].startswith("From ")
    reasons = {d["topic_id"]: d for d in update["change_details"]}
    assert any("after your quiz" in d["reason"] for d in reasons.values())

    after = client.get("/study-plans/current").json()
    assert after["trigger"] == "assessment_submitted"
    # Today's commitments are untouched...
    assert [t["title"] for t in _tasks(after, TODAY)] == [t["title"] for t in _tasks(before, TODAY)]
    # ...but the schedule from tomorrow changed: weak topics gain time, demonstrated ones lose it.
    m_before = _minutes_by_topic(before, TOMORROW)
    m_after = _minutes_by_topic(after, TOMORROW)
    weak = [t["id"] for t in physics if t["id"] not in known]
    strong = list(known)
    assert sum(m_after[t] for t in strong) < sum(m_before[t] for t in strong)
    assert sum(m_after[t] for t in weak) >= sum(m_before[t] for t in weak)
    # Demonstrated topics move into spaced revision instead.
    revised = {t["topic_id"] for t in _tasks(after) if t["title"].startswith("Spaced revision")}
    assert set(strong) <= revised

    # Priorities moved with the evidence.
    priorities_after = {p["topic_id"]: p["score"] for p in client.get("/priorities").json()}
    assert all(priorities_after[t] < priorities_before[t] for t in strong)
    assert all(priorities_after[t] > priorities_before[t] for t in weak)


def test_no_replan_without_a_plan_or_meaningful_change(client):
    syllabus = ready_student(client)
    result = _diagnostic(client, syllabus)
    assert result["plan_update"] is None  # no plan yet
    client.post("/study-plans/generate")
    versions = client.get("/study-plans/versions").json()
    assert len(versions) == 1


# --- Calibration ----------------------------------------------------------------------------


def test_overconfidence_is_flagged_with_evidence(client):
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    client.patch(f"/topics/{topic['id']}", json={"self_rating": 5})
    _diagnostic(client, syllabus, topic_ids=[topic["id"]], confidence=3)

    t = client.get(f"/topics/{topic['id']}").json()
    assert t["calibration"]["status"] == "overconfident"
    assert t["calibration"]["action"] == "reassess"
    assert t["mastery_band"] == "weak"

    detail = client.get(f"/topics/{topic['id']}/mastery").json()
    assert detail["evidence_count"] == 3 and len(detail["evidence"]) == 3
    assert all(e["confidence"] == 3 and e["correct"] is False for e in detail["evidence"])
    assert detail["method"] == "beta-recency-v2" and detail["parameters"]["half_life_days"] == 21
    assert len(detail["history"]) == 1 and detail["history"][0]["trigger"].startswith("assessment:")
    kinds = [c["kind"] for c in detail["confidence_history"]]
    assert kinds == ["self_rating", "answer_confidence"]


def test_low_confidence_does_not_downgrade_strong_results(client, clock):
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    client.post(f"/topics/{topic['id']}/confidence", json={"value": 1})
    _diagnostic(client, syllabus, correct={topic["id"]}, topic_ids=[topic["id"]])
    clock(days=1)
    _diagnostic(client, syllabus, correct={topic["id"]}, topic_ids=[topic["id"]])

    t = client.get(f"/topics/{topic['id']}").json()
    assert t["mastery_band"] == "strong"
    assert t["mastery_provisional"] is False
    assert t["calibration"]["status"] == "underconfident"
    assert t["calibration"]["action"] == "validate"


def test_thin_evidence_is_reported_as_insufficient(client):
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    client.patch(f"/topics/{topic['id']}", json={"self_rating": 4})
    a = client.post(
        "/assessments/diagnostic",
        json={
            "subject_id": subject(syllabus, "Physics")["id"],
            "topic_ids": [topic["id"]],
            "questions_per_topic": 2,
        },
    ).json()
    answers = answer_all(client, a, correct_topics=set(), key=answer_key(a["id"]))
    client.post(f"/assessments/{a['id']}/submit", json={"answers": answers})
    t = client.get(f"/topics/{topic['id']}").json()
    assert t["calibration"]["status"] == "insufficient_evidence"
    assert t["mastery_provisional"] is True


# --- Mistake notebook -----------------------------------------------------------------------


def test_mistakes_are_recorded_reviewed_and_only_resolved_by_later_evidence(client, clock):
    syllabus = ready_student(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    _diagnostic(client, syllabus, topic_ids=[topic["id"]])  # all wrong

    mistakes = client.get("/mistakes").json()
    assert len(mistakes) == 3
    m = mistakes[0]
    assert m["status"] == "open" and m["error_category"] is None  # never guessed
    assert m["explanation"] and m["correct_option_id"] != m["your_answer_id"]

    reviewed = client.post(f"/mistakes/{m['id']}/review", json={"error_category": "conceptual"})
    assert reviewed.json()["status"] == "reviewed"
    assert reviewed.json()["error_category"] == "conceptual"

    # Retrying straight after reading the explanation doesn't resolve it.
    retry = client.post(f"/mistakes/{m['id']}/retry", json={"option_id": m["correct_option_id"]})
    assert retry.json()["correct"] is True and retry.json()["status"] == "reviewed"

    # A correct answer a day later does.
    clock(days=2)
    retry = client.post(f"/mistakes/{m['id']}/retry", json={"option_id": m["correct_option_id"]})
    assert retry.json()["status"] == "resolved"

    # Getting it wrong again in an assessment reopens it.
    _diagnostic(client, syllabus, topic_ids=[topic["id"]])
    again = next(x for x in client.get("/mistakes").json() if x["id"] == m["id"])
    assert again["status"] == "open" and again["wrong_count"] == 2

    patterns = client.get("/mistakes/patterns").json()
    assert patterns["recurring_topics"][0]["topic_id"] == topic["id"]
    assert patterns["repeated_questions"] == 3
    assert patterns["categories"] == {"conceptual": 1}


def test_repeated_mistakes_lead_to_targeted_follow_up_practice(client):
    syllabus = ready_student(client)
    physics = topics_of(subject(syllabus, "Physics"))
    target = physics[0]
    others = {t["id"] for t in physics[1:]}
    _diagnostic(client, syllabus, correct=others)  # wrong only on `target`

    plan = client.post("/study-plans/generate").json()
    review = [t for t in _tasks(plan) if t["activity_type"] == "review_mistakes"]
    assert review and {t["topic_id"] for t in review} == {target["id"]}
    assert review[0]["screen_free"] is True

    why = client.get(f"/topics/{target['id']}/priority").json()
    assert "unresolved mistake" in why["explanation"]
    assert any(f["key"] == "mistakes" and f["value"] == 1.0 for f in why["factors"])


# --- Adaptive triggers ----------------------------------------------------------------------


def test_small_miss_is_rescheduled_automatically_within_limits(client, clock):
    ready_student(client)
    plan = client.post("/study-plans/generate").json()
    today_tasks = _tasks(plan, TODAY)
    for t in today_tasks[1:]:  # do everything today except the first task
        client.post(f"/study-tasks/{t['id']}/complete", json={})
    clock(days=1)

    synced = client.post("/study-plans/sync").json()
    assert synced["backlog"] is None
    adapted = synced["adapted"]
    assert adapted["trigger"] == "missed_tasks" and adapted["replan_from"] == TOMORROW.isoformat()
    assert [t["id"] for t in _tasks(adapted) if t["status"] == "missed"]
    assert all(
        d["planned_minutes"] <= d["capacity_minutes"]
        for d in adapted["days"]
        if d["date"] >= TOMORROW.isoformat()
    )
    assert any("missed" in c["reason"] for c in adapted["change_details"])
    again = client.post("/study-plans/sync").json()
    assert again["adapted"] is None and again["backlog"] is None  # idempotent


def test_large_backlog_is_proposed_for_review_not_dumped_on_tomorrow(client, clock):
    ready_student(client)
    client.post("/study-plans/generate")
    clock(days=2)

    synced = client.post("/study-plans/sync").json()
    assert synced["adapted"] is None
    backlog = synced["backlog"]
    assert backlog["kind"] == "backlog" and backlog["status"] == "proposed"
    assert synced["missed_minutes"] > 90
    assert backlog["preview"]["trade_offs"]
    assert len(client.get("/study-plans/versions").json()) == 1  # nothing applied yet

    accepted = client.post(f"/study-plans/recovery/{backlog['id']}/accept").json()
    assert accepted["trigger"] == "backlog:balanced"
    first_day = (TODAY + timedelta(days=2)).isoformat()
    assert all(
        d["planned_minutes"] <= d["capacity_minutes"]
        for d in accepted["days"]
        if d["date"] >= first_day
    )
    behavior = client.get("/analytics/behavior").json()
    assert behavior["tasks_missed"] == len([t for t in _tasks(accepted) if t["status"] == "missed"])
    assert client.post(f"/study-plans/recovery/{backlog['id']}/accept").status_code == 409


def test_availability_change_replans_only_from_the_first_affected_day(client):
    ready_student(client)
    before = client.post("/study-plans/generate").json()
    current = client.get("/students/me/availability").json()
    body = {k: current[k] for k in ("budget", "windows", "commitments", "exceptions")}

    # Saving unchanged availability doesn't create a version.
    client.put("/students/me/availability", json=body)
    assert len(client.get("/study-plans/versions").json()) == 1

    blocked = TODAY + timedelta(days=3)
    body["exceptions"] = [{"date": blocked.isoformat(), "available_minutes": 0}]
    client.put("/students/me/availability", json=body)
    after = client.get("/study-plans/current").json()
    assert after["trigger"] == "availability_changed"
    assert after["replan_from"] == blocked.isoformat()
    assert not _tasks(after, blocked)
    for offset in range(3):  # days before the change are untouched
        day = TODAY + timedelta(days=offset)
        assert [t["title"] for t in _tasks(after, day)] == [t["title"] for t in _tasks(before, day)]


def test_completing_a_task_does_not_replan(client):
    ready_student(client)
    plan = client.post("/study-plans/generate").json()
    client.post(f"/study-tasks/{_tasks(plan, TODAY)[0]['id']}/complete", json={})
    assert len(client.get("/study-plans/versions").json()) == 1


# --- Priorities and weights -----------------------------------------------------------------


def test_priorities_have_buckets_factors_and_respect_custom_weights(client):
    ready_student(client)
    client.post("/study-plans/generate")
    rows = client.get("/priorities").json()
    assert len(rows) == 14
    assert {r["bucket"] for r in rows} <= {
        "needs_attention",
        "mastered_needs_revision",
        "deferrable",
        "may_not_fit",
    }
    first = rows[0]
    contributions = [f["contribution"] for f in first["factors"]]
    assert contributions == sorted(contributions, reverse=True)
    unknown = [r for r in rows if r["weightage_unknown"]]
    assert unknown and all("unknown" in r["explanation"] for r in unknown)

    weights = client.get("/students/me/scheduling-weights").json()
    assert weights["is_default"] is True
    zero = {k: 0 for k in weights["defaults"]}
    assert client.put("/students/me/scheduling-weights", json=zero).status_code == 422
    only_difficulty = {**zero, "difficulty": 1}
    assert (
        client.put("/students/me/scheduling-weights", json=only_difficulty).json()["is_default"]
        is False
    )
    client.post("/study-plans/generate")
    top = client.get("/priorities").json()[0]
    assert top["factors"][0]["key"] == "difficulty"
    assert client.delete("/students/me/scheduling-weights").status_code == 204
    assert client.get("/students/me/scheduling-weights").json()["is_default"] is True


# --- Analytics ------------------------------------------------------------------------------


def test_swot_is_evidence_backed_and_behavioural_only(client):
    syllabus = ready_student(client)
    physics = topics_of(subject(syllabus, "Physics"))
    _diagnostic(client, syllabus, correct={t["id"] for t in physics[:3]})
    client.post("/study-plans/generate")

    swot = client.get("/analytics/swot").json()
    weak_titles = " ".join(o["title"] for o in swot["weaknesses"])
    assert physics[3]["name"] in weak_titles
    assert all(
        o["evidence"]
        for k in ("strengths", "weaknesses", "opportunities", "threats")
        for o in swot[k]
    )
    assert any("Repeated mistakes" in o["title"] for o in swot["weaknesses"])
    assert any("diagnostic" in o["title"] for o in swot["suggestions"])  # Maths/Chemistry
    text = str(swot).lower()
    for word in ("adhd", "anxiety", "lazy", "intelligence", "depress"):
        assert word not in text

    behavior = client.get("/analytics/behavior").json()
    assert len(behavior["daily"]) == 28
    assert behavior["assessment_scores"][0]["score"] == 0.5
    assert behavior["mastery_trend"] and "Physics" in behavior["mastery_trend"][-1]["subjects"]


def test_new_endpoints_enforce_ownership(make_client):
    alice, bob = make_client(), make_client()
    syllabus = ready_student(alice, "alice@example.com")
    ready_student(bob, "bob@example.com")
    topic = topics_of(subject(syllabus, "Physics"))[0]
    _diagnostic(alice, syllabus, topic_ids=[topic["id"]])
    alice.post("/study-plans/generate")
    mistake = alice.get("/mistakes").json()[0]

    for method, path, body in [
        ("get", f"/topics/{topic['id']}/mastery", None),
        ("get", f"/topics/{topic['id']}/priority", None),
        ("post", f"/topics/{topic['id']}/confidence", {"value": 3}),
        ("post", f"/mistakes/{mistake['id']}/review", {}),
        ("post", f"/mistakes/{mistake['id']}/retry", {"option_id": mistake["correct_option_id"]}),
    ]:
        res = getattr(bob, method)(path, **({"json": body} if body is not None else {}))
        assert res.status_code == 404, (path, res.status_code)
    assert bob.get("/mistakes").json() == []
    assert bob.get("/priorities").json() == [] or all(
        p["topic_id"] != topic["id"] for p in bob.get("/priorities").json()
    )
