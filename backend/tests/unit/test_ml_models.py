import json

import pytest

from app.ml import predict, simulator
from app.ml.dataset import build_dataset
from app.ml.features import FEATURE_COLUMNS
from app.ml.train import ARTIFACTS_DIR, train_all

MODEL_KEYS = {
    "id",
    "name",
    "kind",
    "description",
    "metrics",
    "cv",
    "confusion_matrix",
    "feature_importance",
    "learning_curve",
}
DATASET_KEYS = {
    "rows",
    "students",
    "synthetic_rows",
    "real_rows",
    "train_students",
    "test_students",
    "positive_rate",
}
MODEL_IDS = {"baseline_formula", "logistic_regression", "decision_tree", "mlp"}


def assert_valid_metrics(m: dict) -> None:
    assert set(m) == {"generated_at", "dataset", "models", "best_model_id", "fairness", "notes"}
    assert set(m["dataset"]) == DATASET_KEYS
    assert {x["id"] for x in m["models"]} == MODEL_IDS
    for x in m["models"]:
        assert set(x) == MODEL_KEYS
        assert x["kind"] in {"baseline", "ml"}
        assert set(x["metrics"]) == {"accuracy", "precision", "recall", "f1", "roc_auc"}
        assert set(x["cv"]) == {"k", "f1_mean", "f1_std"} and x["cv"]["k"] == 5
        (tn, fp), (fn, tp) = x["confusion_matrix"]
        assert all(isinstance(v, int) for v in (tn, fp, fn, tp))
        assert all(set(f) == {"feature", "value"} for f in x["feature_importance"])
        assert all(set(p) == {"train_size", "train_f1", "val_f1"} for p in x["learning_curve"])
    for name in ("mlp", "logistic_regression"):
        assert next(x for x in m["models"] if x["id"] == name)["learning_curve"]
    assert m["best_model_id"] in MODEL_IDS
    assert all(set(g) == {"group", "n", "accuracy", "f1"} for g in m["fairness"])
    assert {g["group"] for g in m["fairness"]} <= {"weak students", "average", "strong students"}
    assert any("ynthetic" in n for n in m["notes"])


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    out = tmp_path_factory.mktemp("artifacts")
    frame = build_dataset(simulator.simulate(n_students=40, seed=3))
    metrics = train_all(frame, out, quick=True, log=lambda *_: None)
    return out, metrics


def test_tiny_training_writes_contract_metrics(trained):
    out, metrics = trained
    assert_valid_metrics(metrics)
    assert_valid_metrics(json.loads((out / "metrics.json").read_text()))
    assert (out / "model.joblib").exists()
    assert "|---" in (out / "decision_tree.txt").read_text()
    # Every test answer is in the confusion matrix and in exactly one fairness group.
    test_rows = sum(map(sum, metrics["models"][0]["confusion_matrix"]))
    assert len(metrics["fairness"]) == 3
    assert sum(g["n"] for g in metrics["fairness"]) == test_rows


def test_committed_metrics_validate():
    path = ARTIFACTS_DIR / "metrics.json"
    if not path.exists():
        pytest.skip("no committed metrics.json")
    assert_valid_metrics(json.loads(path.read_text()))


FEATURES = {
    "question_difficulty": 2,
    "prior_attempts_topic": 5,
    "prior_accuracy_topic": 0.8,
    "baseline_mastery": 0.72,
    "days_since_last_practice": 2.0,
    "self_rating": None,
    "confidence": None,
    "time_spent_seconds": None,
}


def test_predict_falls_back_without_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr(predict, "MODEL_PATH", tmp_path / "missing.joblib")
    predict.reset_cache()
    out = predict.predict_next_correct(FEATURES)
    assert out["is_fallback"] is True
    assert out["model_id"] == "baseline_formula"
    assert out["probability"] == 0.72
    assert out["contributions"][0]["feature"] == "baseline_mastery"
    assert set(out) == {"probability", "model_id", "model_name", "contributions", "is_fallback"}


def test_predict_uses_trained_model_with_contributions(trained, monkeypatch):
    out_dir, metrics = trained
    monkeypatch.setattr(predict, "MODEL_PATH", out_dir / "model.joblib")
    predict.reset_cache()
    out = predict.predict_next_correct(FEATURES)
    assert out["is_fallback"] is False
    assert out["model_id"] == metrics["best_model_id"]
    assert 0.0 <= out["probability"] <= 1.0
    assert {c["feature"] for c in out["contributions"]} == set(FEATURE_COLUMNS)
    weak = predict.predict_next_correct(
        {**FEATURES, "baseline_mastery": 0.2, "prior_accuracy_topic": 0.1}
    )
    assert weak["probability"] < out["probability"]
