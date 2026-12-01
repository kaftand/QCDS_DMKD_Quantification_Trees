"""W-02: calibration-admissible CQB/CEB splits (cause 1), composed with W-01 (cause 2).

Three things are pinned here, and they are deliberately separate:

  * **Parity.**  ``min_calibration_support=0`` must reproduce the frozen builder exactly, so the
    experiment has a control arm rather than a new baseline.
  * **Cause 1 is a build-time property.**  The scene below is the published collapse in
    miniature: the split the QE criterion prefers concentrates the calibration rows on one side,
    so the pruner merges everything back into a single leaf.  Looking ahead at the calibration
    split makes the builder take a supported split instead, and pruning then has nothing to do.
  * **The two causes need different fixes.**  The criterion does not repair the zero-gain stump,
    and reweighting does not repair a calibration-thin split.  Only running both at once gets a
    tree that both splits *and* survives pruning.
"""
from __future__ import annotations

import copy
import pathlib
import sys
import unittest

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from leafem.pruning import CalibrationSupportPrunedTree  # noqa: E402
from leafem.trees import (  # noqa: E402
    ClassificationQuantificationBalancingTree,
    QuantificationErrorBalancingTree,
)
from leafem.trees.qe_criterion import (  # noqa: E402
    CalibrationAdmissibleCQBTree,
    CalibrationAdmissibleQEBTree,
)
from leafem.trees.qe_weights import inverse_train_prevalence_weights  # noqa: E402

OBJECTIVES = (  # (frozen class, criterion class) for the paper's two QE trees
    (QuantificationErrorBalancingTree, CalibrationAdmissibleQEBTree),          # CEB / qeb
    (ClassificationQuantificationBalancingTree, CalibrationAdmissibleCQBTree),  # CQB / qcqb
)


def fingerprint(node):
    """Structure + split + prediction, as an order-sensitive tuple."""
    if node["is_leaf"]:
        return ("L", int(node["n"]), int(node["prediction"]))
    return ("N", int(node["feature"]), float(node["threshold"]),
            fingerprint(node["left"]), fingerprint(node["right"]))


def leaf_predictions(node, acc=None):
    acc = [] if acc is None else acc
    if node["is_leaf"]:
        acc.append(node)
        return acc
    leaf_predictions(node["left"], acc)
    leaf_predictions(node["right"], acc)
    return acc


def support_scene(seed, n_train=500, n_cal=80, band=0.30, tail=0.15, floor=0.40):
    """Cause 1 in miniature: the best QE split is the one calibration cannot support.

    Feature 0 separates a fat, perfectly pure band (30% of the fitting rows) — a large, obvious
    QE gain.  The calibration split is drawn from a shifted marginal that contains **no** rows in
    that band, so the split that wins the search leaves one child with zero calibration rows, and
    the pruner merges the whole tree back to a stump.  Feature 1 carries a weaker but fully
    supported signal, which is what an admissible search should fall back to.
    """
    r = np.random.RandomState(seed)
    f0, f1 = r.rand(n_train), r.rand(n_train)
    X = np.column_stack([f0, f1])
    y = ((f0 < band) | (f1 > 1.0 - tail)).astype(int)
    rc = np.random.RandomState(101)          # fixed: the shifted marginal is the designed property
    X_cal = np.column_stack([floor + (1.0 - floor) * rc.rand(n_cal), rc.rand(n_cal)])
    y_cal = ((X_cal[:, 0] < band) | (X_cal[:, 1] > 1.0 - tail)).astype(int)
    return X, y, X_cal, y_cal


def stump_scene(n=90, stride=6):
    """Cause 2 in miniature: a minority too thin to win any raw-count branch vote."""
    X = np.arange(n, dtype=float).reshape(-1, 1)
    y = np.zeros(n, dtype=int)
    y[np.arange(stride - 1, n, stride)] = 1
    return X, y


def prune(tree, X, y, X_cal, y_cal, min_cal=5):
    return CalibrationSupportPrunedTree(
        tree=copy.deepcopy(tree), X_cal=X_cal, y_cal=y_cal,
        min_samples_per_leaf=min_cal, n_classes=2, X_train=X, y_train=y)


