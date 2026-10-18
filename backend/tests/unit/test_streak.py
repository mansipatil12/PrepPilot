from datetime import date, timedelta

from app.services.streak import streaks

TODAY = date(2026, 11, 2)


def days(*offsets):
    return {TODAY - timedelta(days=n) for n in offsets}


def test_current_streak_counts_back_from_today():
    assert streaks(days(0, 1, 2), TODAY) == (3, 3)


def test_streak_survives_until_a_whole_day_is_missed():
    # Nothing yet today, but yesterday and the day before count.
    assert streaks(days(1, 2), TODAY) == (2, 2)
    # Missed yesterday as well: the streak is over.
    assert streaks(days(2, 3), TODAY) == (0, 2)


def test_longest_streak_is_kept_after_a_break():
    assert streaks(days(0, 1, 5, 6, 7, 8), TODAY) == (2, 4)


def test_no_days():
    assert streaks(set(), TODAY) == (0, 0)
