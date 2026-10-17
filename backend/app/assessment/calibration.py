"""Confidence-versus-performance calibration (SPEC §16). Transparent, deterministic rules.

"Claimed" understanding is the student's most recent confidence reading for the topic
(confidence answering questions, else their 1–5 self-rating). It is compared with assessed
mastery only when there is enough evidence:

- OVERCONFIDENT:  claimed ≥ 4/5 but mastery < 45%   → reassess and do targeted practice.
- UNDERCONFIDENT: claimed ≤ 2/5 but mastery ≥ 70%   → a short validation check, not extra revision.
- ALIGNED:        otherwise.
- INSUFFICIENT_EVIDENCE: fewer than MIN_EVIDENCE graded answers — no conclusion is drawn.
- NOT_RATED:      the student hasn't given a rating or confidence.

Calibration never changes mastery; it only flags topics and explains why.
"""

from dataclasses import dataclass
from enum import StrEnum

from app.assessment.mastery import STRONG_FROM, WEAK_BELOW, MasteryEstimate

MIN_EVIDENCE = 3
HIGH_CLAIM = 4
LOW_CLAIM = 2


class CalibrationStatus(StrEnum):
    NOT_RATED = "not_rated"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    ALIGNED = "aligned"
    OVERCONFIDENT = "overconfident"
    UNDERCONFIDENT = "underconfident"


class CalibrationAction(StrEnum):
    NONE = "none"
    ASSESS = "assess"  # take a diagnostic/quiz so there's evidence at all
    REASSESS = "reassess"  # reassess + targeted practice
    VALIDATE = "validate"  # short validation check instead of extensive revision


@dataclass(frozen=True)
class Calibration:
    status: CalibrationStatus
    action: CalibrationAction
    claimed: int | None  # 1–5
    message: str


def calibrate(claimed: int | None, estimate: MasteryEstimate) -> Calibration:
    if claimed is None:
        if estimate.evidence_count == 0:
            return Calibration(
                CalibrationStatus.NOT_RATED,
                CalibrationAction.ASSESS,
                None,
                "Not rated or assessed yet.",
            )
        return Calibration(
            CalibrationStatus.NOT_RATED,
            CalibrationAction.NONE,
            None,
            "You haven't rated this topic.",
        )
    if estimate.value is None or estimate.evidence_count < MIN_EVIDENCE:
        n = estimate.evidence_count
        return Calibration(
            CalibrationStatus.INSUFFICIENT_EVIDENCE,
            CalibrationAction.ASSESS,
            claimed,
            f"You rated this {claimed}/5, but there {'is' if n == 1 else 'are'} only {n} graded "
            f"answer{'s' * (n != 1)} so far — not enough to compare yet.",
        )
    pct = f"{estimate.value:.0%}"
    if claimed >= HIGH_CLAIM and estimate.value < WEAK_BELOW:
        return Calibration(
            CalibrationStatus.OVERCONFIDENT,
            CalibrationAction.REASSESS,
            claimed,
            f"You rated this {claimed}/5, but your answers put mastery at {pct} across "
            f"{estimate.evidence_count} questions. Worth reassessing with targeted practice.",
        )
    if claimed <= LOW_CLAIM and estimate.value >= STRONG_FROM:
        return Calibration(
            CalibrationStatus.UNDERCONFIDENT,
            CalibrationAction.VALIDATE,
            claimed,
            f"You rated this {claimed}/5, but you've done well ({pct} across "
            f"{estimate.evidence_count} questions). A short check should confirm it, rather "
            "than lots of extra revision.",
        )
    return Calibration(
        CalibrationStatus.ALIGNED,
        CalibrationAction.NONE,
        claimed,
        f"Your rating ({claimed}/5) matches your results ({pct}).",
    )


def confidence_to_rating(confidence: int) -> int:
    """Map per-question confidence (1 guessing, 2 fairly sure, 3 certain) to the 1–5 scale."""
    return {1: 1, 2: 3, 3: 5}[confidence]
