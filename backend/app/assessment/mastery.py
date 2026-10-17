"""Deterministic mastery estimation from graded answers.

Model: a difficulty-weighted Beta-Bernoulli estimate,

    mastery = (weighted_correct + PRIOR_CORRECT) / (weighted_total + PRIOR_CORRECT + PRIOR_WRONG)

The prior pulls small samples toward 0.5, so a single easy correct answer can't produce a high
score (SPEC §8). Harder questions carry more weight in both directions. Self-reported
understanding is intentionally not an input (SPEC §1).

Assumptions / limitations:
- All evidence counts equally regardless of age (recency is handled in Milestone 2).
- Multiple-choice guessing isn't modelled beyond the prior.
"""

from dataclasses import dataclass
from enum import StrEnum

DIFFICULTY_WEIGHT = {1: 0.75, 2: 1.0, 3: 1.25}
PRIOR_CORRECT = 1.0
PRIOR_WRONG = 1.0
# Fewer graded answers than this → the estimate is shown as provisional.
MIN_CONFIDENT_EVIDENCE = 4

WEAK_BELOW = 0.45
STRONG_FROM = 0.70


class MasteryBand(StrEnum):
    NOT_ASSESSED = "not_assessed"
    WEAK = "weak"
    DEVELOPING = "developing"
    STRONG = "strong"


@dataclass(frozen=True)
class Evidence:
    correct: bool
    difficulty: int  # 1–3


@dataclass(frozen=True)
class MasteryEstimate:
    value: float | None
    evidence_count: int
    band: MasteryBand
    provisional: bool


def band_for(value: float | None) -> MasteryBand:
    if value is None:
        return MasteryBand.NOT_ASSESSED
    if value < WEAK_BELOW:
        return MasteryBand.WEAK
    if value < STRONG_FROM:
        return MasteryBand.DEVELOPING
    return MasteryBand.STRONG


def estimate_mastery(evidence: list[Evidence]) -> MasteryEstimate:
    if not evidence:
        return MasteryEstimate(None, 0, MasteryBand.NOT_ASSESSED, provisional=True)
    weighted_correct = sum(DIFFICULTY_WEIGHT[e.difficulty] for e in evidence if e.correct)
    weighted_total = sum(DIFFICULTY_WEIGHT[e.difficulty] for e in evidence)
    value = (weighted_correct + PRIOR_CORRECT) / (weighted_total + PRIOR_CORRECT + PRIOR_WRONG)
    value = round(value, 4)
    return MasteryEstimate(
        value=value,
        evidence_count=len(evidence),
        band=band_for(value),
        provisional=len(evidence) < MIN_CONFIDENT_EVIDENCE,
    )
