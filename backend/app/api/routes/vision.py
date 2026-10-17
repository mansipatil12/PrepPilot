"""Read my handwritten notes: OCR of a photo, with every computer-vision stage shown, and a
key-term coverage check (syllabus Unit 3, Making Machines See). See `app/vision/ocr.py`."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel, Field

from app.api.deps import AppSettings, CurrentUser, DbSession, enforce_rate_limit, get_owned_or_404
from app.core.errors import AppError
from app.core.security import FixedWindowRateLimiter
from app.models import Topic
from app.services import handwritten

router = APIRouter(prefix="/vision", tags=["vision"])

# OCR is CPU-heavy (about a second per photo), so limit it per student (in-process; README).
OCR_LIMIT_PER_MINUTE = 10
_ocr_limiter = FixedWindowRateLimiter(OCR_LIMIT_PER_MINUTE, 60)


def get_ocr_rate_limiter() -> FixedWindowRateLimiter:
    return _ocr_limiter


class VisionStageOut(BaseModel):
    key: Literal["original", "greyscale", "thresholded", "deskewed", "words"]
    cv_stage: Literal["acquisition", "preprocessing", "feature_extraction"] = Field(
        description="Which of the four computer-vision stages this image belongs to."
    )
    title: str
    explanation: str
    image_png_base64: str = Field(description="A small PNG preview (max 480 px wide), base64.")


class OcrWordOut(BaseModel):
    text: str
    confidence: float = Field(description="Tesseract's confidence in this word, 0-100.")
    line: int = Field(description="0-based line number, top to bottom.")
    low_confidence: bool


class KeyTermMatchOut(BaseModel):
    term: str
    source: str = Field(
        description='Where the term came from: "you", "topic name", "topic description", '
        '"revision pack (AI) · file", "revision pack (rule-based) · file" or '
        '"frequent words · file".'
    )
    score: float = Field(description="Best fuzzy-match similarity (0-1) in the recognised text.")
    matched_text: str | None = Field(description="The recognised words that matched, if covered.")


class VisionTopicRef(BaseModel):
    id: uuid.UUID
    name: str


class HandwrittenOut(BaseModel):
    stages: list[VisionStageOut]
    text: str = Field(description="Recognised text, one line per line of writing.")
    words: list[OcrWordOut]
    mean_confidence: float | None = Field(description="Average word confidence; null if none.")
    low_confidence_threshold: float
    skew_angle_degrees: float = Field(description="Rotation applied to level the writing.")
    image_width: int
    image_height: int
    topic: VisionTopicRef | None
    terms_from: Literal["typed", "topic", "none"]
    covered_terms: list[KeyTermMatchOut]
    missing_terms: list[KeyTermMatchOut]
    coverage: float | None = Field(description="Share of key terms covered; null with no terms.")
    match_threshold: float
    engine: str
    stored: bool = Field(description="True only if you chose to save the photo.")
    material_id: uuid.UUID | None = Field(description="The saved study material, if stored.")
    labels: list[str] = Field(description="Privacy and accuracy notes to show with the result.")


@router.post("/handwritten-notes", response_model=HandwrittenOut)
def read_handwritten_notes(
    user: CurrentUser,
    db: DbSession,
    settings: AppSettings,
    limiter: Annotated[FixedWindowRateLimiter, Depends(get_ocr_rate_limiter)],
    image: Annotated[UploadFile, File(description="A JPEG or PNG photo of your notes.")],
    topic_id: Annotated[uuid.UUID | None, Form()] = None,
    key_terms: Annotated[
        str | None,
        Form(max_length=4000, description="Your own key terms, separated by commas or lines."),
    ] = None,
    save_photo: Annotated[
        bool, Form(description="Keep the photo and its text as a study material.")
    ] = False,
):
    """Read a photo of handwritten notes and check which key terms of the topic you covered.

    Shows each computer-vision stage: acquisition (the photo), preprocessing (greyscale,
    threshold, deskew), feature extraction (word boxes and recognition by Tesseract) and
    analysis (fuzzy key-term matching). The photo isn't stored unless `save_photo` is true.
    Returns `ocr_unavailable` (503) if the server has no OCR engine installed.
    """
    topic = get_owned_or_404(db, Topic, topic_id, user) if topic_id else None
    enforce_rate_limit(limiter, f"vision-ocr:{user.id}")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = image.file.read(max_bytes + 1)  # read at most one byte over the limit
    if len(data) > max_bytes:
        raise AppError(413, "too_large", f"Photos can be up to {settings.max_upload_mb} MB")
    return handwritten.read_notes(
        db,
        user.id,
        data,
        image.filename or "handwritten-notes",
        topic,
        key_terms,
        save_photo,
    )
