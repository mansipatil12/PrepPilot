"""Train and evaluate the next-answer models; write backend/ml/artifacts/.

Usage:
    uv run python -m scripts.train_models            # uses backend/ml/data/responses.csv
    uv run python -m scripts.train_models --regenerate

Writes metrics.json (plan §5.2), model.joblib (best model) and decision_tree.txt.
If the CSV doesn't exist (or --regenerate), it is first built from the simulator.
"""

import argparse
from pathlib import Path

from app.ml import simulator
from app.ml.dataset import DATA_PATH, build_dataset, read_csv, write_csv
from app.ml.train import ARTIFACTS_DIR, train_all


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and evaluate the models.")
    parser.add_argument("--data", type=Path, default=DATA_PATH)
    parser.add_argument("--out", type=Path, default=ARTIFACTS_DIR)
    parser.add_argument("--regenerate", action="store_true", help="rebuild the synthetic CSV")
    parser.add_argument("--quick", action="store_true", help="fewer iterations (smoke test)")
    args = parser.parse_args()

    if args.regenerate or not args.data.exists():
        write_csv(build_dataset(simulator.simulate()), args.data)
        print(f"Wrote {args.data}")
    metrics = train_all(read_csv(args.data), args.out, quick=args.quick)

    print(f"\n{'model':<22}{'acc':>7}{'prec':>7}{'rec':>7}{'f1':>7}{'auc':>7}{'cv f1':>14}")
    for m in metrics["models"]:
        s, cv = m["metrics"], m["cv"]
        print(
            f"{m['id']:<22}{s['accuracy']:>7.3f}{s['precision']:>7.3f}{s['recall']:>7.3f}"
            f"{s['f1']:>7.3f}{s['roc_auc']:>7.3f}   {cv['f1_mean']:.3f}±{cv['f1_std']:.3f}"
        )
    print(f"\nbest: {metrics['best_model_id']}")
    for g in metrics["fairness"]:
        print(f"  {g['group']:<16} n={g['n']:<6} acc={g['accuracy']:.3f} f1={g['f1']:.3f}")
    print(f"\nWrote {args.out}")


if __name__ == "__main__":
    main()
