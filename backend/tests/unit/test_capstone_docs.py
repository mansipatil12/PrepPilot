"""The capstone docs quote the numbers in ml/artifacts/metrics.json; keep them in step.

If a test here fails after retraining, update the named doc (see docs/capstone/PLACEHOLDERS.md
for where each number comes from). Lines are found by their text, never by line number.
Rounding follows the docs: metrics to 2 dp, CV standard deviations to 3 dp, counts with commas.
"""

import json
import re
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[2]
DOCS = BACKEND_DIR.parent / "docs" / "capstone"
METRICS = json.loads((BACKEND_DIR / "ml" / "artifacts" / "metrics.json").read_text())

MODELS = {m["id"]: m for m in METRICS["models"]}
BEST = MODELS[METRICS["best_model_id"]]
BASELINE = MODELS["baseline_formula"]
FAIR = {g["group"]: g for g in METRICS["fairness"]}
DATASET = METRICS["dataset"]

# How each model is named in the 02 comparison table.
TABLE_NAMES = {
    "baseline_formula": "Baseline formula",
    "logistic_regression": "Logistic regression",
    "decision_tree": "Decision tree",
    "mlp": "MLP neural network",
}
FAIR_ROWS = {
    "weak students": "Weak students",
    "average": "Average",
    "strong students": "Strong students",
}
ALLOWED_PLACEHOLDERS = {"DEMO_PROBABILITY", "TEACHER_NAME", "PLACEHOLDER"}


def m2(value: float) -> str:
    return f"{value:.2f}"


def count(value: int) -> str:
    return f"{value:,}"


def cv(model: dict) -> str:
    return f"{model['cv']['f1_mean']:.2f} ± {model['cv']['f1_std']:.3f}"


def _read(name: str) -> str:
    return (DOCS / name).read_text(encoding="utf-8")


def _lines(name: str, locator: str) -> list[str]:
    """Lines of `name` matching the regex `locator`; fails if there are none."""
    found = [line for line in _read(name).splitlines() if re.search(locator, line)]
    assert found, f"docs/capstone/{name}: no line matches {locator!r} (was it reworded?)"
    return found


def _has(line: str, value: str) -> bool:
    """`value` appears as a whole number in `line` (0.78 doesn't match inside 0.785)."""
    return re.search(rf"(?<![\d.,]){re.escape(value)}(?![\d]|\.\d|,\d)", line) is not None


def assert_quotes(name: str, locator: str, **expected: str) -> None:
    for line in _lines(name, locator):
        for what, value in expected.items():
            assert _has(line, value), (
                f"docs/capstone/{name}: stale {what}; expected {value} (metrics.json) "
                f"in the line: {line.strip()}"
            )


def _cells(line: str) -> list[str]:
    return [c.strip().strip("*").strip() for c in line.strip().strip("|").split("|")]


def _table_lines(name: str, header: str) -> list[str]:
    """The rows of the Markdown table whose header line matches the regex `header`."""
    lines = _read(name).splitlines()
    start = next((i for i, line in enumerate(lines) if re.search(header, line)), None)
    assert start is not None, f"docs/capstone/{name}: no table header matches {header!r}"
    rows = []
    for line in lines[start + 2 :]:  # skip the header and its |---| separator
        if not line.startswith("|"):
            break
        rows.append(line)
    return rows


def table_row(name: str, first_cell: str, header: str | None = None) -> list[str]:
    """The cells after the first one, for the table row starting with `first_cell`.

    With `header`, only that table is searched (the same first cell may appear in another).
    """
    pattern = rf"^\|\s*{re.escape(first_cell)}\s*\|"
    if header:
        rows = [line for line in _table_lines(name, header) if re.search(pattern, line)]
        assert rows, f"docs/capstone/{name}: no row {first_cell!r} in the table {header!r}"
    else:
        rows = _lines(name, pattern)
    assert len(rows) == 1, f"docs/capstone/{name}: {len(rows)} rows start with {first_cell!r}"
    return _cells(rows[0])[1:]


