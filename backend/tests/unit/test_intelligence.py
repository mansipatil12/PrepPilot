"""Milestone 3 pure logic: spaced revision, readiness, recovery modes, weak prerequisites."""

from collections import defaultdict
from datetime import timedelta

from app.models.enums import ActivityType
from app.planning.activities import build_activities
from app.planning.availability import day_capacity
from app.planning.readiness import TopicReadinessInput, subject_readiness
from app.planning.revision import forgetting_risk, initial_state, update
from app.planning.scheduler import PlanInput, RevisionItem, generate_plan
from tests.unit.test_planner import TODAY, avail, topic

# --- Spaced revision -----------------------------------------------------------------------


def test_poor_recall_schedules_earlier_revision():
    state = initial_state(2, TODAY)
    recalled = update(state, 1.0, TODAY, 2)
    recalled = update(recalled, 1.0, recalled.due, 2)
    forgotten = update(recalled, 0.2, recalled.due, 2)
    good_again = update(recalled, 0.9, recalled.due, 2)
    assert (forgotten.due - recalled.due).days == 1
    assert good_again.due > forgotten.due
    assert good_again.interval_days > recalled.interval_days
    assert forgotten.failures == 1 and forgotten.ease < recalled.ease


def test_hard_topics_come_back_sooner_than_easy_ones():
    assert initial_state(3, TODAY).due < initial_state(1, TODAY).due


def test_revision_is_pulled_before_the_exam():
    exam = TODAY + timedelta(days=4)
    state = update(initial_state(1, TODAY), 1.0, TODAY, 1)
    state = update(state, 1.0, TODAY + timedelta(days=1), 1, exam_date=exam)
    assert state.due == exam - timedelta(days=1)


def test_forgetting_risk_rises_over_time_and_resets_on_recall():
    state = update(initial_state(2, TODAY), 1.0, TODAY, 2)
    soon = forgetting_risk(state, TODAY + timedelta(days=1))
    later = forgetting_risk(state, TODAY + timedelta(days=10))
    assert 0 < soon < later < 1
    assert forgetting_risk(None, TODAY) is None
    failed = update(initial_state(2, TODAY), 0.0, TODAY, 2)
    assert forgetting_risk(failed, TODAY) == 1.0


# --- Readiness -----------------------------------------------------------------------------


def r(id, weightage=10.0, completed=False, mastery=None, evidence=0, risk=None):
    return TopicReadinessInput(id, id, weightage, completed, mastery, evidence, risk)


def test_readiness_distinguishes_coverage_from_mastery():
    covered_not_demonstrated = subject_readiness([r(f"t{i}", completed=True) for i in range(4)])
    assert covered_not_demonstrated.coverage == 1.0
    assert covered_not_demonstrated.mastery is None
    assert covered_not_demonstrated.readiness == 0.0
    assert covered_not_demonstrated.provisional

    demonstrated = subject_readiness([r(f"t{i}", mastery=0.8, evidence=4) for i in range(4)])
    assert demonstrated.coverage == 0.0 and demonstrated.readiness == 0.8
    assert not demonstrated.provisional


def test_unassessed_topics_and_forgetting_lower_readiness():
    half = subject_readiness([r("a", mastery=0.9, evidence=10), r("b")])
    assert half.readiness == 0.45 and half.mastery == 0.9 and half.provisional
    fading = subject_readiness([r("a", mastery=0.9, evidence=10, risk=1.0)])
    assert fading.readiness == 0.45
    assert any("hasn't been assessed" in line for line in half.limitations)


def test_weightage_drives_readiness():
    heavy_known = subject_readiness(
        [r("a", 30, mastery=1.0, evidence=5), r("b", 10, mastery=0.0, evidence=5)]
    )
    assert heavy_known.readiness == 0.75


# --- Recovery modes ------------------------------------------------------------------------


def _tight(mode, min_coverage=0.3):
    topics = [topic(f"p{i}", "phy", weightage=float(10 + i), minutes=120) for i in range(6)] + [
        topic(f"m{i}", "math", weightage=float(5 + i), mastery=0.3, minutes=120) for i in range(6)
    ]
    return generate_plan(
        PlanInput(
            today=TODAY,
            topics=topics,
            exams={"phy": TODAY + timedelta(days=5), "math": TODAY + timedelta(days=6)},
            availability=avail(weekday_minutes=90, weekend_minutes=90, max_daily_minutes=90),
            subject_names={"phy": "Physics", "math": "Maths"},
            mode=mode,
            min_coverage=min_coverage,
        )
    )


def test_recovery_modes_never_exceed_workload_limits():
    for mode in ("normal", "balanced", "max_attainable"):
        result = _tight(mode)
        per_day = defaultdict(int)
        for t in result.tasks:
            per_day[t.day] += t.minutes
        assert all(m <= 90 for m in per_day.values()), mode


def test_recovery_covers_more_topics_and_keeps_minimum_coverage_per_subject():
    normal, balanced, maximum = _tight("normal"), _tight("balanced"), _tight("max_attainable")

    def fully_covered(res):  # topics whose whole sequence, ending in a quiz, was scheduled
        return {
            t.topic_id for t in res.tasks if t.activity_type == ActivityType.QUIZ and t.topic_id
        }

    assert len(fully_covered(balanced)) > len(fully_covered(normal))
    assert len(fully_covered(maximum)) > len(fully_covered(normal))
    for res in (balanced, maximum):
        subjects = {t.subject_id for t in res.tasks}
        assert subjects == {"phy", "math"}  # no subject abandoned
        assert sum(s.unscheduled_minutes for s in res.shortfalls) < sum(
            s.unscheduled_minutes for s in normal.shortfalls
        )


def test_rescue_sequences_keep_practice_and_a_check():
    acts = build_activities(topic("a", minutes=120), 45, mode="balanced")
    kinds = [a.activity_type for a in acts]
    assert ActivityType.WATCH_VIDEO not in kinds
    assert ActivityType.PRACTICE_QUESTIONS in kinds and ActivityType.QUIZ in kinds


# --- Revision lane and weak prerequisites --------------------------------------------------


def test_due_revision_is_scheduled_before_new_learning_and_within_limits():
    cfg = avail(weekday_minutes=60, weekend_minutes=60)
    revisions = [RevisionItem("old", "phy", "Old topic", TODAY + timedelta(days=1), 20, 0.6)]
    result = generate_plan(
        PlanInput(
            today=TODAY,
            topics=[topic(f"t{i}", minutes=240) for i in range(5)],
            exams={"phy": TODAY + timedelta(days=8)},
            availability=cfg,
            revisions=revisions,
        )
    )
    day1 = [t for t in result.tasks if t.day == TODAY + timedelta(days=1)]
    assert day1[0].title == "Spaced revision: Old topic"
    assert (
        sum(t.minutes for t in day1) <= day_capacity(cfg, TODAY + timedelta(days=1)).study_minutes
    )


def test_weak_prerequisites_add_targeted_revision_without_blocking():
    t = topic("advanced", weak_prereqs=[("basics", "Basics")])
    acts = build_activities(t, 45)
    assert acts[0].activity_type == ActivityType.REVISE
    assert "Basics" in acts[0].title and "advanced" in acts[0].title
    assert any(a.activity_type == ActivityType.PRACTICE_QUESTIONS for a in acts)
