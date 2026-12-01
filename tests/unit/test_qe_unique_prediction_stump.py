"""Cause 2 of QE degeneracy: no admissible split creates two distinct predictions.

A QE tree collapses to one leaf for two *independent* reasons, and only one of them
is shared with gini.

1. **Calibration-support pruning.**  A leaf holding fewer than ``min_calibration_samples``
   calibration rows is merged away; if every leaf is thin, the tree collapses.  This hits
   gini and QE trees alike, and is what ``min_calibration_support`` (C-05/C-06) prevents.
2. **The QE criterion itself.**  QEB/CEB score a split from FP/FN *counts of hard branch
   predictions*.  If a branch's majority class is the same as its sibling's, the two
   branches together reproduce the parent's confusion exactly: FP and FN cancel per class,
   so ``gain = ||E_parent|| - ||E_children||`` is *identically zero*, and the builder's
   strict ``delta > best_delta`` against ``best_delta = 0`` rejects every candidate and
   returns a leaf.  Under class imbalance the minority class can be spread so thinly that
   **no** admissible branch is minority-majority, so no split can ever produce two
   distinct predictions and the tree is a stump at build time — before any pruning.

This module pins cause 2 in isolation, and pins that the W-01 inverse-prevalence weights
lift it: equalising class *mass* lets a branch whose raw counts are majority-dominated
still predict the minority class, which restores a nonzero gain.  The scene below is
engineered for that gap; the accompanying gini control proves the data is separable, so
the stump is a property of the objective, not of the geometry.
"""
from __future__ import annotations

import pathlib
import sys
import unittest

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from leafem.trees import (  # noqa: E402
    ClassificationTree,
    ClassificationQuantificationBalancingTree,
    QuantificationErrorBalancingTree,
)
from leafem.trees.qe_weights import inverse_train_prevalence_weights  # noqa: E402

MIN_SAMPLES_LEAF = 5
N_ROWS = 30
MINORITY_ROWS = (5, 10, 15, 20, 25)   # every 5th row: no admissible branch is minority-majority


def scene():
    """A separable minority whose rows are too thin to ever win a raw-count vote.

    ``x`` is monotone in the row index, so an admissible split is a prefix/suffix pair,
    and with ``min_samples_leaf=5`` every prefix of length >= 5 that contains minority
    rows contains strictly more majority rows.  The minority is perfectly separable — the
    gini control splits it — the QE criterion simply cannot see the split as progress.
    """
    X = np.arange(N_ROWS, dtype=float).reshape(-1, 1)
    y = np.zeros(N_ROWS, dtype=int)
    y[list(MINORITY_ROWS)] = 1
    return X, y


def admissible_thresholds(y, min_samples_leaf):
    """Yield (position, left_counts, right_counts) for splits the builder may evaluate."""
    for pos in range(len(y) - 1):
        left_n, right_n = pos + 1, len(y) - pos - 1
        if left_n < min_samples_leaf or right_n < min_samples_leaf:
            continue
        yield (pos,
               np.bincount(y[:pos + 1], minlength=2),
               np.bincount(y[pos + 1:], minlength=2))


def fp_fn(branches):
    """The paper's FP/FN for a set of branches, each predicting its own argmax class.

    Written independently of ``_frozen/tree_variants.py`` so the tests below are a check
    on the criterion, not a restatement of the implementation.
    """
    # Entries are class *mass*: raw counts for the unweighted criterion, weighted
    # counts for the W-01 variant -- which is exactly what the builder feeds it.
    branches = np.atleast_2d(np.asarray(branches, dtype=np.float64))
    FP = np.zeros(branches.shape[1])
    FN = np.zeros(branches.shape[1])
    for row in branches:
        p = int(np.argmax(row))
        FP[p] += row.sum() - row[p]
        FN += row
        FN[p] -= row[p]
    return FP, FN


def qe_norm(branches, squared=False):
    """||E||_2 with E_c = |FP_c - FN_c| (QEB) or |FP_c^2 - FN_c^2| (CQB/CEB)."""
    FP, FN = fp_fn(branches)
    e = np.abs(FP * FP - FN * FN) if squared else np.abs(FP - FN)
    return float(np.linalg.norm(e))


def leaf_records(node, acc=None):
    acc = [] if acc is None else acc
    if node["is_leaf"]:
        acc.append((int(node["prediction"]), int(node["n"])))
        return acc
    leaf_records(node["left"], acc)
    leaf_records(node["right"], acc)
    return acc