def assert_row(name: str, first_cell: str, expected: list[str], header: str | None = None) -> None:
    cells = table_row(name, first_cell, header)
    assert cells == expected, (
        f"docs/capstone/{name}: stale row '{first_cell}'; it reads {cells} but metrics.json "
        f"gives {expected}"
    )


# --- 02 data science methodology -------------------------------------------------------------


@pytest.mark.parametrize("model_id", list(TABLE_NAMES))
def test_methodology_comparison_table_rows(model_id):
    model = MODELS[model_id]
    s = model["metrics"]
    expected = [m2(s[k]) for k in ("accuracy", "precision", "recall", "f1", "roc_auc")]
    assert_row(
        "02-data-science-methodology.md",
        TABLE_NAMES[model_id],
        [*expected, cv(model)],
        header=r"^\| Model \| Accuracy \| Precision \|",
    )


def test_methodology_best_model_sentence():
    gain = BEST["metrics"]["f1"] - BASELINE["metrics"]["f1"]
    assert_quotes(
        "02-data-science-methodology.md",
        r"Best model:",
        best_model_name=BEST["name"],
        best_f1=m2(BEST["metrics"]["f1"]),
        baseline_f1=m2(BASELINE["metrics"]["f1"]),
        f1_gain=f"{gain:+.2f}",
    )


def test_methodology_dataset_table():
    doc = "02-data-science-methodology.md"
    assert_row(doc, "Total rows (graded answers)", [count(DATASET["rows"])])
    assert_row(doc, "Students", [count(DATASET["students"])])
    assert_row(doc, "Synthetic rows", [count(DATASET["synthetic_rows"])])
    assert_row(doc, "Real rows", [count(DATASET["real_rows"])])
    assert_row(doc, "Students in training set", [count(DATASET["train_students"])])
    assert_row(doc, "Students in test set", [count(DATASET["test_students"])])
    assert_row(doc, "Share of answers that were correct", [f"{DATASET['positive_rate']:.0%}"])


def test_best_confusion_matrix():
    (tn, fp), (fn, tp) = BEST["confusion_matrix"]
    for doc, locator in (
        ("02-data-science-methodology.md", r"TN = |TP = "),
        ("03-model-card.md", r"Confusion matrix \(test set\)"),
    ):
        text = " ".join(_lines(doc, locator))
        for label, value in (("TN", tn), ("FP", fp), ("FN", fn), ("TP", tp)):
            assert f"{label} = {count(value)}" in text, (
                f"docs/capstone/{doc}: stale {label}; expected {label} = {count(value)}"
            )


# --- fairness tables (01, 02, 03) and the viva answer (06) ----------------------------------


@pytest.mark.parametrize(
    "doc", ["01-project-logbook.md", "02-data-science-methodology.md", "03-model-card.md"]
)
@pytest.mark.parametrize("group", list(FAIR_ROWS))
def test_fairness_table_rows(doc, group):
    g = FAIR[group]
    assert_row(doc, FAIR_ROWS[group], [count(g["n"]), m2(g["accuracy"]), m2(g["f1"])])


def test_viva_fairness_answer():
    assert_quotes(
        "06-viva-prep.md",
        r"Weak: F1",
        weak_f1=m2(FAIR["weak students"]["f1"]),
        average_f1=m2(FAIR["average"]["f1"]),
        strong_f1=m2(FAIR["strong students"]["f1"]),
    )


# --- best model, best F1 and baseline F1 wherever they are quoted ---------------------------

BEST_VS_BASELINE = [
    ("01-project-logbook.md", r"Best model: \*\*"),
    ("05-video-script.md", r"The best, .* scored"),
    ("06-viva-prep.md", r"^\| Best F1 vs baseline F1 \|"),
    ("06-viva-prep.md", r"Without a baseline, an F1 of"),
    ("06-viva-prep.md", r"with F1 [\d.]+ vs the baseline's"),
]


