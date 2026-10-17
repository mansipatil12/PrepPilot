"""Deterministic mastery estimation from graded answers (SPEC §4, §8, §16).

Model ("beta-recency-v2"): a difficulty- and recency-weighted Beta-Bernoulli estimate,

    w_i     = DIFFICULTY_WEIGHT[difficulty_i] × 0.5 ** (age_days_i / HALF_LIFE_DAYS)
    mastery = (Σ w_i·correct_i + PRIOR_CORRECT) / (Σ w_i + PRIOR_CORRECT + PRIOR_WRONG)

- The prior pulls small samples toward 0.5, so a single easy correct answer can't produce a
  high score (SPEC §8).
- Harder questions carry more weight in both directions.
- Older answers fade with a 21-day half-life, so recent performance dominates.
- `uncertainty` is the half-width of an approximate 90% interval of the Beta posterior.
- `trend` compares accuracy on the most recent half of the answers with the older half.

Self-reported understanding is intentionally not an input (SPEC §1).

Assumptions / limitations:
- Multiple-choice guessing isn't modelled beyond the prior.
- Retries of questions the student has already seen explained are not used as evidence.
"""

import math
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

METHOD = "beta-recency-v2"
DIFFICULTY_WEIGHT = {1: 0.75, 2: 1.0, 3: 1.25}
PRIOR_CORRECT = 1.0
PRIOR_WRONG = 1.0
HALF_LIFE_DAYS = 21.0
# Fewer graded answers than this → the estimate is shown as provisional.
MIN_CONFIDENT_EVIDENCE = 4
# Minimum answers in each half before a trend is reported.
MIN_TREND_EVIDENCE = 3
TREND_THRESHOLD = 0.25

WEAK_BELOW = 0.45
STRONG_FROM = 0.70

PARAMETERS = {
    "difficulty_weight": DIFFICULTY_WEIGHT,
    "prior": [PRIOR_CORRECT, PRIOR_WRONG],
    "half_life_days": HALF_LIFE_DAYS,
    "min_confident_evidence": MIN_CONFIDENT_EVIDENCE,
    "bands": {"weak_below": WEAK_BELOW, "strong_from": STRONG_FROM},
}


class MasteryBand(StrEnum):
    NOT_ASSESSED = "not_assessed"
    WEAK = "weak"
    DEVELOPING = "developing"
    STRONG = "strong"


class Trend(StrEnum):
    IMPROVING = "improving"
    STABLE = "stable"
    DECLINING = "declining"


@dataclass(frozen=True)
class Evidence:
    correct: bool
    difficulty: int  # 1–3
    answered_at: datetime | None = None


@dataclass(frozen=True)
class MasteryEstimate:
    value: float | None
    evidence_count: int
    band: MasteryBand
    provisional: bool
    uncertainty: float | None = None
    trend: Trend | None = None
    weights: list[float] = field(default_factory=list, compare=False)


def band_for(value: float | None) -> MasteryBand:
    if value is None:
        return MasteryBand.NOT_ASSESSED
    if value < WEAK_BELOW:
        return MasteryBand.WEAK
    if value < STRONG_FROM:
        return MasteryBand.DEVELOPING
    return MasteryBand.STRONG


def recency_factor(answered_at: datetime | None, now: datetime | None) -> float:
    if answered_at is None or now is None:
        return 1.0
    age_days = max(0.0, (now - answered_at).total_seconds() / 86400)
    return 0.5 ** (age_days / HALF_LIFE_DAYS)


def _trend(evidence: list[Evidence]) -> Trend | None:
    if len(evidence) < 2 * MIN_TREND_EVIDENCE:
        return None
    ordered = sorted(evidence, key=lambda e: e.answered_at or datetime.min)
    half = len(ordered) // 2
    older = sum(e.correct for e in ordered[:half]) / half
    recent = sum(e.correct for e in ordered[half:]) / (len(ordered) - half)
    if recent - older >= TREND_THRESHOLD:
        return Trend.IMPROVING
    if older - recent >= TREND_THRESHOLD:
        return Trend.DECLINING
    return Trend.STABLE


def estimate_mastery(evidence: list[Evidence], now: datetime | None = None) -> MasteryEstimate:
    if not evidence:
        return MasteryEstimate(None, 0, MasteryBand.NOT_ASSESSED, provisional=True)
    if now is None:
        now = max((e.answered_at for e in evidence if e.answered_at), default=None)
    weights = [
        DIFFICULTY_WEIGHT[e.difficulty] * recency_factor(e.answered_at, now) for e in evidence
    ]
    a = sum(w for w, e in zip(weights, evidence, strict=True) if e.correct) + PRIOR_CORRECT
    b = sum(w for w, e in zip(weights, evidence, strict=True) if not e.correct) + PRIOR_WRONG
    value = round(a / (a + b), 4)
    std = math.sqrt(a * b / ((a + b) ** 2 * (a + b + 1)))
    return MasteryEstimate(
        value=value,
        evidence_count=len(evidence),
        band=band_for(value),
        provisional=len(evidence) < MIN_CONFIDENT_EVIDENCE,
        uncertainty=round(min(0.5, 1.645 * std), 4),
        trend=_trend(evidence),
        weights=[round(w, 4) for w in weights],
    )
