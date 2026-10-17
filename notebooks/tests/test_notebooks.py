"""Run every practical-file notebook top to bottom against the real project dataset."""

import importlib.util
import os
from pathlib import Path

import nbformat
import pytest
from nbclient import NotebookClient

from conftest import NOTEBOOKS_DIR

NOTEBOOKS = sorted(p.name for p in NOTEBOOKS_DIR.glob("P*.ipynb"))
# Per-cell limit. The slowest cell, P6's learning curve (five 128x128 MLPs on the full dataset),
# takes about 4-5 minutes on a laptop; everything else finishes in seconds.
CELL_TIMEOUT = int(os.environ.get("NOTEBOOK_CELL_TIMEOUT", "900"))
HAVE_TF = importlib.util.find_spec("tensorflow") is not None


def run_notebook(path: Path, prepend: str | None = None) -> nbformat.NotebookNode:
    """Execute `path` in its own folder; raises CellExecutionError on any cell error."""
    nb = nbformat.read(path, as_version=4)
    if prepend:
        nb.cells.insert(0, nbformat.v4.new_code_cell(prepend))
    client = NotebookClient(
        nb,
        timeout=CELL_TIMEOUT,
        kernel_name="python3",
        resources={"metadata": {"path": str(path.parent)}},
    )
    client.execute()
    return nb


def text_output(nb: nbformat.NotebookNode) -> str:
    chunks = []
    for cell in nb.cells:
        for out in cell.get("outputs", []):
            if out.get("output_type") == "stream":
                chunks.append(out.get("text", ""))
            elif "data" in out:
                chunks.append(out["data"].get("text/plain", ""))
    return "".join(chunks)


def test_all_practical_notebooks_are_covered():
    assert len(NOTEBOOKS) == 8, NOTEBOOKS


@pytest.mark.parametrize("name", NOTEBOOKS)
def test_notebook_runs_on_project_dataset(workdir, name):
    nb = run_notebook(workdir / name)
    out = text_output(nb)
    if name.startswith("P1") or name.startswith("P7"):
        return  # P1 builds its own DataFrame; P7 uses a tiny inline table
    assert "Using the project dataset" in out, f"{name} fell back to the sample data"
    assert "Project dataset not found" not in out


def test_p2_writes_cleaned_csv_in_the_copy_only(workdir):
    run_notebook(workdir / "P2_csv_and_missing_values.ipynb")
    assert (workdir / "data" / "responses_clean.csv").exists()


def test_p7_runs_without_tensorflow(workdir):
    """Hide TensorFlow even if it is installed: the import guard must skip the Keras cells."""
    nb = run_notebook(
        workdir / "P7_tensorflow_celsius_to_fahrenheit.ipynb",
        prepend="import sys\nsys.modules['tensorflow'] = None  # makes `import tensorflow` fail",
    )
    out = text_output(nb)
    assert "TensorFlow is not installed" in out
    assert "Skipped: TensorFlow not installed." in out
    assert "Learnt weight: 1.8" in out  # the NumPy version still runs to completion


@pytest.mark.skipif(not HAVE_TF, reason="tensorflow not installed (uv run --group tensorflow)")
def test_p7_keras_cells_learn_the_formula(workdir):
    out = text_output(run_notebook(workdir / "P7_tensorflow_celsius_to_fahrenheit.ipynb"))
    assert "Finished training the model." in out
