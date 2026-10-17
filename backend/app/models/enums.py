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
    VERIFIED_PYQ = "verified_pyq"  # Verified previous-year question with source metadata.


class AssessmentKind(StrEnum):
    DIAGNOSTIC = "diagnostic"
    QUIZ = "quiz"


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


class ActivityEventType(StrEnum):
    TASK_COMPLETED = "task_completed"
    TASK_SKIPPED = "task_skipped"
    TASK_RESCHEDULED = "task_rescheduled"
    PLAN_GENERATED = "plan_generated"
    ASSESSMENT_SUBMITTED = "assessment_submitted"
    AVAILABILITY_CHANGED = "availability_changed"
