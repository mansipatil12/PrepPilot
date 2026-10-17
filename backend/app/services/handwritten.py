"""Read my handwritten notes: photo → OCR → which of the topic's key terms the student covered
(syllabus Unit 3, Making Machines See). The vision pipeline is in `app/vision/ocr.py`.

Key terms, in order of preference:
1. the list the student typed (used on its own when given);
2. otherwise the topic: its name, short phrases from its description, key terms from revision
   packs made from its study materials, and, for materials with no pack yet, the rule-based
   frequent-term extract (`materials.extractive_pack`).

Privacy: the photo is processed in memory and thrown away. It is saved only when the student
ticks "save", and then as one of their own study materials (with the recognised text), which they
can delete at any time.
"""

import hashlib
import re
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import GeneratedContent, StudyMaterial, Topic
from app.services import materials as materials_svc
from app.vision import ocr

MAX_TERMS = 25
MAX_TYPED_TERMS = 50

STAGES = [
    (
        "original",
        "acquisition",
        "1. Acquisition",
        "Your photo as uploaded: to the computer, just a grid of coloured pixels.",
    ),
    (
        "greyscale",
        "preprocessing",
        "2. Greyscale, resize, denoise",
        "Colour is dropped (3 numbers per pixel become 1), the page is scaled to a standard width "
        "and camera grain is smoothed away.",
    ),
    (
        "thresholded",
        "preprocessing",
        "3. Adaptive threshold",
        "Every pixel becomes black (ink) or white (paper). The cut-off is worked out separately "
        "for each small area, so shadows don't hide your writing.",
    ),
    (
        "deskewed",
        "preprocessing",
        "4. Deskew",
        "The page is rotated until the lines of writing are level, which OCR needs.",
    ),
    (
        "words",
        "feature_extraction",
        "Feature extraction",
        "Tesseract finds each word's box (green = confident, orange = unsure) and its neural "
        "network reads the letters.",
    ),
]

LABELS = [
    "Privacy: your photo is processed in memory and not stored unless you choose to save it.",
    "Recognised by Tesseract OCR, which is trained mostly on printed text, so expect some "
    "mistakes in handwriting. Highlighted words are ones it was unsure about.",
    "Covered terms are found by fuzzy matching, so a term counts even with a small OCR error. "
    "This checks which words you wrote, not whether your explanation is correct.",
]


def parse_typed_terms(raw: str | None) -> list[str]:
    """Terms the student typed, separated by commas, semicolons or new lines."""
    if not raw:
        return []
    out: list[str] = []
    for part in re.split(r"[,;\n]", raw):
        term = " ".join(part.split())[:80]
        if term and term.lower() not in {t.lower() for t in out}:
            out.append(term)
    return out[:MAX_TYPED_TERMS]


def _description_phrases(description: str | None) -> list[str]:
    """Short phrases from a topic description: "Force, mass and acceleration; action–reaction"
    → ["Force", "mass", "acceleration", "action–reaction"]."""
    if not description:
        return []
    parts = re.split(r"[;,.:()]|\band\b", description)
    phrases = []
    for p in parts:
        p = " ".join(p.split())
        if 4 <= len(p) and len(p.split()) <= 4:
            phrases.append(p)
    return phrases


def topic_terms(db: Session, topic: Topic) -> list[tuple[str, str]]:
    """(term, source) pairs for a topic, best sources first, de-duplicated, capped."""
    pairs: list[tuple[str, str]] = [(topic.name, "topic name")]
    pairs += [(p, "topic description") for p in _description_phrases(topic.description)]

    materials = db.scalars(
        select(StudyMaterial)
        .where(StudyMaterial.topic_id == topic.id, StudyMaterial.user_id == topic.user_id)
        .order_by(StudyMaterial.created_at.desc())
    ).all()
    for m in materials:
        packs = db.scalars(
            select(GeneratedContent)
            .where(GeneratedContent.material_id == m.id)
            .order_by(GeneratedContent.created_at.desc())
        ).all()
        if packs:
            pack = packs[0]
            source = (
                f"revision pack (AI) · {m.filename}"
                if pack.provenance == "generated"
                else f"revision pack (rule-based) · {m.filename}"
            )
            terms = [k.get("term", "") for k in (pack.content or {}).get("key_terms", [])]
        elif m.extraction_status == "ok" and m.extracted_text:
            source = f"frequent words · {m.filename}"
            extract = materials_svc.extractive_pack(m.extracted_text)
            terms = [k["term"] for k in extract["key_terms"]]
        else:
            continue
        pairs += [(t, source) for t in terms if isinstance(t, str) and t.strip()]

    seen: set[str] = set()
    out = []
    for term, source in pairs:
        key = "".join(ocr.word_tokens(term))
        if key and key not in seen:
            seen.add(key)
            out.append((term.strip(), source))
    return out[:MAX_TERMS]


