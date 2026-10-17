"""Ask my notes: answer a question from the student's own uploaded materials, with citations.

Pipeline (retrieval is in `app/rag/retrieval.py`):

1. Load the student's readable materials (optionally only the ones they picked), chunk them
   and rank the chunks against the question with BM25. The top-k chunks are labelled
   S1, S2, … in rank order.
2. **Grounded answer** (a language model is configured): the prompt contains *only* those
   chunks, each labelled `[S1] (filename, p. N)`. The model must answer from them alone, cite
   them like [S1], and say "Your notes don't cover this" when they don't. Its output is
   validated: citations that don't refer to a retrieved chunk are dropped, never shown.
3. **Extractive answer** (no model configured, or the model call failed): the top passages are
   returned word for word. Nothing is generated, and the answer is labelled as an extract.
4. **Without notes** (optional, for the hallucination demo): the same question goes to the
   model with no notes at all. That answer is labelled as possibly confidently wrong.

If no chunk shares any word with the question, the model isn't called for the grounded answer:
the reply is simply that the notes don't cover it.
"""

import re
import uuid

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import StudyMaterial
from app.providers.base import ProviderError
from app.providers.llm import LLMProvider
from app.rag.retrieval import DEFAULT_TOP_K, Chunk, ScoredChunk, bm25_rank, chunks_for, tokenize

NOT_COVERED = "Your notes don't cover this."
EXTRACT_PASSAGES = 3
SNIPPET_CHARS = 280

LABEL_GROUNDED = "AI-generated from your notes. Check the cited passages."
LABEL_EXTRACTIVE = (
    "Extractive answer: no AI is configured, so these are the best-matching passages from your "
    "notes, quoted word for word. Nothing was generated."
)
LABEL_FALLBACK = (
    "The AI call failed, so these are the best-matching passages, quoted word for word."
)
LABEL_WITHOUT = "Answer without your notes, may be confidently wrong."


class GroundedAnswer(BaseModel):
    """What the model must return in grounded mode."""

    answer: str = Field(description="The answer, citing sources inline like [S1].")
    cited_source_ids: list[str] = Field(description='Source ids used, e.g. ["S1", "S3"].')
    covered: bool = Field(description="False if the sources don't contain the answer.")


GROUNDED_SYSTEM = (
    "You answer a student's question using ONLY the numbered sources from their own notes. "
    "Rules: (1) Use only facts stated in the sources; do not add outside knowledge. "
    "(2) Cite every claim with its source id in square brackets, like [S1] or [S1][S2]. "
    "(3) If the sources don't answer the question, set covered to false and answer exactly: "
    f'"{NOT_COVERED}" — optionally followed by one sentence on what the notes do cover. '
    "(4) Be concise and clear for a school student."
)

WITHOUT_SYSTEM = (
    "You are a study assistant. Answer the student's question concisely from your general "
    "knowledge."
)


def source_label(sid: str, chunk: Chunk) -> str:
    where = (
        f"p. {chunk.page}"
        if chunk.page is not None
        else (f'section "{chunk.section}"' if chunk.section else "no page numbers")
    )
    return f"[{sid}] ({chunk.filename}, {where})"


def build_grounded_prompt(question: str, sources: dict[str, ScoredChunk]) -> str:
    blocks = [f"{source_label(sid, s.chunk)}\n{s.chunk.text}" for sid, s in sources.items()]
    return (
        "Sources from the student's notes:\n\n"
        + "\n\n".join(blocks)
        + f"\n\nQuestion: {question}\n\nAnswer using only the sources above, with citations."
    )


_CITE = re.compile(r"\[(S\d+)\]")


def validate_citations(
    answer: GroundedAnswer, valid_ids: set[str]
) -> tuple[str, list[str], list[str]]:
    """Keep only citations that refer to retrieved chunks.

    Citations come from the model's list *and* from [Sx] markers in its text. Unknown ids are
    dropped from the list and their markers removed from the text.
    Returns (cleaned answer text, valid cited ids in first-seen order, dropped ids).
    """
    seen = list(dict.fromkeys([*answer.cited_source_ids, *_CITE.findall(answer.answer)]))
    cited = [sid for sid in seen if sid in valid_ids]
    dropped = [sid for sid in seen if sid not in valid_ids]
    text = _CITE.sub(lambda m: m.group(0) if m.group(1) in valid_ids else "", answer.answer)
    text = re.sub(r"[ \t]{2,}", " ", text).strip()
    return text, cited, dropped


def _snippet(text: str) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= SNIPPET_CHARS else flat[: SNIPPET_CHARS - 1].rstrip() + "…"


def _chunk_out(sid: str, s: ScoredChunk) -> dict:
    c = s.chunk
    return {
        "id": sid,
        "material_id": c.material_id,
        "filename": c.filename,
        "page": c.page,
        "section": c.section,
        "chunk_index": c.index,
        "text": c.text,
        "score": s.score,
        "matched_terms": s.matched_terms,
    }


