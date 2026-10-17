"""Transparent topic-priority scoring (SPEC §6, §21).

score = Σ weight_i × factor_i / Σ weight_i, each factor normalised to 0–1:

- weightage:     topic weightage / highest known weightage in its subject. Unknown weightage
                 uses the subject's median known weightage (or 0.5 if none are known), and is
                 flagged so the explanation says so.
- knowledge_gap: 1 − mastery. Not-yet-assessed topics use 0.6 (a moderate gap).
- urgency:       1 / (1 + days_until_deadline / 7): 1.0 when due today, 0.5 at a week.
- difficulty:    (difficulty − 1) / 2.
- prerequisite:  number of topics depending on it / most dependents of any topic.
- time_needed:   estimated learning minutes / largest estimate among the topics (big topics
                 need to start earlier).
- mistakes:      unresolved mistake-notebook entries for the topic, capped at 3 → 1.0.
- forgetting_risk: from the spaced-revision schedule (0 for topics not yet in revision).

Weights are configurable per student (SchedulingWeights) and normalised by their sum.

Buckets (SPEC §21):
- may_not_fit:             the topic is in the plan's shortfall.
- mastered_needs_revision: strong assessed mastery but important (weightage factor ≥ 0.5).
- needs_attention:         score ≥ DEFER_BELOW.
- deferrable:              everything else.
"""

from dataclasses import asdict, dataclass, field
from datetime import date
from statistics import median

from app.assessment.mastery import MasteryBand, band_for
from app.models.enums import PriorityBucket

UNASSESSED_GAP = 0.6
MISTAKES_CAP = 3
DEFER_BELOW = 0.4
IMPORTANT_WEIGHTAGE = 0.5


@dataclass(frozen=True)
class PriorityWeights:
    weightage: float = 0.25
    knowledge_gap: float = 0.25
    urgency: float = 0.20
    difficulty: float = 0.05
    prerequisite: float = 0.10
    time_needed: float = 0.05
    mistakes: float = 0.10
    forgetting_risk: float = 0.05

    def as_dict(self) -> dict[str, float]:
        return asdict(self)


@dataclass
class TopicInput:
    id: str
    name: str
    subject_id: str
    subject_name: str
    difficulty: int
    weightage: float | None
    estimated_minutes: int
    mastery: float | None
    status: str = "not_started"
    prerequisite_ids: list[str] = field(default_factory=list)
    open_mistakes: int = 0
    forgetting_risk: float | None = None
    # (id, name) of prerequisites that are assessed and still weak.
    weak_prereqs: list[tuple[str, str]] = field(default_factory=list)


@dataclass(frozen=True)
class TopicPriority:
    score: float
    factors: dict[str, float]  # normalised factor values
    contributions: dict[str, float]  # weight × factor / Σ weights
    weightage_unknown: bool
    dependents: int
    days_until_deadline: int


def _weightage_scales(topics: list[TopicInput]) -> dict[str, tuple[float, float]]:
    """Per subject: (max known weightage, fallback weightage for unknown topics)."""
    by_subject: dict[str, list[float]] = {}
    for t in topics:
        by_subject.setdefault(t.subject_id, [])
        if t.weightage is not None:
            by_subject[t.subject_id].append(t.weightage)
    scales = {}
    for subject_id, values in by_subject.items():
        if values and max(values) > 0:
            scales[subject_id] = (max(values), median(values))
        else:
            scales[subject_id] = (0.0, 0.0)
    return scales


def score_topics(
    topics: list[TopicInput],
    deadlines: dict[str, date],  # subject_id → last day to study the subject
    today: date,
    weights: PriorityWeights | None = None,
) -> dict[str, TopicPriority]:
    weights = weights or PriorityWeights()
    scales = _weightage_scales(topics)
    dependents: dict[str, int] = {t.id: 0 for t in topics}
    for t in topics:
        for p in t.prerequisite_ids:
            if p in dependents:
                dependents[p] += 1
    max_dependents = max(dependents.values(), default=0)
    max_minutes = max((t.estimated_minutes for t in topics), default=1) or 1
    weight_map = weights.as_dict()
    total_weight = sum(weight_map.values()) or 1.0

    result: dict[str, TopicPriority] = {}
    for t in topics:
        max_w, fallback = scales[t.subject_id]
        unknown = t.weightage is None
        if max_w <= 0:
            weightage_factor = 0.5
        else:
            weightage_factor = (fallback if unknown else t.weightage) / max_w
        days = max(0, (deadlines[t.subject_id] - today).days) if t.subject_id in deadlines else 60
        factors = {
            "weightage": weightage_factor,
            "knowledge_gap": UNASSESSED_GAP if t.mastery is None else 1 - t.mastery,
            "urgency": 1 / (1 + days / 7),
            "difficulty": (t.difficulty - 1) / 2,
            "prerequisite": dependents[t.id] / max_dependents if max_dependents else 0.0,
            "time_needed": t.estimated_minutes / max_minutes,
            "mistakes": min(t.open_mistakes, MISTAKES_CAP) / MISTAKES_CAP,
            "forgetting_risk": t.forgetting_risk or 0.0,
        }
        contributions = {k: weight_map[k] * v / total_weight for k, v in factors.items()}
        result[t.id] = TopicPriority(
            score=round(min(1.0, max(0.0, sum(contributions.values()))), 4),
            factors=factors,
            contributions=contributions,
            weightage_unknown=unknown,
            dependents=dependents[t.id],
            days_until_deadline=days,
        )
    return result


