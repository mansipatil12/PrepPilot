"""The Model Lab report and per-topic predictions (docs/AI_CONCEPTS_PLAN.md §5.2, §5.3)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DatasetSummary(BaseModel):
    rows: int
    students: int
    synthetic_rows: int
    real_rows: int
    train_students: int
    test_students: int
    positive_rate: float


class ClassificationMetrics(BaseModel):
    accuracy: float
    precision: float
    recall: float
    f1: float
    roc_auc: float | None = None


class CrossValidation(BaseModel):
    k: int
    f1_mean: float
    f1_std: float


class FeatureValue(BaseModel):
    feature: str
    value: float


class LearningCurvePoint(BaseModel):
    train_size: int
    train_f1: float
    val_f1: float


class ModelEntry(BaseModel):
    id: str = Field(description="baseline_formula | logistic_regression | decision_tree | mlp")
    name: str
    kind: Literal["baseline", "ml"]
    description: str
    metrics: ClassificationMetrics
    cv: CrossValidation | None = None
    confusion_matrix: list[list[int]] = Field(description="[[TN, FP], [FN, TP]]")
    feature_importance: list[FeatureValue] = []
    learning_curve: list[LearningCurvePoint] = []


class FairnessRow(BaseModel):
    group: str
    n: int
    accuracy: float
    f1: float


class ModelReport(BaseModel):
    generated_at: datetime
    dataset: DatasetSummary
    models: list[ModelEntry]
    best_model_id: str
    fairness: list[FairnessRow] = []
    notes: list[str] = []


class TopicPrediction(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    subject_id: uuid.UUID
    subject_name: str
    status: Literal["predicted", "not_enough_data"]
    graded_answers: int
    # Chance of answering the next (medium-difficulty) question right; None without data.
    probability: float | None
    model_id: str | None
    model_name: str | None
    is_fallback: bool | None
    # Top 3 factors by size; a positive value raises the chance, a negative one lowers it.
    contributions: list[FeatureValue]
    explanation: str


class PredictionsOut(BaseModel):
    topics: list[TopicPrediction]
    note: str