def _citation_out(sid: str, s: ScoredChunk) -> dict:
    c = s.chunk
    return {
        "id": sid,
        "material_id": c.material_id,
        "filename": c.filename,
        "page": c.page,
        "section": c.section,
        "snippet": _snippet(c.text),
        "score": s.score,
    }


def _materials(
    db: Session, user_id: uuid.UUID, material_ids: list[uuid.UUID] | None
) -> list[StudyMaterial]:
    query = select(StudyMaterial).where(
        StudyMaterial.user_id == user_id, StudyMaterial.extraction_status == "ok"
    )
    if material_ids:
        query = query.where(StudyMaterial.id.in_(material_ids))
    return list(db.scalars(query.order_by(StudyMaterial.created_at)))


def _without_notes(llm: LLMProvider, question: str) -> dict:
    if llm.is_mock:
        return {
            "answer": (
                "No AI is configured, so there is no answer without your notes to compare. With "
                "a language model, this side shows what it says from memory alone: fluent, but "
                "it can be confidently wrong about things only your notes contain."
            ),
            "available": False,
            "provider": llm.name,
            "model": None,
            "is_mock": True,
            "label": LABEL_WITHOUT,
            "error": None,
        }
    try:
        completion = llm.complete(question, system=WITHOUT_SYSTEM, max_tokens=1024)
        return {
            "answer": completion.text.strip(),
            "available": True,
            "provider": completion.provider,
            "model": completion.model,
            "is_mock": False,
            "label": LABEL_WITHOUT,
            "error": None,
        }
    except ProviderError as exc:
        return {
            "answer": "The AI call failed, so there is no answer without your notes this time.",
            "available": False,
            "provider": llm.name,
            "model": None,
            "is_mock": False,
            "label": LABEL_WITHOUT,
            "error": exc.reason,
        }


def ask(
    db: Session,
    llm: LLMProvider,
    user_id: uuid.UUID,
    question: str,
    material_ids: list[uuid.UUID] | None = None,
    compare_without_notes: bool = False,
    top_k: int = DEFAULT_TOP_K,
) -> dict:
    """Answer `question` from the student's notes. Callers must check ownership of
    `material_ids` first; this only ever reads materials belonging to `user_id`."""
    materials = _materials(db, user_id, material_ids)
    chunks = [
        c for m in materials for c in chunks_for(m.id, m.filename, m.extracted_text or "", m.pages)
    ]
    ranked = bm25_rank(question, chunks, top_k)
    sources = {f"S{i}": s for i, s in enumerate(ranked, start=1)}
    labels: list[str] = []
    dropped: list[str] = []

    if not materials:
        mode, answer, covered, cited = "no_materials", NOT_COVERED, False, []
        labels.append("You have no readable notes yet (or none selected). Upload some first.")
    elif not ranked:
        mode, answer, covered, cited = "not_found", NOT_COVERED, False, []
        labels.append("No passage in your notes shares a keyword with the question.")
    else:
        mode = "grounded" if not llm.is_mock else "extractive"
        answer, covered, cited = "", False, []
        if not llm.is_mock:
            try:
                result = llm.complete_structured(
                    build_grounded_prompt(question, sources), GroundedAnswer, system=GROUNDED_SYSTEM
                )
                answer, cited, dropped = validate_citations(result, set(sources))
                covered = result.covered and bool(cited)
                if not covered and not answer:
                    answer = NOT_COVERED
                labels.append(LABEL_GROUNDED)
                if dropped:
                    labels.append(
                        f"Removed {len(dropped)} citation(s) that didn't match a retrieved "
                        "passage: " + ", ".join(dropped) + "."
                    )
                if result.covered and not cited:
                    labels.append(
                        "The answer cited no valid passage, so it's marked as not covered."
                    )
            except ProviderError as exc:
                mode = "extractive"
                labels.append(f"{LABEL_FALLBACK} ({exc.reason})")
        else:
            labels.append(LABEL_EXTRACTIVE)
        if mode == "extractive":
            cited = list(sources)[:EXTRACT_PASSAGES]
            answer = "\n\n".join(f"[{sid}] {sources[sid].chunk.text}" for sid in cited)
            covered = True
            labels.append(
                "Here “covered” only means matching passages were found; read them to check they "
                "really answer the question."
            )

    without = _without_notes(llm, question) if compare_without_notes else None
    return {
        "question": question,
        "mode": mode,
        "answer": answer,
        "covered": covered,
        "citations": [_citation_out(sid, sources[sid]) for sid in cited],
        "retrieval": [_chunk_out(sid, s) for sid, s in sources.items()],
        "query_terms": list(dict.fromkeys(tokenize(question))),
        "materials_searched": len(materials),
        "chunks_searched": len(chunks),
        "dropped_citations": dropped,
        "without_notes": without,
        "provider": llm.name if mode == "grounded" else "extractive",
        "model": llm.model if mode == "grounded" else None,
        "is_mock": llm.is_mock,
        "ai_generated": mode == "grounded",
        "labels": labels,
    }
