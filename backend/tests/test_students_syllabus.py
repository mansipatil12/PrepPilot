from datetime import timedelta

from app.providers.llm import MockLLMProvider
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


def _csv(client, text: str, name="syllabus.csv", **form):
    return client.post(
        "/syllabus/import-csv", files={"file": (name, text.encode(), "text/csv")}, data=form
    )


def test_csv_import_builds_syllabus_and_merges_on_reimport(client):
    onboard(client)
    text = (
        "Subject,Chapter,Topic,Difficulty,Weightage,Estimated Minutes\n"
        "Biology,Cells,Cell structure,easy,8%,45\n"
        ",,Cell division,3,10,90\n"
        ",Genetics,Mendel's laws,,,\n"
        "Chemistry,Atoms,Bohr model,2,5,60\n"
    )
    res = _csv(client, text)
    assert res.status_code == 200, res.text
    assert res.json() == {
        "subjects_created": 2,
        "chapters_created": 3,
        "topics_created": 4,
        "topics_skipped": 0,
        "weightage_estimated": 1,  # only Mendel's laws had none; the mock LLM means an even split
        "weightage_method": "even_split",
    }
    syllabus = client.get("/syllabus").json()
    bio = {t["name"]: t for t in topics_of(subject(syllabus, "Biology"))}
    assert bio["Cell structure"]["difficulty"] == 1 and bio["Cell structure"]["weightage"] == 8
    assert bio["Cell division"]["estimated_minutes"] == 90
    assert bio["Mendel's laws"]["difficulty"] == 2
    assert [c["name"] for c in subject(syllabus, "Biology")["chapters"]] == ["Cells", "Genetics"]

    again = _csv(client, text + "biology,cells,Osmosis\n").json()
    assert again["subjects_created"] == 0 and again["topics_created"] == 1
    assert again["topics_skipped"] == 4


def test_csv_import_is_all_or_nothing_and_reports_line_numbers(client):
    onboard(client)
    res = _csv(client, "subject,chapter,topic,difficulty\nBio,Cells,Ok,2\nBio,Cells,Bad,9\nBio,,\n")
    assert res.status_code == 422
    error = res.json()["error"]
    assert error["code"] == "invalid_csv"
    assert [d["line"] for d in error["details"]] == [3, 4]
    assert client.get("/syllabus").json()["subjects"] == []


def test_csv_import_needs_the_header_columns(client):
    onboard(client)
    res = _csv(client, "name,class\nA,B\n")
    assert res.status_code == 422 and "subject" in res.json()["error"]["message"]
    assert _csv(client, "subject;chapter;topic\nMaths;Algebra;Sets\n").status_code == 200


class _ShareLLM(MockLLMProvider):
    """Pretends to be a real LLM that returns fixed chapter shares."""

    is_mock = False

    def __init__(self, shares):
        self.shares = shares

    def complete_structured(self, prompt, output, *, system=None):
        return output(chapters=[{"chapter": c, "share_percent": v} for c, v in self.shares.items()])


def _use_llm(llm):
    from app.main import app
    from app.providers.registry import Providers, get_providers

    base = get_providers()
    app.dependency_overrides[get_providers] = lambda: Providers(
        llm=llm, video_search=base.video_search, questions=base.questions, statuses=[]
    )


def _clear_overrides():
    from app.main import app
    from app.providers.registry import get_providers

    app.dependency_overrides.pop(get_providers, None)


def test_csv_import_estimates_missing_weightage_with_the_llm(client):
    onboard(client)
    _use_llm(_ShareLLM({"Cells": 75, "Genetics": 25}))
    try:
        text = (
            "subject,chapter,topic\nBiology,Cells,A\nBiology,Cells,B\n"
            "Biology,Genetics,C\nBiology,Genetics,D\n"
        )
        res = _csv(client, text).json()
    finally:
        _clear_overrides()
    assert res["weightage_estimated"] == 4 and res["weightage_method"] == "ai"
    topics = {t["name"]: t for t in topics_of(subject(client.get("/syllabus").json(), "Biology"))}
    assert topics["A"]["weightage"] == 37.5 and topics["C"]["weightage"] == 12.5
    assert all(t["weightage_source"] == "ai_estimate" for t in topics.values())

    # Editing the number makes it the student's own, no longer an estimate.
    edited = client.patch(f"/topics/{topics['A']['id']}", json={"weightage": 40}).json()
    assert edited["weightage"] == 40 and edited["weightage_source"] is None
    # Saving an unchanged value keeps the label.
    same = client.patch(f"/topics/{topics['B']['id']}", json={"weightage": 37.5}).json()
    assert same["weightage_source"] == "ai_estimate"


def test_csv_import_falls_back_when_the_llm_misses_a_chapter_and_respects_given_values(client):
    onboard(client)
    _use_llm(_ShareLLM({"cells": 50}))  # one of two chapters: too little of the answer to trust
    try:
        text = (
            "subject,chapter,topic,weightage\nBio,Cells,A,\nBio,Cells,B,\n"
            "Bio,Genetics,C,\nBio,Genetics,D,9\n"
        )
        res = _csv(client, text).json()
    finally:
        _clear_overrides()
    assert res["weightage_estimated"] == 3 and res["weightage_method"] == "even_split"
    topics = {t["name"]: t for t in topics_of(subject(client.get("/syllabus").json(), "Bio"))}
    assert topics["A"]["weightage"] == topics["B"]["weightage"] == topics["C"]["weightage"] == 33.33
    assert topics["D"]["weightage"] == 9 and topics["D"]["weightage_source"] is None


def test_estimate_matches_chapter_names_loosely_and_fills_a_skipped_chapter():
    from app.models import Topic
    from app.services.weightage_estimate import estimate_weightage

    topics = [
        ("Chem", chapter, Topic(name=f"{chapter}{i}"))
        for chapter, n in {"Acids & Bases": 2, "Atoms": 1, "Bonding": 1, "Redox": 1}.items()
        for i in range(n)
    ]
    llm = _ShareLLM({"acids and bases": 60, "ATOMS.": 20, "Bonding": 20})  # "Redox" skipped
    result = estimate_weightage(topics, llm, "JEE")
    assert result.method == "ai" and result.updated == 5
    by_chapter = {c: t.weightage for _, c, t in topics}
    assert abs(sum(t.weightage for _, _, t in topics) - 100) < 0.1
    # Redox got the average share (33.3), then everything was rescaled to total 100.
    assert by_chapter["Redox"] == 25.0 and by_chapter["Atoms"] == 15.0


def test_csv_import_can_skip_estimation(client):
    onboard(client)
    res = _csv(client, "subject,chapter,topic\nBio,Cells,A\n", estimate_weightage="false").json()
    assert res["weightage_estimated"] == 0 and res["weightage_method"] is None
    topic = topics_of(subject(client.get("/syllabus").json(), "Bio"))[0]
    assert topic["weightage"] is None
