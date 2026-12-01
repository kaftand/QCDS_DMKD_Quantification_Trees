"""T-X2 / L1 (plan §5.1): golden unit test — replay the frozen units, compare to the golden file.

Off by default because a unit costs seconds-to-minutes of compute; the nightly job runs
it with ``LEAFEM_RUN_GOLDEN=1`` (plan §6 "CI runs L0 + L1 nightly").

    LEAFEM_RUN_GOLDEN=1 .venv/bin/python -m unittest tests.integration.test_l1_golden

What must be exact, and what cannot be
----------------------------------------

``n_leaves_retained`` and ``true_prevalence`` are integers and file labels: any drift there
is a config or environment change, and the test says so.  ``pred_prevalence`` and
AE/RAE/NKLD are *not* comparable at a fixed epsilon — the budgets are per estimator and come
from ``ladder._row_tol``, i.e. the measured BLAS thread sensitivity of this code
(errata **E-05**, ``results/thread_envelope.json``), because upstream's stored values are
two-thread results and this repo pins one thread for the sake of R-STEP-4.  Reusing
``_row_tol`` here rather than a local ``np.allclose(atol=…)`` is deliberate: the nightly
gate and ``scripts/ladder.py golden`` must not disagree about what "close enough" means, or
one of them is decoration.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))

GOLDEN = REPO / "tests" / "golden" / "L1_golden_units.csv"
JOIN_KEY = [
    "dataset", "seed", "dt_ratio", "train_distribution", "test_distribution",
    "tree", "estimator", "min_calibration_samples",
]
ATOL = float(os.environ.get("LEAFEM_GOLDEN_ATOL", "1e-10"))


def _load_golden() -> pd.DataFrame:
    return pd.read_csv(GOLDEN, comment="#")


@unittest.skipUnless(os.environ.get("LEAFEM_RUN_GOLDEN") == "1", "set LEAFEM_RUN_GOLDEN=1")
@unittest.skipUnless(GOLDEN.is_file(), f"no golden file at {GOLDEN} (run scripts/ladder.py golden --write)")
class TestL1GoldenUnits(unittest.TestCase):
    def test_replayed_rows_match_the_golden_file(self):
        import json

        from ladder import _run_unit_worker

        report_path = GOLDEN.with_suffix(".report.json")
        if not report_path.is_file():
            self.skipTest(f"missing {report_path}; regenerate the golden set")
        units = json.loads(report_path.read_text())["units"]

        golden = _load_golden()
        rows = [r for block in map(_run_unit_worker, units) for r in block]
        replayed = pd.DataFrame(rows)

        joined = replayed.merge(golden, on=JOIN_KEY, how="inner", suffixes=("_new", "_gold"))
        self.assertEqual(
            len(joined), len(golden),
            f"only {len(joined)}/{len(golden)} golden rows were reproduced",
        )
        from ladder import _row_tol, _vectors_close

        for col in ("n_leaves_retained", "true_prevalence"):
            a, b = joined[col + "_new"].astype(str), joined[col + "_gold"].astype(str)
            self.assertTrue((a == b).all(), f"{col} must be exact; drift = config/env change")

        for col in ("pred_prevalence",):
            tol = _row_tol(joined, col, ATOL)
            a = joined[col + "_new"].astype(str).to_numpy()
            b = joined[col + "_gold"].astype(str).to_numpy()
            bad = [(x, y, tol[i]) for i, (x, y) in enumerate(zip(a, b))
                   if x != y and not _vectors_close(x, y, float(tol[i]))]
            self.assertFalse(bad,
                             f"{col} differs beyond the per-estimator budget: {bad[:3]}")

        for col in ("AE", "RAE", "NKLD"):
            a = joined[col + "_new"].to_numpy(float)
            b = joined[col + "_gold"].to_numpy(float)
            tol = _row_tol(joined, col, ATOL)
            with np.errstate(invalid="ignore"):
                diff = np.abs(a - b)
            ok = (diff <= tol) | (np.isnan(a) & np.isnan(b))
            worst = int(np.argmax(np.where(ok, -1.0, diff))) if (~ok).any() else -1
            self.assertTrue(
                bool(ok.all()),
                f"{col}: {(~ok).sum()} row(s) beyond the measured budget; worst "
                f"{joined.estimator[worst]} at {diff[worst]:.3e} "
                f"(budget {tol[worst]:.1e}, policy {ATOL:g} — see errata E-05)",
            )

    def test_golden_covers_the_plan_strata(self):
        golden = _load_golden()
        di = pd.read_csv(REPO / "data" / "data_index.csv", sep=";", usecols=["dataset", "classes"])
        mode = dict(zip(di.dataset, np.where(di.classes == 2, "binary", "multiclass")))
        modes = {mode.get(d) for d in golden.dataset.unique()}
        self.assertIn("binary", modes)
        self.assertIn("multiclass", modes)
        self.assertGreaterEqual(set(golden.estimator.unique()), {"leaf_em", "acc", "pacc"})
        self.assertGreaterEqual(len(golden), 100, "golden set too small to be a guard")


if __name__ == "__main__":
    unittest.main()
