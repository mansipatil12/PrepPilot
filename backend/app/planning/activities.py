"""Turn a topic into an ordered learning sequence of bounded activities (SPEC §6, §7).

The sequence and total time depend on assessed mastery. Watching a video is never the whole
plan: every sequence ends with screen-free practice and a quiz.
"""

from dataclasses import dataclass

from app.assessment.mastery import MasteryBand, band_for
from app.models.enums import ActivityType as A
from app.planning.priority import TopicInput

# (activity, share of the topic's time)
SEQUENCES: dict[str, list[tuple[A, float]]] = {
    "learn": [
        (A.WATCH_VIDEO, 0.20),
        (A.READ, 0.25),
        (A.HANDWRITTEN_NOTES, 0.15),
        (A.PRACTICE_QUESTIONS, 0.30),
        (A.QUIZ, 0.10),
    ],
    "strengthen": [
        (A.READ, 0.25),
        (A.ACTIVE_RECALL, 0.20),
        (A.PRACTICE_QUESTIONS, 0.40),
        (A.QUIZ, 0.15),
    ],
    "maintain": [(A.ACTIVE_RECALL, 0.40), (A.PRACTICE_QUESTIONS, 0.40), (A.QUIZ, 0.20)],
    # Recovery modes (SPEC §10): trimmed sequences that keep screen-free practice and a check.
    "rescue_learn": [(A.READ, 0.30), (A.PRACTICE_QUESTIONS, 0.50), (A.QUIZ, 0.20)],
    "rescue_strengthen": [(A.PRACTICE_QUESTIONS, 0.70), (A.QUIZ, 0.30)],
    "rescue_maintain": [(A.ACTIVE_RECALL, 1.0)],
}
RESCUE_WORKLOAD = {"balanced": 0.7, "max_attainable": 0.6}
PREREQ_REVISION_MINUTES = 20

# Multiplier on the topic's estimated learning time.
WORKLOAD = {
    MasteryBand.NOT_ASSESSED: 1.0,
    MasteryBand.WEAK: 1.2,
    MasteryBand.DEVELOPING: 0.8,
    MasteryBand.STRONG: 0.4,
}
IN_PROGRESS_FACTOR = 0.6  # some of the work is already done
MIN_TASK_MINUTES = 15
MISTAKE_REVIEW_BASE = 10
MISTAKE_REVIEW_MAX = 30

TITLES = {
    A.WATCH_VIDEO: "Watch a video lesson",
    A.READ: "Read the textbook or notes",
    A.HANDWRITTEN_NOTES: "Write handwritten notes",
    A.ACTIVE_RECALL: "Active recall",
    A.PRACTICE_QUESTIONS: "Solve practice questions",
    A.REVISE: "Revise",
    A.QUIZ: "Take a short quiz",
    A.REVIEW_MISTAKES: "Review mistakes",
}

OUTCOMES = {
    A.WATCH_VIDEO: "Understand the core idea and the main worked examples.",
    A.READ: "Screen-free: read the textbook section and mark anything unclear.",
    A.HANDWRITTEN_NOTES: "Screen-free: a one-page handwritten summary in your own words.",
    A.ACTIVE_RECALL: "Screen-free: write down key ideas and formulas from memory, then check.",
    A.PRACTICE_QUESTIONS: "Screen-free: solve problems independently and note where you got stuck.",
    A.REVISE: "Refresh the key ideas and redo one or two problems you found hard.",
    A.QUIZ: "Measure what you've learned so the plan can adapt.",
    A.REVIEW_MISTAKES: "Screen-free: rework each notebook mistake and note why it happened.",
}


@dataclass(frozen=True)
class PlannedActivity:
    activity_type: A
    minutes: int
    title: str
    expected_outcome: str


def _round5(minutes: float) -> int:
    return int(5 * round(minutes / 5))


def sequence_for(band: MasteryBand) -> str:
    if band in (MasteryBand.NOT_ASSESSED, MasteryBand.WEAK):
        return "learn"
    if band == MasteryBand.DEVELOPING:
        return "strengthen"
    return "maintain"


def build_activities(
    topic: TopicInput,
    max_task_minutes: int,
    done: list[str] | tuple[str, ...] = (),
    mode: str = "normal",
) -> list[PlannedActivity]:
    """The topic's remaining learning sequence.

    `done` lists activity types already completed (or kept from an earlier plan version); one
    matching activity is removed per entry, so adapting a plan doesn't repeat finished work.
    Topics with unresolved mistakes start with a targeted mistake review (SPEC §18).
    """
    band = band_for(topic.mastery)
    total = topic.estimated_minutes * WORKLOAD[band]
    if topic.status == "in_progress" and not done:
        total *= IN_PROGRESS_FACTOR  # marked in progress by hand: assume some work is done
    sequence = sequence_for(band)
    if mode in RESCUE_WORKLOAD:
        total *= RESCUE_WORKLOAD[mode]
        sequence = f"rescue_{sequence}"

    activities: list[PlannedActivity] = []
    # Weak prerequisites get a short targeted revision first (SPEC §19) — not a hard block.
    for _prereq_id, prereq_name in topic.weak_prereqs[:2]:
        activities.append(
            PlannedActivity(
                activity_type=A.REVISE,
                minutes=min(PREREQ_REVISION_MINUTES, max_task_minutes),
                title=f"Revise prerequisite: {prereq_name} (for {topic.name})",
                expected_outcome=(
                    f"Screen-free: rework the parts of {prereq_name} that {topic.name} builds on."
                ),
            )
        )
    if topic.open_mistakes:
        minutes = min(MISTAKE_REVIEW_MAX, MISTAKE_REVIEW_BASE + 5 * topic.open_mistakes)
        for chunk in split_minutes(minutes, max_task_minutes):
            activities.append(
                PlannedActivity(
                    activity_type=A.REVIEW_MISTAKES,
                    minutes=chunk,
                    title=f"{TITLES[A.REVIEW_MISTAKES]}: {topic.name}",
                    expected_outcome=OUTCOMES[A.REVIEW_MISTAKES],
                )
            )
    for activity_type, share in SEQUENCES[sequence]:
        minutes = max(MIN_TASK_MINUTES, _round5(share * total))
        for chunk in split_minutes(minutes, max_task_minutes):
            activities.append(
                PlannedActivity(
                    activity_type=activity_type,
                    minutes=chunk,
                    title=f"{TITLES[activity_type]}: {topic.name}",
                    expected_outcome=OUTCOMES[activity_type],
                )
            )

    for kind in done:
        match = next((a for a in activities if a.activity_type == kind), None)
        if match is not None:
            activities.remove(match)
    return activities


def split_minutes(minutes: int, max_chunk: int) -> list[int]:
    """Split into the fewest near-equal chunks (multiples of 5) that are each ≤ max_chunk."""
    max_chunk = max(5, max_chunk - max_chunk % 5)
    count = -(-minutes // max_chunk)  # ceiling division
    units, extra = divmod(minutes // 5, count)
    return [5 * (units + (1 if i < extra else 0)) for i in range(count)]
