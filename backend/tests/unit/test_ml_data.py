from dataclasses import replace
from datetime import UTC, datetime, timedelta

from app.assessment.mastery import Evidence, estimate_mastery
from app.ml import simulator
from app.ml.dataset import DATA_PATH, anonymise, build_dataset, read_csv, write_csv
from app.ml.features import CSV_COLUMNS, AnswerEvent, build_rows, next_question_features

T0 = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)


def _history(n=6):
    return [
        AnswerEvent(
            "S0001",
            "Maths",
            "Matrices",
            T0 + timedelta(days=i),
            difficulty=1 + i % 3,
            correct=i % 2 == 0,
            confidence=3,
            time_spent_seconds=40 + i,
        )
        for i in range(n)
    ]


def test_simulator_is_deterministic():
    a = simulator.simulate(n_students=5, seed=7)
    b = simulator.simulate(n_students=5, seed=7)
    c = simulator.simulate(n_students=5, seed=8)
    assert a == b
    assert a != c
    assert {e.source for e in a} == {"synthetic"}


def test_simulator_has_spread_of_ability_and_missing_values():
    events = simulator.simulate(n_students=40, seed=1)
    rows = build_dataset(events)
    by_student = rows.groupby("student_id")["correct"].mean()
    assert by_student.min() < 0.45 and by_student.max() > 0.8
    assert 0.2 < rows["self_rating"].isna().mean() < 0.8
    assert 0.1 < rows["confidence"].isna().mean() < 0.6
    assert set(rows["confidence"].dropna().unique()) <= {1, 3, 5}


def test_three_parameter_logistic_has_guessing_floor():
    assert simulator.p_correct(-50, 0) == simulator.GUESS
    assert abs(simulator.p_correct(0, 0) - (0.25 + 0.75 * 0.5)) < 1e-9
    assert simulator.p_correct(50, 0) > 0.999


def test_features_use_only_earlier_answers():
    history = _history()
    rows = build_rows(history)
    changed = [*history[:3], *(replace(e, correct=not e.correct) for e in history[3:])]
    changed_rows = build_rows(changed)
    for i in range(4):  # row 3's own label changes, but none of its features
        feats = {k: v for k, v in rows[i].items() if k != "correct"}
        assert feats == {k: v for k, v in changed_rows[i].items() if k != "correct"}
    assert rows[4]["prior_accuracy_topic"] != changed_rows[4]["prior_accuracy_topic"]


def test_baseline_mastery_comes_from_the_existing_estimator():
    history = _history()
    rows = build_rows(history)
    assert rows[0]["baseline_mastery"] == 0.5 and rows[0]["prior_accuracy_topic"] is None
    expected = estimate_mastery(
        [Evidence(e.correct, e.difficulty, e.answered_at) for e in history[:4]],
        now=history[4].answered_at,
    ).value
    assert rows[4]["baseline_mastery"] == expected
    assert rows[4]["prior_attempts_topic"] == 4 and rows[4]["attempt_index"] == 5
    assert rows[4]["days_since_last_practice"] == 1.0


def test_next_question_features_match_the_row_builder():
    history = _history()
    nxt = next_question_features(history[:4], history[4].answered_at, history[4].difficulty)
    row = build_rows(history)[4]
    for key in ("baseline_mastery", "prior_accuracy_topic", "prior_attempts_topic"):
        assert nxt[key] == row[key]
    assert nxt["confidence"] is None and nxt["time_spent_seconds"] is None


def test_csv_columns_match_the_contract(tmp_path):
    path = write_csv(build_dataset(simulator.simulate(n_students=3)), tmp_path / "r.csv")
    frame = read_csv(path)
    assert list(frame.columns) == CSV_COLUMNS
    assert set(frame["correct"].unique()) <= {0, 1}
    assert frame["question_difficulty"].between(1, 3).all()
    assert frame["true_ability"].notna().all()


def test_committed_csv_matches_the_contract():
    if DATA_PATH.exists():
        assert list(read_csv(DATA_PATH).columns) == CSV_COLUMNS


def test_anonymised_ids_are_salted_hashes():
    uid = "8a0f6c4e-0000-4000-8000-000000000001"
    assert anonymise(uid, "a") == anonymise(uid, "a")
    assert anonymise(uid, "a") != anonymise(uid, "b")
    assert uid not in anonymise(uid, "a") and anonymise(uid, "a").startswith("R")
