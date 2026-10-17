"""Subject readiness (SPEC §22). Three separate measures, never merged into one number:

- coverage:  share of the syllabus (by weightage) whose learning is completed.
- mastery:   weighted average assessed mastery over the topics that HAVE been assessed.
- readiness: weighted average over ALL topics of effective mastery, where effective mastery is
             assessed mastery discounted by forgetting risk (× (1 − 0.5 × risk)) and unassessed
             topics count as 0. It's a conservative "share of the syllabus you've demonstrated",
             not a probability of passing or a predicted score.

Weights: topic weightage; unknown weightage uses the median known weightage (equal weights if
none are known). The estimate is provisional when under 60% of the syllabus (by weight) has been
assessed, or there are fewer than 10 graded answers in the subject.
"""

from dataclasses import dataclass, field
from statistics import median

PROVISIONAL_ASSESSED_SHARE = 0.6
PROVISIONAL_MIN_EVIDENCE = 10
FORGETTING_DISCOUNT = 0.5


@dataclass
class TopicReadinessInput:
    id: str
    name: str
    weightage: float | None
    completed: bool
    mastery: float | None
    evidence_count: int
    forgetting_risk: float | None = None


@dataclass
class Readiness:
    coverage: float
    mastery: float | None
    readiness: float
    assessed_share: float
    provisional: bool
    evidence: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)


def subject_readiness(topics: list[TopicReadinessInput]) -> Readiness:
    if not topics:
        return Readiness(0.0, None, 0.0, 0.0, True, [], ["No topics in this subject."])
    known = [t.weightage for t in topics if t.weightage]
    fallback = median(known) if known else 1.0
    w = {t.id: (t.weightage if t.weightage else fallback) for t in topics}
    total = sum(w.values()) or 1.0

    assessed = [t for t in topics if t.mastery is not None]
    coverage = sum(w[t.id] for t in topics if t.completed) / total
    assessed_weight = sum(w[t.id] for t in assessed)
    assessed_share = assessed_weight / total
    mastery = (
        sum(w[t.id] * t.mastery for t in assessed) / assessed_weight if assessed_weight else None
    )
    effective = sum(
        w[t.id] * t.mastery * (1 - FORGETTING_DISCOUNT * (t.forgetting_risk or 0.0))
        for t in assessed
    )
    readiness = effective / total
    evidence_total = sum(t.evidence_count for t in topics)
    provisional = (
        assessed_share < PROVISIONAL_ASSESSED_SHARE or evidence_total < PROVISIONAL_MIN_EVIDENCE
    )

    evidence = [
        f"{sum(t.completed for t in topics)} of {len(topics)} topics completed",
        f"{len(assessed)} of {len(topics)} topics assessed ({evidence_total} graded answers)",
    ]
    if mastery is not None:
        evidence.append(f"Average assessed mastery {mastery:.0%}")
    at_risk = [t.name for t in assessed if (t.forgetting_risk or 0) >= 0.5]
    if at_risk:
        evidence.append(f"Due for revision: {', '.join(at_risk[:3])}")
    limitations = []
    if assessed_share < 1:
        limitations.append(
            f"{1 - assessed_share:.0%} of the syllabus (by weight) hasn't been assessed and counts "
            "as not yet demonstrated."
        )
    if not known:
        limitations.append("No topic weightages are known, so all topics count equally.")
    elif len(known) < len(topics):
        limitations.append("Topics with unknown weightage use the median known weightage.")
    if provisional:
        limitations.append("Provisional: there isn't enough assessment evidence yet.")
    return Readiness(
        coverage=round(coverage, 4),
        mastery=round(mastery, 4) if mastery is not None else None,
        readiness=round(readiness, 4),
        assessed_share=round(assessed_share, 4),
        provisional=provisional,
        evidence=evidence,
        limitations=limitations,
    )
