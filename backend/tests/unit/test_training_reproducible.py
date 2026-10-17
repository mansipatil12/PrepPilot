"""Slow: retrain from the committed CSV and check the committed metrics.json is reproduced.

Skipped by default. Run it with either of (from backend/):

    RUN_SLOW=1 uv run pytest tests/unit/test_training_reproducible.py
    uv run pytest -m slow
"""

import json
import math
import subprocess
import sys
import time
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[2]
COMMITTED = BACKEND_DIR / "ml" / "artifacts" / "metrics.json"
DATA = BACKEND_DIR / "ml" / "data" / "responses.csv"
TOLERANCE = 1e-6
# Differs on every run by design.
VOLATILE_KEYS = {"generated_at"}


def _diff(expected, actual, path="$") -> list[str]:
    """Human-readable differences between two JSON values (numbers within TOLERANCE)."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        out = []
        for key in sorted(set(expected) | set(actual)):
            if key in VOLATILE_KEYS:
                continue
            if key not in actual or key not in expected:
                out.append(f"{path}.{key}: only in {'committed' if key in expected else 'new'}")
                continue
            out += _diff(expected[key], actual[key], f"{path}.{key}")
        return out
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return [f"{path}: length {len(expected)} committed vs {len(actual)} new"]
        out = []
        for i, (e, a) in enumerate(zip(expected, actual, strict=True)):
            out += _diff(e, a, f"{path}[{i}]")
        return out
    numbers = (int, float)
    if isinstance(expected, numbers) and isinstance(actual, numbers):
        if not isinstance(expected, bool) and math.isclose(
            expected, actual, rel_tol=0, abs_tol=TOLERANCE
        ):
            return []
    if expected == actual:
        return []
    return [f"{path}: committed {expected!r} vs new {actual!r}"]


@pytest.mark.slow
def test_training_reproduces_committed_metrics(tmp_path):
    started = time.perf_counter()
    res = subprocess.run(
        [sys.executable, "-m", "scripts.train_models", "--data", str(DATA), "--out", str(tmp_path)],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        timeout=1800,
    )
    elapsed = time.perf_counter() - started
    assert res.returncode == 0, res.stdout + res.stderr
    print(f"\nFull training took {elapsed:.1f}s")

    new = json.loads((tmp_path / "metrics.json").read_text())
    committed = json.loads(COMMITTED.read_text())
    differences = _diff(committed, new)
    assert not differences, (
        "Retraining did not reproduce backend/ml/artifacts/metrics.json:\n"
        + "\n".join(differences[:40])
    )
    assert (tmp_path / "model.joblib").exists()
    assert (tmp_path / "decision_tree.txt").read_text() == (
        BACKEND_DIR / "ml" / "artifacts" / "decision_tree.txt"
    ).read_text()
