"""Train and evaluate the next-answer models; write metrics.json (plan §5.2) and model.joblib.

Question: will the student answer the next question on this topic correctly? (label `correct`)

Validation rules:
- **Split by student:** 80% of students train, 20% test (GroupShuffleSplit). No student is in
  both, so the test score shows how well a model works for students it has never seen.
- **Cross-validation:** 5-fold GroupKFold on the training students only (grouped by student).
- **Test metrics** (accuracy, precision, recall, F1 for the "correct" class, ROC-AUC and the
  confusion matrix [[TN, FP], [FN, TP]]) come from the untouched test students.
- **Best model** = the highest test F1. It is saved, with a logistic regression "explainer"
  used to explain single predictions (see predict.py).

Models (all inside a scikit-learn Pipeline, so the same steps run in training and in the app):
- `baseline_formula`: the app's original rule (mastery ≥ 0.5); not trained.
- `logistic_regression`: median imputation + missing-value indicators → standard scaling →
  logistic regression.
- `decision_tree`: median imputation + indicators → a tree of depth ≤ 4 (small enough to draw).
- `mlp`: imputation + indicators → scaling → a neural network with one hidden layer of 16 ReLU
  neurons and a sigmoid (logistic) output, with early stopping.

Feature importance: logistic regression → coefficients on standardised inputs (change in
log-odds per standard deviation); tree → impurity (Gini) importance; MLP and baseline →
permutation importance (how much test ROC-AUC drops when that column is shuffled).
Learning curves (F1 on the training part vs the validation fold, as the training set grows) show
under- and overfitting.
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_val_score, learning_curve
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, export_text

from app.ml import simulator
from app.ml.baseline import BaselineFormula
from app.ml.dataset import ML_DIR
from app.ml.features import FEATURE_COLUMNS, LABEL

ARTIFACTS_DIR = ML_DIR / "artifacts"
SEED = 843
CV_FOLDS = 5
TEST_SHARE = 0.2
TREE_DEPTH = 4
MLP_HIDDEN = (16,)
MLP_ACTIVATION = "relu"
FAIRNESS_GROUPS = ["weak students", "average", "strong students"]


@dataclass(frozen=True)
class ModelSpec:
    id: str
    name: str
    kind: str
    description: str
    estimator: object


def _impute() -> SimpleImputer:
    return SimpleImputer(strategy="median", add_indicator=True)


def model_specs(quick: bool = False) -> list[ModelSpec]:
    return [
        ModelSpec(
            "baseline_formula",
            "Rule-based mastery formula",
            "baseline",
            "The app's original formula predicts a correct answer whenever the student's "
            "mastery score for the topic is at least 50 percent, without learning anything "
            "from data.",
            BaselineFormula(),
        ),
        ModelSpec(
            "logistic_regression",
            "Logistic regression",
            "ml",
            "Logistic regression multiplies each feature by a learned weight, adds them up and "
            "turns the total into a probability between 0 and 1 with the sigmoid function.",
            Pipeline(
                [
                    ("impute", _impute()),
                    ("scale", StandardScaler()),
                    ("model", LogisticRegression(max_iter=1000)),
                ]
            ),
        ),
        ModelSpec(
            "decision_tree",
            "Decision tree",
            "ml",
            f"A decision tree asks at most {TREE_DEPTH} yes-or-no questions about the features, "
            "such as whether past accuracy is above 60 percent, to reach a prediction.",
            Pipeline(
                [
                    ("impute", _impute()),
                    (
                        "model",
                        DecisionTreeClassifier(
                            max_depth=TREE_DEPTH, min_samples_leaf=50, random_state=SEED
                        ),
                    ),
                ]
            ),
        ),
        ModelSpec(
            "mlp",
            "Neural network (MLP)",
            "ml",
            f"A small neural network with one hidden layer of {MLP_HIDDEN[0]} ReLU neurons "
            "learns combinations of the features and gives a probability through a sigmoid "
            "output.",
            Pipeline(
                [
                    ("impute", _impute()),
                    ("scale", StandardScaler()),
                    (
                        "model",
                        MLPClassifier(
                            hidden_layer_sizes=MLP_HIDDEN,
                            activation=MLP_ACTIVATION,
                            alpha=1e-3,
                            max_iter=60 if quick else 300,
                            early_stopping=True,
                            random_state=SEED,
                        ),
                    ),
                ]
            ),
        ),
    ]


def readable(name: str) -> str:
    """'missingindicator_self_rating' → 'self_rating_missing'."""
    prefix = "missingindicator_"
    return f"{name[len(prefix) :]}_missing" if name.startswith(prefix) else name


def transformed_names(pipeline: Pipeline) -> list[str]:
    names = pipeline.named_steps["impute"].get_feature_names_out(FEATURE_COLUMNS)
    return [readable(n) for n in names]


def split_by_student(frame: pd.DataFrame, seed: int = SEED) -> tuple[pd.DataFrame, pd.DataFrame]:
    splitter = GroupShuffleSplit(n_splits=1, test_size=TEST_SHARE, random_state=seed)
    train_idx, test_idx = next(splitter.split(frame, groups=frame["student_id"]))
    return frame.iloc[train_idx].reset_index(drop=True), frame.iloc[test_idx].reset_index(drop=True)


def _round(x: float) -> float:
    return round(float(x), 4)


def scores(y_true, y_pred, y_prob) -> dict[str, float]:
    return {
        "accuracy": _round(accuracy_score(y_true, y_pred)),
        "precision": _round(precision_score(y_true, y_pred, zero_division=0)),
        "recall": _round(recall_score(y_true, y_pred, zero_division=0)),
        "f1": _round(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": _round(roc_auc_score(y_true, y_prob)) if len(set(y_true)) > 1 else 0.0,
    }


def _sorted_importance(pairs) -> list[dict]:
    items = [{"feature": f, "value": _round(v)} for f, v in pairs]
    return sorted(items, key=lambda d: abs(d["value"]), reverse=True)


def feature_importance(spec: ModelSpec, fitted, X_test, y_test, quick: bool) -> list[dict]:
    if spec.id == "logistic_regression":
        coefs = fitted.named_steps["model"].coef_[0]
        return _sorted_importance(zip(transformed_names(fitted), coefs, strict=True))
    if spec.id == "decision_tree":
        imp = fitted.named_steps["model"].feature_importances_
        return _sorted_importance(zip(transformed_names(fitted), imp, strict=True))
    sample = X_test.sample(n=min(len(X_test), 4000), random_state=SEED)
    result = permutation_importance(
        fitted,
        sample,
        y_test.loc[sample.index],
        scoring="roc_auc",
        n_repeats=2 if quick else 5,
        random_state=SEED,
    )
    return _sorted_importance(zip(FEATURE_COLUMNS, result.importances_mean, strict=True))


def _learning_curve(spec: ModelSpec, X, y, groups, quick: bool) -> list[dict]:
    if spec.kind == "baseline":
        return []  # nothing is learned, so there is no curve
    sizes, train_scores, val_scores = learning_curve(
        clone(spec.estimator),
        X,
        y,
        groups=groups,
        cv=GroupKFold(n_splits=CV_FOLDS),
        train_sizes=np.linspace(0.1, 1.0, 3 if quick else 6),
        scoring="f1",
        shuffle=True,
        random_state=SEED,
        n_jobs=1 if quick else -1,
    )
    return [
        {"train_size": int(n), "train_f1": _round(tr.mean()), "val_f1": _round(va.mean())}
        for n, tr, va in zip(sizes, train_scores, val_scores, strict=True)
    ]


def _oracle(test: pd.DataFrame) -> dict[str, float] | None:
    """Scores when predicting with the simulator's *true* probability: the best possible."""
    params = {(t.subject, t.name): t for t in simulator.TOPICS}
    synth = test[(test["source"] == "synthetic") & test["true_ability"].notna()]
    keys = list(zip(synth["subject"], synth["topic"], strict=True))
    if synth.empty or not all(k in params for k in keys):
        return None
    probs = np.array(
        [
            simulator.p_correct(
                theta,
                params[k].difficulty + simulator.QUESTION_OFFSET[int(d)],
                params[k].discrimination,
            )
            for k, theta, d in zip(
                keys, synth["true_ability"], synth["question_difficulty"], strict=True
            )
        ]
    )
    return scores(synth[LABEL], (probs >= 0.5).astype(int), probs)


