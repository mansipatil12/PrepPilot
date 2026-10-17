"""Planner behaviour required by SPEC §6, §20, §29 (pure functions, no database)."""

from collections import defaultdict
from datetime import date, time, timedelta

import pytest

from app.models.enums import ActivityType
from app.planning.activities import build_activities, split_minutes
from app.planning.availability import AvailabilityConfig, TimeRange, day_capacity
from app.planning.priority import TopicInput, explain, score_topics
from app.planning.scheduler import PlanInput, generate_plan

TODAY = date(2026, 11, 2)  # a Monday


def avail(**overrides) -> AvailabilityConfig:
    base = dict(
        weekday_minutes=120,
        weekend_minutes=180,
        max_daily_minutes=240,
        session_minutes=45,
        break_minutes=10,
    )
    base.update(overrides)
    return AvailabilityConfig(**base)


def topic(
    id,
    subject="phy",
    *,
    weightage=10.0,
    mastery=None,
    difficulty=2,
    minutes=90,
    prereqs=(),
    status="not_started",
    name=None,
    open_mistakes=0,
    weak_prereqs=(),
) -> TopicInput:
    return TopicInput(
        id=id,
        name=name or id,
        subject_id=subject,
        subject_name={"phy": "Physics", "math": "Maths"}.get(subject, subject),
        difficulty=difficulty,
        weightage=weightage,
        estimated_minutes=minutes,
        mastery=mastery,
        status=status,
        prerequisite_ids=list(prereqs),
        open_mistakes=open_mistakes,
        weak_prereqs=list(weak_prereqs),
    )


def plan(topics, exams, availability=None, today=TODAY):
    return generate_plan(
        PlanInput(
            today=today,
            topics=topics,
            exams=exams,
            availability=availability or avail(),
            subject_names={"phy": "Physics", "math": "Maths"},
        )
    )


def minutes_by_day(result):
    totals = defaultdict(int)
    for t in result.tasks:
        totals[t.day] += t.minutes
    return totals


# --- Availability -------------------------------------------------------------------------


def test_capacity_uses_weekday_and_weekend_budgets_capped_by_max():
    cfg = avail(weekday_minutes=120, weekend_minutes=600, max_daily_minutes=300)
    assert day_capacity(cfg, TODAY).study_minutes == 120
    assert day_capacity(cfg, TODAY + timedelta(days=5)).study_minutes == 300  # Saturday, capped


def test_commitments_reduce_window_time():
    cfg = avail(
        weekday_minutes=600,
        max_daily_minutes=600,
        windows={0: [TimeRange(time(16), time(20))]},
        commitments={0: [TimeRange(time(17), time(18)), TimeRange(time(17, 30), time(18, 30))]},
    )
    cap = day_capacity(cfg, TODAY)
    assert cap.window_minutes == 240 - 90  # overlapping commitments merged
    assert cap.study_minutes == 150


def test_exception_overrides_budget():
    cfg = avail(exceptions={TODAY: 0, TODAY + timedelta(days=1): 30})
    assert day_capacity(cfg, TODAY).study_minutes == 0
    assert day_capacity(cfg, TODAY + timedelta(days=1)).study_minutes == 30


# --- Scheduling constraints ----------------------------------------------------------------


def test_never_exceeds_daily_limits_or_window_time_including_breaks():
    cfg = avail(
        weekday_minutes=200,
        weekend_minutes=200,
        max_daily_minutes=90,
        session_minutes=40,
        break_minutes=15,
        windows={d: [TimeRange(time(18), time(20))] for d in range(7)},
    )
    topics = [topic(f"t{i}", minutes=240) for i in range(6)]
    result = plan(topics, {"phy": TODAY + timedelta(days=10)}, cfg)
    assert result.tasks
    for day, total in minutes_by_day(result).items():
        cap = day_capacity(cfg, day)
        count = sum(1 for t in result.tasks if t.day == day)
        assert total <= cap.study_minutes <= 90
        assert total + 15 * (count - 1) <= cap.window_minutes
    assert all(t.minutes <= 40 for t in result.tasks)


