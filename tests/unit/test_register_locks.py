"""Locks named by [errata](../../docs/errata.md) rows that had no test behind them.

The register's rule is that a frozen bug without a lock is a rumour.  `test_drift_detectors` now
resolves every backticked lock in the register (file exists, function exists in it), which turned
up six rows whose named test did not exist — the more dangerous kind of rumour, because it reads
like coverage.  Five of them are implemented here; C-07's row now points at
``test_tree_contracts.py::test_class_is_unreachable_from_the_runners``, which was the test it
meant.

Every test here pins **frozen** behaviour.  Where the behaviour is wrong, the docstring says
what the fix (docs/phase2.md) will change and which switch owns it, so the numbers in a
paper-frozen table stay reproducible while the queue stays honest.
"""

from __future__ import annotations

import pathlib
import sys
import unittest

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from leafem.experiment import runner_ensemble  # noqa: E402
from leafem.pruning import CalibrationSupportPrunedTree as ProductionPruner  # noqa: E402
from leafem.transfer import build_transfer_matrix_from_leaf_assignments  # noqa: E402
from leafem.trees import ClassificationTree, QuantificationErrorBalancingTree  # noqa: E402

RUNNER_MATRIX = (REPO / "src/leafem/experiment/runner_matrix.py").read_text(encoding="utf-8")
RUNNER_ENSEMBLE = (REPO / "src/leafem/experiment/runner_ensemble.py").read_text(encoding="utf-8")
TREE_VARIANTS = (REPO / "src/leafem/_frozen/tree_variants.py").read_text(encoding="utf-8")


def _binary_scene(seed: int = 3, n: int = 200):
    """Overlapping binary data; deep tree so the calibration split has thin leaves."""
    rng = np.random.default_rng(seed)
    X = rng.normal(0.0, 1.0, (n, 4))
    p = np.exp(X[:, 0]) / (1.0 + np.exp(X[:, 0]))
    y = (rng.random(n) < p).astype(int)
    idx = rng.permutation(n)
    return X, y, idx[: n - 60], idx[n - 60:]


def _fitted_tree(X, y, tr, **params):
    params.setdefault("max_depth", 6)
    params.setdefault("min_samples_leaf", 1)
    # Deterministic across test order: the builder's tie-breaking draws from the global numpy
    # stream, so without this the leaf geometry depends on which tests ran first.
    params.setdefault("random_state", 0)
    return ClassificationTree(**params).fit(X[tr], y[tr])


