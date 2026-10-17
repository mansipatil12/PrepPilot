"""Deterministic day-wise scheduler (SPEC §6, §20).

Pure function: `generate_plan(PlanInput) -> PlanResult`. No database, no randomness, no LLM.

Algorithm
1. For each subject with an upcoming exam, the last study day is the day before the exam.
   If there are at least two study days, that last day is reserved for revision and a mock
   quiz, and new learning must finish the day before (the "learning deadline").
2. Each unfinished topic becomes an ordered chain of activities (see activities.py) and gets a
   priority score (see priority.py).
3. Day by day, revision tasks for subjects whose revision day it is are placed first. Then
   learning activities are placed one at a time:
   - pick the subject under the most time pressure (remaining minutes ÷ days left before its
     learning deadline), so subjects are interleaved — unless the shared capacity left before
     some deadline is nearly used up by the subjects due by then, in which case the
     earliest-deadline subject goes first (EDF), which keeps nested deadlines feasible;
   - within it, continue a topic already started, otherwise start the highest-priority topic
     whose in-plan prerequisites are at least half scheduled (so foundations come first but
     learning can overlap). If every remaining topic is blocked, the highest-priority one is
     allowed, so prerequisites never deadlock the plan;
   - at most MAX_ACTIVITIES_PER_TOPIC_PER_DAY activities of one topic per day (spacing);
   - within URGENT_DAYS of a subject's learning deadline, prerequisite gating and the daily
     per-topic cap are relaxed: getting through the material beats ideal ordering (SPEC §19).
   An activity is placed only if it fits the day's study budget *and* window time including
   breaks, so daily limits are never exceeded.
4. Anything left over is reported as a shortfall (by subject and topic) instead of being
   squeezed into an impossible timetable. Because selection is priority-ordered, leftovers
   are the lowest-priority topics.
"""

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

from app.models.enums import ActivityType
from app.planning.activities import OUTCOMES, PlannedActivity, build_activities, split_minutes
from app.planning.availability import AvailabilityConfig, DayLoad, day_capacity
from app.planning.priority import PriorityWeights, TopicInput, TopicPriority, explain, score_topics

MAX_ACTIVITIES_PER_TOPIC_PER_DAY = 3
URGENT_DAYS = 2  # days before the learning deadline (inclusive of the deadline day)
REVISION_TOPICS_PER_SUBJECT = 2
REVISION_MINUTES = 30
MOCK_QUIZ_MINUTES = 30
REVISION_RESERVED_MINUTES = REVISION_TOPICS_PER_SUBJECT * REVISION_MINUTES + MOCK_QUIZ_MINUTES


@dataclass
class PlanInput:
    today: date
    topics: list[TopicInput]
    exams: dict[str, date]  # subject_id → next exam date
    availability: AvailabilityConfig
    subject_names: dict[str, str] = field(default_factory=dict)
    weights: PriorityWeights = field(default_factory=PriorityWeights)
    # For adapting an existing plan: activity types already done per topic, and study minutes /
    # task counts already used on days the new schedule covers (kept, completed tasks).
    done_activities: dict[str, list[str]] = field(default_factory=dict)
    day_usage: dict[date, tuple[int, int]] = field(default_factory=dict)
    # Spaced-revision sessions, placed in their own lane before new learning (SPEC §17).
    revisions: list["RevisionItem"] = field(default_factory=list)
    # "normal", or a recovery mode: "balanced" | "max_attainable" (SPEC §10).
    mode: str = "normal"
    # Recovery modes: share of each subject's topics (highest priority first) that must be
    # covered before lower-value work elsewhere, so no subject is abandoned.
    min_coverage: float = 0.0


@dataclass(frozen=True)
class RevisionItem:
    topic_id: str
    subject_id: str
    topic_name: str
    due: date
    minutes: int
    forgetting_risk: float
    priority_score: float = 0.5


@dataclass
class PlannedTask:
    day: date
    sequence: int
    subject_id: str
    topic_id: str | None
    activity_type: ActivityType
    minutes: int
    title: str
    priority_score: float
    reason: str
    expected_outcome: str


@dataclass
class Shortfall:
    subject_id: str
    subject_name: str
    exam_date: date
    unscheduled_minutes: int
    topics: list[dict]  # [{"id", "name", "minutes"}]


