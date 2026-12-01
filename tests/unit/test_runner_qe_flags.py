"""The QE experiment flags must actually reach the fitted tree.

The first W-01 arm measured nothing.  Its rewrite inserted a weighted ``fit`` *above* the
unweighted one instead of replacing it, so the second call overwrote the first, every cell ran
unweighted, and ``tree_source`` still said ``qe_inverse_train_prevalence_…`` because it was
derived from a loop-local variable rather than from the object that had just been refitted.
The class-level tests passed; the arm was still wrong.

So these tests go through ``run_single_unit`` — the real artefact path — and assert both halves
of what was missing: the provenance must be read back off the fitted tree, and a flag that is
wired but inert must fail the test rather than produce a quiet duplicate of the frozen numbers.

No dataset files are needed: ``helpers.get_xy`` is replaced with a synthetic scene, so this runs
anywhere the package imports.
"""
from __future__ import annotations

import pathlib
import sys
import unittest
from unittest import mock

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from leafem.experiment import runner_matrix as R  # noqa: E402

N_ROWS = 400
KEY = ["dataset", "seed", "dt_ratio", "train_distribution", "test_distribution",
       "tree", "estimator", "min_calibration_samples"]
_CACHE: dict = {}


def _synthetic_xy(dta_name, load_from_disk=True, binned=False):
    """Cause-2 geometry: a 5% minority interleaved every STRIDE rows.

    No branch of these rows is ever minority-majority by count, so the unweighted QE search
    cannot create two distinct predictions and returns a stump; equalising class mass lets a
    branch predict the minority and the search splits.  A scene with this property is what makes
    the weighting flag's effect on the artefact observable rather than incidental.
    """
    stride = 20
    X = np.column_stack([np.arange(N_ROWS) / N_ROWS,
                         np.random.RandomState(1).rand(N_ROWS),
                         np.random.RandomState(2).rand(N_ROWS)])
    y = np.zeros(N_ROWS, dtype=int)
    y[np.arange(0, N_ROWS, stride)] = 1
    Y = np.array([0, 1])
    return X, y, N_ROWS, Y, 2, np.bincount(y), [np.flatnonzero(y == c) for c in (0, 1)]


def _rows(**flags):
    """Run one work unit through the runner, with the QE experiment flags as given."""
    tag = tuple(sorted(flags.items()))
    if tag not in _CACHE:
        with mock.patch.object(R.helpers, "get_xy", _synthetic_xy):
            _CACHE[tag] = R.run_single_unit(
                dta_name="synthetic", seed=1, dt_ratio=[0.5, 0.5],
                train_distr=np.array([0.9, 0.1]), test_distr=np.array([0.5, 0.5]),
                trees=["qeb", "qcqb"], estimators=["leaf_em"],
                min_calibration_samples_list=[1, 5],
                max_depth=None, min_samples_leaf=2, kde_bandwidth=0.05,
                qeb_max_features=None, qeb_max_thresholds=None,
                load_from_disk=True, em_alpha=1.0, hdx_bins=300, hdx_grid_size=1001,
                verbose=False, **flags)
    return _CACHE[tag]


def _index(rows):
    return {tuple(r[k] for k in KEY): r for r in rows}


class TestRunnerQEFlags(unittest.TestCase):
    def test_default_is_the_frozen_path(self):
        for r in _rows():
            self.assertIn(r["tree_source"],
                          {"QuantificationErrorBalancingTree",
                           "ClassificationQuantificationBalancingTree"},
                          r["tree_source"])

    def test_weighting_flag_reaches_the_fitted_tree(self):
        base = _index(_rows())
        got = _index(_rows(qe_weighting_policy="inverse_train_prevalence"))
        self.assertEqual(set(base), set(got))
        changed = 0
        for k, row in got.items():
            self.assertTrue(row["tree_source"].startswith("qe_inverse_train_prevalence_"),
                            f"{k}: provenance does not claim weighting, so the weighted fit "
                            f"was overwritten -- exactly the W-01 duplicate-fit regression")
            if row["n_leaves_retained"] != base[k]["n_leaves_retained"]:
                changed += 1
        self.assertGreater(changed, 0,
                           "weighting was accepted, labelled, and changed nothing: a flag that "
                           "is wired but inert reads as a null result instead of a bug")

    def test_support_floor_reaches_the_builder(self):
        """An impossible floor must produce stumps; that is the cheapest proof the flag is live."""
        rows = _rows(qe_min_calibration_support=999)
        self.assertTrue(all(r["tree_source"] == "qe_calsupport_s999" for r in rows))
        self.assertTrue(all(r["n_leaves_retained"] == 1 for r in rows),
                        "a 999-row calibration floor was affordable, so the criterion is not wired in")

    def test_both_flags_are_recorded_together(self):
        rows = _rows(qe_weighting_policy="inverse_train_prevalence",
                     qe_min_calibration_support=5)
        self.assertTrue(all(r["tree_source"] == "qe_invprev_calsupport_s5" for r in rows),
                        {r["tree_source"] for r in rows})

    def test_a_floor_at_the_pruning_value_leaves_pruning_nothing_to_do(self):
        """Built with support 5 ⇒ pruning at 5 removes no leaf, which is the construction's claim."""
        base = _index(_rows())
        got = _index(_rows(qe_min_calibration_support=5))
        rows5 = [r for r in got.values() if r["min_calibration_samples"] == 5]
        self.assertTrue(rows5)
        for row in rows5:
            frozen = base[(row["dataset"], row["seed"], row["dt_ratio"], row["train_distribution"],
                           row["test_distribution"], row["tree"], row["estimator"], 5)]
            self.assertGreaterEqual(row["n_leaves_retained"], frozen["n_leaves_retained"],
                                    "the admissible tree retained fewer leaves than the pruned frozen one")


if __name__ == "__main__":
    unittest.main()
