"""Ask my notes: retrieval-augmented answers from the student's own materials, with citations
(syllabus Unit 7, Generative AI). See `app/services/notes_qa.py` and `app/rag/retrieval.py`."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.api.deps import CurrentUser, DbSession, enforce_rate_limit, get_owned_or_404
from app.core.security import FixedWindowRateLimiter
from app.models import StudyMaterial
from app.providers.registry import Providers, get_providers
from app.services import notes_qa

router = APIRouter(prefix="/notes", tags=["ask my notes"])
ProvidersDep = Annotated[Providers, Depends(get_providers)]

# Each question can cost up to two model calls, so limit them per student (in-process; README).
ASK_LIMIT_PER_MINUTE = 20
_ask_limiter = FixedWindowRateLimiter(ASK_LIMIT_PER_MINUTE, 60)


def get_ask_rate_limiter() -> FixedWindowRateLimiter:
    return _ask_limiter


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    material_ids: list[uuid.UUID] | None = Field(
        default=None, max_length=50, description="Only search these materials (default: all)."
    )
    compare_without_notes: bool = Field(
        default=False, description="Also answer with no notes, to show hallucination."
    )

    @field_validator("question")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if len(v) < 3:
            raise ValueError("Ask a question of at least 3 characters")
        return v


class CitationOut(BaseModel):
    id: str = Field(description='Source id used in the answer, e.g. "S1".')
    material_id: uuid.UUID
    filename: str
    page: int | None = Field(description="PDF page number; null for text/Markdown files.")
    section: str | None = Field(description="Nearest Markdown heading, for files without pages.")
    snippet: str
    score: float = Field(description="BM25 retrieval score.")


class RetrievedChunkOut(BaseModel):
    id: str
    material_id: uuid.UUID
    filename: str
    page: int | None
    section: str | None
    chunk_index: int
    text: str
    score: float = Field(description="BM25 score (higher = more relevant).")
    matched_terms: list[str] = Field(description="Question words found in this chunk.")


class WithoutNotesOut(BaseModel):
    answer: str
    available: bool = Field(description="False when no model is configured or the call failed.")
    provider: str
    model: str | None
    is_mock: bool
    label: str
    error: str | None


class AskOut(BaseModel):
    question: str
    mode: Literal["grounded", "extractive", "not_found", "no_materials"] = Field(
        description='"grounded": AI answer from retrieved passages; "extractive": passages '
        "quoted verbatim (no AI); otherwise nothing relevant was found."
    )
    answer: str
    covered: bool
    citations: list[CitationOut]
    retrieval: list[RetrievedChunkOut] = Field(description="Top-k chunks with BM25 scores.")
    query_terms: list[str] = Field(description="Question words after tokenising/stopwords.")
    materials_searched: int
    chunks_searched: int
    dropped_citations: list[str] = Field(description="Invalid citations removed from the answer.")
    without_notes: WithoutNotesOut | None
    provider: str
    model: str | None
    is_mock: bool
    ai_generated: bool
    labels: list[str]


@router.post("/ask", response_model=AskOut)
def ask_notes(
    body: AskIn,
    user: CurrentUser,
    db: DbSession,
    providers: ProvidersDep,
    limiter: Annotated[FixedWindowRateLimiter, Depends(get_ask_rate_limiter)],
):
    """Answer a question from your own uploaded notes, citing the passages used.

    Retrieval is BM25 over chunks of your materials. With an AI model configured the answer is
    generated from the retrieved passages only; without one, the best passages are quoted. Set
    `compare_without_notes` to also see the model's answer with no notes (hallucination demo).
    """
    enforce_rate_limit(limiter, f"notes-ask:{user.id}")
    ids = list(dict.fromkeys(body.material_ids or []))
    for material_id in ids:
        get_owned_or_404(db, StudyMaterial, material_id, user)
    return notes_qa.ask(
        db,
        providers.llm,
        user.id,
        body.question,
        material_ids=ids or None,
        compare_without_notes=body.compare_without_notes,
    )
