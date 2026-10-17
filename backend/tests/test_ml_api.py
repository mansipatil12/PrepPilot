"""Model Lab endpoints: the training report and advisory per-topic predictions (W2)."""

import json
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.main import app
from tests.helpers import answer_all, answer_key, ready_student, subject, topics_of

FIXTURE = Path(__file__).parent / "fixtures" / "ml_metrics_sample.json"


@pytest.fixture
def metrics_path():
    """Point the API at a metrics file for one test."""

    def _use(path: Path) -> None:
        settings = get_settings().model_copy(update={"ml_metrics_path": str(path)})
        app.dependency_overrides[get_settings] = lambda: settings

    yield _use
    app.dependency_overrides.pop(get_settings, None)


def _all_topic_ids(syllabus):
    return {t["id"] for s in syllabus["subjects"] for t in topics_of(s)}


def test_ml_endpoints_require_auth(client):
    for path in ("/ml/model-report", "/ml/predictions"):
        res = client.get(path)
        assert res.status_code == 401, path
        assert res.json()["error"]["code"] == "unauthorized"


def test_model_report_returns_typed_metrics(client, metrics_path):
    metrics_path(FIXTURE)
    ready_student(client)
    res = client.get("/ml/model-report")
    assert res.status_code == 200, res.text
    body = res.json()
    expected = json.loads(FIXTURE.read_text())

    assert {m["id"] for m in body["models"]} == {
        "baseline_formula",
        "logistic_regression",
        "decision_tree",
        "mlp",
    }
    assert body["best_model_id"] == expected["best_model_id"]
    assert body["dataset"]["synthetic_rows"] == expected["dataset"]["synthetic_rows"]
    assert any(n.startswith("Synthetic data") for n in body["notes"])
    baseline = next(m for m in body["models"] if m["id"] == "baseline_formula")
    assert baseline["kind"] == "baseline"
    for model in body["models"]:
        assert set(model["metrics"]) >= {"accuracy", "precision", "recall", "f1", "roc_auc"}
        (tn, fp), (fn, tp) = model["confusion_matrix"]
        assert tn + fp + fn + tp > 0
    assert {g["group"] for g in body["fairness"]} == {"weak students", "average", "strong students"}


def test_missing_model_report_is_a_clear_error(client, metrics_path, tmp_path):
    metrics_path(tmp_path / "does-not-exist.json")
    ready_student(client)
    res = client.get("/ml/model-report")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "model_report_unavailable"


def test_malformed_model_report_is_unavailable(client, metrics_path, tmp_path):
    bad = tmp_path / "metrics.json"
    bad.write_text('{"models": "nope"}')
    metrics_path(bad)
    ready_student(client)
    res = client.get("/ml/model-report")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "model_report_unavailable"


def test_predictions_cover_only_own_topics_and_flag_missing_data(make_client):
    alice, bob = make_client(), make_client()
    alice_syllabus = ready_student(alice, "alice@example.com")
    bob_syllabus = ready_student(bob, "bob@example.com")

    physics = subject(alice_syllabus, "Physics")
    assessment = alice.post("/assessments/diagnostic", json={"subject_id": physics["id"]}).json()
    answered = {topics_of(physics)[0]["id"]}
    key = answer_key(assessment["id"])
    res = alice.post(
        f"/assessments/{assessment['id']}/submit",
        json={"answers": answer_all(alice, assessment, answered, key)},
    )
    assert res.status_code == 200, res.text

    body = alice.get("/ml/predictions").json()
    assert "rule-based scheduler" in body["note"]
    ids = {p["topic_id"] for p in body["topics"]}
    assert ids == _all_topic_ids(alice_syllabus)
    assert not ids & _all_topic_ids(bob_syllabus)

    physics_ids = {t["id"] for t in topics_of(physics)}
    for p in body["topics"]:
        if p["topic_id"] in physics_ids:
            assert p["status"] == "predicted"
            assert p["graded_answers"] == 3
            assert 0 <= p["probability"] <= 1
            assert p["model_name"] and isinstance(p["is_fallback"], bool)
            assert 1 <= len(p["contributions"]) <= 3
            assert "chance" in p["explanation"]
        else:
            assert p["status"] == "not_enough_data"
            assert p["probability"] is None and p["contributions"] == []
            assert "Not enough data" in p["explanation"]

    right = next(p for p in body["topics"] if p["topic_id"] in answered)
    wrong = next(
        p for p in body["topics"] if p["topic_id"] in physics_ids and p["topic_id"] not in answered
    )
    assert right["probability"] > wrong["probability"]

    # Bob's answers-free syllabus has no confident predictions, and none of Alice's topics.
    bob_body = bob.get("/ml/predictions").json()
    assert {p["topic_id"] for p in bob_body["topics"]} == _all_topic_ids(bob_syllabus)
    assert all(p["status"] == "not_enough_data" for p in bob_body["topics"])
