"""Estimate exam weightage for imported topics that came without one.

The LLM is asked only for each chapter's typical share of the subject's marks. That share is
spread evenly over the chapter's topics. If the LLM is unavailable, or its answer doesn't cover
every chapter, the subject falls back to an even split by topic count. Estimates are labelled
(`ai_estimate` / `even_split`) so they are never mistaken for official weightage, and editing a
topic's weightage clears the label.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from pydantic import BaseModel

from app.models import Topic
from app.providers.base import ProviderError
from app.providers.llm import LLMProvider

logger = logging.getLogger("app.weightage")

AI = "ai_estimate"
EVEN = "even_split"
MIN_WEIGHTAGE = 0.01  # the planner treats 0 as "unknown"

SYSTEM = (
    "You are an experienced exam-preparation teacher. You estimate how exam marks are usually "
    "distributed across the chapters of a subject, using what you know of the syllabus and past "
    "papers. Be realistic; chapters differ a lot in importance."
)


class ChapterShare(BaseModel):
    chapter: str
    share_percent: float


class SubjectShares(BaseModel):
    chapters: list[ChapterShare]


@dataclass
class Estimate:
    updated: int = 0
    method: str | None = None  # "ai", "even_split" or "mixed"


def _even_shares(counts: dict[str, int]) -> dict[str, float]:
    total = sum(counts.values())
    return {name: 100 * n / total for name, n in counts.items()}


def _ai_shares(
    llm: LLMProvider, subject: str, counts: dict[str, int], context: str
) -> dict[str, float] | None:
    # Free models are inconsistent, so give the answer one more try before falling back.
    for _attempt in range(2):
        if (shares := _ask(llm, subject, counts, context)) is not None:
            return shares
    return None


def _ask(
    llm: LLMProvider, subject: str, counts: dict[str, int], context: str
) -> dict[str, float] | None:
    chapters = "\n".join(f"- {name} ({n} topics)" for name, n in counts.items())
    prompt = (
        f"Exam: {context}\nSubject: {subject}\n\nChapters:\n{chapters}\n\n"
        "For each chapter, estimate its typical share of the subject's marks in this exam. "
        "Use each chapter name exactly as written above, include every chapter once, and make "
        "the shares add up to 100."
    )
    try:
        out = llm.complete_structured(prompt, SubjectShares, system=SYSTEM)
    except ProviderError as exc:
        logger.warning(
            "weightage estimate failed", extra={"subject": subject, "reason": exc.reason}
        )
        return None
    # Match names loosely (case, punctuation, "&" vs "and"); the model often reformats them.
    returned = {_key(c.chapter): max(c.share_percent, 0.0) for c in out.chapters}
    matched = {name: returned[_key(name)] for name in counts if _key(name) in returned}
    if len(matched) < 0.75 * len(counts) or sum(matched.values()) <= 0:
        logger.warning("weightage estimate did not cover the chapters", extra={"subject": subject})
        return None
    # A few chapters the model skipped get the average share rather than discarding the answer.
    average = sum(matched.values()) / len(matched)
    shares = {name: matched.get(name, average) for name in counts}
    total = sum(shares.values())
    return {name: 100 * share / total for name, share in shares.items()}


def _key(name: str) -> str:
    return "".join(ch for ch in name.lower().replace("&", "and") if ch.isalnum())


def estimate_weightage(
    topics: list[tuple[str, str, Topic]], llm: LLMProvider, context: str
) -> Estimate:
    """`topics` is (subject name, chapter name, topic) for topics with no weightage."""
    by_subject: dict[str, dict[str, list[Topic]]] = {}
    for subject, chapter, topic in topics:
        by_subject.setdefault(subject, {}).setdefault(chapter, []).append(topic)
    if not by_subject:
        return Estimate()

    def work(item):
        subject, chapters = item
        counts = {name: len(ts) for name, ts in chapters.items()}
        shares = None if llm.is_mock else _ai_shares(llm, subject, counts, context)
        return subject, shares

    with ThreadPoolExecutor(max_workers=min(4, len(by_subject))) as pool:
        results = dict(pool.map(work, by_subject.items()))

    methods: set[str] = set()
    updated = 0
    for subject, chapters in by_subject.items():
        shares = results[subject]
        source = AI if shares else EVEN
        methods.add("ai" if shares else "even_split")
        if shares is None:
            shares = _even_shares({name: len(ts) for name, ts in chapters.items()})
        for name, ts in chapters.items():
            each = max(round(shares[name] / len(ts), 2), MIN_WEIGHTAGE)
            for topic in ts:
                topic.weightage = each
                topic.weightage_source = source
                updated += 1
    return Estimate(updated, methods.pop() if len(methods) == 1 else "mixed")