class TestFrozenParity(unittest.TestCase):
    """min_calibration_support=0 must be the frozen construction, not an approximation."""

    def _scenes(self):
        r2 = np.random.RandomState(4)
        X2 = r2.rand(120, 3)
        y2 = (X2[:, 0] + 0.4 * r2.rand(120) > 0.62).astype(int)
        r3 = np.random.RandomState(5)
        X3 = r3.rand(150, 2)
        y3 = np.digitize(X3[:, 0] + 0.3 * X3[:, 1], [0.35, 0.7])
        noisy = np.random.RandomState(6).rand(90, 2)
        yield "binary", X2, y2
        yield "multiclass", X3, y3
        yield "ties", np.round(noisy * 4) / 2.0, (np.round(noisy * 4)[:, 0] > 1.5).astype(int)
        yield "thin", np.arange(40, dtype=float).reshape(-1, 1), (np.arange(40) % 7 < 2).astype(int)

    def test_support_zero_is_structurally_identical(self):
        for label, X, y in self._scenes():
            for frozen_cls, crit_cls in OBJECTIVES:
                for kwargs in ({}, {"max_depth": 4}, {"max_features": 1},
                               {"max_thresholds": 5}, {"min_samples_leaf": 5}):
                    with self.subTest(scene=label, builder=crit_cls.__name__, **kwargs):
                        a = frozen_cls(random_state=3, **kwargs).fit(X, y)
                        b = crit_cls(random_state=3, min_calibration_support=0, **kwargs).fit(X, y)
                        self.assertEqual(fingerprint(a.tree_), fingerprint(b.tree_))
                        self.assertEqual(a.n_leaves_, b.n_leaves_)

    def test_support_zero_with_weights_matches_the_weighted_frozen_path(self):
        for label, X, y in self._scenes():
            w = inverse_train_prevalence_weights(y, len(np.unique(y)))
            for frozen_cls, crit_cls in OBJECTIVES:
                with self.subTest(scene=label, builder=crit_cls.__name__):
                    a = frozen_cls(random_state=3).fit(X, y, sample_weight=w)
                    b = crit_cls(random_state=3, min_calibration_support=0).fit(X, y, sample_weight=w)
                    self.assertEqual(fingerprint(a.tree_), fingerprint(b.tree_))
                    self.assertEqual(b.weighting_, "inverse_train_prevalence")


class TestAdmissibilityMechanism(unittest.TestCase):
    def test_criterion_needs_the_calibration_split(self):
        X, y = stump_scene()
        with self.assertRaises(ValueError):
            CalibrationAdmissibleQEBTree(min_calibration_support=5).fit(X, y)

    def test_calibration_labels_are_not_needed_and_not_used(self):
        """The criterion counts rows per child; it must not consume calibration labels."""
        X, y, X_cal, y_cal = support_scene(3)
        a = CalibrationAdmissibleQEBTree(min_samples_leaf=5, random_state=0,
                                         min_calibration_support=5).set_calibration(X_cal, y_cal).fit(X, y)
        b = CalibrationAdmissibleQEBTree(min_samples_leaf=5, random_state=0,
                                         min_calibration_support=5).set_calibration(X_cal, None).fit(X, y)
        self.assertEqual(fingerprint(a.tree_), fingerprint(b.tree_))

    def test_every_leaf_carries_the_support_floor(self):
        """The invariant the whole construction rests on: no leaf is thinner than the floor."""
        X, y, X_cal, y_cal = support_scene(7)
        for need in (1, 3, 5, 10):
            for _frozen, crit in OBJECTIVES:
                with self.subTest(need=need, builder=crit.__name__):
                    tree = crit(min_samples_leaf=5, random_state=0,
                                min_calibration_support=need).set_calibration(X_cal, y_cal).fit(X, y)
                    ids = tree.get_leaf_indices(X_cal)
                    per_leaf = np.bincount(ids, minlength=int(ids.max()) + 1)
                    self.assertTrue(all(c >= need for c in per_leaf),
                                    f"a leaf holds {sorted(per_leaf)} < {need} calibration rows")
                    self.assertGreater(tree.n_degenerate_candidates_, 0,
                                       "the criterion never fired, so this scene proves nothing")


