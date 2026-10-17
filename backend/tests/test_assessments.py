from tests.helpers import answer_all, answer_key, import_sample, onboard, subject, topics_of


def _start(client, syllabus, name="Physics", **extra):
    res = client.post(
        "/assessments/diagnostic", json={"subject_id": subject(syllabus, name)["id"], **extra}
    )
    assert res.status_code in (200, 201), res.text
    return res


def test_diagnostic_never_exposes_answers_before_submission(client):
    onboard(client)
    syllabus = import_sample(client)
    assessment = _start(client, syllabus).json()
    assert assessment["total_count"] == 18  # 6 topics × 3
    assert {q["difficulty"] for q in assessment["questions"]} == {1, 2, 3}
    raw = str(assessment)
    assert "is_correct" not in raw and "explanation" not in raw and "correct_option_id" not in raw
    assert assessment["result"] is None
    fetched = client.get(f"/assessments/{assessment['id']}").json()
    assert fetched["result"] is None and "explanation" not in str(fetched)


def test_diagnostic_resumes_with_saved_answers(client):
    onboard(client)
    syllabus = import_sample(client)
    first = _start(client, syllabus).json()
    q = first["questions"][0]
    saved = client.put(
        f"/assessments/{first['id']}/answers",
        json={"question_id": q["question_id"], "option_id": q["options"][1]["id"]},
    )
    assert saved.json()["answered_count"] == 1

    again = _start(client, syllabus)
    assert again.status_code == 200
    body = again.json()
    assert body["id"] == first["id"] and body["resumed"] is True
    assert body["questions"][0]["selected_option_id"] == q["options"][1]["id"]


def test_answer_must_belong_to_question(client):
    onboard(client)
    syllabus = import_sample(client)
    a = _start(client, syllabus).json()
    q0, q1 = a["questions"][0], a["questions"][1]
    res = client.put(
        f"/assessments/{a['id']}/answers",
        json={"question_id": q0["question_id"], "option_id": q1["options"][0]["id"]},
    )
    assert res.status_code == 422


def test_submit_scores_by_topic_and_updates_mastery(client):
    onboard(client)
    syllabus = import_sample(client)
    physics_topics = topics_of(subject(syllabus, "Physics"))
    strong_ids = {t["id"] for t in physics_topics[:3]}
    a = _start(client, syllabus).json()

    answers = answer_all(client, a, correct_topics=strong_ids, key=answer_key(a["id"]))
    res = client.post(f"/assessments/{a['id']}/submit", json={"answers": answers})
    assert res.status_code == 200, res.text
    result = res.json()["result"]

    assert result["correct"] == 9 and result["total"] == 18 and result["score"] == 0.5
    by_topic = {t["topic_id"]: t for t in result["topics"]}
    for tid in strong_ids:
        assert by_topic[tid]["accuracy"] == 1.0
        # 3 answers: provisional, and not a jump to certainty.
        assert by_topic[tid]["mastery_provisional"] is True
        assert by_topic[tid]["mastery_after"] < 0.9
    weak = [t for t in result["topics"] if t["topic_id"] not in strong_ids]
    assert all(t["accuracy"] == 0.0 and t["mastery_band"] == "weak" for t in weak)
    assert len(result["strengths"]) == 3 and len(result["weaknesses"]) == 3
    assert all("explanation" in r and "correct_option_id" in r for r in result["review"])

    syllabus_after = client.get("/syllabus").json()
    t0 = next(t for t in topics_of(subject(syllabus_after, "Physics")) if t["id"] in strong_ids)
    assert t0["mastery"] is not None and t0["evidence_count"] == 3

    # Submitted assessments are immutable.
    assert client.post(f"/assessments/{a['id']}/submit", json={}).status_code == 409


def test_self_rating_is_kept_separate_from_assessed_mastery(client):
    onboard(client)
    syllabus = import_sample(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    client.patch(f"/topics/{topic['id']}", json={"self_rating": 5})
    a = _start(client, syllabus, topic_ids=[topic["id"]]).json()
    answers = answer_all(client, a, correct_topics=(), key=answer_key(a["id"]))
    result = client.post(f"/assessments/{a['id']}/submit", json={"answers": answers}).json()[
        "result"
    ]
    t = result["topics"][0]
    assert t["self_rating"] == 5
    assert t["mastery_band"] == "weak"


def test_submit_requires_an_answer(client):
    onboard(client)
    syllabus = import_sample(client)
    a = _start(client, syllabus).json()
    res = client.post(f"/assessments/{a['id']}/submit", json={})
    assert res.status_code == 422


def test_topics_without_questions_are_reported_as_skipped(client):
    onboard(client)
    syllabus = import_sample(client)
    physics = subject(syllabus, "Physics")
    new = client.post(
        "/topics", json={"chapter_id": physics["chapters"][0]["id"], "name": "Vectors"}
    ).json()
    a = _start(client, syllabus).json()
    assert [s["name"] for s in a["skipped_topics"]] == ["Vectors"]
    only_new = client.delete(f"/assessments/{a['id']}")
    assert only_new.status_code == 204
    res = client.post(
        "/assessments/diagnostic", json={"subject_id": physics["id"], "topic_ids": [new["id"]]}
    )
    assert res.status_code == 422 and res.json()["error"]["code"] == "no_questions"
