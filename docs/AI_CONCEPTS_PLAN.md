# Capstone plan: Adaptive Study OS for CBSE Class 12 AI (843)

This plan turns Adaptive Study OS into a CBSE Class 12 Artificial Intelligence capstone for a **team of 3**. It has been checked against the official **2026-27 curriculum** ([843-AI-XII.pdf](https://cbseacademic.nic.in/web_material/Curriculum27/SrSec/843-AI-XII.pdf)) and the **CBSE-IBM AI Projects Cookbook** project guidelines ([pages 3–15](https://cbseacademic.nic.in/web_material/Curriculum25/publication/srsec/843_AI_Projects_Cookbook.pdf)).

## 1. What the marks are for

Total: 100 marks, 50 theory and 50 practical. The project feeds 30 of the practical marks directly and helps with 10 more.

| Component | Marks | What earns it |
|---|---|---|
| Capstone project | 15 | Working AI solution, SDG-aligned, built by the team |
| Project documentation | 6 | The cookbook's 12 steps (section 6) |
| Video | 4 | **Exactly 3 minutes**, fixed order (section 7) |
| Viva voce | 5 | Questions on the capstone and practical file; every member must explain their part |
| Practical file | 10 | 6+ Python programs, 3+ Orange programs, 1 data story (our notebooks double as these) |
| Lab test | 10 | Individual Python and Orange skill; not affected by the project |

Capstone rules from the curriculum:
- groups of 3–5 students;
- aligned with an SDG;
- documented following the cookbook;
- either Python or Orange may be used.

## 2. Project framing

- **SDG 4: Quality Education.** Target 4.1 (effective learning outcomes) and 4.4 (relevant skills).
- **Problem statement (cookbook template):** *How can we help Class 11–12 students preparing for board exams find a way to spend limited study time on the topics they actually don't know yet, so that they can raise their measured topic mastery before the exam rather than re-studying what they already know?*
- **AI question:** can a model trained on quiz history predict whether a student will answer the next question on a topic correctly, better than a hand-written formula? The planner then uses that prediction to prioritise topics.
- **The story:** the original rule-based engine is the **baseline**. Trained models are compared with it using proper metrics, and the best one is deployed into the website with explanations.

## 3. Scope

### Build (today)

| ID | Deliverable | Syllabus units |
|---|---|---|
| **W1** | Synthetic student simulator, dataset export, trained models (logistic regression, decision tree, MLP neural network) vs the rule-based baseline, with full evaluation | U2 Data Science Methodology (validation, metrics), U6 Neural Networks, U1 Python-II |
| **W2** | "Model Lab" page in the app (metrics, confusion matrices, feature importance, fairness check) plus a per-topic "chance you'll get the next question right" with explanation | U2, U3 "website containing an ML model", U8 Data Storytelling |
| **W3** | "Ask my notes": retrieval-augmented answers from uploaded notes with page citations, and a side-by-side "without retrieval" demo of hallucination | U7 Generative AI (LLMs, generative vs discriminative, ethics) |
| **W4** | `notebooks/` practical-file programs (including the TensorFlow °C→°F model), an Excel sheet for U2's MSE/RMSE and confusion-matrix activities, Orange guides, TensorFlow Playground guide, and a data story notebook | U1 Python-II, U4 Orange, U5 Big Data (Orange analytics), U8 Data Storytelling |
| **W5** | Capstone documentation, 3-minute video script, model card, viva preparation | All units; cookbook steps 1–12 |

### Stretch (only if W1–W5 are done)

- **Handwritten-notes OCR** (U3 Making Machines See), framed with the four computer-vision stages: acquisition, preprocessing, feature extraction, analysis.

### Dropped, and why

- **k-means clustering of study patterns:** clustering isn't in the 2026-27 syllabus.
- **Regression model for study time:** low marks value for the effort. Regression is still covered by notebook program P5 (linear regression with a train-test split).
- **A full NLP pipeline in the app:** Class 12 covers NLP only through Orange. W4 covers it with an Orange word cloud of mistake notes.
- **Calling the app "big data":** it isn't. U5 is covered honestly through Orange analytics in W4 and in the documentation.

## 4. Team roles (3 students)

Each member owns one area deeply, so they can answer viva questions on it without help. Cookbook roles are in brackets.

| Member | Owns | Cookbook roles |
|---|---|---|
| **Student A** | W1 + W2: data, models, evaluation, Model Lab | Data expert, prototype builder |
| **Student B** | W3 + the app demo: generative AI, RAG, ethics of LLMs | Information researcher, designer, project leader |
| **Student C** | W4 + W5: notebooks, Orange, data story, documentation, video | Tester, marketing/communications leader, video producer |

All three take part in user testing and write their own individual reflection.

## 5. Shared technical contracts

The workstreams are built in parallel, so they must agree on these.

### 5.1 Dataset CSV: `backend/ml/data/responses.csv`

One row per graded answer. Features are computed only from the student's history **before** that answer, to avoid leakage.

| Column | Type | Notes |
|---|---|---|
| `student_id` | str | Anonymised (`S0001`… for synthetic data, salted hash for real data) |
| `source` | `synthetic` \| `real` | Always present; synthetic data is labelled as such |
| `subject` | str | |
| `topic` | str | |
| `attempt_index` | int | Nth answer by this student on this topic (1-based) |
| `question_difficulty` | int 1–3 | |
| `prior_attempts_topic` | int | Graded answers on this topic before this one |
| `prior_accuracy_topic` | float \| blank | Blank when there are no prior attempts |
| `baseline_mastery` | float | The existing `beta-recency-v2` estimate just before this answer |
| `days_since_last_practice` | float \| blank | |
| `self_rating` | int 1–5 \| blank | Deliberately often missing, for the missing-value practical |
| `confidence` | int 1–5 \| blank | The app records 1–3 per question, mapped to 1, 3 or 5 |
| `time_spent_seconds` | int \| blank | |
| `true_ability` | float \| blank | Synthetic only: the hidden ground truth |
| `correct` | 0/1 | **Label** |

The split is **by student**: 80% of students train, 20% test, and 5-fold cross-validation (grouped by student) runs on the training set.

### 5.2 Metrics file: `backend/ml/artifacts/metrics.json`

```json
{
  "generated_at": "ISO-8601",
  "dataset": {"rows": 0, "students": 0, "synthetic_rows": 0, "real_rows": 0,
              "train_students": 0, "test_students": 0, "positive_rate": 0.0},
  "models": [{
    "id": "baseline_formula | logistic_regression | decision_tree | mlp",
    "name": "Human-readable name",
    "kind": "baseline | ml",
    "description": "One sentence a Class 12 student can say in the viva",
    "metrics": {"accuracy": 0.0, "precision": 0.0, "recall": 0.0, "f1": 0.0, "roc_auc": 0.0},
    "cv": {"k": 5, "f1_mean": 0.0, "f1_std": 0.0},
    "confusion_matrix": [[0, 0], [0, 0]],
    "feature_importance": [{"feature": "prior_accuracy_topic", "value": 0.0}],
    "learning_curve": [{"train_size": 0, "train_f1": 0.0, "val_f1": 0.0}]
  }],
  "best_model_id": "…",
  "fairness": [{"group": "weak students | average | strong students", "n": 0,
                "accuracy": 0.0, "f1": 0.0}],
  "notes": ["Synthetic data: …"]
}
```

`confusion_matrix` is `[[TN, FP], [FN, TP]]`. The best model is saved as `backend/ml/artifacts/model.joblib`.

### 5.3 Prediction API in Python: `backend/app/ml/predict.py`

```python
def predict_next_correct(features: dict) -> dict:
    """features: the CSV feature columns (no label, ids or true_ability).
    Returns {"probability": float, "model_id": str, "model_name": str,
             "contributions": [{"feature": str, "value": float}], "is_fallback": bool}.
    Falls back to the baseline formula (is_fallback=True) if no trained model exists."""

def features_for_topic(db, student_id, topic_id, difficulty: int = 2) -> dict:
    """Build the same features from the live database for the next question on a topic."""
```

### 5.4 Rules every workstream follows

- **Advisory only:** trained models advise, and the deterministic planner stays in charge and stays the fallback.
- **Explainability:** every prediction shown to a student comes with its main contributing factors.
- **Labelling:** synthetic data and AI-generated text are always labelled.
- **No new heavy runtime dependencies in the app:** scikit-learn, numpy, pandas and joblib are allowed. TensorFlow appears only in notebooks. The **TensorFlow Celsius→Fahrenheit model is evaluated in practicals** (U6) and is a required practical-file program; only its Keras variant is for advanced learners.
- **Privacy:** with an API key set, Ask my notes and revision packs send note text to the Anthropic API. Students must be told this, and it is disclosed in the docs.
- **Existing tests keep passing:** new code gets its own tests, and `ruff` stays clean.

## 6. Documentation (cookbook steps → files in `docs/capstone/`)

| Cookbook step | Content | Who / how |
|---|---|---|
| 1. Prepare for the project | Local issue: wasted revision time before boards | Drafted; team edits |
| 2. Form a team | Roles table (section 4), communication plan, **meeting minutes log** | Team fills in minutes |
| 3. Define the problem | Problem statement (section 2); why AI fits (pattern-finding in data, recommender) | Drafted |
| 4. Understand your users | Interview questions, **empathy map**, refined statement | **Team interviews 3–5 classmates** |
| 5. Brainstorm | Ideas list, **priority grid** (value vs ease), chosen idea | Drafted; team confirms |
| 6. Design the solution | User flow / storyboard | Drafted from the app |
| 7. Collect data | Simulator, consented real data, privacy, bias | Drafted from W1 |
| 8. Build the prototype | Architecture, models, tools used | Drafted from W1–W3 |
| 9. Test the prototype | Test plan, **feedback form**, observations, changes made | **Team runs sessions** |
| 10. Team reflection | Template | Team writes |
| 11. Individual reflections | One template per member | **Each member writes their own** |
| 12. Video pitch | Script (section 7) | Team records |

The **Data Science Methodology** report (Business understanding → Analytic approach → Data requirements → Data collection → Data understanding → Data preparation → Modelling → Evaluation → Deployment → Feedback) is a separate chapter, mapped onto W1's actual numbers.

## 7. Video: exactly 3:00

| Time | Segment (required order) | Speaker |
|---|---|---|
| 0:00–0:25 | Problem statement | B |
| 0:25–0:40 | SDG 4 alignment | B |
| 0:40–1:30 | AI concepts used: dataset, classifier vs baseline, metrics, neural network, RAG, generative vs discriminative | A |
| 1:30–2:30 | Working of the project: live demo | C |
| 2:30–2:50 | Conclusion and future work | C |
| 2:50–3:00 | Acknowledgement to the teacher | All |

## 8. Things only the team can do

- Interview classmates and build the empathy map.
- Run user tests with 3–5 classmates and record feedback.
- Get consent before using any real classmate data.
- Build the Orange workflows in the Orange GUI and paste screenshots into the practical file. The guides are written for you, but the lab test checks *your* skill.
- Write meeting minutes and individual reflections.
- Record and edit the video.
- Read and understand your own workstream before the viva (`docs/capstone/06-viva-prep.md`).

## 9. Open questions

1. **Submission and viva dates:** not yet known.
2. **Real data:** confirm with the teacher whether consented classmate data is expected, or whether clearly labelled synthetic data is acceptable.
