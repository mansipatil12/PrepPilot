"""LLM question generation. Every question is validated before saving and stored with source
GENERATED — never presented as a verified past-paper question (SPEC §14, §24)."""

import logging

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.models import AnswerOption, Question, Topic
from app.models.enums import QuestionSource
from app.providers.base import Provenance, ProviderError
from app.providers.llm import LLMProvider
from app.providers.questions import QuestionDraft

logger = logging.getLogger("app.question_gen")

SYSTEM = (
    "You write accurate multiple-choice practice questions for students. Each question has one "
    "unambiguously correct option, plausible distractors, and a short explanation of the answer. "
    "Only use facts you are confident are correct for the stated syllabus level."
)


class GenQuestion(BaseModel):
    stem: str
    options: list[str]
    correct_index: int
    explanation: str
    difficulty: int


class GenQuestionSet(BaseModel):
    questions: list[GenQuestion]


def generate_for_topic(
    db: Session,
    llm: LLMProvider,
    topic: Topic,
    count: int,
    level: str | None = None,
    source_text: str | None = None,
    source_ref: str | None = None,
) -> list[Question]:
    """Generate, validate and save up to `count` questions. Returns [] if the LLM is a mock or
    fails; invalid questions are dropped, not repaired."""
    if llm.is_mock:
        return []
    context = f"\n\nSource material:\n{source_text}" if source_text else ""
    prompt = (
        f"Write {count} multiple-choice questions (4 options each) on the topic "
        f"'{topic.name}'{f' for {level} students' if level else ''}."
        f"{f' Topic description: {topic.description}.' if topic.description else ''}"
        " Mix difficulties 1 (easy), 2 (medium), 3 (hard). correct_index is 0-based."
        f"{' Base every question only on the source material.' if source_text else ''}{context}"
    )
    try:
        result = llm.complete_structured(prompt, GenQuestionSet, system=SYSTEM)
    except ProviderError as exc:
        logger.warning("question generation failed", extra={"reason": exc.reason})
        return []
    saved = []
    for q in result.questions[:count]:
        try:
            draft = QuestionDraft(
                topic_key=str(topic.id),
                stem=q.stem,
                options=q.options,
                correct_index=q.correct_index,
                explanation=q.explanation,
                difficulty=min(3, max(1, q.difficulty)),
                provenance=Provenance.GENERATED,
            )
        except ValidationError:
            continue
        question = Question(
            user_id=topic.user_id,
            topic_id=topic.id,
            stem=draft.stem,
            explanation=draft.explanation,
            difficulty=draft.difficulty,
            source=QuestionSource.GENERATED,
            source_ref=source_ref or f"{llm.name}:{llm.model}",
            options=[
                AnswerOption(position=i, text=t, is_correct=i == draft.correct_index)
                for i, t in enumerate(draft.options)
            ],
        )
        db.add(question)
        saved.append(question)
    db.flush()
    return saved
