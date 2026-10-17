"""Model Lab endpoints: the training report and advisory per-topic predictions (W2)."""

import json
from datetime import timedelta
from pathlib import Path

import pytest

from app.core.clock import get_now
from app.core.config import get_settings
from app.main import app
from app.services import ml as ml_service
from tests.conftest import FIXED_NOW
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


def test_model_report_supports_conditional_requests(client, metrics_path, tmp_path):
    metrics_path(FIXTURE)
    ready_student(client)
    first = client.get("/ml/model-report")
    assert first.status_code == 200
    etag = first.headers["etag"]
    assert etag.startswith('W/"')
    assert first.headers["cache-control"] == "private, no-cache"

    again = client.get("/ml/model-report", headers={"If-None-Match": etag})
    assert again.status_code == 304
    assert again.content == b""
    assert again.headers["etag"] == etag

    # A strong form of the same tag, or one of several, also matches.
    either = client.get("/ml/model-report", headers={"If-None-Match": f'"x", {etag[2:]}'})
    assert either.status_code == 304

    # A retrained report gets a new tag and the full body.
    changed = json.loads(FIXTURE.read_text())
    changed["best_model_id"] = "decision_tree"
    retrained = tmp_path / "metrics.json"
    retrained.write_text(json.dumps(changed))
    metrics_path(retrained)
    fresh = client.get("/ml/model-report", headers={"If-None-Match": etag})
    assert fresh.status_code == 200
    assert fresh.headers["etag"] != etag
    assert fresh.json()["best_model_id"] == "decision_tree"


def test_model_report_conditional_request_still_needs_a_session(client, metrics_path):
    metrics_path(FIXTURE)
    res = client.get("/ml/model-report", headers={"If-None-Match": "*"})
    assert res.status_code == 401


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


def _quiz_physics_topic(client):
    """A student who answered every question on one Physics topic correctly (at FIXED_NOW)."""
    syllabus = ready_student(client)
    physics = subject(syllabus, "Physics")
    topic = topics_of(physics)[0]
    a = client.post(
        "/assessments/diagnostic",
        json={"subject_id": physics["id"], "topic_ids": [topic["id"]]},
    ).json()
    answers = answer_all(client, a, correct_topics={topic["id"]}, key=answer_key(a["id"]))
    res = client.post(f"/assessments/{a['id']}/submit", json={"answers": answers})
    assert res.status_code == 200, res.text
    return topic["id"]


def _predicted(body, topic_id):
    return next(p for p in body["topics"] if p["topic_id"] == topic_id)


UNKNOWN_FOR_NEXT_QUESTION = {"confidence", "time_spent_seconds"}


def test_predictions_never_cite_features_unknown_for_the_next_question(client):
    """With the real model: the next question's confidence and time are blank, so not reasons."""
    topic_id = _quiz_physics_topic(client)
    p = _predicted(client.get("/ml/predictions").json(), topic_id)
    assert p["status"] == "predicted"
    assert p["contributions"]
    assert not {c["feature"] for c in p["contributions"]} & UNKNOWN_FOR_NEXT_QUESTION
    assert "how sure you said" not in p["explanation"]
    assert "time spent" not in p["explanation"]


def test_contributions_for_blank_features_are_dropped_from_card_and_text(client, monkeypatch):
    """Even when the blank features push hardest, they are filtered out before the top 3."""
    topic_id = _quiz_physics_topic(client)

    def fake_predict(features):
        assert features["confidence"] is None and features["time_spent_seconds"] is None
        return {
            "probability": 0.7,
            "model_id": "logistic_regression",
            "model_name": "Logistic regression",
            "is_fallback": False,
            "contributions": [
                {"feature": "confidence", "value": -2.0},
                {"feature": "time_spent_seconds", "value": 1.5},
                {"feature": "prior_accuracy_topic", "value": 0.9},
                {"feature": "baseline_mastery", "value": 0.4},
                {"feature": "question_difficulty", "value": -0.2},
                {"feature": "prior_attempts_topic", "value": 0.1},
            ],
        }

    monkeypatch.setattr(ml_service, "predict_next_correct", fake_predict)
    p = _predicted(client.get("/ml/predictions").json(), topic_id)
    assert [c["feature"] for c in p["contributions"]] == [
        "prior_accuracy_topic",
        "baseline_mastery",
        "question_difficulty",
    ]
    assert "how sure you said" not in p["explanation"]
    assert "time spent" not in p["explanation"]
    assert "Raising it: your accuracy on this topic so far (100%)" in p["explanation"]
    assert "Lowering it: the question's difficulty (medium)." in p["explanation"]


def test_predictions_use_the_request_clock(client, monkeypatch):
    """`days_since_last_practice` follows an overridden get_now, not the wall clock."""
    topic_id = _quiz_physics_topic(client)  # answered at FIXED_NOW
    later = FIXED_NOW + timedelta(days=10)
    app.dependency_overrides[get_now] = lambda: later

    seen = {}
    real_features = ml_service.features_for_topic

    def spy(db, user_id, tid, **kwargs):
        features = real_features(db, user_id, tid, **kwargs)
        if str(tid) == topic_id:
            seen.update(now=kwargs.get("now"), features=features)
        return features

    def fake_predict(features):
        return {
            "probability": 0.6,
            "model_id": "logistic_regression",
            "model_name": "Logistic regression",
            "is_fallback": False,
            "contributions": [{"feature": "days_since_last_practice", "value": -0.5}],
        }

    monkeypatch.setattr(ml_service, "features_for_topic", spy)
    monkeypatch.setattr(ml_service, "predict_next_correct", fake_predict)
    p = _predicted(client.get("/ml/predictions").json(), topic_id)

    assert seen["now"] == later
    assert seen["features"]["days_since_last_practice"] == 10.0
    assert "Lowering it: 10 days since you last practised." in p["explanation"]


def test_predictions_ignore_answers_after_the_request_clock(client):
    """At a clock before the quiz, its answers haven't happened yet: not enough data."""
    topic_id = _quiz_physics_topic(client)
    app.dependency_overrides[get_now] = lambda: FIXED_NOW - timedelta(days=1)
    p = _predicted(client.get("/ml/predictions").json(), topic_id)
    assert p["status"] == "not_enough_data"
    assert p["graded_answers"] == 0
