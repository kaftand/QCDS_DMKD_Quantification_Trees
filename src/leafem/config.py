"""Config-as-data replacement for upstream ``config.py`` (plan §4).

Upstream ``config.py`` is a 660-line module that mixes the experiment grid (seeds,
train/test ratios, prevalence grids) with the legacy QuantIFy baseline registry, and
hard-codes cluster paths.  Only the part the surviving LeafEM pipeline needs is kept
here, and the values now live in ``configs/*.toml``:

=========================  =============================================
name                        source
=========================  =============================================
``GLOBAL_SEEDS``            ``configs/experiment.toml [grid] seeds``
``TRAIN_TEST_RATIOS``       ``configs/experiment.toml [grid] train_test_ratios``
``TRAINING_DISTRIBUTIONS``  ``configs/experiment.toml [training_distributions]``
``TEST_DISTRIBUTIONS``      ``configs/experiment.toml [test_distributions]``
``DATASET_INDEX``           ``data/data_index.csv`` (upstream file, same read call)
=========================  =============================================

Design notes (why not "everything in TOML"):

* ``DATASET_INDEX`` is read from the *same* CSV with the *same* ``read_csv`` options as
  upstream.  Re-typing it in TOML would risk dtype drift (`classes`/`size` feed
  ``int()`` and size filters), so the CSV stays the source of truth and
  ``configs/datasets.toml`` is a generated snapshot checked in CI
  (``tests/unit/test_config_parity.py``).
* ``os`` / ``np`` / ``pd`` are re-exported on purpose: upstream ``helpers.py`` does
  ``from config import *`` and relies on them being in scope.  The frozen port keeps
  that line, so the packaged config must provide the same names.

Paths may be overridden by environment (``LEAFEM_DATA_PATH``, ``LEAFEM_RESULTS_PATH``,
``LEAFEM_RAW_OUT``) which is how the ladder and the SLURM templates redirect output
into ``results/raw/<run_id>/`` without touching the frozen runner code.
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

import numpy as np  # noqa: F401  (star-imported by the frozen helpers.py)
import pandas as pd  # noqa: F401  (star-imported by the frozen helpers.py)

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "configs"

# --------------------------------------------------------------------------------------
# Paths (env-overridable; defaults inside this repo — never inside the upstream tree)
# --------------------------------------------------------------------------------------
MAIN_DIR = REPO_ROOT
DATA_PATH = Path(os.environ.get("LEAFEM_DATA_PATH", REPO_ROOT / "data"))
RESULTS_PATH = Path(os.environ.get("LEAFEM_RESULTS_PATH", REPO_ROOT / "results"))
#: Where runners drop their CSVs.  Upstream: ``results/raw``.  The ladder and SLURM
#: jobs set ``LEAFEM_RAW_OUT`` to a per-run directory ``results/raw/<run_id>``.
RAW_RESULT_FILES_PATH = Path(
    os.environ.get("LEAFEM_RAW_OUT", RESULTS_PATH / "raw")
)
PREPROCESSED_RESULTS_PATH = RESULTS_PATH / "preprocessed"

PICKLED_DATA_FILE_NAME = "dta.pkl"
PICKLED_BINNED_DATA_FILE_NAME = "dta_binned.pkl"
DATA_PREP_SCRIPT_NAME = "prep.py"

# --------------------------------------------------------------------------------------
# Experiment grid (config-as-data)
# --------------------------------------------------------------------------------------
with open(CONFIG_DIR / "experiment.toml", "rb") as fh:
    _EXPERIMENT = tomllib.load(fh)

_GRID = _EXPERIMENT["grid"]

GLOBAL_SEEDS: list[int] = list(_GRID["seeds"])
TRAIN_TEST_RATIOS: list[np.ndarray] = [
    np.array(ratio, dtype=float) for ratio in _GRID["train_test_ratios"]
]

TRAINING_DISTRIBUTIONS: dict[int, np.ndarray] = {
    int(k): np.array(v, dtype=float) for k, v in _EXPERIMENT["training_distributions"].items()
}
TEST_DISTRIBUTIONS: dict[int, np.ndarray] = {
    int(k): np.array(v, dtype=float) for k, v in _EXPERIMENT["test_distributions"].items()
}

# --------------------------------------------------------------------------------------
# Modes / measures
# --------------------------------------------------------------------------------------
BINARY_MODE_KEY = "binary"
MULTICLASS_MODE_KEY = "multiclass"
OVR_MODE_KEY = "ovr"
MAIN_EXPERIMENT_MODES = [BINARY_MODE_KEY, MULTICLASS_MODE_KEY]
MAIN_EXPERIMENT_MEASURES = list(_EXPERIMENT["measures"])

# --------------------------------------------------------------------------------------
# Dataset index — same file, same read call as upstream config.py
# --------------------------------------------------------------------------------------
DATASET_INDEX = pd.read_csv(
    DATA_PATH / "data_index.csv",
    sep=";",
    index_col="dataset",
)

# Opt-in widening of the dataset universe.  The paper's registry above is byte-identical to
# upstream's and is what every reproduction run must use; the quapy arrivals live in a second
# registry (data/data_index_quapy.csv) so that no design script can silently widen the paper's
# 40-binary/17-multiclass grid while still calling it the paper's design.  A run that WANTS them
# says so, in its environment, and the flag has to survive into whatever reads DATASET_INDEX:
#     LEAFEM_INCLUDE_QUAPY=1 python -m leafem.experiment.runner_matrix ...
# Default off => DATASET_INDEX is exactly the frozen frame, and the parity tests keep it that way.
if os.environ.get("LEAFEM_INCLUDE_QUAPY", "0") == "1":
    _quapy_index = DATA_PATH / "data_index_quapy.csv"
    if not _quapy_index.is_file():
        raise FileNotFoundError(
            f"LEAFEM_INCLUDE_QUAPY=1 but {_quapy_index} is missing; "
            "rebuild it with scripts/add_quapy_datasets.py"
        )
    DATASET_INDEX = pd.concat(
        [DATASET_INDEX, pd.read_csv(_quapy_index, sep=";", index_col="dataset")],
        axis=0,
    )

DATASET_LIST = list(DATASET_INDEX.index)


def n_classes_of(dataset: str) -> int:
    """``int(DATASET_INDEX.loc[ds, "classes"])`` spelled out once (runners used to inline it)."""
    return int(DATASET_INDEX.loc[dataset, "classes"])


def distributions_for(n_classes: int) -> tuple[np.ndarray, np.ndarray]:
    """The (train, test) prevalence grids that apply to a dataset with K classes."""
    return TRAINING_DISTRIBUTIONS[n_classes], TEST_DISTRIBUTIONS[n_classes]
