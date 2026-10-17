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
}

# Multiplier on the topic's estimated learning time.
WORKLOAD = {
    MasteryBand.NOT_ASSESSED: 1.0,
    MasteryBand.WEAK: 1.2,
    MasteryBand.DEVELOPING: 0.8,
    MasteryBand.STRONG: 0.4,
}
IN_PROGRESS_FACTOR = 0.6  # some of the work is already done
MIN_TASK_MINUTES = 15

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
    A.REVIEW_MISTAKES: "Understand why each mistake happened and how to avoid it.",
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


def build_activities(topic: TopicInput, max_task_minutes: int) -> list[PlannedActivity]:
    band = band_for(topic.mastery)
    total = topic.estimated_minutes * WORKLOAD[band]
    if topic.status == "in_progress":
        total *= IN_PROGRESS_FACTOR

    activities: list[PlannedActivity] = []
    for activity_type, share in SEQUENCES[sequence_for(band)]:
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
    return activities


def split_minutes(minutes: int, max_chunk: int) -> list[int]:
    """Split into the fewest near-equal chunks (multiples of 5) that are each ≤ max_chunk."""
    max_chunk = max(5, max_chunk - max_chunk % 5)
    count = -(-minutes // max_chunk)  # ceiling division
    units, extra = divmod(minutes // 5, count)
    return [5 * (units + (1 if i < extra else 0)) for i in range(count)]