class TestNoUniquePredictionStump(unittest.TestCase):
    """Cause 2, measured on the objective rather than on a fitted tree."""

    def test_under_raw_counts_no_admissible_split_creates_two_predictions(self):
        _, y = scene()
        parent = np.bincount(y, minlength=2)
        n_admissible = 0
        for _pos, lc, rc in admissible_thresholds(y, MIN_SAMPLES_LEAF):
            n_admissible += 1
            # The two branches predict the same class...
            self.assertEqual(int(np.argmax(lc)), int(np.argmax(rc)),
                             "scene is no longer a pure cause-2 case")
            # ...so FP/FN cancel to the parent's, for both objectives, exactly.
            for squared in (False, True):
                self.assertAlmostEqual(
                    qe_norm(parent, squared) - qe_norm(np.vstack([lc, rc]), squared),
                    0.0, places=12,
                    msg=f"a same-prediction split scored nonzero for squared={squared}")
        self.assertGreater(n_admissible, 0, "scene admits no split at all, not even trivially")

    def test_inverse_weights_admit_a_split_that_creates_two_predictions(self):
        _, y = scene()
        w = inverse_train_prevalence_weights(y, 2)
        parent = np.bincount(y, minlength=2)
        lifted = []
        for pos, lc, rc in admissible_thresholds(y, MIN_SAMPLES_LEAF):
            lw = np.bincount(y[:pos + 1], weights=w[:pos + 1], minlength=2)
            rw = np.bincount(y[pos + 1:], weights=w[pos + 1:], minlength=2)
            if int(np.argmax(lw)) != int(np.argmax(rw)):
                self.assertEqual(int(np.argmax(lc)), int(np.argmax(rc)))  # raw was still stuck
                weighted_parent = np.bincount(y, weights=w, minlength=2)
                for squared in (False, True):
                    self.assertGreater(
                        qe_norm(weighted_parent, squared) - qe_norm(np.vstack([lw, rw]), squared),
                        0.0, msg=f"weighting did not restore gain at {pos}")
                lifted.append(pos)
        self.assertTrue(lifted, "equalised class mass produced no branch with a second prediction")

    def test_qeb_and_ceb_are_stumps_without_weights_with_pruning_ruled_out(self):
        X, y = scene()
        for name, cls in (("qeb", QuantificationErrorBalancingTree),
                          ("qcqb", ClassificationQuantificationBalancingTree)):
            with self.subTest(builder=name):
                tree = cls(max_depth=None, min_samples_leaf=MIN_SAMPLES_LEAF, random_state=0).fit(X, y)
                # The collapse is present in the *unpruned* tree: pruning cannot be the cause.
                self.assertEqual(tree.n_leaves_, 1)
                self.assertEqual(leaf_records(tree.tree_), [(0, N_ROWS)])
                self.assertEqual(tree.weighting_, "none")

    def test_inverse_prevalence_weighting_lifts_the_stump(self):
        X, y = scene()
        w = inverse_train_prevalence_weights(y, 2)
        for name, cls in (("qeb", QuantificationErrorBalancingTree),
                          ("qcqb", ClassificationQuantificationBalancingTree)):
            with self.subTest(builder=name):
                tree = cls(max_depth=None, min_samples_leaf=MIN_SAMPLES_LEAF, random_state=0).fit(
                    X, y, sample_weight=w)
                records = leaf_records(tree.tree_)
                self.assertGreater(tree.n_leaves_, 1, "weighting left the tree a stump")
                self.assertIn(1, {p for p, _ in records},
                              "the tree split but never predicted the minority class")
                # Objective-only intervention: raw cardinality still satisfies the structural rule.
                self.assertTrue(all(n >= MIN_SAMPLES_LEAF for _p, n in records))

    def test_gini_splits_the_same_scene_so_the_stump_is_criterion_specific(self):
        X, y = scene()
        gini = ClassificationTree(max_depth=None, min_samples_leaf=MIN_SAMPLES_LEAF,
                                  random_state=0).fit(X, y)
        leaves = np.unique(gini.tree_.apply(X))
        self.assertGreater(len(leaves), 1, "the scene is not separable, so the QE stump proves nothing")
        assignment = gini.tree_.apply(X)
        self.assertTrue(any(1 in set(y[assignment == l]) for l in leaves),
                        "even gini never isolates minority rows; weak scene")


if __name__ == "__main__":
    unittest.main()
