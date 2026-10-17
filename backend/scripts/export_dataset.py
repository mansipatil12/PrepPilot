"""Write backend/ml/data/responses.csv (plan §5.1): synthetic rows, plus real ones if asked.

Usage:
    uv run python -m scripts.export_dataset                       # synthetic only
    uv run python -m scripts.export_dataset --include-real --salt "$ML_EXPORT_SALT"

Real rows: graded answers from the database, student ids replaced by a salted hash, and no
names or emails. Only include classmates who have given consent.
"""

import argparse
import os
import secrets
from pathlib import Path

from app.ml import simulator
from app.ml.dataset import DATA_PATH, build_dataset, events_from_db, write_csv


def main() -> None:
    parser = argparse.ArgumentParser(description="Export the ML dataset CSV.")
    parser.add_argument("--students", type=int, default=simulator.DEFAULT_STUDENTS)
    parser.add_argument("--seed", type=int, default=simulator.DEFAULT_SEED)
    parser.add_argument("--include-real", action="store_true", help="append anonymised DB rows")
    parser.add_argument("--salt", default=os.environ.get("ML_EXPORT_SALT"))
    parser.add_argument("--out", type=Path, default=DATA_PATH)
    args = parser.parse_args()

    synthetic = simulator.simulate(args.students, args.seed)
    real = []
    if args.include_real:
        from app.db.session import SessionLocal

        salt = args.salt
        if not salt:
            salt = secrets.token_hex(16)
            print("No --salt / ML_EXPORT_SALT given: using a random salt (ids change per run).")
        with SessionLocal() as db:
            real = events_from_db(db, salt=salt)
    frame = build_dataset(synthetic, real)
    path = write_csv(frame, args.out)
    synth = int((frame["source"] == "synthetic").sum())
    print(f"Wrote {path}: {len(frame)} rows ({synth} synthetic, {len(frame) - synth} real).")


if __name__ == "__main__":
    main()