class TestA06TwoPrunersDiverge(unittest.TestCase):
    """A-06: two pruning implementations, and `n_leaves_retained` does not mean the same thing."""

    def setUp(self):
        X, y, tr, cal = _binary_scene()
        self.X, self.y, self.cal = X, y, cal
        # Two identically-fitted trees: the production pruner prunes the tree it is *given*
        # (see test_production_pruner_mutates_the_tree_it_wraps), so sharing one object between
        # the two pruners would compare a pruned tree against an unpruned one and hide A-06
        # behind an artefact.
        self.t_prod = _fitted_tree(X, y, tr)
        self.t_ens = _fitted_tree(X, y, tr)
        self.leaf_ids = self.t_ens.get_leaf_indices(X[cal])
        thr = 5
        self.prod = ProductionPruner(self.t_prod, X[cal], y[cal],
                                     min_samples_per_leaf=thr, n_classes=2)
        self.ens = runner_ensemble.CalibrationSupportPrunedTree(
            self.t_ens, self.leaf_ids, y[cal], min_samples_per_leaf=thr, n_classes=2)

    def test_the_runners_use_different_classes(self):
        """Same class *name*, two definitions: the matrix runner imports the frozen engine, the
        ensemble runner carries its own — so no fix can reach both by editing one file."""
        self.assertIsNot(ProductionPruner, runner_ensemble.CalibrationSupportPrunedTree)
        self.assertEqual(runner_ensemble.CalibrationSupportPrunedTree.__module__,
                         "leafem.experiment.runner_ensemble")
        self.assertIn("from leafem.pruning import CalibrationSupportPrunedTree", RUNNER_MATRIX)
        self.assertIn("class CalibrationSupportPrunedTree:", RUNNER_ENSEMBLE)

    def test_n_leaves_retained_means_different_things(self):
        """Identical tree, identical calibration split, identical threshold: 2 vs 5 leaves out
        of 15.  The column is not comparable between the two runners' tables."""
        raw = sorted(set(self.leaf_ids.tolist()))
        self.assertEqual(len(raw), 15)                     # the geometry both start from
        self.assertEqual(self.prod.n_leaves_retained_, 2)  # merged down to two regions
        self.assertEqual(self.ens.n_leaves_retained_, 5)   # five leaves kept, ten orphaned
        # production *merges* thin leaves into the surviving structure (new ids);
        # the ensemble pruner keeps the raw ids and *redirects* the thin ones elsewhere.
        self.assertLess(self.prod.n_leaves_retained_, self.ens.n_leaves_retained_)

    def test_redirect_is_not_a_merge(self):
        """The ensemble pruner's structure is untouched; only a lookup table changed."""
        self.assertIs(self.ens.tree, self.t_ens)           # structure untouched
        out = sorted(set(self.ens.get_leaf_indices(self.X[self.cal]).tolist()))
        self.assertEqual(out, sorted(self.ens.supported_leaf_ids))
        self.assertEqual(sorted(set(self.ens._leaf_redirect.values())), [min(out)])
        # Nine orphaned raw leaves collapse onto one destination, so the ensemble's rows for
        # those instances carry another leaf's posterior entirely.
        self.assertEqual(len(self.ens._leaf_redirect), 10)

    def test_production_pruner_mutates_the_tree_it_wraps(self):
        """Structural pruning happens *in place* on the wrapped tree (`keep_original=True` keeps
        a copy aside, it does not protect the caller's object).  Harmless in the runner, which
        prunes last — but it is why the two pruners above need separate trees, and it is the
        mechanism behind A-06's different geometry."""
        self.assertIsNot(self.prod.tree, self.prod.original_tree_)
        self.assertIsNot(self.t_prod, self.prod.original_tree_)
        self.assertEqual(len(set(np.asarray(self.t_prod.get_leaf_indices(self.X[self.cal]))
                                 .ravel().tolist())), self.prod.n_leaves_retained_)


class TestC05C06QEBuilderGuards(unittest.TestCase):
    """C-05 (max_features is plumbed but never exercised) and C-06 (no min_samples_split)."""

    def setUp(self):
        X, y, tr, _ = _binary_scene(seed=11, n=120)
        rng = np.random.default_rng(11)
        # Four pure-noise features: with max_features=1 the builder must sometimes choose a
        # feature it would never have chosen, which is what makes the branch observable.
        self.X = np.hstack([X, rng.normal(0, 5, (len(X), 4))])
        self.y = y

    def test_qeb_max_features_plumbing(self):
        """The parameter is live (leaf counts differ), and no published number exercises it."""
        full = QuantificationErrorBalancingTree(max_depth=4, max_features=None,
                                                random_state=0).fit(self.X, self.y)
        one = QuantificationErrorBalancingTree(max_depth=4, max_features=1,
                                               random_state=0).fit(self.X, self.y)
        self.assertEqual((full.n_leaves_, one.n_leaves_), (15, 16))   # frozen: it does change
        self.assertIn("qeb_max_features=None", RUNNER_MATRIX)
        self.assertIn("qeb_max_thresholds=None", RUNNER_MATRIX)

    def test_qeb_degenerate_node(self):
        """No min_samples_split guard exists in the builders — `min_samples_leaf` alone decides,
        so a node of two rows may split into two singleton leaves and a leaf can carry one
        calibration instance.  That is not an error today (it is what makes the support threshold
        in pruning meaningful), but it means the QE trees' thin leaves are by construction, not
        by bad luck."""
        self.assertEqual(TREE_VARIANTS.count("min_samples_split"), 0)
        X2 = np.array([[0.0], [1.0]])
        two = QuantificationErrorBalancingTree(max_depth=5, min_samples_leaf=1).fit(
            X2, np.array([0, 1]))
        self.assertEqual(np.asarray(two.get_leaf_indices(X2)).ravel().tolist(), [0, 1])
        X4 = np.array([[0.0], [1.0], [2.0], [3.0]])
        leafy = QuantificationErrorBalancingTree(max_depth=3, min_samples_leaf=1).fit(
            X4, np.array([0, 1, 0, 1]))
        _, counts = np.unique(np.asarray(leafy.get_leaf_indices(X4)).ravel(), return_counts=True)
        self.assertEqual(sorted(counts.tolist()), [1, 3])  # a singleton calibration leaf
        calm = QuantificationErrorBalancingTree(max_depth=3, min_samples_leaf=2).fit(
            X4, np.array([0, 1, 0, 1]))
        self.assertEqual(np.asarray(calm.get_leaf_indices(X4)).ravel().tolist(), [0, 0, 0, 0])