@pytest.mark.parametrize(("doc", "locator"), BEST_VS_BASELINE)
def test_best_f1_against_baseline(doc, locator):
    assert_quotes(
        doc,
        locator,
        best_f1=m2(BEST["metrics"]["f1"]),
        baseline_f1=m2(BASELINE["metrics"]["f1"]),
    )


BEST_NAME = [
    ("01-project-logbook.md", r"Best model: \*\*"),
    ("03-model-card.md", r"^\| \*\*Model\*\* \|"),
    ("04-ai-concepts-map.md", r"^\| \*\*Where\*\* \|"),
    ("05-video-script.md", r"The best, .* scored"),
    ("06-viva-prep.md", r"^\| Best model \|"),
    ("06-viva-prep.md", r"with F1 [\d.]+ vs the baseline's"),
]


@pytest.mark.parametrize(("doc", "locator"), BEST_NAME)
def test_best_model_name(doc, locator):
    for line in _lines(doc, locator):
        assert BEST["name"] in line, (
            f"docs/capstone/{doc}: stale best model; expected {BEST['name']!r} in the line: "
            f"{line.strip()}"
        )


def test_model_card_metric_table():
    doc = "03-model-card.md"
    for label, key in (
        ("Accuracy", "accuracy"),
        ("Precision", "precision"),
        ("Recall", "recall"),
        ("F1", "f1"),
        ("ROC-AUC", "roc_auc"),
    ):
        first = f"**{label}**" if key == "f1" else label
        assert_row(doc, first, [m2(BEST["metrics"][key]), m2(BASELINE["metrics"][key])])
    assert_row(doc, "5-fold CV F1 (grouped by student)", [cv(BEST), cv(BASELINE)])
    model_line = _lines(doc, r"^\| \*\*Model\*\* \|")[0]
    assert f"`{METRICS['best_model_id']}`" in model_line, (
        f"docs/capstone/{doc}: stale best model id; expected `{METRICS['best_model_id']}` in "
        f"the line: {model_line.strip()}"
    )


def test_viva_cross_validation_line():
    assert_quotes("06-viva-prep.md", r"^\| Cross-validation \|", best_cv=cv(BEST))


# --- dataset size ---------------------------------------------------------------------------

DATASET_SIZE = [
    ("01-project-logbook.md", r"\*\*Size:\*\*", True),
    ("03-model-card.md", r"\*\*Size:\*\*", True),
    ("03-model-card.md", r"^\| \*\*Trained on\*\* \|", False),
    ("04-ai-concepts-map.md", r"Our app is not big data", False),
    ("06-viva-prep.md", r"^\| Dataset size \|", True),
    ("06-viva-prep.md", r"We built a simulator of", True),
    ("06-viva-prep.md", r"ours is a single CSV of", False),
]


@pytest.mark.parametrize(("doc", "locator", "with_students"), DATASET_SIZE)
def test_dataset_rows_and_students(doc, locator, with_students):
    expected = {"dataset_rows": count(DATASET["rows"])}
    if with_students:
        expected["dataset_students"] = count(DATASET["students"])
    assert_quotes(doc, locator, **expected)


def test_video_script_student_count():
    assert_quotes(
        "05-video-script.md",
        r"We built a simulator of",
        dataset_students=count(DATASET["students"]),
    )


# --- placeholders ---------------------------------------------------------------------------


def test_no_unfilled_placeholders():
    leftovers = []
    for path in sorted(DOCS.glob("*.md")):
        if path.name == "PLACEHOLDERS.md":
            continue  # the reference list of every placeholder
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for name in re.findall(r"\{\{\s*([^}]*?)\s*\}\}", line):
                if name not in ALLOWED_PLACEHOLDERS:
                    leftovers.append(f"docs/capstone/{path.name}:{lineno}: {{{{{name}}}}}")
    assert not leftovers, "Unfilled placeholders (see PLACEHOLDERS.md):\n" + "\n".join(leftovers)