@dataclass
class PlanResult:
    start_date: date
    end_date: date
    tasks: list[PlannedTask]
    shortfalls: list[Shortfall]
    warnings: list[str]
    required_minutes: int
    capacity_minutes: int
    priorities: dict[str, TopicPriority]

    @property
    def feasible(self) -> bool:
        return not self.shortfalls


@dataclass
class _Chain:
    topic: TopicInput
    activities: list[PlannedActivity]
    priority: TopicPriority
    reason: str
    next_index: int = 0
    placed_today: int = 0
    core: bool = False  # recovery modes: part of the subject's minimum coverage

    @property
    def gain_per_minute(self) -> float:
        """Expected improvement per minute: importance × knowledge gap ÷ time still needed."""
        f = self.priority.factors
        return f["weightage"] * f["knowledge_gap"] / max(1, self.remaining_minutes)

    @property
    def done(self) -> bool:
        return self.next_index >= len(self.activities)

    @property
    def started(self) -> bool:
        return self.next_index > 0

    @property
    def remaining_minutes(self) -> int:
        return sum(a.minutes for a in self.activities[self.next_index :])


def generate_plan(inp: PlanInput) -> PlanResult:
    today = inp.today
    warnings: list[str] = []
    names = inp.subject_names

    upcoming = {sid: d for sid, d in inp.exams.items() if d > today}
    subjects_with_topics = {t.subject_id for t in inp.topics}
    for sid in sorted(subjects_with_topics - upcoming.keys(), key=lambda s: names.get(s, s)):
        warnings.append(
            f"{names.get(sid, 'A subject')} has no upcoming exam date, so its topics "
            "weren't scheduled. Add an exam date to include it."
        )

    last_study_day = {sid: d - timedelta(days=1) for sid, d in upcoming.items()}
    revision_day: dict[str, date] = {}
    learning_deadline: dict[str, date] = {}
    for sid, last in last_study_day.items():
        if (last - today).days >= 1:
            revision_day[sid] = last
            learning_deadline[sid] = last - timedelta(days=1)
        else:
            learning_deadline[sid] = last

    topics = [t for t in inp.topics if t.subject_id in upcoming and t.status != "completed"]
    priorities = score_topics(topics, learning_deadline, today, inp.weights)
    max_task = inp.availability.max_task_minutes

    chains_by_subject: dict[str, list[_Chain]] = {}
    for t in topics:
        chain = _Chain(
            topic=t,
            activities=build_activities(
                t, max_task, inp.done_activities.get(t.id, ()), mode=inp.mode
            ),
            priority=priorities[t.id],
            reason=explain(t, priorities[t.id], upcoming[t.subject_id]),
        )
        chains_by_subject.setdefault(t.subject_id, []).append(chain)
    recovery = inp.mode != "normal"
    for chains in chains_by_subject.values():
        chains.sort(key=lambda c: (-c.priority.score, c.topic.name))
        if recovery and inp.min_coverage > 0:
            for c in chains[: math.ceil(inp.min_coverage * len(chains))]:
                c.core = True
        if inp.mode == "max_attainable":
            chains.sort(key=lambda c: (not c.core, -c.gain_per_minute, c.topic.name))
    chain_by_topic = {c.topic.id: c for cs in chains_by_subject.values() for c in cs}

    required = sum(c.remaining_minutes for cs in chains_by_subject.values() for c in cs)
    end = max(last_study_day.values(), default=today)
    tasks: list[PlannedTask] = []
    capacity_total = 0

    # Learning capacity per future day (revision days lose the time reserved for revision).
    reserved: dict[date, int] = {}
    for rd in revision_day.values():
        reserved[rd] = reserved.get(rd, 0) + REVISION_RESERVED_MINUTES
    pending_revisions = sorted(
        (r for r in inp.revisions if r.subject_id in last_study_day),
        key=lambda r: (r.due, -r.forgetting_risk, r.topic_name),
    )
    for r in pending_revisions:
        on = max(r.due, today)
        reserved[on] = reserved.get(on, 0) + r.minutes
    learning_capacity: dict[date, int] = {}
    d = today
    while d <= end:
        cap = day_capacity(inp.availability, d).study_minutes
        used = inp.day_usage.get(d, (0, 0))[0]
        learning_capacity[d] = max(0, cap - reserved.get(d, 0) - used)
        d += timedelta(days=1)
    slack_guard = 2 * max_task

    def choose_subject(candidates: list[str], day: date, today_left: int) -> str:
        """Earliest deadline first when any deadline is at risk, else most time pressure."""
        by_deadline = sorted(candidates, key=lambda s: (learning_deadline[s], s))
        cumulative = 0
        for s in by_deadline:
            cumulative += sum(c.remaining_minutes for c in chains_by_subject[s])
            future = sum(
                learning_capacity[x] for x in learning_capacity if day < x <= learning_deadline[s]
            )
            if today_left + future - cumulative <= slack_guard:
                return by_deadline[0]
        if inp.mode == "max_attainable":
            return max(candidates, key=lambda s: _best_gain(chains_by_subject[s]))
        return max(
            candidates, key=lambda s: _pressure(chains_by_subject[s], learning_deadline[s], day)
        )

    day = today
    while day <= end:
        used_minutes, used_count = inp.day_usage.get(day, (0, 0))
        day_load = DayLoad(
            day_capacity(inp.availability, day),
            inp.availability.break_minutes,
            used_minutes=used_minutes,
            task_count=used_count,
        )
        placer = _DayPlacer(day, day_load, tasks)
        load = placer.load
        place = placer.place
        capacity_total += load.capacity.study_minutes
        for c in chain_by_topic.values():
            c.placed_today = 0

        # 1) Reserved revision + mock quiz on each subject's last study day.
        for sid in sorted(s for s, d in revision_day.items() if d == day):
            _place_revision(
                sid,
                names.get(sid, "this subject"),
                upcoming[sid],
                inp.topics,
                priorities,
                max_task,
                place,
            )

        # 2) Spaced revision due today (or overdue), in its own lane so new learning can't
        #    displace it. Anything that doesn't fit rolls to the next day before the exam.
        for r in list(pending_revisions):
            if r.due > day or day > last_study_day[r.subject_id]:
                continue
            placed = place(
                {
                    "subject_id": r.subject_id,
                    "topic_id": r.topic_id,
                    "activity_type": ActivityType.ACTIVE_RECALL,
                    "title": f"Spaced revision: {r.topic_name}",
                    "priority_score": r.priority_score,
                    "reason": (
                        f"Due for spaced revision (forgetting risk {r.forgetting_risk:.0%}). "
                        "Recalling it now keeps it from fading before the exam."
                    ),
                    "expected_outcome": (
                        "Screen-free: write what you remember, then take the short recall quiz."
                    ),
                },
                r.minutes,
            )
            if placed:
                pending_revisions.remove(r)

        # 3) Learning activities, one at a time. In recovery modes, each subject's core
        #    (minimum-coverage) topics go first; then everything else.
        blocked_subjects: set[str] = set()
        core_only = recovery and inp.min_coverage > 0
        while True:
            candidates = [
                sid
                for sid, chains in chains_by_subject.items()
                if sid not in blocked_subjects
                and learning_deadline[sid] >= day
                and any(not c.done and (c.core or not core_only) for c in chains)
            ]
            if not candidates and core_only:
                core_only, blocked_subjects = False, set()
                continue
            if not candidates or load.remaining < 5:
                break
            sid = choose_subject(candidates, day, load.remaining)
            urgent = (learning_deadline[sid] - day).days < URGENT_DAYS
            pool = [c for c in chains_by_subject[sid] if c.core or not core_only]
            chain = _next_chain(pool, chain_by_topic, urgent)
            if chain is None:
                blocked_subjects.add(sid)
                continue
            activity = chain.activities[chain.next_index]
            placed = place(
                {
                    "subject_id": sid,
                    "topic_id": chain.topic.id,
                    "activity_type": activity.activity_type,
                    "title": activity.title,
                    "priority_score": chain.priority.score,
                    "reason": chain.reason,
                    "expected_outcome": activity.expected_outcome,
                },
                activity.minutes,
            )
            if placed:
                chain.next_index += 1
                chain.placed_today += 1
            else:
                blocked_subjects.add(sid)
        day += timedelta(days=1)

    shortfalls = []
    for sid, chains in chains_by_subject.items():
        left = [c for c in chains if not c.done]
        if left:
            shortfalls.append(
                Shortfall(
                    subject_id=sid,
                    subject_name=names.get(sid, ""),
                    exam_date=upcoming[sid],
                    unscheduled_minutes=sum(c.remaining_minutes for c in left),
                    topics=[
                        {"id": c.topic.id, "name": c.topic.name, "minutes": c.remaining_minutes}
                        for c in left
                    ],
                )
            )
    shortfalls.sort(key=lambda s: s.exam_date)
    for r in pending_revisions:
        warnings.append(
            f"Spaced revision of {r.topic_name} couldn't fit before its exam with your current "
            "study time."
        )

    return PlanResult(
        start_date=today,
        end_date=end,
        tasks=tasks,
        shortfalls=shortfalls,
        warnings=warnings,
        required_minutes=required,
        capacity_minutes=capacity_total,
        priorities=priorities,
    )


