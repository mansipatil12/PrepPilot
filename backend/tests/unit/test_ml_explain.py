from app.schemas.ml import FeatureValue
from app.services.ml import _top, explain


def test_top_contributions_are_the_three_largest_by_size():
    top = _top(
        [
            {"feature": "a", "value": 0.01},
            {"feature": "b", "value": -0.4},
            {"feature": "c", "value": 0.2},
            {"feature": "d", "value": 0.3},
        ]
    )
    assert [c.feature for c in top] == ["b", "d", "c"]


def test_explanation_names_factors_in_plain_words():
    features = {"prior_accuracy_topic": 0.8, "days_since_last_practice": 12.4}
    text = explain(
        0.72,
        [
            FeatureValue(feature="prior_accuracy_topic", value=0.3),
            FeatureValue(feature="days_since_last_practice", value=-0.1),
        ],
        features,
        fallback=False,
    )
    assert text.startswith("About 72% chance")
    assert "Raising it: your accuracy on this topic so far (80%)." in text
    assert "Lowering it: 12 days since you last practised." in text
    assert "rule-based formula" not in text


def test_fallback_explanation_says_so():
    text = explain(0.5, [FeatureValue(feature="baseline_mastery", value=0.0)], {}, fallback=True)
    assert "Based on your mastery estimate." in text
    assert "rule-based formula" in text