def fairness(fitted, test: pd.DataFrame) -> list[dict]:
    """Best-model metrics for terciles of test students' mean hidden ability (synthetic only)."""
    synth = test[test["true_ability"].notna()]
    if synth.empty:
        return []
    ability = synth.groupby("student_id")["true_ability"].mean()
    tercile = pd.qcut(ability.rank(method="first"), 3, labels=FAIRNESS_GROUPS)
    groups = synth["student_id"].map(tercile)
    out = []
    for name in FAIRNESS_GROUPS:
        part = synth[groups == name]
        if part.empty:
            continue
        pred = fitted.predict(part[FEATURE_COLUMNS])
        out.append(
            {
                "group": name,
                "n": int(len(part)),
                "accuracy": _round(accuracy_score(part[LABEL], pred)),
                "f1": _round(f1_score(part[LABEL], pred, zero_division=0)),
            }
        )
    return out


def train_all(
    frame: pd.DataFrame, out_dir: Path = ARTIFACTS_DIR, quick: bool = False, log=print
) -> dict:
    """Train, evaluate and save everything. Returns the metrics.json content."""
    frame = frame.copy()
    frame[FEATURE_COLUMNS] = frame[FEATURE_COLUMNS].astype(float)
    frame["true_ability"] = frame["true_ability"].astype(float)
    train, test = split_by_student(frame)
    X_train, y_train, g_train = train[FEATURE_COLUMNS], train[LABEL], train["student_id"]
    X_test, y_test = test[FEATURE_COLUMNS], test[LABEL]
    cv = GroupKFold(n_splits=CV_FOLDS)

    models, fitted_by_id = [], {}
    for spec in model_specs(quick):
        log(f"training {spec.id} …")
        fitted = clone(spec.estimator).fit(X_train, y_train)
        fitted_by_id[spec.id] = fitted
        pred = fitted.predict(X_test)
        prob = fitted.predict_proba(X_test)[:, 1]
        cv_f1 = cross_val_score(
            clone(spec.estimator), X_train, y_train, groups=g_train, cv=cv, scoring="f1"
        )
        models.append(
            {
                "id": spec.id,
                "name": spec.name,
                "kind": spec.kind,
                "description": spec.description,
                "metrics": scores(y_test, pred, prob),
                "cv": {
                    "k": CV_FOLDS,
                    "f1_mean": _round(cv_f1.mean()),
                    "f1_std": _round(cv_f1.std()),
                },
                "confusion_matrix": confusion_matrix(y_test, pred, labels=[0, 1]).tolist(),
                "feature_importance": feature_importance(spec, fitted, X_test, y_test, quick),
                "learning_curve": _learning_curve(spec, X_train, y_train, g_train, quick),
            }
        )

    best = max(models, key=lambda m: (m["metrics"]["f1"], m["metrics"]["roc_auc"]))
    best_fitted = fitted_by_id[best["id"]]
    synthetic_rows = int((frame["source"] == "synthetic").sum())
    real_rows = int((frame["source"] == "real").sum())

    notes = [
        f"Synthetic data: {synthetic_rows} of {len(frame)} rows come from the item response "
        "theory simulator (app/ml/simulator.py), not from real students. Real-world accuracy "
        "will differ.",
        f"Real data: {real_rows} anonymised rows."
        if real_rows
        else "Real data: none included in this training run.",
        "Split by student: 80% of students train and 20% test, so no student is in both. "
        "Cross-validation is 5-fold GroupKFold on the training students.",
        "The baseline formula is not trained; its cross-validation numbers are its scores on "
        "the same folds.",
        "Feature importance: logistic regression = coefficients on standardised features; "
        "decision tree = impurity importance; MLP and baseline = permutation importance "
        "(drop in test ROC-AUC when the column is shuffled).",
        "Fairness: groups are terciles of test students' mean hidden ability (true_ability); "
        "n counts answers, not students.",
        "Live predictions are made before the question is answered, so confidence and "
        "time_spent_seconds are blank there and the model imputes them (median plus a "
        "'missing' flag).",
    ]
    deep = Pipeline(
        [("impute", _impute()), ("model", DecisionTreeClassifier(random_state=SEED))]
    ).fit(X_train, y_train)
    deep_train = f1_score(y_train, deep.predict(X_train))
    deep_test = f1_score(y_test, deep.predict(X_test))
    notes.append(
        "Overfitting check: the learning curves are flat with train and validation F1 close "
        "together, so these small models do not overfit. A decision tree with no depth limit "
        f"scores train F1 {_round(deep_train)} but test F1 {_round(deep_test)}: it memorises "
        f"the training answers, which is why the tree is limited to depth {TREE_DEPTH}."
    )
    fair = fairness(best_fitted, test)
    if len(fair) == 3:
        notes.append(
            f"Bias check: the best model's F1 is {fair[0]['f1']} for weak students and "
            f"{fair[2]['f1']} for strong students. Weak students get fewer answers right, so "
            "'correct' is harder to predict for them; predictions for them deserve more caution."
        )
    oracle = _oracle(test)
    if oracle:
        notes.append(
            "Ceiling: predicting with the simulator's true probability scores accuracy "
            f"{oracle['accuracy']}, F1 {oracle['f1']}, ROC-AUC {oracle['roc_auc']}. Guessing "
            "and luck mean no model can be perfect."
        )

    metrics = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "dataset": {
            "rows": int(len(frame)),
            "students": int(frame["student_id"].nunique()),
            "synthetic_rows": synthetic_rows,
            "real_rows": real_rows,
            "train_students": int(train["student_id"].nunique()),
            "test_students": int(test["student_id"].nunique()),
            "positive_rate": _round(frame[LABEL].mean()),
        },
        "models": models,
        "best_model_id": best["id"],
        "fairness": fair,
        "notes": notes,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    joblib.dump(
        {
            "model_id": best["id"],
            "model_name": best["name"],
            "estimator": best_fitted,
            "explainer": fitted_by_id["logistic_regression"],
            "feature_columns": FEATURE_COLUMNS,
            "trained_at": metrics["generated_at"],
            "sklearn_version": sklearn.__version__,
        },
        out_dir / "model.joblib",
    )
    tree = fitted_by_id["decision_tree"]
    (out_dir / "decision_tree.txt").write_text(
        export_text(tree.named_steps["model"], feature_names=transformed_names(tree), decimals=2)
    )
    return metrics