def test_respects_exam_dates_and_unavailable_days():
    exam = TODAY + timedelta(days=6)
    cfg = avail(exceptions={TODAY + timedelta(days=2): 0})
    result = plan([topic("a"), topic("b")], {"phy": exam}, cfg)
    assert all(t.day < exam for t in result.tasks)
    assert not any(t.day == TODAY + timedelta(days=2) for t in result.tasks)


def test_reserves_last_day_for_revision_and_mock_quiz():
    exam = TODAY + timedelta(days=5)
    result = plan([topic("a"), topic("b")], {"phy": exam})
    last_day = [t for t in result.tasks if t.day == exam - timedelta(days=1)]
    assert {t.activity_type for t in last_day} >= {ActivityType.REVISE, ActivityType.QUIZ}
    learning = [
        t
        for t in result.tasks
        if t.activity_type != ActivityType.REVISE and not t.title.startswith("Mock quiz")
    ]
    assert all(t.day < exam - timedelta(days=1) for t in learning)


def test_includes_screen_free_work_and_assessment_for_each_topic():
    result = plan([topic("a")], {"phy": TODAY + timedelta(days=14)})
    kinds = {t.activity_type for t in result.tasks if t.topic_id == "a"}
    assert kinds & {
        ActivityType.READ,
        ActivityType.HANDWRITTEN_NOTES,
        ActivityType.PRACTICE_QUESTIONS,
    }
    assert ActivityType.QUIZ in kinds
    assert kinds != {ActivityType.WATCH_VIDEO}


def test_prerequisites_come_first_but_learning_can_overlap():
    topics = [topic("advanced", weightage=20, prereqs=["basics"]), topic("basics", weightage=5)]
    result = plan(topics, {"phy": TODAY + timedelta(days=20)})
    learning = [t for t in result.tasks if t.topic_id and t.activity_type != ActivityType.REVISE]
    order = [t.topic_id for t in learning]
    # Even though "advanced" has higher priority, its foundation starts first...
    assert order[0] == "basics"
    # ...and "advanced" only starts once at least half of "basics" is scheduled.
    basics_total = order.count("basics")
    basics_before = order[: order.index("advanced")].count("basics")
    assert basics_before * 2 >= basics_total


def test_prerequisites_relaxed_close_to_deadline():
    # Two days to learn both: gating is relaxed so the high-priority topic isn't starved.
    topics = [topic("advanced", weightage=20, prereqs=["basics"]), topic("basics", weightage=5)]
    result = plan(
        topics,
        {"phy": TODAY + timedelta(days=3)},
        avail(weekday_minutes=240, max_daily_minutes=240),
    )
    assert result.feasible


def test_prerequisite_cycle_does_not_deadlock():
    topics = [topic("a", prereqs=["b"]), topic("b", prereqs=["a"])]
    result = plan(topics, {"phy": TODAY + timedelta(days=20)})
    assert {t.topic_id for t in result.tasks} >= {"a", "b"}


def test_interleaves_subjects_instead_of_one_at_a_time():
    topics = [topic(f"p{i}", "phy") for i in range(4)] + [topic(f"m{i}", "math") for i in range(4)]
    exams = {"phy": TODAY + timedelta(days=12), "math": TODAY + timedelta(days=14)}
    result = plan(topics, exams)
    first_three_days = {t.subject_id for t in result.tasks if t.day < TODAY + timedelta(days=3)}
    assert first_three_days == {"phy", "math"}


