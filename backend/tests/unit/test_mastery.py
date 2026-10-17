from app.assessment.mastery import Evidence, MasteryBand, estimate_mastery


def test_no_evidence_is_not_assessed_and_provisional():
    est = estimate_mastery([])
    assert est.value is None
    assert est.band == MasteryBand.NOT_ASSESSED
    assert est.provisional


def test_single_easy_correct_answer_does_not_jump_to_strong():
    est = estimate_mastery([Evidence(True, 1)])
    assert est.band != MasteryBand.STRONG
    assert est.value < 0.7
    assert est.provisional


def test_small_sample_is_provisional_even_when_perfect():
    est = estimate_mastery([Evidence(True, 2)] * 3)
    assert est.provisional
    assert est.value == 0.8


def test_consistent_correct_answers_reach_strong_with_enough_evidence():
    est = estimate_mastery([Evidence(True, 2)] * 6)
    assert est.band == MasteryBand.STRONG
    assert not est.provisional


def test_consistent_wrong_answers_are_weak():
    est = estimate_mastery([Evidence(False, 2)] * 5)
    assert est.band == MasteryBand.WEAK


def test_hard_questions_count_more_than_easy_ones():
    hard_right_easy_wrong = estimate_mastery([Evidence(True, 3), Evidence(False, 1)])
    easy_right_hard_wrong = estimate_mastery([Evidence(True, 1), Evidence(False, 3)])
    assert hard_right_easy_wrong.value > easy_right_hard_wrong.value


def test_estimate_is_deterministic():
    ev = [Evidence(True, 1), Evidence(False, 2), Evidence(True, 3)]
    assert estimate_mastery(ev) == estimate_mastery(list(ev))