class TestP03RedirectTarget(unittest.TestCase):
    """P-03: the fallback destination for an unsupported leaf is the lowest supported leaf id."""

    def test_redirect_target_frozen(self):
        X, y, tr, cal = _binary_scene()
        tree = _fitted_tree(X, y, tr)
        leaf_ids = tree.get_leaf_indices(X[cal])
        pruner = runner_ensemble.CalibrationSupportPrunedTree(tree, leaf_ids, y[cal],
                                                             min_samples_per_leaf=5, n_classes=2)
        self.assertEqual(len(pruner._leaf_redirect), 10)
        target = min(pruner.supported_leaf_ids)
        # One destination for nine different orphaned leaves — arbitrary, deterministic, and
        # class-0-leaning because leaf ids follow traversal order, not class balance.
        self.assertEqual(sorted(set(pruner._leaf_redirect.values())), [target])
        out = pruner.get_leaf_indices(X[cal])
        self.assertTrue(set(out.tolist()) <= pruner.supported_leaf_ids)


class TestD01LabelsArePositional(unittest.TestCase):
    """D-01: the class axis is ``np.arange(n_classes)``, so any coding but 0..K-1 is silently
    re-cut by position.  Frozen behaviour — fixed behind a switch in W3 (docs/phase2.md)."""

    def test_get_xy_relabels_by_position(self):
        X, y, tr, cal = _binary_scene()
        tree = _fitted_tree(X, y, tr)
        leaf_ids = tree.get_leaf_indices(X[cal])
        # Relabel the calibration labels to {1, 3}: two classes, neither 0-based nor contiguous.
        y_pos = np.where(y[cal] == 1, 3, 1)
        pruner = runner_ensemble.CalibrationSupportPrunedTree(tree, leaf_ids, y_pos,
                                                             min_samples_per_leaf=1, n_classes=2)
        P, _leaf_to_row, class_list = build_transfer_matrix_from_leaf_assignments(
            pruner, leaf_ids, y_pos, alpha=0.0)
        self.assertEqual(sorted(set(y_pos.tolist())), [1, 3])
        np.testing.assert_array_equal(class_list, np.array([0, 1]))
        # The matrix is a conditional distribution over classes per leaf, so its rows must sum
        # to 1.  With a coding the builder cannot see, mass vanishes: label 3 is compared against
        # no column, and no row is a distribution any more.
        row_sums = P.sum(axis=1)
        self.assertFalse(np.any(np.isclose(row_sums, 1.0)),
                         f"expected every row broken, got {row_sums}")
        self.assertTrue(np.all(row_sums < 1.0))
        # And the runner is where the assumption lives, in both places it builds a class axis:
        self.assertIn("class_list = np.arange(n_classes)", RUNNER_MATRIX)


if __name__ == "__main__":
    unittest.main()