def test_shortfall_is_reported_instead_of_an_impossible_plan():
    cfg = avail(weekday_minutes=60, weekend_minutes=60)
    # ~80 min of work per topic, 3 learning days × 60 min available.
    topics = [topic(f"t{i}", weightage=float(i + 1), minutes=60) for i in range(5)]
    result = plan(topics, {"phy": TODAY + timedelta(days=4)}, cfg)
    assert not result.feasible
    shortfall = result.shortfalls[0]
    assert shortfall.unscheduled_minutes > 0
    assert result.required_minutes > result.capacity_minutes
    assert all(total <= 60 for total in minutes_by_day(result).values())
    # Lowest-priority topics are the ones left over.
    leftover = {t["id"] for t in shortfall.topics}
    assert "t0" in leftover and "t4" not in leftover


def test_subject_without_exam_is_skipped_with_warning():
    result = plan([topic("a", "phy"), topic("b", "math")], {"phy": TODAY + timedelta(days=10)})
    assert all(t.subject_id == "phy" for t in result.tasks)
    assert any("Maths" in w for w in result.warnings)


def test_completed_topics_are_not_rescheduled():
    result = plan([topic("a", status="completed"), topic("b")], {"phy": TODAY + timedelta(days=10)})
    learning = [t for t in result.tasks if t.activity_type != ActivityType.REVISE]
    assert all(t.topic_id != "a" for t in learning)


def test_plan_is_deterministic():
    topics = [topic(f"t{i}", weightage=float(i), mastery=i / 10) for i in range(5)]
    exams = {"phy": TODAY + timedelta(days=9)}
    a, b = plan(topics, exams), plan(topics, exams)
    assert [(t.day, t.title, t.minutes) for t in a.tasks] == [
        (t.day, t.title, t.minutes) for t in b.tasks
    ]


# --- Priority ------------------------------------------------------------------------------


def _scores(topics, days=14):
    return score_topics(topics, {"phy": TODAY + timedelta(days=days)}, TODAY)


def test_priority_rises_with_weightage_and_falls_with_mastery():
    s = _scores([topic("hi_w", weightage=20), topic("lo_w", weightage=5)])
    assert s["hi_w"].score > s["lo_w"].score
    s = _scores([topic("weak", mastery=0.2), topic("strong", mastery=0.9)])
    assert s["weak"].score > s["strong"].score


def test_priority_rises_as_exam_approaches():
    near = _scores([topic("a")], days=2)["a"].score
    far = _scores([topic("a")], days=40)["a"].score
    assert near > far


def test_unknown_weightage_uses_labelled_fallback():
    topics = [
        topic("known", weightage=10),
        topic("other", weightage=20),
        topic("unk", weightage=None),
    ]
    s = _scores(topics)
    assert s["unk"].weightage_unknown
    assert s["unk"].factors["weightage"] == pytest.approx(15 / 20)  # median / max
    reason = explain(topics[2], s["unk"], TODAY + timedelta(days=15))
    assert "weightage is unknown" in reason


def test_explanation_names_the_main_factors():
    t = topic("a", weightage=20, mastery=0.2, difficulty=3)
    s = score_topics(
        [t, topic("b", weightage=5, prereqs=["a"])], {"phy": TODAY + timedelta(days=3)}, TODAY
    )
    reason = explain(t, s["a"], TODAY + timedelta(days=4))
    assert reason.startswith("Prioritized because")
    assert "20%" in reason and "low demonstrated mastery (20%)" in reason


# --- Activities ----------------------------------------------------------------------------


def test_activity_sequence_depends_on_mastery():
    new = build_activities(topic("a", mastery=None, minutes=120), 45)
    strong = build_activities(topic("a", mastery=0.9, minutes=120), 45)
    assert new[0].activity_type == ActivityType.WATCH_VIDEO
    assert sum(a.minutes for a in strong) < sum(a.minutes for a in new)
    assert all(a.minutes <= 45 for a in new + strong)


@pytest.mark.parametrize(("minutes", "cap"), [(100, 45), (45, 45), (15, 45), (200, 30), (50, 47)])
def test_split_minutes(minutes, cap):
    parts = split_minutes(minutes, cap)
    assert sum(parts) == minutes
    assert all(p <= cap and p % 5 == 0 for p in parts)
    assert max(parts) - min(parts) <= 5


