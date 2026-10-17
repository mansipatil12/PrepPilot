"""Synthetic students for training data, using item response theory (IRT). Seeded, deterministic.

Every simulated student has a hidden ability θ (a "logit": 0 is average, +1 strong, -1 weak) for
each topic. Every question has a difficulty b. The chance of a correct answer is the
three-parameter logistic (3PL) model:

    P(correct) = c + (1 − c) · sigmoid(a · (θ − b))         sigmoid(x) = 1 / (1 + e^(−x))

- c = 0.25 is the guessing chance on a 4-option multiple-choice question.
- a is the topic's discrimination: how sharply the topic separates weak from strong students.
- b = topic difficulty + QUESTION_OFFSET[question difficulty 1–3] (easy −1, medium 0, hard +1).

Ability changes over time:

- **Learning:** after every answer, θ rises by the student's learning rate (about 0.03–0.10).
- **Forgetting:** before a session, θ falls by FORGET_PER_DAY for each day since the student last
  practised the topic, capped at MAX_FORGET for one gap.

Students differ: general ability g ~ Normal(0, 1), and each topic's starting θ = g + Normal(0, 0.6),
so there are weak, average and strong students and each has stronger and weaker topics.
Practice is spread over SIM_DAYS simulated days in 1–6 sessions per topic, 3–8 questions each.

Noisy correlates of θ (they hint at ability, but are not the answer):

- `confidence` (1–5): the app asks "how sure?" as 1–3; that is generated from θ − b plus noise
  and a personal over/under-confidence bias, then mapped to 1, 3, 5 exactly as the app does.
  Some students skip it most of the time, others only sometimes.
- `self_rating` (1–5): a topic rating given at the start of some sessions, from θ plus bias and
  noise. About 40% of students never rate, so this column is often blank.
- `time_spent_seconds`: longer for harder questions and for students below the question's level,
  with log-normal noise; occasionally not reported.

`true_ability` in the output is θ **as a logit** at the moment of the answer (before learning
from it). It is the hidden ground truth and is never a model input.
"""

import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import numpy as np

from app.assessment.calibration import confidence_to_rating
from app.ml.features import AnswerEvent

GUESS = 0.25
QUESTION_OFFSET = {1: -1.0, 2: 0.0, 3: 1.0}
FORGET_PER_DAY = 0.02
MAX_FORGET = 0.6
SIM_DAYS = 90
START = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)
DEFAULT_SEED = 843
DEFAULT_STUDENTS = 300


@dataclass(frozen=True)
class SimTopic:
    subject: str
    name: str
    difficulty: float  # b of a medium question
    discrimination: float  # a


TOPICS = [
    SimTopic("Physics", "Electrostatics", 0.3, 1.2),
    SimTopic("Physics", "Current Electricity", 0.0, 1.4),
    SimTopic("Physics", "Optics", 0.6, 1.1),
    SimTopic("Chemistry", "Solutions", -0.4, 1.3),
    SimTopic("Chemistry", "Electrochemistry", 0.5, 1.2),
    SimTopic("Chemistry", "Organic Chemistry Basics", 0.8, 1.0),
    SimTopic("Maths", "Matrices", -0.6, 1.5),
    SimTopic("Maths", "Integrals", 0.7, 1.3),
]


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def p_correct(theta: float, b: float, a: float = 1.0, c: float = GUESS) -> float:
    """3PL item response function."""
    return c + (1.0 - c) * sigmoid(a * (theta - b))


def _sure_1_to_3(z: float) -> int:
    return 1 if z < -0.6 else 2 if z < 0.9 else 3


def simulate(
    n_students: int = DEFAULT_STUDENTS,
    seed: int = DEFAULT_SEED,
    topics: list[SimTopic] | None = None,
) -> list[AnswerEvent]:
    """Simulated graded answers for `n_students`; the same seed always gives the same answers."""
    topics = topics or TOPICS
    rng = np.random.default_rng(seed)
    events: list[AnswerEvent] = []
    for s in range(n_students):
        sid = f"S{s + 1:04d}"
        g = rng.normal(0.0, 1.0)
        learn_rate = rng.uniform(0.03, 0.10)
        conf_bias = rng.normal(0.0, 0.6)  # >0 overconfident, <0 underconfident
        conf_skip = 0.85 if rng.random() < 0.25 else 0.12
        rates_topics = rng.random() >= 0.4
        speed = rng.lognormal(0.0, 0.25)
        for topic in topics:
            theta = g + rng.normal(0.0, 0.6)
            n_sessions = int(rng.integers(1, 7))
            days = np.sort(rng.choice(SIM_DAYS, size=n_sessions, replace=False))
            last_day: float | None = None
            self_rating: int | None = None
            for day in days:
                if last_day is not None:
                    theta -= min(MAX_FORGET, FORGET_PER_DAY * (day - last_day))
                last_day = float(day)
                if rates_topics and rng.random() < 0.5:
                    raw = 3 + 1.2 * (theta + conf_bias) + rng.normal(0.0, 0.8)
                    self_rating = int(np.clip(round(raw), 1, 5))
                moment = START + timedelta(days=int(day), minutes=int(rng.integers(0, 12 * 60)))
                for _ in range(int(rng.integers(3, 9))):
                    difficulty = int(rng.choice([1, 2, 3], p=[0.3, 0.45, 0.25]))
                    b = topic.difficulty + QUESTION_OFFSET[difficulty]
                    correct = rng.random() < p_correct(theta, b, topic.discrimination)
                    confidence = None
                    if rng.random() >= conf_skip:
                        z = (theta - b) + conf_bias + rng.normal(0.0, 0.9)
                        confidence = confidence_to_rating(_sure_1_to_3(z))
                    seconds = None
                    if rng.random() >= 0.05:
                        base = 45 * (1 + 0.5 * (difficulty - 1)) * speed
                        raw_t = base * math.exp(-0.25 * (theta - b)) * rng.lognormal(0.0, 0.35)
                        seconds = int(np.clip(round(raw_t), 5, 3600))
                    events.append(
                        AnswerEvent(
                            student_id=sid,
                            subject=topic.subject,
                            topic=topic.name,
                            answered_at=moment,
                            difficulty=difficulty,
                            correct=bool(correct),
                            confidence=confidence,
                            self_rating=self_rating,
                            time_spent_seconds=seconds,
                            true_ability=round(float(theta), 4),
                            source="synthetic",
                        )
                    )
                    theta += learn_rate
                    moment += timedelta(seconds=(seconds or 60) + int(rng.integers(5, 30)))
    return events
