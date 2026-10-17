"""The Orange CSV script, the Excel workbook script and the Orange workflow files."""

import subprocess
import sys
import xml.etree.ElementTree as ET

import pandas as pd
import pytest
from openpyxl import load_workbook

from conftest import NOTEBOOKS_DIR

ORANGE_HEADER = [
    "mS#student_id",
    "mD#source",
    "D#subject",
    "D#topic",
    "C#attempt_index",
    "D#question_difficulty",
    "C#prior_attempts_topic",
    "C#prior_accuracy_topic",
    "C#baseline_mastery",
    "C#days_since_last_practice",
    "C#self_rating",
    "C#confidence",
    "C#time_spent_seconds",
    "mC#true_ability",
    "cD#correct",
]


def run_script(workdir, script):
    res = subprocess.run(
        [sys.executable, script], cwd=workdir, capture_output=True, text=True, timeout=300
    )
    assert res.returncode == 0, res.stdout + res.stderr
    return res.stdout


def test_prepare_orange_csv(workdir, dataset):
    out = run_script(workdir, "prepare_orange_csv.py")
    assert "Using the project dataset" in out

    path = workdir / "data" / "responses_orange.csv"
    header = path.read_text(encoding="utf-8").splitlines()[0]
    assert header.split(",") == ORANGE_HEADER

    rows = len(pd.read_csv(path))
    assert rows == len(pd.read_csv(dataset))
    assert f"{rows} rows, {len(ORANGE_HEADER)} columns" in out


def test_committed_orange_csv_matches_the_dataset(dataset):
    """The committed copy should be rebuilt whenever the dataset changes."""
    path = NOTEBOOKS_DIR / "data" / "responses_orange.csv"
    assert path.read_text(encoding="utf-8").splitlines()[0].split(",") == ORANGE_HEADER
    assert len(pd.read_csv(path)) == len(pd.read_csv(dataset))


def _formula(ws, label: str) -> str:
    """The value in column B of the row whose column A is `label`."""
    for row in ws.iter_rows(min_col=1, max_col=2):
        if row[0].value == label:
            return row[1].value
    raise AssertionError(f"{ws.title}: no row labelled {label!r}")


def _assert_formula(ws, label: str, *parts: str) -> None:
    value = _formula(ws, label)
    assert isinstance(value, str) and value.startswith("="), (
        f"{ws.title}!{label}: expected a formula, found the value {value!r}"
    )
    for part in parts:
        assert part in value.upper(), f"{ws.title}!{label}: {value!r} should use {part}"


def test_make_u2_metrics_writes_formulas(workdir):
    target = workdir / "excel" / "U2_metrics.xlsx"
    target.unlink()  # prove the script (not the committed copy) produced it
    run_script(workdir, "excel/make_u2_metrics.py")
    wb = load_workbook(target)  # data_only=False: formulas, not cached values

    mse = wb["MSE_RMSE"]
    _assert_formula(mse, "MSE = sum of squared errors / n", "AVERAGE(")
    _assert_formula(mse, "RMSE = square root of MSE", "SQRT(")
    _assert_formula(mse, "Check: MSE with SUMXMY2", "SUMXMY2(")
    # Per-row error and squared error are formulas too; actual/predicted are typed inputs.
    assert mse["E5"].value == "=C5-D5" and mse["F5"].value == "=E5^2"
    assert isinstance(mse["C5"].value, int | float)

    cm = wb["Confusion_Matrix"]
    _assert_formula(cm, "Accuracy", "C6", "B5")
    _assert_formula(cm, "Precision", "C6", "C5")
    _assert_formula(cm, "Recall", "C6", "B6")
    _assert_formula(cm, "F1 score", "2*")
    for ref in ("B5", "C5", "B6", "C6"):
        assert isinstance(cm[ref].value, int) and cm[ref].value > 0, ref


@pytest.mark.parametrize("path", sorted(NOTEBOOKS_DIR.glob("orange/*.ows")), ids=lambda p: p.name)
def test_orange_workflow_is_valid(path):
    root = ET.parse(path).getroot()
    assert root.tag == "scheme"
    nodes = root.findall("./nodes/node")
    links = root.findall("./links/link")
    assert nodes, f"{path.name} has no nodes"
    assert links, f"{path.name} has no links"
    ids = {n.get("id") for n in nodes}
    assert any(n.get("name") == "File" for n in nodes), f"{path.name} has no File widget"
    for link in links:
        assert link.get("source_node_id") in ids and link.get("sink_node_id") in ids, (
            f"{path.name}: link {link.get('id')} points at a missing node"
        )


def test_there_are_three_orange_workflows():
    assert len(list(NOTEBOOKS_DIR.glob("orange/*.ows"))) == 3
