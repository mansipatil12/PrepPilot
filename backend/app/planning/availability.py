"""Daily study capacity from the student's budget, study windows, commitments and exceptions.

Rules (SPEC §20):
- Budget = weekday/weekend minutes, or the date's exception if one exists, capped at
  `max_daily_minutes`. The cap is never exceeded.
- Free window time = study windows for that weekday (default 06:00–22:00 when none are set)
  minus overlapping commitments. Breaks between sessions consume window time, not budget.
- Study minutes for a day = min(budget, free window time).
"""

from dataclasses import dataclass, field
from datetime import date, time

DEFAULT_WINDOW_START = time(6, 0)
DEFAULT_WINDOW_END = time(22, 0)


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


@dataclass(frozen=True)
class TimeRange:
    start: time
    end: time

    @property
    def minutes(self) -> int:
        return max(0, _minutes(self.end) - _minutes(self.start))


@dataclass
class AvailabilityConfig:
    weekday_minutes: int
    weekend_minutes: int
    max_daily_minutes: int
    session_minutes: int
    break_minutes: int
    windows: dict[int, list[TimeRange]] = field(default_factory=dict)  # weekday → windows
    commitments: dict[int, list[TimeRange]] = field(default_factory=dict)
    exceptions: dict[date, int] = field(default_factory=dict)  # date → available minutes

    @property
    def max_task_minutes(self) -> int:
        """Longest single task: one session, and never longer than a normal day allows."""
        typical_day = max(self.weekday_minutes, self.weekend_minutes)
        return max(15, min(self.session_minutes, self.max_daily_minutes, typical_day or 15))


@dataclass(frozen=True)
class DayCapacity:
    day: date
    study_minutes: int
    window_minutes: int
    note: str | None = None


def _free_minutes(windows: list[TimeRange], commitments: list[TimeRange]) -> int:
    total = 0
    for window in windows:
        start, end = _minutes(window.start), _minutes(window.end)
        blocked: list[tuple[int, int]] = []
        for c in commitments:
            lo, hi = max(start, _minutes(c.start)), min(end, _minutes(c.end))
            if hi > lo:
                blocked.append((lo, hi))
        # Merge overlapping blocked intervals before subtracting.
        blocked.sort()
        merged: list[tuple[int, int]] = []
        for lo, hi in blocked:
            if merged and lo <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
            else:
                merged.append((lo, hi))
        total += (end - start) - sum(hi - lo for lo, hi in merged)
    return total


def day_capacity(config: AvailabilityConfig, day: date) -> DayCapacity:
    weekday = day.weekday()
    note = None
    if day in config.exceptions:
        budget = config.exceptions[day]
        note = "unavailable" if budget == 0 else "temporary change"
    else:
        budget = config.weekend_minutes if weekday >= 5 else config.weekday_minutes
    budget = min(budget, config.max_daily_minutes)

    windows = config.windows.get(weekday) or [TimeRange(DEFAULT_WINDOW_START, DEFAULT_WINDOW_END)]
    free = _free_minutes(windows, config.commitments.get(weekday, []))
    return DayCapacity(
        day=day, study_minutes=max(0, min(budget, free)), window_minutes=free, note=note
    )


@dataclass
class DayLoad:
    """Tracks what has been placed on a day so far."""

    capacity: DayCapacity
    break_minutes: int
    used_minutes: int = 0
    task_count: int = 0

    def fits(self, minutes: int) -> bool:
        breaks = self.break_minutes * self.task_count  # a break before each additional task
        return (
            self.used_minutes + minutes <= self.capacity.study_minutes
            and self.used_minutes + minutes + breaks <= self.capacity.window_minutes
        )

    def add(self, minutes: int) -> None:
        self.used_minutes += minutes
        self.task_count += 1

    @property
    def remaining(self) -> int:
        return self.capacity.study_minutes - self.used_minutes
