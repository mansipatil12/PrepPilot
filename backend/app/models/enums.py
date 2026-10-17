from enum import StrEnum

from sqlalchemy import Enum as SAEnum


def str_enum(enum_cls: type[StrEnum], length: int = 32) -> SAEnum:
    """Store enums as VARCHAR + CHECK constraint (portable, easy to extend in migrations)."""
    return SAEnum(
        enum_cls,
        native_enum=False,
        create_constraint=True,
        length=length,
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
    )


class TopicStatus(StrEnum):
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class QuestionSource(StrEnum):
    SEEDED = "seeded"  # Curated bank shipped with the app.
    GENERATED = "generated"  # Produced by an LLM; never presented as a past paper question.
    VERIFIED_PYQ = "verified_pyq"  # From an authorised, verified past-paper dataset.
    PAST_PAPER = (
        "past_paper"  # Entered by the student from a past paper; not independently verified.
    )


class AssessmentKind(StrEnum):
    DIAGNOSTIC = "diagnostic"
    QUIZ = "quiz"
    RECALL = "recall"  # spaced-revision recall quiz
    CHECKPOINT = "checkpoint"  # during a video learning session
    FOLLOWUP = "followup"  # after the screen-free part of a learning session
    RESCUE = "rescue"  # questions inside a short rescue session
    MOCK = "mock"  # timed mock test


class AssessmentStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"


class ActivityType(StrEnum):
    WATCH_VIDEO = "watch_video"
    READ = "read"
    HANDWRITTEN_NOTES = "handwritten_notes"
    ACTIVE_RECALL = "active_recall"
    PRACTICE_QUESTIONS = "practice_questions"
    REVISE = "revise"
    QUIZ = "quiz"
    REVIEW_MISTAKES = "review_mistakes"


class TaskStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    MISSED = "missed"  # still pending after its day passed


class ActivityEventType(StrEnum):
    TASK_COMPLETED = "task_completed"
    TASK_SKIPPED = "task_skipped"
    TASK_RESCHEDULED = "task_rescheduled"
    PLAN_GENERATED = "plan_generated"
    ASSESSMENT_SUBMITTED = "assessment_submitted"
    AVAILABILITY_CHANGED = "availability_changed"
    TASK_MISSED = "task_missed"
    PLAN_ADAPTED = "plan_adapted"
    REVISION_RECORDED = "revision_recorded"
    RECOVERY_ACCEPTED = "recovery_accepted"
    RESCUE_COMPLETED = "rescue_completed"


class ConfidenceKind(StrEnum):
    SELF_RATING = "self_rating"  # "how well do you understand this topic?" (1–5)
    ANSWER_CONFIDENCE = "answer_confidence"  # derived from per-question "how sure?" (1–5)


class MistakeStatus(StrEnum):
    OPEN = "open"
    REVIEWED = "reviewed"  # student has looked at it; not yet confirmed by later performance
    RESOLVED = "resolved"  # reviewed and later answered correctly


class ErrorCategory(StrEnum):
    CONCEPTUAL = "conceptual"
    FORMULA_OR_METHOD = "formula_or_method"
    CALCULATION = "calculation"
    MISREAD_QUESTION = "misread_question"
    FORGOTTEN = "forgotten"
    CARELESS = "careless"


class MistakeEventType(StrEnum):
    ASSESSMENT_WRONG = "assessment_wrong"
    ASSESSMENT_CORRECT = "assessment_correct"
    REVIEWED = "reviewed"
    CATEGORIZED = "categorized"
    RETRY_CORRECT = "retry_correct"
    RETRY_WRONG = "retry_wrong"
    RESOLVED = "resolved"
    REOPENED = "reopened"


class PriorityBucket(StrEnum):
    NEEDS_ATTENTION = "needs_attention"
    MASTERED_NEEDS_REVISION = "mastered_needs_revision"
    DEFERRABLE = "deferrable"
    MAY_NOT_FIT = "may_not_fit"


class RecoveryMode(StrEnum):
    BALANCED = "balanced"
    MAX_ATTAINABLE = "max_attainable"


class DecisionStatus(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
