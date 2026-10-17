"""Import every model here so Alembic and `Base.metadata` see all tables."""

from app.models.assessment import AnswerOption, Assessment, AssessmentResponse, Question
from app.models.planning import PlanVersion, StudyActivityEvent, StudyPlan, StudyTask
from app.models.student import AvailabilityException, AvailabilityWindow, Commitment, StudentProfile
from app.models.syllabus import Chapter, Exam, StudentTopicState, Subject, Topic, TopicPrerequisite
from app.models.user import User, UserSession

__all__ = [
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
