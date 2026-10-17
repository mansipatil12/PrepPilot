"""Calibration and mastery-v2 behaviour required by SPEC §16 and §29."""

from datetime import UTC, datetime, timedelta

from app.assessment.calibration import CalibrationAction, CalibrationStatus, calibrate
from app.assessment.mastery import Evidence, MasteryBand, Trend, estimate_mastery

NOW = datetime(2026, 11, 2, tzinfo=UTC)


def ev(correct, difficulty=2, days_ago=0):
    return Evidence(correct, difficulty, NOW - timedelta(days=days_ago))


def test_high_confidence_with_repeated_poor_results_triggers_reassessment():
    est = estimate_mastery([ev(False)] * 5 + [ev(True)], NOW)
    cal = calibrate(5, est)
    assert cal.status == CalibrationStatus.OVERCONFIDENT
    assert cal.action == CalibrationAction.REASSESS
    assert "5/5" in cal.message


def test_strong_results_are_not_downgraded_by_low_confidence():
    evidence = [ev(True)] * 6
    est = estimate_mastery(evidence, NOW)
    cal = calibrate(1, est)
    assert est.band == MasteryBand.STRONG  # mastery unaffected by the rating
    assert cal.status == CalibrationStatus.UNDERCONFIDENT
    assert cal.action == CalibrationAction.VALIDATE  # short check, not extra revision


def test_insufficient_evidence_draws_no_conclusion():
    est = estimate_mastery([ev(False), ev(False)], NOW)
    cal = calibrate(5, est)
    assert cal.status == CalibrationStatus.INSUFFICIENT_EVIDENCE
    assert est.provisional
    assert "not enough" in cal.message


def test_aligned_and_unrated():
    est = estimate_mastery([ev(True)] * 3 + [ev(False)], NOW)
    assert calibrate(3, est).status == CalibrationStatus.ALIGNED
    assert calibrate(None, est).status == CalibrationStatus.NOT_RATED
    assert calibrate(None, estimate_mastery([], NOW)).action == CalibrationAction.ASSESS


def test_recent_answers_outweigh_old_ones():
    old_wrong_recent_right = estimate_mastery(
        [ev(False, days_ago=60)] * 4 + [ev(True, days_ago=1)] * 4, NOW
    )
    old_right_recent_wrong = estimate_mastery(
        [ev(True, days_ago=60)] * 4 + [ev(False, days_ago=1)] * 4, NOW
    )
    assert old_wrong_recent_right.value > 0.6 > old_right_recent_wrong.value


def test_trend_and_uncertainty():
    improving = estimate_mastery([ev(False, days_ago=10)] * 3 + [ev(True, days_ago=1)] * 3, NOW)
    assert improving.trend == Trend.IMPROVING
    few = estimate_mastery([ev(True)], NOW)
    many = estimate_mastery([ev(True)] * 12, NOW)
    assert few.uncertainty > many.uncertainty
    assert few.trend is None  # not enough answers to call a trend