def _store(
    db: Session,
    user_id: uuid.UUID,
    topic: Topic | None,
    filename: str,
    data: bytes,
    content_type: str,
    text: str,
) -> StudyMaterial:
    settings = get_settings()
    ext = ".png" if content_type == "image/png" else ".jpg"
    folder = Path(settings.materials_dir) / str(user_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}{ext}"
    path.write_bytes(data)
    stem = Path(filename).stem[:200] or "handwritten-notes"
    material = StudyMaterial(
        user_id=user_id,
        topic_id=topic.id if topic else None,
        filename=f"{stem}{ext}",
        content_type=content_type,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        storage_path=str(path),
        extraction_status="ok" if text.strip() else "empty",
        extraction_error=None if text.strip() else "No text could be recognised in this photo.",
        extracted_text=text or None,
        pages=[],
    )
    db.add(material)
    db.commit()
    return material


def read_notes(
    db: Session,
    user_id: uuid.UUID,
    data: bytes,
    filename: str,
    topic: Topic | None,
    typed_terms: str | None,
    save_photo: bool,
) -> dict:
    settings = get_settings()
    result = ocr.run_pipeline(data, settings.max_upload_mb * 1024 * 1024, settings.tesseract_cmd)
    rec = result.recognition

    typed = parse_typed_terms(typed_terms)
    if typed:
        terms, terms_from = [(t, "you") for t in typed], "typed"
    elif topic is not None:
        terms, terms_from = topic_terms(db, topic), "topic"
    else:
        terms, terms_from = [], "none"
    matches = ocr.match_terms(rec.text, terms)
    covered = [m for m in matches if m.covered]
    missing = [m for m in matches if not m.covered]

    material = None
    if save_photo:
        material = _store(db, user_id, topic, filename, data, result.content_type, rec.text)

    return {
        "stages": [
            {
                "key": key,
                "cv_stage": cv_stage,
                "title": title,
                "explanation": explanation
                + (f" Rotated by {result.pre.skew_angle:+.1f}°." if key == "deskewed" else ""),
                "image_png_base64": result.previews[key],
            }
            for key, cv_stage, title, explanation in STAGES
        ],
        "text": rec.text,
        "words": [
            {
                "text": w.text,
                "confidence": w.confidence,
                "line": w.line,
                "low_confidence": w.confidence < ocr.LOW_CONFIDENCE,
            }
            for w in rec.words
        ],
        "mean_confidence": rec.mean_confidence,
        "low_confidence_threshold": ocr.LOW_CONFIDENCE,
        "skew_angle_degrees": result.pre.skew_angle,
        "image_width": result.original_size[0],
        "image_height": result.original_size[1],
        "topic": {"id": topic.id, "name": topic.name} if topic else None,
        "terms_from": terms_from,
        "covered_terms": [
            {"term": m.term, "source": m.source, "score": m.score, "matched_text": m.matched_text}
            for m in covered
        ],
        "missing_terms": [
            {"term": m.term, "source": m.source, "score": m.score, "matched_text": None}
            for m in missing
        ],
        "coverage": round(len(covered) / len(matches), 2) if matches else None,
        "match_threshold": ocr.MATCH_THRESHOLD,
        "engine": rec.engine,
        "stored": material is not None,
        "material_id": material.id if material else None,
        "labels": LABELS,
    }
