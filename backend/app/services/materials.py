"""Uploaded study materials → revision notes, flashcards, key terms, formulas, recall prompts and
practice questions (SPEC §25).

- Accepted: PDF, plain text and Markdown up to MAX_UPLOAD_MB. Type is checked by extension
  *and* content (PDFs must start with %PDF). Files are stored outside the web root under a
  random name; the original is always kept, even if extraction or generation fails.
- With an LLM configured, a structured "revision pack" is generated from the extracted text
  (up to `max_generation_chars`; anything beyond is reported as not used). Every item carries
  the source pages it came from when the model can attribute them; the pack is validated and
  labelled AI-generated. Practice questions are validated and saved with source GENERATED.
- Without an LLM (or if it fails) a rule-based extract is produced instead and labelled as such:
  leading sentences, definition-style sentences as flashcards, frequent terms, lines that look
  like formulas, and recall prompts. It never invents questions.
- Scanned PDFs: pages with no text layer are read by OCR (`app/vision/ocr.py`) when Tesseract is
  installed, for at most OCR_MAX_PAGES pages. Those pages are flagged `"ocr": true` and the file
  carries a note that OCR text may contain recognition errors.
"""

import hashlib
import io
import re
import uuid
from collections import Counter
from pathlib import Path

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models import GeneratedContent, StudyMaterial, Topic
from app.providers.base import ProviderError
from app.providers.llm import LLMProvider
from app.services import question_gen

ALLOWED = {".pdf": "application/pdf", ".txt": "text/plain", ".md": "text/markdown"}
MAX_STORED_TEXT = 500_000
STOP = set(
    "about above after again against also although among because been before being below between "
    "both could does doing during each either every from further have having here into itself "
    "just more most other ours over same should since some such than that their them then there "
    "these they this those through under until very were what when where which while whom whose "
    "will with within without would your which".split()
)


OCR_MAX_PAGES = 5  # OCR takes about a second a page, and runs during the upload request
OCR_MAX_IMAGES_PER_PAGE = 2


def _ocr_page(page) -> str:
    """Recognise the text in the scanned images of an image-only PDF page ("" on any failure)."""
    import numpy as np

    from app.vision import ocr

    texts = []
    try:
        images = list(page.images)[:OCR_MAX_IMAGES_PER_PAGE]
    except Exception:  # unsupported image encodings (e.g. JBIG2) or a malformed page
        return ""
    for img in images:
        try:
            pil = img.image
            if pil is None or pil.width * pil.height > ocr.MAX_PIXELS:
                continue
            gray = np.asarray(pil.convert("L"))
            rec = ocr.recognise(ocr.preprocess(gray).deskewed, get_settings().tesseract_cmd)
        except Exception:
            continue
        if rec.text.strip():
            texts.append(rec.text)
    return "\n".join(texts)


def _extract(path: Path, ext: str) -> tuple[str, list[dict], str | None]:
    """Return (text, page spans, error)."""
    try:
        if ext == ".pdf":
            from pypdf import PdfReader

            from app.vision import ocr

            reader = PdfReader(io.BytesIO(path.read_bytes()))
            text, pages = "", []
            ocr_budget = None  # checked lazily: only image-only pages need Tesseract
            for i, page in enumerate(reader.pages, start=1):
                start = len(text)
                page_text = page.extract_text() or ""
                used_ocr = False
                if not page_text.strip():
                    if ocr_budget is None:
                        available = ocr.tesseract_version(get_settings().tesseract_cmd)
                        ocr_budget = OCR_MAX_PAGES if available else 0
                    if ocr_budget > 0:
                        ocr_budget -= 1
                        page_text = _ocr_page(page)
                        used_ocr = bool(page_text.strip())
                text += page_text + "\n\n"
                span = {"page": i, "start": start, "end": len(text)}
                if used_ocr:
                    span["ocr"] = True
                pages.append(span)
            return text, pages, None
        text = path.read_bytes().decode("utf-8", errors="replace")
        return text, [], None
    except Exception as exc:  # malformed/encrypted files: keep the original, report the reason
        return "", [], f"{type(exc).__name__}: could not read text from this file"