def explain(topic: TopicInput, priority: TopicPriority, exam_date: date | None) -> str:
    """One-sentence, student-facing explanation of the main priority factors."""
    phrases: list[str] = []
    ranked = sorted(priority.contributions.items(), key=lambda kv: kv[1], reverse=True)
    for key, contribution in ranked:
        if len(phrases) == 3 or contribution < 0.03:
            break
        f = priority.factors[key]
        if key == "weightage" and not priority.weightage_unknown:
            pct = f"{topic.weightage:g}%"
            phrases.append(
                f"high exam weightage ({pct})" if f >= 0.66 else f"exam weightage of {pct}"
            )
        elif key == "knowledge_gap":
            if topic.mastery is None:
                phrases.append("it hasn't been assessed yet")
            elif topic.mastery < 0.45:
                phrases.append(f"low demonstrated mastery ({topic.mastery:.0%})")
            elif f >= 0.2:
                phrases.append(f"room to improve (mastery {topic.mastery:.0%})")
        elif key == "urgency" and exam_date is not None:
            days = priority.days_until_deadline + 1
            phrases.append(f"the {topic.subject_name} exam is in {days} day{'s' * (days != 1)}")
        elif key == "difficulty" and topic.difficulty == 3:
            phrases.append("it's a hard topic that needs extra time")
        elif key == "prerequisite" and priority.dependents:
            n = priority.dependents
            phrases.append(f"it's needed for {n} later topic{'s' * (n != 1)}")
        elif key == "mistakes" and topic.open_mistakes:
            n = topic.open_mistakes
            phrases.append(f"you have {n} unresolved mistake{'s' * (n != 1)} here")
        elif key == "time_needed" and f >= 0.75:
            phrases.append("it needs a lot of study time")
        elif key == "forgetting_risk" and f >= 0.5:
            phrases.append("it's at risk of being forgotten")

    if topic.open_mistakes and not any("mistake" in p for p in phrases):
        # Always mention mistakes: they also add a dedicated review task to the plan.
        n = topic.open_mistakes
        phrases.append(f"you have {n} unresolved mistake{'s' * (n != 1)} here")
    if phrases:
        body = phrases[0] if len(phrases) == 1 else ", ".join(phrases[:-1]) + f" and {phrases[-1]}"
        sentence = f"Prioritized because {body}."
    else:
        sentence = "Scheduled to keep steady coverage of the syllabus."
    if priority.weightage_unknown:
        sentence += " Exam weightage is unknown, so it's treated as average for this subject."
    return sentence


def bucket_for(
    topic: TopicInput, priority: TopicPriority, in_shortfall: bool = False
) -> PriorityBucket:
    if in_shortfall:
        return PriorityBucket.MAY_NOT_FIT
    if band_for(topic.mastery) == MasteryBand.STRONG:
        if priority.factors["weightage"] >= IMPORTANT_WEIGHTAGE:
            return PriorityBucket.MASTERED_NEEDS_REVISION
        return PriorityBucket.DEFERRABLE
    if priority.score >= DEFER_BELOW:
        return PriorityBucket.NEEDS_ATTENTION
    return PriorityBucket.DEFERRABLE


FACTOR_LABELS = {
    "weightage": "Exam weightage",
    "knowledge_gap": "Knowledge gap",
    "urgency": "Exam urgency",
    "difficulty": "Difficulty",
    "prerequisite": "Needed for later topics",
    "time_needed": "Study time needed",
    "mistakes": "Unresolved mistakes",
    "forgetting_risk": "Forgetting risk",
}
