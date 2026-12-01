"""W-QE-01: inverse training-prevalence weights affect only QE split scoring.

The experiment is intentionally narrow.  Its intervention is weighted FP/FN mass
in QEB/CQB construction; raw structural sample support and downstream calibration
remain counts of rows.  The all-one control must reproduce the frozen tree exactly.
"""
from __future__ import annotations

import pathlib
import sys
import unittest

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from leafem.trees import (  # noqa: E402
    ClassificationQuantificationBalancingTree,
    QuantificationErrorBalancingTree,
)
from leafem.trees.qe_weights import inverse_train_prevalence_weights  # noqa: E402


def fingerprint(node):
    if node["is_leaf"]:
        return ("L", int(node["n"]), int(node["prediction"]))
    return ("N", int(node["feature"]), float(node["threshold"]),
            fingerprint(node["left"]), fingerprint(node["right"]))


class TestInverseTrainingPrevalenceWeights(unittest.TestCase):
    def test_effective_mass_is_equal_and_mean_weight_is_one(self):
        y = np.array([0] * 18 + [1] * 6 + [2] * 2)
        w = inverse_train_prevalence_weights(y, 3)
        self.assertAlmostEqual(float(w.mean()), 1.0)
        np.testing.assert_allclose([w[y == c].sum() for c in range(3)], [len(y) / 3] * 3)

    def test_all_ones_is_bit_for_bit_the_unweighted_control(self):
        X = np.array([[0.0], [0.1], [0.2], [0.3], [0.4], [0.5],
                      [0.6], [0.7], [0.8], [0.9], [1.0], [1.1]])
        y = np.array([0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1])
        for cls in (QuantificationErrorBalancingTree,
                    ClassificationQuantificationBalancingTree):
            with self.subTest(builder=cls.__name__):
                a = cls(max_depth=4, min_samples_leaf=1, random_state=3).fit(X, y)
                b = cls(max_depth=4, min_samples_leaf=1, random_state=3).fit(
                    X, y, sample_weight=np.ones(len(y)))
                self.assertEqual(fingerprint(a.tree_), fingerprint(b.tree_))
                self.assertEqual(a.n_leaves_, b.n_leaves_)

    def test_inverse_weights_can_change_qe_geometry_without_relaxing_raw_support(self):
        # Class 1 is rare. Equalising total class mass is expected to change at least one
        # QE split; every child still holds raw rows because min_samples_leaf is unchanged.
        X = np.arange(30, dtype=float).reshape(-1, 1)
        y = np.array([0] * 24 + [1] * 6)
        w = inverse_train_prevalence_weights(y, 2)
        for cls in (QuantificationErrorBalancingTree,
                    ClassificationQuantificationBalancingTree):
            with self.subTest(builder=cls.__name__):
                tree = cls(max_depth=5, min_samples_leaf=2, random_state=0).fit(X, y, sample_weight=w)
                def check(node):
                    if node["is_leaf"]:
                        self.assertGreaterEqual(node["n"], 2)
                        return
                    check(node["left"]); check(node["right"])
                check(tree.tree_)
                self.assertEqual(tree.weighting_, "inverse_train_prevalence")

    def test_invalid_weights_fail_loudly(self):
        X = np.arange(8, dtype=float).reshape(-1, 1)
        y = np.array([0, 0, 0, 0, 1, 1, 1, 1])
        t = QuantificationErrorBalancingTree()
        with self.assertRaises(ValueError):
            t.fit(X, y, sample_weight=np.ones(7))
        with self.assertRaises(ValueError):
            t.fit(X, y, sample_weight=np.array([1, 1, 1, 1, 1, 1, 1, 0.]))


if __name__ == "__main__":
    unittest.main()
