"""Spaced revision and forgetting risk (SPEC §17). Deterministic, SM-2-inspired.

State per topic: interval (days), ease, due date, success/failure counts, last successful recall.

- A topic enters revision when its learning is finished or it's assessed at ≥ developing.
  First interval: 3 / 2 / 1 days for easy / medium / hard topics; starting ease 2.5 / 2.3 / 2.1.
- After a recall attempt scored s (fraction correct, or self-check 1/0):
    s ≥ 0.7  (recalled):  interval ← interval × ease (first success: the initial interval),
                          ease += 0.1 (max 3.0)
    s ≥ 0.5  (shaky):     interval ← interval × 1.2, ease −= 0.05
    s < 0.5  (forgotten): interval ← 1 day, ease −= 0.2 (min 1.3)
- Exam-aware: a due date on/after the subject's exam is pulled back to the day before it, so the
  final revision always happens before the exam.
- Forgetting risk ≈ 1 − exp(−days_since_last_success / (1.5 × interval)): about 50% on the due
  date, rising when overdue. A topic never successfully recalled has risk 0.5 until assessed.
"""

import math
from dataclasses import dataclass, replace
from datetime import date, timedelta

INITIAL_INTERVAL = {1: 3.0, 2: 2.0, 3: 1.0}
INITIAL_EASE = {1: 2.5, 2: 2.3, 3: 2.1}
RECALLED, SHAKY = 0.7, 0.5
MIN_EASE, MAX_EASE = 1.3, 3.0
REVISION_MINUTES = {1: 15, 2: 20, 3: 25}
UNKNOWN_RISK = 0.5


@dataclass(frozen=True)
class RevisionState:
    interval_days: float
    ease: float
    due: date
    successes: int = 0
    failures: int = 0
    last_success: date | None = None


def _clamp_to_exam(due: date, today: date, exam_date: date | None) -> date:
    if exam_date is not None and due >= exam_date:
        return max(today + timedelta(days=1), exam_date - timedelta(days=1))
    return due


def initial_state(difficulty: int, today: date, exam_date: date | None = None) -> RevisionState:
    interval = INITIAL_INTERVAL[difficulty]
    due = _clamp_to_exam(today + timedelta(days=int(interval)), today, exam_date)
    return RevisionState(interval_days=interval, ease=INITIAL_EASE[difficulty], due=due)


def outcome_for(score: float) -> str:
    if score >= RECALLED:
        return "recalled"
    if score >= SHAKY:
        return "shaky"
    return "forgotten"


def update(
    state: RevisionState, score: float, today: date, difficulty: int, exam_date: date | None = None
) -> RevisionState:
    outcome = outcome_for(score)
    if outcome == "recalled":
        interval = (
            state.interval_days * state.ease if state.successes else INITIAL_INTERVAL[difficulty]
        )
        new = replace(
            state,
            interval_days=round(max(1.0, interval), 2),
            ease=min(MAX_EASE, state.ease + 0.1),
            successes=state.successes + 1,
            last_success=today,
        )
    elif outcome == "shaky":
        new = replace(
            state,
            interval_days=round(max(1.0, state.interval_days * 1.2), 2),
            ease=max(MIN_EASE, state.ease - 0.05),
        )
    else:
        new = replace(
            state,
            interval_days=1.0,
            ease=max(MIN_EASE, state.ease - 0.2),
            failures=state.failures + 1,
        )
    due = today + timedelta(days=max(1, round(new.interval_days)))
    return replace(new, due=_clamp_to_exam(due, today, exam_date))


def forgetting_risk(state: RevisionState | None, today: date) -> float | None:
    if state is None:
        return None
    if state.last_success is None:
        return UNKNOWN_RISK if state.failures == 0 else 1.0
    elapsed = max(0, (today - state.last_success).days)
    return round(1 - math.exp(-elapsed / (1.5 * max(1.0, state.interval_days))), 4)