def upload(
    db: Session, user_id: uuid.UUID, filename: str, data: bytes, topic: Topic | None
) -> StudyMaterial:
    settings = get_settings()
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED:
        raise AppError(415, "unsupported_type", "Upload a PDF, .txt or .md file")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise AppError(413, "too_large", f"Files can be up to {settings.max_upload_mb} MB")
    if not data:
        raise AppError(422, "empty_file", "That file is empty")
    if ext == ".pdf" and not data.startswith(b"%PDF"):
        raise AppError(415, "unsupported_type", "That file isn't a valid PDF")

    folder = Path(settings.materials_dir) / str(user_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}{ext}"
    path.write_bytes(data)
    text, pages, error = _extract(path, ext)
    text = text[:MAX_STORED_TEXT]
    status = "failed" if error else ("ok" if text.strip() else "empty")
    ocr_pages = [p["page"] for p in pages if p.get("ocr")]
    note = (
        f"Read by OCR (no text layer) on page{'s' if len(ocr_pages) > 1 else ''} "
        f"{', '.join(map(str, ocr_pages))}; that text may contain recognition errors."
        if ocr_pages and status == "ok"
        else None
    )
    material = StudyMaterial(
        user_id=user_id,
        topic_id=topic.id if topic else None,
        filename=Path(filename).name[:255],
        content_type=ALLOWED[ext],
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        storage_path=str(path),
        extraction_status=status,
        extraction_error=error
        or note
        or ("No text found (it may be a scanned image)." if status == "empty" else None),
        extracted_text=text or None,
        pages=pages,
    )
    db.add(material)
    db.commit()
    return material


# --- Generation -----------------------------------------------------------------------------


class NoteSection(BaseModel):
    heading: str
    points: list[str]
    source_pages: list[int]


class Flashcard(BaseModel):
    front: str
    back: str
    source_pages: list[int]


class KeyTerm(BaseModel):
    term: str
    definition: str
    source_pages: list[int]


class Formula(BaseModel):
    formula: str
    meaning: str
    source_pages: list[int]


class RevisionPack(BaseModel):
    notes: list[NoteSection]
    flashcards: list[Flashcard]
    key_terms: list[KeyTerm]
    formulas: list[Formula]
    recall_prompts: list[str]


SYSTEM = (
    "You turn a student's study material into revision aids. Use only what is in the material; "
    "do not add outside facts. For each item list the page numbers (from the [Page N] markers) it "
    "comes from, or an empty list if there are no markers. Keep wording concise and accurate."
)


def _paged_text(material: StudyMaterial, limit: int) -> tuple[str, bool]:
    text = material.extracted_text or ""
    if material.pages:
        parts = [
            f"[Page {p['page']}]\n{text[p['start'] : p['end']].strip()}" for p in material.pages
        ]
        text = "\n\n".join(parts)
    return text[:limit], len(text) > limit


def _sentences(text: str) -> list[str]:
    flat = re.sub(r"\s+", " ", text)
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", flat) if 25 <= len(s.strip()) <= 300]


def extractive_pack(text: str) -> dict:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if len(p.strip()) > 40]
    leads = []
    for p in paragraphs:
        first = _sentences(p)
        if first:
            leads.append(first[0])
        if len(leads) == 8:
            break
    definitions = [
        s
        for s in _sentences(text)
        if re.search(r"\b(is defined as|refers to|is called|is known as|means|is the)\b", s)
    ][:12]
    flashcards = []
    for s in definitions:
        m = re.match(
            r"(.{3,60}?)\s+(is defined as|refers to|is called|is known as|means|is the)\s+(.+)", s
        )
        if m:
            flashcards.append(
                {
                    "front": f"What {m.group(2)} {m.group(1).strip()}?"
                    if m.group(2) != "is the"
                    else f"What is {m.group(1).strip()}?",
                    "back": s,
                    "source_pages": [],
                }
            )
    words = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z-]{4,}", text)]
    common = [w for w, n in Counter(w for w in words if w not in STOP).most_common(15) if n >= 2]
    formulas = [
        line.strip()
        for line in text.splitlines()
        if "=" in line and re.search(r"[A-Za-z]", line) and len(line.strip()) <= 80
    ][:10]
    return {
        "notes": [{"heading": "Key sentences", "points": leads, "source_pages": []}]
        if leads
        else [],
        "flashcards": flashcards,
        "key_terms": [{"term": w, "definition": "", "source_pages": []} for w in common],
        "formulas": [{"formula": f, "meaning": "", "source_pages": []} for f in formulas],
        "recall_prompts": [f"Explain '{w}' in your own words." for w in common[:5]]
        + [f"Without looking, write down: {f}" for f in formulas[:3]],
    }