def test_nested_deadlines_stay_feasible_when_capacity_is_shared():
    # Physics is due first with less total work; Maths has more work but a later exam.
    # Pure "time pressure" would starve Physics near its deadline; the EDF guard prevents it.
    cfg = avail(weekday_minutes=120, weekend_minutes=120)
    topics = [topic(f"p{i}", "phy", minutes=90) for i in range(4)] + [
        topic(f"m{i}", "math", minutes=90) for i in range(10)
    ]
    exams = {"phy": TODAY + timedelta(days=6), "math": TODAY + timedelta(days=15)}
    result = plan(topics, exams, cfg)
    assert result.required_minutes < result.capacity_minutes
    assert result.feasible, result.shortfalls


# --- Milestone 2: mistakes, buckets, adapting ----------------------------------------------


def test_repeated_mistakes_raise_priority_and_add_targeted_review():
    with_mistakes = topic("a", open_mistakes=2)
    without = topic("b")
    s = score_topics([with_mistakes, without], {"phy": TODAY + timedelta(days=14)}, TODAY)
    assert s["a"].score > s["b"].score
    acts = build_activities(with_mistakes, 45)
    assert acts[0].activity_type == ActivityType.REVIEW_MISTAKES
    reason = explain(with_mistakes, s["a"], TODAY + timedelta(days=15))
    assert "2 unresolved mistakes" in reason


def test_buckets():
    from app.models.enums import PriorityBucket
    from app.planning.priority import bucket_for

    topics = [
        topic("weak_hi", weightage=20, mastery=0.2),
        topic("strong_hi", weightage=20, mastery=0.9),
        topic("strong_lo", weightage=2, mastery=0.9),
        topic("easy_far", weightage=1, mastery=0.6, difficulty=1, minutes=15),
    ]
    s = score_topics(topics, {"phy": TODAY + timedelta(days=60)}, TODAY)
    b = {t.id: bucket_for(t, s[t.id]) for t in topics}
    assert b["weak_hi"] == PriorityBucket.NEEDS_ATTENTION
    assert b["strong_hi"] == PriorityBucket.MASTERED_NEEDS_REVISION
    assert b["strong_lo"] == PriorityBucket.DEFERRABLE
    assert b["easy_far"] == PriorityBucket.DEFERRABLE
    assert bucket_for(topics[0], s["weak_hi"], in_shortfall=True) == PriorityBucket.MAY_NOT_FIT


def test_done_activities_are_not_rescheduled():
    full = build_activities(topic("a"), 45)
    partial = build_activities(topic("a"), 45, done=["watch_video", "read"])
    assert len(partial) == len(full) - 2
    assert partial[0].activity_type == ActivityType.HANDWRITTEN_NOTES


def test_day_usage_from_kept_tasks_counts_against_capacity():
    cfg = avail(weekday_minutes=120, weekend_minutes=120)
    result = generate_plan(
        PlanInput(
            today=TODAY,
            topics=[topic(f"t{i}") for i in range(4)],
            exams={"phy": TODAY + timedelta(days=10)},
            availability=cfg,
            day_usage={TODAY: (100, 3)},
        )
    )
    assert minutes_by_day(result)[TODAY] <= 20


def test_custom_weights_change_ranking():
    from app.planning.priority import PriorityWeights

    topics = [topic("heavy", weightage=20, mastery=0.9), topic("gap", weightage=2, mastery=0.1)]
    deadlines = {"phy": TODAY + timedelta(days=14)}
    weightage_only = PriorityWeights(1, 0, 0, 0, 0, 0, 0)
    gap_only = PriorityWeights(0, 1, 0, 0, 0, 0, 0)
    s1 = score_topics(topics, deadlines, TODAY, weightage_only)
    s2 = score_topics(topics, deadlines, TODAY, gap_only)
    assert s1["heavy"].score > s1["gap"].score
    assert s2["gap"].score > s2["heavy"].score
