"""Make an Orange-ready copy of the quiz-responses CSV.

Run from the notebooks/ folder:

    python prepare_orange_csv.py

It reads ../backend/ml/data/responses.csv if it exists (the project dataset), otherwise
data/sample_responses.csv, and writes data/responses_orange.csv.

Orange understands a "single-line header": each column name can start with flags and a '#':
    C = continuous (numeric)    D = discrete (categories)    S = string (text)
    c = class (the target)      m = meta (shown, but not used for learning)
For example "cD#correct" means: the column 'correct' is discrete and is the class to predict.
"""

import os

import pandas as pd

REAL_PATH = "../backend/ml/data/responses.csv"
SAMPLE_PATH = "data/sample_responses.csv"
OUT_PATH = "data/responses_orange.csv"

# Flags for each column of the dataset (see docs/AI_CONCEPTS_PLAN.md, section 5.1)
FLAGS = {
    "student_id": "mS",            # meta: an ID, not something to learn from
    "source": "mD",                # meta: synthetic / real label
    "subject": "D",
    "topic": "D",
    "attempt_index": "C",
    "question_difficulty": "D",    # levels 1, 2, 3 (discrete, so Box Plot can group by it)
    "prior_attempts_topic": "C",
    "prior_accuracy_topic": "C",
    "baseline_mastery": "C",
    "days_since_last_practice": "C",
    "self_rating": "C",
    "confidence": "C",
    "time_spent_seconds": "C",
    "true_ability": "mC",          # meta: hidden ground truth, using it to predict would be cheating
    "correct": "cD",               # class: what the model predicts (0 = wrong, 1 = right)
}


def main():
    if os.path.exists(REAL_PATH):
        in_path = REAL_PATH
        print("Using the project dataset:", REAL_PATH)
    else:
        in_path = SAMPLE_PATH
        print("Project dataset not found, using the sample file:", SAMPLE_PATH)

    df = pd.read_csv(in_path)

    missing_cols = [c for c in FLAGS if c not in df.columns]
    if missing_cols:
        raise SystemExit(f"These expected columns are missing from {in_path}: {missing_cols}")

    df = df[list(FLAGS)]                                  # keep the columns in the documented order
    # Whole-number columns with blanks would be saved as 4.0, 5.0 ...; "Int64" keeps them as 4, 5
    for col in ["attempt_index", "question_difficulty", "prior_attempts_topic", "self_rating",
                "confidence", "time_spent_seconds", "correct"]:
        df[col] = df[col].astype("Int64")
    df.columns = [f"{FLAGS[c]}#{c}" for c in df.columns]  # add Orange's header flags
    df.to_csv(OUT_PATH, index=False)                      # blank cells are read by Orange as missing values

    print(f"Wrote {OUT_PATH}: {len(df)} rows, {len(df.columns)} columns")
    print("Header:", ",".join(df.columns))


if __name__ == "__main__":
    main()
