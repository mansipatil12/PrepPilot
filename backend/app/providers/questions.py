import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Self

from pydantic import BaseModel, Field, model_validator

from app.providers.base import Provenance

SEED_QUESTIONS_PATH = Path(__file__).resolve().parent.parent / "seed" / "questions.json"


class QuestionDraft(BaseModel):
    """A multiple-choice question before it is saved. Validated so bad AI output can't be stored."""

    topic_key: str
    stem: str = Field(min_length=1)
    options: list[str] = Field(min_length=2, max_length=6)
    correct_index: int = Field(ge=0)
    explanation: str
    difficulty: int = Field(ge=1, le=3)  # 1 = easy, 2 = medium, 3 = hard
    provenance: Provenance

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.correct_index >= len(self.options):
            raise ValueError("correct_index is out of range for options")
        if len({o.strip().lower() for o in self.options}) != len(self.options):
            raise ValueError("options must be distinct")
        return self


class QuestionProvider(ABC):
    name: str
    is_mock: bool

    @abstractmethod
    def get_questions(
        self, topic_key: str, *, count: int, difficulties: list[int] | None = None
    ) -> list[QuestionDraft]: ...


class SeededQuestionProvider(QuestionProvider):
    """Serves the curated question bank in `app/seed/questions.json`. Deterministic."""

    name = "seeded-questions"
    is_mock = False

    def __init__(self, path: Path = SEED_QUESTIONS_PATH):
        raw = json.loads(path.read_text())
        self._questions = [
            QuestionDraft(**q, provenance=Provenance.SEEDED) for q in raw["questions"]
        ]

    def get_questions(
        self, topic_key: str, *, count: int, difficulties: list[int] | None = None
    ) -> list[QuestionDraft]:
        matches = [
            q
            for q in self._questions
            if q.topic_key == topic_key and (difficulties is None or q.difficulty in difficulties)
        ]
        # Spread across difficulty levels rather than returning the first N.
        matches.sort(key=lambda q: q.difficulty)
        if len(matches) <= count:
            return matches
        step = len(matches) / count
        return [matches[int(i * step)] for i in range(count)]
