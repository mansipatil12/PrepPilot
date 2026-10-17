import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.assessment.mastery import MasteryBand
from app.models.enums import AssessmentKind, AssessmentStatus, QuestionSource


class DiagnosticCreate(BaseModel):
    subject_id: uuid.UUID
    topic_ids: list[uuid.UUID] | None = Field(
        default=None, description="Defaults to every topic in the subject."
    )
    questions_per_topic: int = Field(default=3, ge=1, le=5)


class OptionOut(BaseModel):
    id: uuid.UUID
    text: str


class QuestionOut(BaseModel):
    """A question as shown while the assessment is in progress — no answer key."""

    question_id: uuid.UUID
    position: int
    topic_id: uuid.UUID
    topic_name: str
    difficulty: int
    source: QuestionSource
    stem: str
    options: list[OptionOut]
    selected_option_id: uuid.UUID | None
    confidence: int | None = None


class AnswerIn(BaseModel):
    question_id: uuid.UUID
    option_id: uuid.UUID | None
    confidence: int | None = Field(
        default=None, ge=1, le=3, description="How sure: 1 guessing, 2 fairly sure, 3 certain."
    )
    time_spent_seconds: int | None = Field(
        default=None, ge=0, le=36000, description="Total seconds spent on this question so far."
    )


class SubmitIn(BaseModel):
    answers: list[AnswerIn] = Field(default_factory=list, max_length=200)


class QuestionReview(BaseModel):
    question_id: uuid.UUID
    selected_option_id: uuid.UUID | None
    correct_option_id: uuid.UUID
    is_correct: bool
    explanation: str


class TopicResult(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    answered: int
    correct: int
    total: int
    accuracy: float | None
    self_rating: int | None
    mastery_before: float | None
    mastery_after: float | None
    mastery_band: MasteryBand
    mastery_provisional: bool


class AssessmentResult(BaseModel):
    correct: int
    answered: int
    total: int
    score: float = Field(description="Correct answers ÷ all questions (unanswered count as wrong).")
    accuracy: float | None = Field(description="Correct ÷ answered.")
    topics: list[TopicResult]
    strengths: list[str]
    weaknesses: list[str]
    review: list[QuestionReview]


class SkippedTopic(BaseModel):
    id: uuid.UUID
    name: str


class AssessmentSummary(BaseModel):
    id: uuid.UUID
    kind: AssessmentKind
    status: AssessmentStatus
    title: str
    subject_id: uuid.UUID | None
    started_at: datetime
    submitted_at: datetime | None
    answered_count: int
    total_count: int
    correct_count: int | None


class PlanUpdate(BaseModel):
    """Set when submitting this assessment adapted the study plan."""

    version: int
    replan_from: str | None
    changes: str | None
    change_details: list[dict]


class AssessmentOut(AssessmentSummary):
    questions: list[QuestionOut]
    skipped_topics: list[SkippedTopic] = Field(default_factory=list)
    resumed: bool = False
    result: AssessmentResult | None = None
    plan_update: PlanUpdate | None = None