@dataclass
class _DayPlacer:
    """Places tasks on one day, refusing anything that would exceed its capacity."""

    day: date
    load: DayLoad
    tasks: list[PlannedTask]
    sequence: int = 0

    def place(self, task_kwargs: dict, minutes: int) -> bool:
        if not self.load.fits(minutes):
            return False
        self.load.add(minutes)
        self.tasks.append(
            PlannedTask(day=self.day, sequence=self.sequence, minutes=minutes, **task_kwargs)
        )
        self.sequence += 1
        return True


def _best_gain(chains: list[_Chain]) -> float:
    return max((c.gain_per_minute for c in chains if not c.done), default=0.0)


def _pressure(chains: list[_Chain], deadline: date, day: date) -> float:
    remaining = sum(c.remaining_minutes for c in chains)
    days_left = (deadline - day).days + 1
    return remaining / max(1, days_left)


def _prereqs_ready(chain: _Chain, chain_by_topic: dict[str, _Chain]) -> bool:
    """In-plan prerequisites must be at least half scheduled before this topic starts."""
    for p in chain.topic.prerequisite_ids:
        prereq = chain_by_topic.get(p)
        if (
            prereq is not None
            and not prereq.done
            and prereq.next_index * 2 < len(prereq.activities)
        ):
            return False
    return True


