"""Import every model here so Alembic and `Base.metadata` see all tables."""

from app.models.adaptive import (
    ConfidenceRecord,
    MasterySnapshot,
    MistakeEntry,
    MistakeReview,
    PrioritySnapshot,
    SchedulingWeights,
)
from app.models.assessment import AnswerOption, Assessment, AssessmentResponse, Question
from app.models.intelligence import (
    ReadinessSnapshot,
    RecallAttempt,
    RecoveryDecision,
    RescueSession,
    RevisionSchedule,
    RiskEvent,
)
from app.models.planning import PlanVersion, StudyActivityEvent, StudyPlan, StudyTask
from app.models.resources import (
    GeneratedContent,
    LearningResource,
    LearningSession,
    ResourceSearchCache,
    StudyMaterial,
    TopicResource,
)
from app.models.review import AccountabilityShare, WeeklyGoal, WeeklySummary
from app.models.student import AvailabilityException, AvailabilityWindow, Commitment, StudentProfile
from app.models.syllabus import Chapter, Exam, StudentTopicState, Subject, Topic, TopicPrerequisite
from app.models.user import User, UserSession

__all__ = [
    "AccountabilityShare",
    "WeeklyGoal",
    "WeeklySummary",
    "GeneratedContent",
    "LearningResource",
    "LearningSession",
    "ResourceSearchCache",
    "StudyMaterial",
    "TopicResource",
    "ReadinessSnapshot",
    "RecallAttempt",
    "RecoveryDecision",
    "RescueSession",
    "RevisionSchedule",
    "RiskEvent",
    "ConfidenceRecord",
    "MasterySnapshot",
    "MistakeEntry",
    "MistakeReview",
    "PrioritySnapshot",
    "SchedulingWeights",
    "AnswerOption",
    "Assessment",
    "AssessmentResponse",
    "AvailabilityException",
    "AvailabilityWindow",
    "Chapter",
    "Commitment",
    "Exam",
    "PlanVersion",
    "Question",
    "StudentProfile",
    "StudentTopicState",
    "StudyActivityEvent",
    "StudyPlan",
    "StudyTask",
    "Subject",
    "Topic",
    "TopicPrerequisite",
    "User",
    "UserSession",
]
