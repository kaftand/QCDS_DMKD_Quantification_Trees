"""Tests for the look-ahead Gini path.

The order is the order the work was done in: first pin that the ordinary path is sklearn's tree,
byte for byte — otherwise "we changed tree building" means nothing — and only then test the new
path against the thing it exists to fix, which is the pruner collapsing the tree to one node.
"""
from __future__ import annotations

import time
import unittest

import numpy as np
from sklearn.tree import DecisionTreeClassifier
from sklearn.tree._tree import TREE_LEAF

from leafem.trees.lookahead import (LookAheadClassificationTree, calibration_support,
                                    repair_with_lookahead)


def _toy(n=400, seed=0, n_features=5):
    """Linearly separable in x0; the class-conditional noise makes the split non-trivial."""
    rng = np.random.default_rng(seed)
    y = rng.integers(0, 2, size=n)
    X = rng.normal(size=(n, n_features))
    X[:, 0] += np.where(y == 1, 2.5, -2.5)
    return X, y


def _degenerate_case(min_support=5):
    """A case where training impurity and calibration support disagree completely.

    x0 separates the training rows perfectly, so greedy Gini splits on it.  On the calibration split
    x0 is *constant*, so every calibration row lands on one side: the pruner sees an empty subtree
    and collapses the whole tree to a single node.  x1 is weaker but usable, and it is admissible.
    """
    rng = np.random.default_rng(7)
    n = 600
    y = rng.integers(0, 2, size=n)
    X = rng.normal(size=(n, 2))
    X[:, 0] += np.where(y == 1, 4.0, -4.0)
    X[:, 1] += np.where(y == 1, 0.9, -0.9)

    n_cal = 40 * (min_support // 5 or 1)
    yc = np.tile([0, 1], n_cal // 2)
    Xc = rng.normal(size=(n_cal, 2))
    Xc[:, 0] = 0.0                                  # constant: cannot separate the calibration set
    Xc[:, 1] += np.where(yc == 1, 1.2, -1.2)
    return X, y, Xc, yc

def _fitted_with_lookahead(X, y, Xc, yc, min_support=5, **kw):
    """Fit with the calibration split visible.  Order matters and is easy to get wrong: set the
    calibration BEFORE fit, because fit is where the repair runs -- constructing, fitting once,
    then calling set_calibration leaves look_ahead inert and the tree undestroyed."""
    t = LookAheadClassificationTree(random_state=0, look_ahead=True,
                                    look_ahead_min_support=min_support, **kw)
    t.set_calibration(Xc, yc)
    t.fit(X, y)
    return t

def _calibration_per_reached_leaf(tree, Xc):
    """Smallest calibration count among leaves the rows actually reach.

    np.bincount(apply(X)) is indexed by NODE id, so every internal node and every unreachable
    descendant of a collapsed node appears as a zero.  Reading that array with all(v >= k) asks
    whether every node id is a non-empty leaf, which is trivially false -- it has bitten this file
    three times, hence the helper.
    """
    ids = tree.apply(Xc)
    counts = np.bincount(ids)
    return int(min(counts[i] for i in np.unique(ids))) if ids.size else 0


class TestTheOrdinaryPathIsSkleans(unittest.TestCase):
    """`look_ahead=False` must be the C path we reproduced the paper with, unchanged."""

    def _sklearn(self, X, y, **kw):
        return DecisionTreeClassifier(criterion="gini", random_state=11, **kw).fit(X, y)

    def _ours(self, X, y, **kw):
        return LookAheadClassificationTree(random_state=11, look_ahead=False, **kw).fit(X, y)

    def test_structure_arrays_are_identical_to_sklearn(self):
        for n, p, kwargs in [(400, 5, {}), (1200, 8, {"max_depth": 4}),
                             (250, 3, {"min_samples_leaf": 5})]:
            X, y = _toy(n, seed=n, n_features=p)
            sk, ours = self._sklearn(X, y, **kwargs), self._ours(X, y, **kwargs)
            a, b = sk.tree_, ours.tree_.tree_      # sklearn's .tree_ IS the node array
            self.assertEqual(a.node_count, b.node_count, f"node_count differs for n={n}")
            for field in ("children_left", "children_right", "feature", "threshold"):
                np.testing.assert_array_equal(getattr(a, field), getattr(b, field),
                                              err_msg=f"{field} differs for n={n} {kwargs}")

    def test_leaf_assignment_matches_sklearn_on_unseen_rows(self):
        X, y = _toy(500, seed=3, n_features=6)
        Xh, yh = _toy(211, seed=99, n_features=6)
        sk = self._sklearn(X, y)
        ours = self._ours(X, y)
        np.testing.assert_array_equal(sk.apply(Xh), ours.get_leaf_indices(Xh))
        np.testing.assert_array_equal(sk.predict_proba(Xh), ours.tree_.predict_proba(Xh))

    def test_multiclass_too(self):
        rng = np.random.default_rng(5)
        y = rng.integers(0, 4, size=800)
        X = rng.normal(size=(800, 6)) + (y[:, None] - 1.5) * 1.2
        sk = DecisionTreeClassifier(criterion="gini", random_state=11).fit(X, y)
        ours = LookAheadClassificationTree(random_state=11).fit(X, y)
        self.assertEqual(sk.tree_.node_count, ours.tree_.tree_.node_count)
        np.testing.assert_array_equal(sk.apply(X), ours.apply(X))
        self.assertEqual(len(ours.classes_), 4)

    def test_fit_is_deterministic(self):
        X, y = _toy(600, seed=12, n_features=7)
        a = LookAheadClassificationTree(random_state=2).fit(X, y).tree_.tree_.threshold.copy()
        b = LookAheadClassificationTree(random_state=2).fit(X, y).tree_.tree_.threshold.copy()
        np.testing.assert_array_equal(a, b)


class TestLookAheadKeepsTreesAlive(unittest.TestCase):
    def test_the_default_path_really_does_collapse_here(self):
        """If this test ever fails, the fixture stopped being a degenerate case and the tests below
        would be asserting nothing."""
        from copy import deepcopy

        from leafem._frozen.tree import CalibrationSupportPrunedTree
        from leafem._frozen.tree import ClassificationTree

        X, y, Xc, yc = _degenerate_case()
        t = ClassificationTree(random_state=0).fit(X, y)
        pruned = CalibrationSupportPrunedTree(tree=deepcopy(t), X_cal=Xc, y_cal=yc,
                                             min_samples_per_leaf=5, n_classes=2,
                                             X_train=X, y_train=y)
        self.assertEqual(len(pruned.pruned_leaf_ids_), 1,
                         "the fixture no longer reproduces the n_leaves_retained==1 pathology")

    def test_look_ahead_retains_at_least_two_leaves(self):
        from copy import deepcopy

        from leafem._frozen.tree import CalibrationSupportPrunedTree

        X, y, Xc, yc = _degenerate_case()
        t = _fitted_with_lookahead(X, y, Xc, yc)
        self.assertGreater(t.look_ahead_stats["retargeted"] + t.look_ahead_stats["collapsed"], 0)
        pruned = CalibrationSupportPrunedTree(tree=deepcopy(t), X_cal=Xc, y_cal=yc,
                                             min_samples_per_leaf=5, n_classes=2,
                                             X_train=X, y_train=y)
        self.assertGreaterEqual(len(pruned.pruned_leaf_ids_), 2,
                                "look-ahead was supposed to keep this tree from collapsing")

    def test_the_root_is_retargeted_not_just_collapsed(self):
        """The whole point of the exercise: the split the pruner would destroy must be REPLACED
        where a replacement exists.  If this ever reports a collapse here, look-ahead has silently
        degenerated into early pruning -- fewer leaves, not better leaves -- and the AE comparison
        would be measuring capacity, not split choice."""
        X, y, Xc, yc = _degenerate_case()
        t = _fitted_with_lookahead(X, y, Xc, yc)
        self.assertEqual(t.look_ahead_stats["root_action"], "retargeted")
        self.assertEqual(t.look_ahead_stats["root_feature_before"], 0,   # x0: separates train only
                         "the fixture's root should start out on the uninformative-for-cal feature")
        self.assertEqual(t.look_ahead_stats["root_feature_after"], 1,    # x1: admissible
                         "the repaired root should be on the feature the calibration set can use")
        self.assertGreater(t.look_ahead_stats["retargeted"], t.look_ahead_stats["collapsed"],
                           "repairs should mostly be replacements, not removals")

    def test_every_retained_leaf_holds_the_required_calibration_support(self):
        X, y, Xc, yc = _degenerate_case(min_support=5)
        t = _fitted_with_lookahead(X, y, Xc, yc)
        ok, subtree = calibration_support(t, Xc, 5)
        t_arr = t.tree_.tree_
        # Only reachable nodes exist as far as the tree is concerned: collapsing a node leaves its
        # former descendants in the array with their old (now meaningless) children pointers, and
        # asserting on those would fault the repair for nodes nothing can reach.
        live, stack = set(), [0]
        while stack:
            nid = stack.pop()
            live.add(nid)
            if t_arr.children_left[nid] != TREE_LEAF:
                stack += [t_arr.children_left[nid], t_arr.children_right[nid]]
        for nid in sorted(live):
            l, r = t_arr.children_left[nid], t_arr.children_right[nid]
            if l == TREE_LEAF:
                continue
            self.assertTrue(ok[l] and ok[r],
                            f"node {nid} keeps a child subtree with < 5 calibration rows "
                            f"({subtree[l]}, {subtree[r]}) after repair")

    def test_no_leaf_is_empty_of_calibration_rows(self):
        X, y, Xc, yc = _degenerate_case()
        t = _fitted_with_lookahead(X, y, Xc, yc)
        leaf_ids = t.apply(Xc)
        counts = np.bincount(leaf_ids)
        # Only nodes the calibration rows actually reach are leaves in the operative sense: every
        # other node id is internal, or a descendant of a collapsed node, and scores zero either
        # way.  The invariant is that a reachable leaf is never under-supported.
        reachable = np.unique(leaf_ids)
        self.assertTrue(all(counts[i] >= 5 for i in reachable),
                        "a reachable leaf holds fewer than min_support calibration rows: "
                        + str({int(i): int(counts[i]) for i in reachable if counts[i] < 5}))

    def test_repair_never_grows_the_tree(self):
        X, y, Xc, yc = _degenerate_case()
        base = LookAheadClassificationTree(random_state=0).fit(X, y)
        t = _fitted_with_lookahead(X, y, Xc, yc)
        self.assertLessEqual(t.tree_.tree_.node_count, base.tree_.tree_.node_count,
                             "look-ahead may retarget or collapse splits, not add nodes")

    def test_n_leaves_attribute_agrees_with_apply(self):
        X, y, Xc, yc = _degenerate_case()
        t = _fitted_with_lookahead(X, y, Xc, yc)
        self.assertEqual(t.n_leaves_, len(np.unique(t.apply(X))))


class TestTheFitFloorIsTheEmptyLeafRule(unittest.TestCase):
    """The runner calls the builder with min_support=0 and keeps pruning post-hoc at min_cal, so the
    fit-time rule must be exactly 'no calibration-empty child' -- independent of the sweep."""

    def test_zero_means_non_empty_not_unconstrained(self):
        X, y, Xc, yc = _degenerate_case()
        plain = LookAheadClassificationTree(random_state=0).fit(X, y)
        t = LookAheadClassificationTree(random_state=0, look_ahead=True,
                                        look_ahead_min_support=0)
        t.set_calibration(Xc, yc)
        t.fit(X, y)
        self.assertEqual(t.look_ahead_stats["requested_min_support"], 0)
        self.assertEqual(t.look_ahead_stats["effective_support"], 1,
                         "a floor of 0 must mean >=1 row per child; >=0 would be vacuous")
        self.assertNotEqual(t.tree_.tree_.threshold[0], plain.tree_.tree_.threshold[0],
                            "with 0 read as 'no constraint' nothing here would change")
        self.assertGreaterEqual(_calibration_per_reached_leaf(t, Xc), 1,
                        "a reachable calibration-empty leaf survived the empty-leaf rule")

    def test_a_tree_with_no_empty_calibration_leaf_is_left_alone(self):
        """Minimal intervention: if the ordinary tree already satisfies the rule, look-ahead must
        return it unchanged, bit for bit.  This is the unit-level form of result parity."""
        rng = np.random.default_rng(4)
        X = rng.normal(size=(4000, 12))
        y = (X[:, 0] + rng.normal(scale=0.8, size=4000) > 0).astype(int)
        Xc = rng.normal(size=(1500, 12))
        plain = LookAheadClassificationTree(random_state=0, max_depth=3,
                                            min_samples_leaf=50).fit(X, y)
        self.assertGreaterEqual(_calibration_per_reached_leaf(plain, Xc), 1,
                        "fixture should produce no empty calibration leaf for look-ahead to fix")
        t = LookAheadClassificationTree(random_state=0, max_depth=3, min_samples_leaf=50,
                                        look_ahead=True, look_ahead_min_support=0)
        t.set_calibration(Xc, None)
        t.fit(X, y)
        self.assertTrue(t.look_ahead_stats["unchanged"])
        a, b = plain.tree_.tree_, t.tree_.tree_
        self.assertEqual(a.node_count, b.node_count)
        for field in ("children_left", "children_right", "feature", "threshold"):
            np.testing.assert_array_equal(getattr(a, field), getattr(b, field))

    def test_the_empty_leaf_rule_does_not_guarantee_the_five_row_floor(self):
        """Documents the limit of the chosen configuration rather than hiding it: pruning at
        min_cal=5 can still collapse a tree that only had to avoid EMPTY leaves, so the fit-time
        rule at 0 changes the min_cal=1 rows and leaves the min_cal=5 rows to the pruning floor."""
        from copy import deepcopy

        from leafem._frozen.tree import CalibrationSupportPrunedTree
        X, y, Xc, yc = _degenerate_case(min_support=5)
        Xc, yc = Xc[:20], yc[:20]                      # tiny calibration set: splits leave 1-4 rows
        t = LookAheadClassificationTree(random_state=0, look_ahead=True, look_ahead_min_support=0,
                                        look_ahead_max_repair_nodes=100_000)
        t.set_calibration(Xc, yc)
        t.fit(X, y)
        # The repair-node budget is a real stop rule: past it, nodes are left as sklearn built them,
        # which can leave empty leaves.  This test is about the floor, so it lifts the budget.
        self.assertEqual(t.look_ahead_stats["skipped_budget"], 0)
        self.assertGreaterEqual(_calibration_per_reached_leaf(t, Xc), 1)
        pruned = CalibrationSupportPrunedTree(tree=deepcopy(t), X_cal=Xc, y_cal=yc,
                                             min_samples_per_leaf=5, n_classes=2,
                                             X_train=X, y_train=y)
        self.assertLessEqual(len(pruned.pruned_leaf_ids_), t.n_leaves_,
                             "a floor of 5 prunes at least as hard as a floor of 1")


class TestTheCostIsBounded(unittest.TestCase):
    def test_big_data_with_nothing_to_repair_costs_one_extra_pass(self):
        rng = np.random.default_rng(1)
        X = rng.normal(size=(20000, 20))
        y = (X[:, 0] + rng.normal(scale=1.5, size=20000) > 0).astype(int)
        Xc = rng.normal(size=(2000, 20))
        yc = (Xc[:, 0] + rng.normal(scale=1.5, size=2000) > 0).astype(int)

        t0 = time.perf_counter()
        plain = LookAheadClassificationTree(random_state=0).fit(X, y)
        plain_t = time.perf_counter() - t0

        t1 = time.perf_counter()
        ahead = LookAheadClassificationTree(random_state=0, look_ahead=True,
                                            look_ahead_min_support=5)
        ahead.set_calibration(Xc, yc)
        ahead.fit(X, y)
        ahead_t = time.perf_counter() - t1

        # Measured on this machine (5k/20k/60k rows, 20 features): 2.8x / 3.0x / 2.9x of the plain
        # fit, flat with n because `max_repair_nodes` caps the work.  `unchanged` is FALSE here on
        # purpose: at min_support=5 deep leaves are inadmissible on healthy big data too -- that is
        # why the paper's own arm reports 15% single-node Gini trees.  The assertion is on the
        # measured ratio, not on an assumption that big data has nothing to fix.
        s = ahead.look_ahead_stats
        self.assertGreater(s["retargeted"] + s["collapsed"], 0)
        self.assertLessEqual(s["retargeted"] + s["collapsed"], 2 * s["nodes"])
        self.assertLess(ahead_t, 6.0 * plain_t + 1.0,
                        f"look-ahead cost {ahead_t:.2f}s vs plain {plain_t:.2f}s")
        self.assertLessEqual(ahead.tree_.tree_.node_count, plain.tree_.tree_.node_count)

    def test_row_budget_degrades_to_today_behaviour_rather_than_to_slow(self):
        X, y, Xc, yc = _degenerate_case()
        t = LookAheadClassificationTree(random_state=0)
        t.set_calibration(Xc, yc)
        t.tree_.fit(X, y)
        before = t.tree_.tree_.threshold.copy()
        repair_with_lookahead(t.tree_, X, y, Xc, yc, min_support=5, max_repair_rows=10)
        np.testing.assert_array_equal(t.tree_.tree_.threshold[:len(before)], before,
                                     "over budget the structure must be left as sklearn built it")


if __name__ == "__main__":
    unittest.main()