def _next_chain(
    chains: list[_Chain], chain_by_topic: dict[str, _Chain], urgent: bool = False
) -> _Chain | None:
    """Pick the chain to advance next within one subject (chains are priority-sorted)."""
    open_chains = [
        c
        for c in chains
        if not c.done and (urgent or c.placed_today < MAX_ACTIVITIES_PER_TOPIC_PER_DAY)
    ]
    for c in open_chains:  # finish what was started first
        if c.started:
            return c
    ready = [c for c in open_chains if urgent or _prereqs_ready(c, chain_by_topic)]
    if ready:
        return ready[0]
    # Nothing in this subject is under way and every remaining topic waits on a prerequisite
    # (a cycle, or a prerequisite in another subject): don't deadlock — take the top one.
    if open_chains and not any(c.started for c in chains if not c.done):
        return open_chains[0]
    return None  # wait for an in-progress prerequisite to continue on a later day


def _place_revision(sid, subject_name, exam_date, all_topics, priorities, max_task, place) -> None:
    subject_topics = [t for t in all_topics if t.subject_id == sid]
    ranked = sorted(
        subject_topics,
        key=lambda t: (-(priorities[t.id].score if t.id in priorities else 0.0), t.name),
    )
    top_score = max((priorities[t.id].score for t in ranked if t.id in priorities), default=0.5)
    reason = (
        f"Final revision before the {subject_name} exam on {exam_date:%d %b}: "
        "consolidate the highest-priority topics and practise under exam conditions."
    )
    for t in ranked[:REVISION_TOPICS_PER_SUBJECT]:
        for minutes in split_minutes(REVISION_MINUTES, max_task):
            place(
                {
                    "subject_id": sid,
                    "topic_id": t.id,
                    "activity_type": ActivityType.REVISE,
                    "title": f"Revise: {t.name}",
                    "priority_score": priorities[t.id].score if t.id in priorities else top_score,
                    "reason": reason,
                    "expected_outcome": OUTCOMES[ActivityType.REVISE],
                },
                minutes,
            )
    for minutes in split_minutes(MOCK_QUIZ_MINUTES, max_task):
        place(
            {
                "subject_id": sid,
                "topic_id": None,
                "activity_type": ActivityType.QUIZ,
                "title": f"Mock quiz: {subject_name}",
                "priority_score": top_score,
                "reason": reason,
                "expected_outcome": "Timed, exam-style practice across the subject.",
            },
            minutes,
        )
