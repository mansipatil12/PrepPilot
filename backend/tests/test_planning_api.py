from collections import defaultdict
from datetime import date, timedelta

from tests.helpers import (
    TODAY,
    answer_all,
    answer_key,
    onboard,
    ready_student,
    subject,
    topics_of,
)


def _generate(client):
    res = client.post("/study-plans/generate")
    assert res.status_code == 201, res.text
    return res.json()


def _all_tasks(plan):
    return [t for d in plan["days"] for t in d["tasks"]]


def test_generate_requires_exams(client):
    onboard(client)
    client.post("/syllabus/import-sample")
    res = client.post("/study-plans/generate")
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "no_upcoming_exams"


def test_generated_plan_respects_limits_exams_and_explains_tasks(client):
    syllabus = ready_student(client)
    plan = _generate(client)
    exams = {s["id"]: date.fromisoformat(s["next_exam"]["exam_date"]) for s in syllabus["subjects"]}

    assert plan["version"] == 1 and plan["start_date"] == TODAY.isoformat()
    for day in plan["days"]:
        assert day["planned_minutes"] <= day["capacity_minutes"]
        weekend = date.fromisoformat(day["date"]).weekday() >= 5
        assert day["planned_minutes"] <= (180 if weekend else 120)
    for task in _all_tasks(plan):
        assert date.fromisoformat(task["date"]) < exams[task["subject_id"]]
        assert task["reason"] and task["expected_outcome"]
        assert task["priority_level"] in {"high", "medium", "low"}
    kinds = {t["activity_type"] for t in _all_tasks(plan)}
    assert {"read", "practice_questions", "quiz", "revise"} <= kinds
    assert any(t["screen_free"] for t in _all_tasks(plan))
    assert "feasible" in plan["feasibility"] and plan["feasibility"]["message"]


def test_shortfall_is_explained_when_time_is_too_short(client):
    onboard(client, weekday_minutes=30, weekend_minutes=30)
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
    plan = _generate(client)
    feas = plan["feasibility"]
    assert feas["feasible"] is False
    assert feas["shortfalls"][0]["subject_name"] == "Physics"
    assert feas["required_minutes"] > feas["capacity_minutes"]
    assert "won't fit" in feas["message"]
    assert all(d["planned_minutes"] <= 30 for d in plan["days"])
    assert any("no upcoming exam" in w for w in feas["warnings"])  # Maths, Chemistry


def test_diagnostic_results_change_priorities(client):
    syllabus = ready_student(client)
    physics = subject(syllabus, "Physics")
    a = client.post("/assessments/diagnostic", json={"subject_id": physics["id"]}).json()
    known = {t["id"] for t in topics_of(physics)[:3]}
    client.post(
        f"/assessments/{a['id']}/submit",
        json={"answers": answer_all(client, a, correct_topics=known, key=answer_key(a["id"]))},
    )
    plan = _generate(client)
    minutes = defaultdict(int)
    for t in _all_tasks(plan):
        if t["topic_id"] and t["activity_type"] != "revise":
            minutes[t["topic_id"]] += t["duration_minutes"]
    weak = [t for t in topics_of(physics) if t["id"] not in known]
    strong = [t for t in topics_of(physics) if t["id"] in known]
    # Weak topics get proportionally more time than ones the student demonstrated.
    weak_ratio = sum(minutes[t["id"]] for t in weak) / sum(t["estimated_minutes"] for t in weak)
    strong_ratio = sum(minutes[t["id"]] for t in strong) / sum(
        t["estimated_minutes"] for t in strong
    )
    assert weak_ratio > strong_ratio


