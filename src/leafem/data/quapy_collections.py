"""Loading the quapy-sourced collections, without going through the frozen path.

``leafem.data.helpers.get_xy`` is the runner's loader and it is a frozen port: it looks datasets up
in ``leafem.config.DATASET_INDEX``, which is ``data/data_index.csv``, which is the paper's registry
and is parity-locked against the source study's own index by ``scripts/gen_configs.py --check``.

Those three facts collide with adding datasets, and the collision is worth stating because the
first attempt here got it wrong: appending the quapy collections to ``data/data_index.csv`` made
the file 111 rows and silently changed what the paper's own scripts compute.  ``scripts/paper_tables.py``
derives "the 40 binary datasets" by filtering that index on class count; it found 70 and asserted.
A design script that had *not* asserted would have quietly widened the reproduction grid — 100k
extra trials wearing the paper's name.  The registry is therefore split:

    data/data_index.csv           57 rows, frozen, byte-identical to upstream
    data/data_index_quapy.csv     54 rows, same columns, the arrivals

and the arrivals are reachable only through this module.  ``get_xy`` on a ``qp_*`` name raises
``KeyError``, which is the intended boundary and is asserted in the tests: a runner cannot pick up
a new collection by accident, and a run that wants them says so explicitly.

``load_xy`` returns the same 7-tuple as ``get_xy`` and mirrors it line for line — read the pickle,
drop the target column by the name the registry gives, ``MaxAbsScaler``, count classes — because a
divergence between the two loaders would show up as a difference between the paper's numbers and
any new ones, and would be blamed on the datasets.
"""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import MaxAbsScaler

from leafem.config import DATA_PATH, PICKLED_DATA_FILE_NAME

REPO = Path(__file__).resolve().parents[3]
QUAPY_INDEX = Path(os.environ.get("LEAFEM_QUAPY_INDEX", REPO / "data" / "data_index_quapy.csv"))

_CACHE: dict[str, pd.DataFrame] = {}


def quapy_index() -> pd.DataFrame:
    """The arrivals' registry, indexed by dataset name."""
    if not QUAPY_INDEX.is_file():
        raise FileNotFoundError(
            f"{QUAPY_INDEX} is missing; the quapy collections are registered there "
            f"(scripts/add_quapy_datasets.py writes it, data/README.md explains the split)")
    idx = pd.read_csv(QUAPY_INDEX, sep=";")
    return idx.set_index("dataset")


def quapy_datasets(classes: int | None = None, runnable_only: bool = True) -> list[str]:
    """Names of the arrivals, optionally by class count.

    ``runnable_only`` drops collections whose largest-but-rarest class cannot fill a calibration
    set of the protocol's size: §Tree Construction needs ``min_calibration_samples = 5`` of every
    class, and UCI abalone's ring-28 class is a single instance in the entire dataset.  Keeping them
    out of the default list is the difference between a grid that finishes and one that spends
    hours raising per-unit exceptions.
    """
    idx = quapy_index()
    out = idx[idx.classes >= 2] if classes is None else idx[idx.classes == classes]
    names = list(out.index)
    if runnable_only:
        names = [n for n in names
                 if min(int(v) for v in str(out.loc[n, "class_distribution"]).strip("[]").split(",")) >= 5]
    return names


def load_xy(dataset: str):
    """``(X, y, N, Y, n_classes, y_cts, y_idx)`` for a quapy collection, same contract as ``get_xy``."""
    idx = quapy_index()
    if dataset not in idx.index:
        raise KeyError(f"{dataset!r} is not in {QUAPY_INDEX.name}; the paper's registry is read by "
                       f"leafem.data.helpers.get_xy and deliberately does not contain arrivals")
    path = Path(DATA_PATH) / dataset / PICKLED_DATA_FILE_NAME
    if not path.is_file():
        raise FileNotFoundError(f"{path}: registered but no data on disk")
    dta = _CACHE.get(dataset)
    if dta is None:
        dta = _CACHE[dataset] = pd.read_pickle(path)

    target = idx.loc[dataset, "target"]
    X = dta.loc[:, ~dta.columns.isin([target])].values
    X = MaxAbsScaler().fit_transform(X)
    y = dta[target].values
    y_cts = np.unique(y, return_counts=True)
    Y, y_cts = y_cts[0], y_cts[1]
    y_idx = [np.where(y == li)[0] for li in Y]
    return X, y, len(y), Y, len(Y), y_cts, y_idx


def load_frame(dataset: str) -> pd.DataFrame:
    """The stored frame itself, for inspection and for the tests."""
    path = Path(DATA_PATH) / dataset / PICKLED_DATA_FILE_NAME
    return pd.read_pickle(path)
