"""The rule-based baseline, wrapped so it can be scored exactly like the trained models.

Rule: predict "correct" when `baseline_mastery` (the app's existing beta-recency-v2 estimate just
before the answer) is at least THRESHOLD. The mastery value itself is used as the probability,
which is what ROC-AUC needs. Nothing is learned: `fit` only records the class labels.
"""

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin

from app.ml.features import NO_HISTORY_MASTERY

THRESHOLD = 0.5


def baseline_probability(baseline_mastery: float | None) -> float:
    if baseline_mastery is None or (
        isinstance(baseline_mastery, float) and np.isnan(baseline_mastery)
    ):
        return NO_HISTORY_MASTERY
    return float(baseline_mastery)


class BaselineFormula(ClassifierMixin, BaseEstimator):
    def fit(self, X: pd.DataFrame, y=None):
        self.classes_ = np.array([0, 1])
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        p = pd.to_numeric(X["baseline_mastery"], errors="coerce").fillna(NO_HISTORY_MASTERY)
        p = p.to_numpy(dtype=float)
        return np.column_stack([1 - p, p])

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return (self.predict_proba(X)[:, 1] >= THRESHOLD).astype(int)