def test_task_actions_and_versions(client):
    ready_student(client)
    plan = _generate(client)
    today_tasks = next(d for d in plan["days"] if d["date"] == TODAY.isoformat())["tasks"]
    first, second = today_tasks[0], today_tasks[1]

    done = client.post(f"/study-tasks/{first['id']}/complete", json={"actual_minutes": 30})
    assert done.status_code == 200 and done.json()["status"] == "completed"
    assert client.post(f"/study-tasks/{first['id']}/complete", json={}).status_code == 409
    topic = client.get(f"/topics/{first['topic_id']}").json()
    assert topic["status"] == "in_progress"

    skipped = client.post(f"/study-tasks/{second['id']}/skip", json={"reason": "Tired"})
    assert skipped.json()["status"] == "skipped"
    # Skipping adapts the plan: its work moves to tomorrow onwards in a new version.
    adapted = client.get("/study-plans/current").json()
    assert adapted["version"] == 2 and adapted["trigger"] == "task_skipped"
    assert adapted["replan_from"] == (TODAY + timedelta(days=1)).isoformat()

    again = _generate(client)
    assert again["version"] == 3 and again["changes"]
    # Completed work is carried into every new version and isn't scheduled again.
    carried = [t for d in again["days"] for t in d["tasks"] if t["status"] == "completed"]
    assert [t["title"] for t in carried] == [first["title"]]
    # The completed task is preserved in history.
    assert client.post(f"/study-tasks/{first['id']}/skip", json={}).status_code == 409


def test_reschedule_respects_capacity_and_exam_date(client):
    syllabus = ready_student(client)
    plan = _generate(client)
    task = _all_tasks(plan)[0]

    past = client.post(
        f"/study-tasks/{task['id']}/reschedule",
        json={"date": (TODAY - timedelta(days=1)).isoformat()},
    )
    assert past.status_code == 422

    exam = next(s for s in syllabus["subjects"] if s["id"] == task["subject_id"])["next_exam"]
    after = client.post(f"/study-tasks/{task['id']}/reschedule", json={"date": exam["exam_date"]})
    assert after.json()["error"]["code"] == "after_exam"

    full_day = next(
        d
        for d in plan["days"][1:]
        if d["planned_minutes"] + task["duration_minutes"] > d["capacity_minutes"]
    )
    full = client.post(f"/study-tasks/{task['id']}/reschedule", json={"date": full_day["date"]})
    assert full.status_code == 409 and full.json()["error"]["code"] == "day_full"

    # Free a slot on day 2 by skipping one of its tasks, then move the task there.
    day2 = plan["days"][1]
    victim = next(t for t in day2["tasks"] if t["duration_minutes"] >= task["duration_minutes"])
    client.post(f"/study-tasks/{victim['id']}/skip", json={})
    ok = client.post(f"/study-tasks/{task['id']}/reschedule", json={"date": day2["date"]})
    assert ok.status_code == 200, ok.text
    assert ok.json()["date"] == day2["date"] and ok.json()["original_date"] == task["date"]


def test_dashboard_summarises_progress(client):
    syllabus = ready_student(client)
    dash = client.get("/dashboard").json()
    assert dash["setup"] == {
        "profile": True,
        "onboarding_completed": False,
        "subjects": True,
        "exams": True,
        "diagnostic": False,
        "plan": False,
    }
    assert [e["days_left"] for e in dash["exams"]] == [10, 14, 18]
    assert dash["attention"] and all(a["reason"] for a in dash["attention"])

    _generate(client)
    dash = client.get("/dashboard").json()
    assert dash["plan"]["has_plan"] and dash["today_tasks"]
    physics = next(s for s in dash["subjects"] if s["name"] == "Physics")
    assert physics["topics_total"] == 6 and physics["average_mastery"] is None
    assert subject(syllabus, "Physics")["id"] == physics["id"]


def test_study_streak_counts_the_days_you_studied(client):
    ready_student(client)
    assert client.get("/study-streak").json() == {
        "current_streak": 0,
        "longest_streak": 0,
        "studied_today": False,
        "days": [],
    }
    plan = _generate(client)
    today_tasks = [t for t in _all_tasks(plan) if t["date"] == TODAY.isoformat()]
    client.post(f"/study-tasks/{today_tasks[0]['id']}/complete", json={})
    streak = client.get("/study-streak").json()
    assert streak["days"] == [TODAY.isoformat()]
    assert streak["studied_today"] is True and streak["current_streak"] == 1
