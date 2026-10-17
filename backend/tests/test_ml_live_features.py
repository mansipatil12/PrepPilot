import uuid
from datetime import timedelta

from app.db.session import SessionLocal
from app.ml.dataset import build_dataset, events_from_db
from app.ml.predict import features_for_topic
from app.models import Topic
from tests.conftest import FIXED_NOW
from tests.helpers import answer_all, answer_key, import_sample, onboard, subject, topics_of


def _quiz_one_topic(client):
    onboard(client)
    syllabus = import_sample(client)
    topic = topics_of(subject(syllabus, "Physics"))[0]
    client.patch(f"/topics/{topic['id']}", json={"self_rating": 4})
    a = client.post(
        "/assessments/diagnostic",
        json={"subject_id": subject(syllabus, "Physics")["id"], "topic_ids": [topic["id"]]},
    ).json()
    answers = answer_all(client, a, correct_topics=(), key=answer_key(a["id"]))
    answers[0]["confidence"] = 3
    res = client.post(f"/assessments/{a['id']}/submit", json={"answers": answers})
    assert res.status_code == 200, res.text
    return uuid.UUID(topic["id"])


def test_features_for_topic_reads_graded_answers(client):
    topic_id = _quiz_one_topic(client)
    with SessionLocal() as db:
        user_id = db.get(Topic, topic_id).user_id
        feats = features_for_topic(db, user_id, topic_id, now=FIXED_NOW + timedelta(days=1))
        empty = features_for_topic(db, user_id, uuid.uuid4(), now=FIXED_NOW)
    assert feats["prior_attempts_topic"] == 3
    assert feats["prior_accuracy_topic"] == 0.0
    assert feats["baseline_mastery"] < 0.5
    assert feats["days_since_last_practice"] == 1.0
    assert feats["self_rating"] == 4
    assert feats["confidence"] is None and feats["time_spent_seconds"] is None
    assert empty["prior_attempts_topic"] == 0 and empty["baseline_mastery"] == 0.5


def test_real_export_is_anonymised(client):
    _quiz_one_topic(client)
    with SessionLocal() as db:
        frame = build_dataset([], events_from_db(db, salt="pepper"))
    assert len(frame) == 3
    assert set(frame["source"]) == {"real"}
    assert frame["student_id"].str.fullmatch(r"R[0-9a-f]{12}").all()
    assert "asha" not in frame.to_csv()
    assert frame["true_ability"].isna().all()
    assert 5 in set(frame["confidence"].dropna())  # "certain" (3) → 5 on the 1–5 scale
