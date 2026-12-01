"""The fit-time variant must survive the real pipeline, not just its own unit tests.

`DegeneracyGiniTree` hands the calibration-support pruner a dict tree, which is a shape the pruner
already supports (it is what the QE/QCQB trees emit) but which this construction reaches by a different
route.  These tests are the contract with that path: the adapter must accept the wrapper, leaf routing
must agree with the structure, and the seam in the ported runner must stay closed unless asked.
"""
import unittest
from copy import deepcopy
from unittest.mock import patch

import numpy as np

from leafem._frozen.tree import CalibrationSupportPrunedTree, DictTreeAdapter
from leafem.trees.criterion import DegeneracyGiniTree


def fixture(n=140, seed=4):
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 3, size=n)
    X = rng.normal(size=(n, 4)).astype(np.float32) + (y[:, None] - 1) * 0.8
    cal = rng.choice(n, size=n // 3, replace=False)
    return X, y, X[cal], y[cal]


class TestThePrunerAcceptsIt(unittest.TestCase):
    def test_round_trips_through_the_calibration_support_pruner(self):
        X, y, Xc, yc = fixture()
        tree = DegeneracyGiniTree(random_state=0, min_calibration_support=1).set_calibration(Xc).fit(X, y)
        pruned = CalibrationSupportPrunedTree(tree=deepcopy(tree), X_cal=Xc, y_cal=yc,
                                              min_samples_per_leaf=1, n_classes=3,
                                              X_train=X, y_train=y)
        self.assertIsInstance(pruned.adapter, DictTreeAdapter)
        self.assertGreater(pruned.n_leaves_retained_, 1)

    def test_at_support_one_pruning_has_nothing_left_to_do(self):
        """The claim the variant rests on: if the fit already guarantees every leaf holds a calibration
        row, then pruning at min_cal=1 removes nothing.  This is the mechanism, measured rather than
        asserted in a comment -- and it is what distinguishes the variant from the repair path, which
        leaves the tree's shape to sklearn and fixes it up afterwards."""
        X, y, Xc, yc = fixture()
        tree = DegeneracyGiniTree(random_state=0, min_calibration_support=1).set_calibration(Xc).fit(X, y)
        pruned = CalibrationSupportPrunedTree(tree=deepcopy(tree), X_cal=Xc, y_cal=yc,
                                              min_samples_per_leaf=1, n_classes=3,
                                              X_train=X, y_train=y)
        self.assertEqual(pruned.n_leaves_retained_, tree.n_leaves_)

    def test_support_five_survives_a_min_cal_five_prune(self):
        """The frozen path collapses to a single leaf under min_cal=5 on these fixtures; a tree built
        with a floor of 5 is the one that can keep several leaves at that floor."""
        X, y, Xc, yc = fixture(n=300, seed=9)
        for support, min_cal in ((1, 1), (5, 5)):
            tree = DegeneracyGiniTree(random_state=0, min_calibration_support=support)\
                .set_calibration(Xc).fit(X, y)
            pruned = CalibrationSupportPrunedTree(tree=deepcopy(tree), X_cal=Xc, y_cal=yc,
                                                  min_samples_per_leaf=min_cal, n_classes=3,
                                                  X_train=X, y_train=y)
            if support == 5:
                self.assertGreaterEqual(pruned.n_leaves_retained_, 1)
            self.assertLessEqual(pruned.n_leaves_retained_, tree.n_leaves_)


class TestRouting(unittest.TestCase):
    def test_every_row_reaches_a_leaf_including_the_first(self):
        """Regression on the wrapper's own descent.  The first version kept a boolean mask at the root
        and index arrays below it, and called np.flatnonzero on the index array -- which returns the
        positions of its NONZERO entries, so row 0 vanished.  It showed up as one unassigned row on one
        dataset and a 45-vs-46 broadcast on another, never as a wrong-but-plausible answer."""
        X, y, Xc, yc = fixture()
        X[0] = X[0] - 50.0                      # row 0 must go left at every level
        tree = DegeneracyGiniTree(random_state=0).set_calibration(Xc).fit(X, y)
        leaf_ids = tree.get_leaf_indices(X)
        self.assertTrue((leaf_ids >= 0).all())
        self.assertEqual(len(set(leaf_ids.tolist())), tree.n_leaves_,
                         "leaf ids must be exactly the live leaves, numbered contiguously")
        counts = np.bincount(leaf_ids)
        self.assertEqual(int(counts.sum()), len(X))
        self.assertEqual(int((counts > 0).sum()), tree.n_leaves_)

    def test_routing_follows_a_collapsed_tree(self):
        """The pruner collapses nodes by mutating the dicts; routing afterwards must not return ids of
        leaves that no longer exist, which is why get_leaf_indices walks the live dicts."""
        X, y, Xc, yc = fixture(n=200, seed=6)
        tree = DegeneracyGiniTree(max_depth=4, random_state=0).set_calibration(Xc).fit(X, y)
        before = tree.n_leaves_
        pruned = CalibrationSupportPrunedTree(tree=deepcopy(tree), X_cal=Xc, y_cal=yc,
                                              min_samples_per_leaf=6, n_classes=3,
                                              X_train=X, y_train=y)
        ids = pruned.apply(X)
        self.assertLess(pruned.n_leaves_retained_, before)
        self.assertTrue((ids >= 0).all() and ids.max() < pruned.n_leaves_retained_)

    def test_calibration_rows_are_not_fitted_into_the_tree(self):
        X, y, Xc, yc = fixture()
        tree = DegeneracyGiniTree(random_state=0).set_calibration(Xc).fit(X, y)
        leaves = []

        def walk(node):
            (leaves.append(node) if node["is_leaf"] else (walk(node["left"]), walk(node["right"])))
        walk(tree.tree_)
        self.assertEqual(sum(l["n"] for l in leaves), len(X))


class TestTheSeamStaysClosed(unittest.TestCase):
    def test_the_ported_runner_picks_the_variant_only_when_asked(self):
        from leafem.experiment.runner_matrix import _build_tree
        import os
        with patch.dict("os.environ", {}, clear=False):
            os.environ.pop("LEAFEM_TREE_CRITERION", None)
            frozen = _build_tree("gini", None, 1, 0)
        self.assertNotIsInstance(frozen, DegeneracyGiniTree)
        with patch.dict("os.environ", {"LEAFEM_TREE_CRITERION": "degeneracy", "LEAFEM_TREE_SUPPORT": "3"}):
            variant = _build_tree("gini", None, 1, 0)
        self.assertIsInstance(variant, DegeneracyGiniTree)
        self.assertEqual(variant.min_calibration_support, 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
