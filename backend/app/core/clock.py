"""Single source of "now", overridable in tests via `app.dependency_overrides[get_now]`."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo


def get_now() -> datetime:
    return datetime.now(UTC)


def local_today(now: datetime, timezone: str | None) -> date:
    """The student's calendar date, which is what schedules and exam countdowns use."""
    return now.astimezone(ZoneInfo(timezone or "UTC")).date()