def generate(
    db: Session,
    llm: LLMProvider,
    material: StudyMaterial,
    level: str | None,
    question_count: int = 5,
) -> GeneratedContent:
    if material.extraction_status != "ok":
        raise AppError(
            422,
            "no_text",
            "No text could be read from this file, so nothing can be generated. The original "
            "file is still saved.",
        )
    settings = get_settings()
    text, truncated = _paged_text(material, settings.max_generation_chars)
    limitations = [
        "Made only from this file — it may not cover the whole official syllabus.",
    ]
    if any(p.get("ocr") for p in material.pages):
        limitations.append("Some pages were read by OCR, which can misread words.")
    if truncated:
        limitations.append(
            f"Only the first {settings.max_generation_chars:,} characters of the file were used."
        )
    topic = db.get(Topic, material.topic_id) if material.topic_id else None

    content, provenance, model, provider = None, "extractive", None, "rule-based"
    if not llm.is_mock:
        try:
            about = f"{level or 'a student'}{f', topic: {topic.name}' if topic else ''}"
            pack = llm.complete_structured(
                f"Study material for {about}:\n\n{text}\n\nCreate concise revision notes, "
                "8-15 flashcards, key terms with definitions, any formulas with their meaning, "
                "and 5 recall prompts.",
                RevisionPack,
                system=SYSTEM,
            )
            content = pack.model_dump()
            provenance, model, provider = "generated", llm.model, llm.name
        except ProviderError as exc:
            limitations.append(
                f"AI generation failed ({exc.reason}), so this is a rule-based extract instead."
            )
    else:
        limitations.append(
            "No AI is configured, so this is a rule-based extract: no practice questions, and "
            "terms come without definitions."
        )
    if content is None:
        content = extractive_pack(material.extracted_text or "")

    saved = 0
    if provenance == "generated" and topic is not None and question_count:
        saved = len(
            question_gen.generate_for_topic(
                db,
                llm,
                topic,
                question_count,
                level,
                source_text=text[:20_000],
                source_ref=f"material:{material.id}",
            )
        )
    elif provenance == "generated" and topic is None:
        limitations.append("Link the file to a topic to also generate practice questions.")

    record = GeneratedContent(
        user_id=material.user_id,
        material_id=material.id,
        topic_id=material.topic_id,
        provenance=provenance,
        provider=provider,
        model=model,
        content=content,
        limitations=limitations,
        questions_saved=saved,
    )
    db.add(record)
    db.commit()
    return record


def material_out(m: StudyMaterial, generated: list[GeneratedContent] | None = None) -> dict:
    return {
        "id": m.id,
        "topic_id": m.topic_id,
        "filename": m.filename,
        "content_type": m.content_type,
        "size_bytes": m.size_bytes,
        "extraction_status": m.extraction_status,
        "extraction_error": m.extraction_error,
        "extracted_chars": len(m.extracted_text or ""),
        "page_count": len(m.pages),
        "created_at": m.created_at,
        "generated": [
            {
                "id": g.id,
                "provenance": g.provenance,
                "provider": g.provider,
                "model": g.model,
                "content": g.content,
                "limitations": g.limitations,
                "questions_saved": g.questions_saved,
                "created_at": g.created_at,
            }
            for g in (generated or [])
        ],
    }