class TestCollapseContrast(unittest.TestCase):
    def test_criterion_prevents_the_prune_collapse(self):
        """Frozen: builds a real tree, pruning merges it to one leaf. Admissible: it survives."""
        for seed in (3, 7, 13):
            X, y, X_cal, y_cal = support_scene(seed)
            for frozen_cls, crit_cls in OBJECTIVES:
                with self.subTest(seed=seed, builder=crit_cls.__name__):
                    frozen = frozen_cls(max_depth=None, min_samples_leaf=5, random_state=0).fit(X, y)
                    f_pruned = prune(frozen, X, y, X_cal, y_cal)
                    self.assertEqual(f_pruned.n_leaves_retained_, 1,
                                     "scene no longer reproduces the collapse it is built for")

                    adm = crit_cls(max_depth=None, min_samples_leaf=5, random_state=0,
                                   min_calibration_support=5).set_calibration(X_cal, y_cal).fit(X, y)
                    a_pruned = prune(adm, X, y, X_cal, y_cal)
                    self.assertGreater(a_pruned.n_leaves_retained_, 1,
                                       "the criterion did not rescue the tree")
                    self.assertEqual(adm.n_leaves_, a_pruned.n_leaves_retained_,
                                     "pruning still had work to do: the builder left thin leaves")
                    # Size is not the claim: the admissible search may take a different, equally
                    # large split.  What it must do is keep what it built.

    def test_weighting_alone_carries_no_support_guarantee(self):
        """Cause 1 is not fixed by W-01.  Weights change which split wins; they do not make the
        winner supported, so pruning still has to remove structure.  Where the weighted search
        happens to survive, it survives by luck of the draw, and the test says exactly that."""
        for seed in (3, 7, 13):
            X, y, X_cal, y_cal = support_scene(seed)
            w = inverse_train_prevalence_weights(y, 2)
            for _frozen, crit_cls in OBJECTIVES:
                with self.subTest(seed=seed, builder=crit_cls.__name__):
                    need = 5
                    weighted_only = crit_cls(max_depth=None, min_samples_leaf=5, random_state=0,
                                             min_calibration_support=0).fit(X, y, sample_weight=w)
                    thinned = prune(weighted_only, X, y, X_cal, y_cal)
                    self.assertLess(thinned.n_leaves_retained_, weighted_only.n_leaves_,
                                    "weighted-only carries the support floor by luck here, "
                                    "so this scene no longer separates the two interventions")
                    ids = weighted_only.get_leaf_indices(X_cal)
                    self.assertLess(np.bincount(ids, minlength=int(ids.max()) + 1).min(), need)

                    both = crit_cls(max_depth=None, min_samples_leaf=5, random_state=0,
                                    min_calibration_support=need)
                    both.set_calibration(X_cal, y_cal)
                    both.fit(X, y, sample_weight=w)
                    kept = prune(both, X, y, X_cal, y_cal)
                    self.assertEqual(both.n_leaves_, kept.n_leaves_retained_,
                                     "the criterion is what makes pruning inert")
                    self.assertGreaterEqual(kept.n_leaves_retained_, thinned.n_leaves_retained_)
                    self.assertIn("invprev", both.construction_,
                                  "provenance must record that both interventions were used")

    def test_criterion_alone_does_not_fix_the_zero_gain_stump(self):
        """Cause 2 is not fixed by W-02: with no split creating two predictions, support is moot."""
        X, y = stump_scene()
        rc = np.random.RandomState(1)
        idx = np.sort(rc.choice(len(y), size=30, replace=False))
        X_cal, y_cal = X[idx], y[idx]
        w = inverse_train_prevalence_weights(y, 2)
        for _frozen, crit_cls in OBJECTIVES:
            with self.subTest(builder=crit_cls.__name__):
                for label, weights in (("unweighted", None), ("weighted", w)):
                    tree = crit_cls(max_depth=None, min_samples_leaf=5, random_state=0,
                                    min_calibration_support=5).set_calibration(X_cal, y_cal)
                    tree.fit(X, y, sample_weight=weights)
                    preds = {int(n["prediction"]) for n in leaf_predictions(tree.tree_)}
                    if label == "unweighted":
                        self.assertEqual((tree.n_leaves_, preds), (1, {0}),
                                         "cause 2 stopped firing on this scene")
                    else:
                        self.assertGreater(tree.n_leaves_, 1,
                                           "weights no longer lift the stump")
                        self.assertIn(1, preds)


if __name__ == "__main__":
    unittest.main()
