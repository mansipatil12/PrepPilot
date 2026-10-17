"""Every student-owned resource is invisible to other students (SPEC §12, §15, §29)."""

from tests.helpers import ready_student, subject, topics_of


def test_other_students_records_are_not_found(make_client):
    alice, bob = make_client(), make_client()
    syllabus = ready_student(alice, "alice@example.com")
    ready_student(bob, "bob@example.com")

    physics = subject(syllabus, "Physics")
    topic = topics_of(physics)[0]
    chapter = physics["chapters"][0]
    exam = physics["next_exam"]
    assessment = alice.post("/assessments/diagnostic", json={"subject_id": physics["id"]}).json()
    task = alice.post("/study-plans/generate").json()["days"][0]["tasks"][0]

    attempts = [
        ("get", f"/topics/{topic['id']}", None),
        ("patch", f"/topics/{topic['id']}", {"self_rating": 1}),
        ("put", f"/topics/{topic['id']}/prerequisites", {"prerequisite_ids": []}),
        ("delete", f"/topics/{topic['id']}", None),
        ("patch", f"/subjects/{physics['id']}", {"name": "Hacked"}),
        ("delete", f"/subjects/{physics['id']}", None),
        ("patch", f"/chapters/{chapter['id']}", {"name": "Hacked"}),
        ("post", "/chapters", {"subject_id": physics["id"], "name": "Injected"}),
        ("patch", f"/exams/{exam['id']}", {"name": "Hacked"}),
        ("delete", f"/exams/{exam['id']}", None),
        ("get", f"/assessments/{assessment['id']}", None),
        ("post", f"/assessments/{assessment['id']}/submit", {"answers": []}),
        ("post", "/assessments/diagnostic", {"subject_id": physics["id"]}),
        ("post", f"/study-tasks/{task['id']}/complete", {}),
        ("post", f"/study-tasks/{task['id']}/reschedule", {"date": task["date"]}),
    ]
    for method, path, body in attempts:
        res = getattr(bob, method)(path, **({"json": body} if body is not None else {}))
        assert res.status_code == 404, (method, path, res.status_code, res.text)

    # Bob's own views never include Alice's data.
    bob_topic_ids = {
        t["id"]
        for s in bob.get("/syllabus").json()["subjects"]
        for c in s["chapters"]
        for t in c["topics"]
    }
    assert topic["id"] not in bob_topic_ids
    assert assessment["id"] not in {a["id"] for a in bob.get("/assessments").json()}

    # Cross-student prerequisite links are rejected too.
    bob_topic = next(iter(bob_topic_ids))
    res = bob.put(f"/topics/{bob_topic}/prerequisites", json={"prerequisite_ids": [topic["id"]]})
    assert res.status_code == 404

    # Alice's data is untouched.
    assert alice.get(f"/topics/{topic['id']}").json()["self_rating"] is None
    assert alice.get(f"/assessments/{assessment['id']}").status_code == 200
