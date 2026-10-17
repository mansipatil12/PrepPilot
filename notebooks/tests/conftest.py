"""Shared fixtures: a throwaway copy of the repo layout the practical files expect.

The notebooks and helper scripts use paths relative to `notebooks/` (for example
`../backend/ml/data/responses.csv`) and some of them write files (P2's cleaned CSV, the Orange
CSV, the Excel workbook). Every test runs in a temp copy so committed files are never touched.
"""

import os
import shutil
from pathlib import Path

import pytest

NOTEBOOKS_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = NOTEBOOKS_DIR.parent
DATASET = REPO_DIR / "backend" / "ml" / "data" / "responses.csv"

# Kernels inherit this environment. Capping BLAS threads avoids oversubscription on many-core
# machines, which made P6's small-matrix MLP fits slower, not faster.
for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_var, "4")


def _copy_layout(root: Path) -> Path:
    """Copy notebooks/ (without tests or caches) and the real dataset under `root`."""
    work = root / "notebooks"
    shutil.copytree(
        NOTEBOOKS_DIR,
        work,
        ignore=shutil.ignore_patterns("tests", ".ipynb_checkpoints", "__pycache__", ".venv"),
    )
    data_dir = root / "backend" / "ml" / "data"
    data_dir.mkdir(parents=True)
    shutil.copy2(DATASET, data_dir / "responses.csv")
    return work


@pytest.fixture(scope="session")
def dataset() -> Path:
    assert DATASET.exists(), f"Real dataset missing: {DATASET} (run scripts.export_dataset)"
    return DATASET


@pytest.fixture
def workdir(tmp_path: Path, dataset: Path) -> Path:
    """A fresh temp `notebooks/` folder with `../backend/ml/data/responses.csv` beside it."""
    return _copy_layout(tmp_path)
