"""Import a syllabus from a CSV file (one topic per row).

Columns (header row required, names are case-insensitive, order doesn't matter):
`subject`, `chapter`, `topic` are required; `difficulty`, `weightage`, `estimated_minutes` and
`description` are optional. A blank subject or chapter cell repeats the one above it, so a sheet
laid out like a printed syllabus works as is. The whole file is checked first; if any row is
invalid nothing is saved and every problem is reported with its line number.
"""

import csv
import io
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Chapter, StudentProfile, Subject, Topic
from app.providers.llm import LLMProvider
from app.schemas.syllabus import CsvImportOut
from app.services.weightage_estimate import estimate_weightage

MAX_ROWS = 2000
MAX_REPORTED_ERRORS = 20

_ALIASES = {
    "subject": {"subject", "subjects"},
    "chapter": {"chapter", "chapters", "unit", "units"},
    "topic": {"topic", "topics"},
    "difficulty": {"difficulty", "level"},
    "weightage": {"weightage", "weightage_percent", "weight", "marks_weightage"},
    "estimated_minutes": {"estimated_minutes", "minutes", "time", "study_minutes"},
    "description": {"description", "notes", "details"},
}
_DIFFICULTY_WORDS = {"easy": 1, "medium": 2, "moderate": 2, "hard": 3, "difficult": 3}


@dataclass
class _Row:
    line: int
    subject: str
    chapter: str
    topic: str
    difficulty: int
    weightage: float | None
    minutes: int
    description: str | None


def _normalise_header(raw: str) -> str:
    key = raw.strip().lower().replace("%", "").replace("(", " ").replace(")", " ")
    return "_".join(key.split())


