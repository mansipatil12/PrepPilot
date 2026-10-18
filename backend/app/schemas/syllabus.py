import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.assessment.calibration import CalibrationAction, CalibrationStatus
from app.assessment.mastery import MasteryBand
from app.models.enums import ConfidenceKind, PriorityBucket, TopicStatus
from app.schemas.common import LongText, Name100, Name150, Name200


class SubjectCreate(BaseModel):
    name: Name100
    position: int | None = None


class SubjectUpdate(BaseModel):
    name: Name100 | None = None
    position: int | None = None


class ChapterCreate(BaseModel):
    subject_id: uuid.UUID
    name: Name150
    position: int | None = None


class ChapterUpdate(BaseModel):
    name: Name150 | None = None
    position: int | None = None


class TopicCreate(BaseModel):
    chapter_id: uuid.UUID
    name: Name200
    description: LongText | None = None
    difficulty: int = Field(default=2, ge=1, le=3)
    weightage: float | None = Field(
        default=None, ge=0, le=100, description="Percent of exam marks; null means unknown."
    )
    estimated_minutes: int = Field(default=60, ge=15, le=6000)
    position: int | None = None
    self_rating: int | None = Field(default=None, ge=1, le=5)


class TopicUpdate(BaseModel):
    """Only fields present in the request change. Send `weightage: null` to mark it unknown."""

    name: Name200 | None = None
    description: LongText | None = None
    difficulty: int | None = Field(default=None, ge=1, le=3)
    weightage: float | None = Field(default=None, ge=0, le=100)
    estimated_minutes: int | None = Field(default=None, ge=15, le=6000)
    status: TopicStatus | None = None
    position: int | None = None
    self_rating: int | None = Field(default=None, ge=1, le=5)


class PrerequisitesIn(BaseModel):
    prerequisite_ids: list[uuid.UUID] = Field(max_length=50)


class CalibrationOut(BaseModel):
    status: CalibrationStatus
    action: CalibrationAction
    claimed: int | None
    message: str


class TopicOut(BaseModel):
    id: uuid.UUID
    chapter_id: uuid.UUID
    subject_id: uuid.UUID
    name: str
    description: str | None
    difficulty: int
    weightage: float | None
    weightage_source: str | None = None
    estimated_minutes: int
    status: TopicStatus
    position: int
    prerequisite_ids: list[uuid.UUID]
    question_count: int
    # Student knowledge — self-report and assessed mastery are reported separately.
    self_rating: int | None
    mastery: float | None
    mastery_band: MasteryBand
    mastery_provisional: bool
    evidence_count: int
    last_assessed_at: datetime | None
    mastery_uncertainty: float | None = None
    mastery_trend: str | None = None
    calibration: CalibrationOut
    open_mistakes: int = 0
    # From the current plan version's priority snapshot, if any.
    priority_score: float | None = None
    priority_bucket: PriorityBucket | None = None


class ChapterOut(BaseModel):
    id: uuid.UUID
    subject_id: uuid.UUID
    name: str
    position: int
    topics: list[TopicOut]


class ExamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject_id: uuid.UUID
    name: str
    exam_date: date
    notes: str | None


class SubjectOut(BaseModel):
    id: uuid.UUID
    name: str
    position: int
    next_exam: ExamOut | None
    chapters: list[ChapterOut]


class SyllabusOut(BaseModel):
    subjects: list[SubjectOut]


class SubjectSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    position: int


class ChapterSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject_id: uuid.UUID
    name: str
    position: int


class ExamCreate(BaseModel):
    subject_id: uuid.UUID
    name: Name150
    exam_date: date
    notes: LongText | None = None


class ExamUpdate(BaseModel):
    name: Name150 | None = None
    exam_date: date | None = None
    notes: LongText | None = None


class CsvImportOut(BaseModel):
    subjects_created: int
    chapters_created: int
    topics_created: int
    topics_skipped: int = Field(description="Topics already in the syllabus (same name).")
    weightage_estimated: int = Field(default=0, description="Topics given an estimated weightage.")
    weightage_method: str | None = Field(
        default=None, description="ai, even_split or mixed; null if nothing was estimated."
    )


class SampleImportOut(BaseModel):
    subjects_created: int
    topics_created: int
    questions_created: int
    skipped_subjects: list[str] = Field(
        description="Subjects that already existed by name and were left unchanged."
    )


class ConfidenceIn(BaseModel):
    value: int = Field(ge=1, le=5)
    kind: ConfidenceKind = ConfidenceKind.SELF_RATING


class EvidenceOut(BaseModel):
    answered_at: datetime | None
    assessment_id: uuid.UUID
    assessment_title: str
    question: str
    difficulty: int
    correct: bool
    confidence: int | None
    weight: float


class MasteryHistoryOut(BaseModel):
    computed_at: datetime
    mastery: float | None
    evidence_count: int
    uncertainty: float | None
    trigger: str


class ConfidenceHistoryOut(BaseModel):
    recorded_at: datetime
    kind: ConfidenceKind
    value: int


class MasteryDetailOut(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    mastery: float | None
    band: MasteryBand
    provisional: bool
    uncertainty: float | None
    trend: str | None
    evidence_count: int
    method: str
    parameters: dict
    calibration: CalibrationOut
    evidence: list[EvidenceOut]
    history: list[MasteryHistoryOut]
    confidence_history: list[ConfidenceHistoryOut]
