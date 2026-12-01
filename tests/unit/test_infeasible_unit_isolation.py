"""An infeasible design cell must cost one unit, not its whole chunk.

Why this test exists: on arm ``qp_val40_bwapp_2026-11-13`` 1,213 chunks of <=20 contiguous
units died on ``helpers.synthetic_draw``'s infeasibility guard and lost 24,236 units, of
which only 1,740 were the infeasible ones -- the remaining 22,496 were feasible work that
never ran because it shared a chunk with a poison unit.  Replaying the actual chunk
``results/raw/slices/qp_new_paired_t0/chunk_0002`` (20 units, 3 of them infeasible) gave
exit 1 and 0 rows before the fix; the same 20 units minus those 3 gave exit 0 and 17 rows
across all 8 datasets.  After the fix the full 20-unit chunk gives exit 0, 17 rows and 3
recorded refusals.

The fix itself is a declared rewrite in ``scripts/port_engine.py`` (this file is generated,
so it is tested rather than hand-edited).  These tests pin the two properties that matter:
the guard is absorbed per unit *and recorded*, and nothing else is absorbed -- a broad
``except ValueError`` would quietly relabel real defects as infeasible designs.
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

from leafem.data import helpers
from leafem.experiment import runner_matrix as rm

# The exact message helpers.py raises; the fix matches on this substring and nothing else.
GUARD = "Under given input distributions a class would miss in training"


def _smallest_binary_dataset_with_data():
    """A registered 2-class collection whose .pkl is on disk (the pre-draw code loads it)."""
    candidates = [
        (int(row["size"]), name)
        for name, row in helpers.DATASET_INDEX.iterrows()
        if int(row["classes"]) == 2 and os.path.exists(f"data/{name}/dta.pkl")
    ]
    if not candidates:
        return None
    return min(candidates)[1]


NAME = _smallest_binary_dataset_with_data()


@unittest.skipIf(NAME is None, "no registered 2-class dataset with on-disk data")
class InfeasibleUnitIsolation(unittest.TestCase):
    def setUp(self):
        self._saved = list(rm._INFEASIBLE_UNITS)
        rm._INFEASIBLE_UNITS.clear()

    def tearDown(self):
        rm._INFEASIBLE_UNITS[:] = self._saved

    def _run(self, side_effect):
        n = len(helpers.TRAINING_DISTRIBUTIONS[2])
        with mock.patch.object(rm.helpers, "synthetic_draw", side_effect=side_effect):
            return rm.run_single_unit(
                dta_name=NAME, seed=4711,
                dt_ratio=helpers.TRAIN_TEST_RATIOS[0],
                train_distr=helpers.TRAINING_DISTRIBUTIONS[2][0],
                test_distr=helpers.TEST_DISTRIBUTIONS[2][0 % n],
                trees=["gini"], estimators=["kdey"], min_calibration_samples_list=[5],
                max_depth=8, min_samples_leaf=1, kde_bandwidth=0.05,
                qeb_max_features=None, qeb_max_thresholds=None,
                load_from_disk=True, em_alpha=1.0, hdx_bins=None, hdx_grid_size=None,
                verbose=False,
            )

    def test_infeasible_guard_is_absorbed_per_unit(self):
        """The refused unit yields no rows -- upstream behaviour -- without killing the caller."""
        self.assertEqual(self._run(ValueError(GUARD)), [])

    def test_refusal_is_recorded_with_its_unit_key(self):
        """Coverage must be measurable from rows plus recorded refusals, never from an exit code."""
        self._run(ValueError(GUARD))
        self.assertEqual(len(rm._INFEASIBLE_UNITS), 1)
        rec = rm._INFEASIBLE_UNITS[0]
        for key in ("dataset", "seed", "dt_ratio", "train_distribution",
                    "test_distribution", "reason", "error"):
            self.assertIn(key, rec, f"refusal record lost the {key!r} field")
        self.assertEqual(rec["dataset"], NAME)
        self.assertEqual(rec["reason"], "infeasible_draw")
        self.assertIn(GUARD, rec["error"])

    def test_unrelated_value_error_still_propagates(self):
        """Only the infeasibility guard is absorbed; a different defect must crash loudly."""
        with self.assertRaises(ValueError) as cm:
            self._run(ValueError("cannot convert float NaN to integer"))
        self.assertIn("NaN", str(cm.exception))
        self.assertEqual(rm._INFEASIBLE_UNITS, [], "an unrelated defect was logged as infeasible")

    def test_other_exception_types_still_propagates(self):
        """The catch is typed as well as message-filtered."""
        with self.assertRaises(RuntimeError):
            self._run(RuntimeError("boom"))
        self.assertEqual(rm._INFEASIBLE_UNITS, [])


if __name__ == "__main__":
    unittest.main()