def _column_map(fieldnames: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    for raw in fieldnames:
        key = _normalise_header(raw)
        for canonical, names in _ALIASES.items():
            if key in names and canonical not in found:
                found[canonical] = raw
    return found


def _parse_difficulty(text: str) -> int:
    word = text.strip().lower()
    if word in _DIFFICULTY_WORDS:
        return _DIFFICULTY_WORDS[word]
    value = int(word)
    if not 1 <= value <= 3:
        raise ValueError
    return value


def parse_syllabus_csv(data: bytes) -> list[_Row]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise AppError(
            422, "invalid_csv", "The file isn't UTF-8 text. Save it as “CSV UTF-8” and try again."
        ) from None
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    columns = _column_map([f for f in (reader.fieldnames or []) if f])
    missing = [name for name in ("subject", "chapter", "topic") if name not in columns]
    if missing:
        raise AppError(
            422,
            "invalid_csv",
            f"The first row must be a header with the columns: subject, chapter, topic. "
            f"Missing: {', '.join(missing)}.",
        )

    def cell(record: dict, name: str) -> str:
        column = columns.get(name)
        return (record.get(column) or "").strip() if column else ""

    rows: list[_Row] = []
    errors: list[dict] = []
    subject = chapter = ""

    def fail(line: int, message: str) -> None:
        errors.append({"line": line, "message": message})

    for record in reader:
        line = reader.line_num
        if not any((v or "").strip() for v in record.values() if isinstance(v, str)):
            continue  # blank line
        if len(rows) >= MAX_ROWS:
            raise AppError(422, "invalid_csv", f"Please keep the file under {MAX_ROWS} topics.")
        new_subject = cell(record, "subject")
        new_chapter = cell(record, "chapter")
        if new_subject and new_subject != subject:
            chapter = ""  # a new subject starts a new chapter list
        subject = new_subject or subject
        chapter = new_chapter or chapter
        topic = cell(record, "topic")
        problems = len(errors)
        if not subject:
            fail(line, "Subject is empty.")
        elif len(subject) > 100:
            fail(line, "Subject is longer than 100 characters.")
        if not chapter:
            fail(line, "Chapter is empty.")
        elif len(chapter) > 150:
            fail(line, "Chapter is longer than 150 characters.")
        if not topic:
            fail(line, "Topic is empty.")
        elif len(topic) > 200:
            fail(line, "Topic is longer than 200 characters.")

        difficulty, weightage, minutes = 2, None, 60
        if text_value := cell(record, "difficulty"):
            try:
                difficulty = _parse_difficulty(text_value)
            except ValueError:
                fail(line, f"Difficulty “{text_value}” should be 1, 2, 3 or easy/medium/hard.")
        if text_value := cell(record, "weightage"):
            try:
                weightage = float(text_value.rstrip("%").strip())
                if not 0 <= weightage <= 100:
                    raise ValueError
            except ValueError:
                fail(line, f"Weightage “{text_value}” should be a number from 0 to 100.")
        if text_value := cell(record, "estimated_minutes"):
            try:
                minutes = int(float(text_value))
                if not 15 <= minutes <= 6000:
                    raise ValueError
            except ValueError:
                fail(line, f"Minutes “{text_value}” should be a number from 15 to 6000.")
        description = cell(record, "description") or None
        if description and len(description) > 5000:
            fail(line, "Description is longer than 5000 characters.")
        if len(errors) == problems:
            rows.append(
                _Row(line, subject, chapter, topic, difficulty, weightage, minutes, description)
            )

    if errors:
        shown = errors[:MAX_REPORTED_ERRORS]
        summary = "; ".join(f"line {e['line']}: {e['message']}" for e in shown[:3])
        more = f" (and {len(errors) - 3} more)" if len(errors) > 3 else ""
        raise AppError(
            422,
            "invalid_csv",
            f"Nothing was imported because of problems in the file. {summary}{more}",
            details=shown,
        )
    if not rows:
        raise AppError(422, "invalid_csv", "The file has a header but no topics.")
    return rows


def import_syllabus_csv(
    db: Session,
    user_id: uuid.UUID,
    data: bytes,
    llm: LLMProvider | None = None,
    estimate: bool = True,
) -> CsvImportOut:
    """Add the file's topics to the student's syllabus, reusing subjects/chapters that already
    exist by name (case-insensitive) and skipping topics that are already there. Topics without a
    weightage get an estimated one (see weightage_estimate) unless `estimate` is false."""
    rows = parse_syllabus_csv(data)

    subjects = {
        s.name.lower(): s for s in db.scalars(select(Subject).where(Subject.user_id == user_id))
    }
    chapters = {
        (c.subject_id, c.name.lower()): c
        for c in db.scalars(select(Chapter).where(Chapter.user_id == user_id))
    }
    topic_names = {
        (t.chapter_id, t.name.lower())
        for t in db.scalars(select(Topic).where(Topic.user_id == user_id))
    }
    next_subject = max((s.position for s in subjects.values()), default=-1) + 1
    chapter_count: dict[uuid.UUID, int] = {}
    topic_count: dict[uuid.UUID, int] = {}
    for c in chapters.values():
        chapter_count[c.subject_id] = max(chapter_count.get(c.subject_id, 0), c.position + 1)
    created = {"subjects": 0, "chapters": 0, "topics": 0, "skipped": 0}
    unweighted: list[tuple[str, str, Topic]] = []

    for row in rows:
        subject = subjects.get(row.subject.lower())
        if subject is None:
            subject = Subject(user_id=user_id, name=row.subject, position=next_subject)
            next_subject += 1
            db.add(subject)
            db.flush()
            subjects[row.subject.lower()] = subject
            created["subjects"] += 1
        chapter = chapters.get((subject.id, row.chapter.lower()))
        if chapter is None:
            chapter = Chapter(
                user_id=user_id,
                subject_id=subject.id,
                name=row.chapter,
                position=chapter_count.get(subject.id, 0),
            )
            chapter_count[subject.id] = chapter.position + 1
            db.add(chapter)
            db.flush()
            chapters[(subject.id, row.chapter.lower())] = chapter
            created["chapters"] += 1
        if (chapter.id, row.topic.lower()) in topic_names:
            created["skipped"] += 1
            continue
        if chapter.id not in topic_count:
            topic_count[chapter.id] = (
                db.scalar(
                    select(Topic.position)
                    .where(Topic.chapter_id == chapter.id)
                    .order_by(Topic.position.desc())
                    .limit(1)
                )
                or -1
            ) + 1
        topic = Topic(
            user_id=user_id,
            chapter_id=chapter.id,
            name=row.topic,
            description=row.description,
            difficulty=row.difficulty,
            weightage=row.weightage,
            estimated_minutes=row.minutes,
            position=topic_count[chapter.id],
        )
        db.add(topic)
        if row.weightage is None:
            unweighted.append((subject.name, chapter.name, topic))
        topic_count[chapter.id] += 1
        topic_names.add((chapter.id, row.topic.lower()))
        created["topics"] += 1

    estimated = (
        estimate_weightage(unweighted, llm, _exam_context(db, user_id))
        if llm and estimate
        else None
    )
    db.commit()
    return CsvImportOut(
        subjects_created=created["subjects"],
        chapters_created=created["chapters"],
        topics_created=created["topics"],
        topics_skipped=created["skipped"],
        weightage_estimated=estimated.updated if estimated else 0,
        weightage_method=estimated.method if estimated else None,
    )


def _exam_context(db: Session, user_id: uuid.UUID) -> str:
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))
    parts = [profile.exam_type, profile.board, profile.academic_level] if profile else []
    return ", ".join(p for p in parts if p) or "a school or entrance exam"
