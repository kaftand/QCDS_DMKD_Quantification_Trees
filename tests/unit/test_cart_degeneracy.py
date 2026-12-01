"""Validation-degeneracy criterion: a split whose child would hold no calibration rows earns zero
information gain.

The definition under test, verbatim from the request:

    If no validation data of ANY class falls in EITHER leaf resulting from a split, the IG from that
    split becomes zero.

Two things follow from the wording that the tests below pin down, because both are places where an
implementation could quietly drift into a different rule:

  * it is a rule about the LEAF being EMPTY, not about every class being present in every leaf.  One
    calibration row in a child is enough to keep the gain.  "No data of any class" means the union over
    classes is empty -- not that some class is missing.
  * it sets the GAIN to zero rather than deleting the candidate.  A zero-gain split is still a split;
    it simply loses to anything with real gain.  Whether a node then splits at all is a separate
    decision (zero_gain_is_leaf), and the two settings are tested against each other.

The quantity being protected is the same one the downstream pruner collapses on -- calibration support
per leaf -- so the acceptance test is stated in those terms: route the calibration rows through the
fitted tree and check the leaves that actually receive them.
"""
import unittest

import numpy as np
from sklearn.datasets import load_iris, load_wine
from sklearn.tree import DecisionTreeClassifier

from leafem.trees.cart import GiniTree


def cal_per_node(tree, X, rows=None):
    """Calibration rows reaching each node id, by descending the tree.

    Written as a descent on purpose: `np.bincount(tree.apply(X))` is indexed by node ID, so internal
    node ids read as empty leaves and a bug that deletes rows looks like a bug that creates leaves.
    This trap has now cost this project three debugging sessions elsewhere.
    """
    n = tree.node_count
    counts = np.zeros(n, dtype=np.int64)
    cl = np.asarray(tree.children_left)
    cr = np.asarray(tree.children_right)
    feat = np.asarray(tree.feature)
    thr = np.asarray(tree.threshold)
    stack = [(0, np.ones(len(X), dtype=bool))]
    while stack:
        nid, sel = stack.pop()
        counts[nid] = sel.sum()
        if cl[nid] == -1:
            continue
        go_left = X[:, feat[nid]] <= thr[nid]
        stack.append((int(cl[nid]), sel & go_left))
        stack.append((int(cr[nid]), sel & ~go_left))
    return counts


def gini_gain(X, y, f, thr):
    """Gini improvement of one split, computed here rather than borrowed, so a test can say how much
    gain the criterion gave up rather than trusting the builder's own arithmetic."""
    y = np.asarray(y)
    k = len(np.unique(y))
    n = len(y)
    def imp(mask):
        c = np.bincount(np.searchsorted(np.unique(y), y[mask]), minlength=k).astype(float)
        m = float(mask.sum())
        return 1.0 - (c * c).sum() / (m * m)
    left = X[:, f] <= thr
    return imp(np.ones(n, bool)) - (left.sum() / n) * imp(left) - ((~left).sum() / n) * imp(~left)


class TestTheDefinitionIsAboutEmptyLeaves(unittest.TestCase):
    def setUp(self):
        # One feature separates the training rows perfectly, and puts every calibration row on ONE
        # side of its only candidate.  Another separates them slightly less well but straddles the
        # calibration rows.  The first is the split a gain-only search prefers and the paper's pruner
        # then collapses.
        rng = np.random.default_rng(7)
        n = 120
        y = np.zeros(n, dtype=int)
        y[n // 2:] = 1
        X = np.zeros((n, 2), dtype=np.float32)
        X[:, 0] = y + rng.normal(scale=0.001, size=n)          # near-perfect, single candidate
        X[:3, 0] = 1 - X[:3, 0]                                # imperfect: gain > 0, < max
        X[:, 1] = y + rng.normal(scale=0.6, size=n)            # real but noisier
        X[:, 1] = np.where(y == 1, X[:, 1] + 0.35, X[:, 1] - 0.35)
        # Calibration rows all sit at the far side of feature 0 (so a split there leaves one child
        # with zero calibration rows), and straddle feature 1.
        self.Xc = np.zeros((40, 2), dtype=np.float32)
        self.Xc[:, 0] = 1.0
        self.Xc[:, 1] = np.linspace(-1.0, 1.0, 40)
        self.X, self.y = X, y

    def test_without_the_criterion_the_gain_only_choice_is_used(self):
        plain = GiniTree(random_state=0).fit(self.X, self.y)
        f = int(plain.tree.feature[0])
        self.assertEqual(f, 0, "premise: the degenerate split is what a gain-only search prefers")
        counts = cal_per_node(plain.tree, self.Xc)
        self.assertEqual(int(counts[1]) + int(counts[2]), int(len(self.Xc)))
        self.assertIn(0, (int(counts[1]), int(counts[2])),
                      "premise: that split leaves a leaf with no calibration rows at all")

    def test_the_criterion_moves_the_root_to_an_admissible_split(self):
        masked = GiniTree(random_state=0, calibration_X=self.Xc).fit(self.X, self.y)
        self.assertNotEqual(int(masked.tree.feature[0]), 0)
        counts = cal_per_node(masked.tree, self.Xc)
        self.assertGreater(int(counts[1]), 0)
        self.assertGreater(int(counts[2]), 0)

    def test_it_gives_up_real_gain_to_do_so(self):
        """The point of zeroing rather than vetoing: the criterion is allowed to lose accuracy on the
        training rows, and the amount is visible and finite."""
        masked = GiniTree(random_state=0, calibration_X=self.Xc).fit(self.X, self.y)
        plain = GiniTree(random_state=0).fit(self.X, self.y)
        g_degen = gini_gain(self.X, self.y, int(plain.tree.feature[0]), float(plain.tree.threshold[0]))
        g_chosen = gini_gain(self.X, self.y, int(masked.tree.feature[0]), float(masked.tree.threshold[0]))
        self.assertLess(g_chosen, g_degen)
        self.assertGreater(g_chosen, 0.0, "an admissible split with real gain should still win")

    def test_one_calibration_row_in_the_leaf_is_enough(self):
        """"No validation data of ANY class" is the union over classes being empty, not a per-class
        requirement.  A child holding a single calibration row keeps its gain."""
        self.Xc[:, 0] = np.where(np.arange(len(self.Xc)) < 1, 0.0, 1.0)  # one row on the far side
        tree = GiniTree(random_state=0, calibration_X=self.Xc).fit(self.X, self.y)
        self.assertEqual(int(tree.tree.feature[0]), 0,
                         "with one calibration row behind it, the split is admissible and should win")
        counts = cal_per_node(tree.tree, self.Xc)
        self.assertIn(1, (int(counts[1]), int(counts[2])))



class TestTheSupportIsSettable(unittest.TestCase):
    """min_calibration_support: a child receiving FEWER than this many calibration rows contributes
    nothing, so the split is credited zero gain.  1 is the empty-leaf rule; the number is the knob."""

    def setUp(self):
        # Feature 0 separates the fitting rows better (so a gain-only search prefers it) and puts every
        # calibration row on one side: degenerate at any support.  Feature 1 separates them a little
        # worse and splits the calibration rows 4 / 6 -- chosen so that the threshold crossing is a
        # fact about the fixture that can be checked, not about the builder's arithmetic.
        n = 40
        y = np.array([0] * 20 + [1] * 20)
        X = np.zeros((n, 2), dtype=np.float32)
        X[:, 0] = y + 0.001 * np.arange(n)             # many candidates, near-perfect
        X[:3, 0] = 1 - X[:3, 0]                        # imperfect enough that feature 1 is not equal
        X[:, 1] = np.where(y == 1, 0.4, -0.4)          # exactly one candidate, at 0.0
        X[:2, 1] = -X[:2, 1]                           # slightly worse gain than feature 0
        # Column order matters: column 0 is feature 0's calibration values (constant, so every split
        # on it starves one child) and column 1 is feature 1's (straddling, 4 rows left / 6 right).
        self.Xc = np.array([[1.0, -0.4]] * 4 + [[1.0, 0.4]] * 6, dtype=np.float32)
        self.yc = np.array([0] * 4 + [1] * 6)          # only used to describe the fixture below
        self.X, self.y = X, y

    def test_the_fixture_says_what_it_needs_to_say(self):
        plain = GiniTree(random_state=0).fit(self.X, self.y)
        self.assertEqual(int(plain.tree.feature[0]), 0,
                         "premise: the split that starves the calibration set is the preferred one")
        self.assertEqual(4, int((self.Xc[:, 1] <= 0.0).sum()))
        self.assertEqual(6, int((self.Xc[:, 1] > 0.0).sum()))

    def test_support_below_the_crossing_keeps_the_split(self):
        for support in (1, 2, 4):
            tree = GiniTree(calibration_X=self.Xc, min_calibration_support=support,
                            random_state=0).fit(self.X, self.y)
            self.assertEqual(int(tree.tree.feature[0]), 1, f"support={support}")
            self.assertGreater(tree.tree.node_count, 1)

    def test_support_above_the_crossing_zeroes_it(self):
        tree = GiniTree(calibration_X=self.Xc, min_calibration_support=5, random_state=0).fit(self.X, self.y)
        self.assertEqual(tree.tree.node_count, 1, "4 rows cannot satisfy a floor of 5")
        self.assertEqual(tree.n_zero_gain_leaves_, 1)

    def test_the_count_is_of_rows_not_of_classes(self):
        """The wording is 'no validation data of ANY class' -- the union over classes is empty.  The 4
        calibration rows on the left of this split are ALL class 0, and support 4 still keeps the
        split, which a per-class floor of 4 would not."""
        self.assertEqual(set(self.yc[self.Xc[:, 1] <= 0.0].tolist()), {0})
        tree = GiniTree(calibration_X=self.Xc, min_calibration_support=4, random_state=0).fit(self.X, self.y)
        self.assertEqual(int(tree.tree.feature[0]), 1)

    def test_zero_is_read_as_one_rather_than_as_nothing(self):
        """A floor of 0 would ask each child to hold >= 0 calibration rows, which every candidate
        passes, so 'zero yields zero IG' has to mean the empty-leaf rule.  Recorded, not just commented:
        the effective value is exposed and the resulting tree is required to match support=1."""
        zero = GiniTree(calibration_X=self.Xc, min_calibration_support=0, random_state=0).fit(self.X, self.y)
        one = GiniTree(calibration_X=self.Xc, min_calibration_support=1, random_state=0).fit(self.X, self.y)
        self.assertEqual(zero.min_calibration_support_, 1)
        self.assertEqual(int(zero.tree.node_count), int(one.tree.node_count))
        np.testing.assert_array_equal(np.asarray(zero.tree.feature), np.asarray(one.tree.feature))

    def test_a_floor_the_calibration_set_cannot_pay_leaves_only_the_root(self):
        tree = GiniTree(calibration_X=self.Xc, min_calibration_support=len(self.Xc),
                        random_state=0).fit(self.X, self.y)
        self.assertEqual(tree.tree.node_count, 1)


class TestTheInvariantAtEverySupport(unittest.TestCase):
    def test_every_child_holds_at_least_the_support(self):
        rng = np.random.default_rng(11)
        cases = []
        y = rng.integers(0, 3, size=400)
        cases.append(("gaussian3", rng.normal(size=(400, 5)).astype(np.float32) + (y[:, None] - 1) * 0.9, y))
        Xi, yi = load_iris(return_X_y=True)
        cases.append(("iris", Xi.astype(np.float32), yi))
        Xw, yw = load_wine(return_X_y=True)
        cases.append(("wine", Xw.astype(np.float32), yw))
        for name, X, y in cases:
            cal = X[np.random.default_rng(3).choice(len(X), size=len(X) // 3, replace=False)]
            for support in (1, 2, 5):
                for depth in (3, None):
                    tree = GiniTree(calibration_X=cal, min_calibration_support=support,
                                    max_depth=depth, random_state=0).fit(X, y)
                    t = tree.tree
                    counts = cal_per_node(t, cal)
                    cl, cr = np.asarray(t.children_left), np.asarray(t.children_right)
                    for nid in np.flatnonzero(cl != -1):
                        for child in (int(cl[nid]), int(cr[nid])):
                            self.assertGreaterEqual(
                                int(counts[child]), support,
                                f"{name} support={support} depth={depth}: node {child} below {nid} "
                                f"holds {int(counts[child])} calibration rows, below the floor")



class TestTheInvariant(unittest.TestCase):
    """The acceptance property, stated the way the pruner sees it."""

    def _cases(self):
        rng = np.random.default_rng(11)
        y = rng.integers(0, 3, size=400)
        X = rng.normal(size=(400, 5)).astype(np.float32) + (y[:, None] - 1) * 0.9
        yield "gaussian3", X, y
        Xi, yi = load_iris(return_X_y=True)
        yield "iris", Xi.astype(np.float32), yi
        Xw, yw = load_wine(return_X_y=True)
        yield "wine", Xw.astype(np.float32), yw

    def test_no_internal_node_has_a_child_without_calibration_rows(self):
        for name, X, y in self._cases():
            rng = np.random.default_rng(3)
            cal = X[rng.choice(len(X), size=max(30, len(X) // 5), replace=False)]
            for depth in (2, 4, None):
                tree = GiniTree(max_depth=depth, calibration_X=cal, random_state=0).fit(X, y)
                t = tree.tree
                counts = cal_per_node(t, cal)
                cl, cr = np.asarray(t.children_left), np.asarray(t.children_right)
                internal = np.flatnonzero(cl != -1)
                for nid in internal:
                    for child in (int(cl[nid]), int(cr[nid])):
                        self.assertGreaterEqual(
                            int(counts[child]), 1,
                            f"{name} depth={depth}: node {child} below node {nid} received no "
                            f"calibration rows -- the criterion let a degenerate leaf through")

    def test_a_feature_constant_on_the_calibration_is_never_used(self):
        """The paper's failure mode, directly: a feature that separates the fitting split and is flat
        on the calibration split must not be chosen anywhere, because every split on it empties one
        child of calibration rows."""
        rng = np.random.default_rng(5)
        n = 200
        y = rng.integers(0, 2, size=n)
        X = rng.normal(size=(n, 3)).astype(np.float32) + (y[:, None] - 0.5)
        X[:, 0] = (y + rng.normal(scale=0.01, size=n)).astype(np.float32)   # near-perfect, and
        cal = rng.normal(size=(60, 3)).astype(np.float32)                    # constant on cal
        cal[:, 0] = 0.5
        plain = GiniTree(random_state=0).fit(X, y)
        masked = GiniTree(random_state=0, calibration_X=cal).fit(X, y)
        self.assertIn(0, set(int(v) for v in np.asarray(plain.tree.feature) if v >= 0),
                      "premise: without the criterion the flat feature is used")
        used = set(int(v) for v in np.asarray(masked.tree.feature) if v >= 0)
        self.assertNotIn(0, used, "the criterion must never spend a split on a calibration-flat feature")
        self.assertGreater(masked.n_degenerate_candidates_, 0)


class TestZeroGainIsALeaf(unittest.TestCase):
    def test_when_every_candidate_is_degenerate_the_node_becomes_a_leaf(self):
        rng = np.random.default_rng(2)
        y = rng.integers(0, 2, size=200)
        X = rng.normal(size=(200, 2)).astype(np.float32) + (y[:, None] - 0.5)
        cal = np.full((50, 2), 7.0, dtype=np.float32)      # no split can put cal rows on both sides
        tree = GiniTree(calibration_X=cal, random_state=0).fit(X, y)
        self.assertEqual(tree.tree.node_count, 1)
        self.assertEqual(tree.n_zero_gain_leaves_, 1)

    def test_turning_the_leaf_rule_off_fits_sklearn_s_appetite_for_zero_gain_splits(self):
        """sklearn splits at zero improvement (min_impurity_decrease defaults to 0.0), so with the rule
        off the criterion zeroes gains and the tree keeps growing anyway.  Both behaviours are wanted:
        this is why it is a flag and not an edit."""
        rng = np.random.default_rng(2)
        y = rng.integers(0, 2, size=200)
        X = rng.normal(size=(200, 2)).astype(np.float32) + (y[:, None] - 0.5)
        cal = np.full((50, 2), 7.0, dtype=np.float32)
        splitting = GiniTree(calibration_X=cal, zero_gain_is_leaf=False, random_state=0).fit(X, y)
        self.assertGreater(splitting.tree.node_count, 1)


class TestTheOrdinaryPathIsStillSklearn(unittest.TestCase):
    """With no calibration supplied the criterion must be perfectly inert -- the paper's numbers are
    produced by the same code."""

    def test_when_nothing_is_degenerate_the_criterion_changes_nothing(self):
        """Inertness, stated so it does not depend on the builder's remaining sklearn gap.

        Passing the FITTING rows as the calibration rows makes every candidate admissible by
        construction: with min_samples_leaf=1 each child holds >= 1 training row, and those rows ARE
        the calibration rows, so no leaf can be empty.  The criterion therefore has nothing to zero,
        and the tree must come out identical -- same shape, same splits, same counts.  Comparing
        against sklearn here instead would have tangled this test with the improvement-tie gap the
        parity file already records; inertness is a claim about this builder's own two paths.
        """
        for loader in (load_iris, load_wine):
            X, y = loader(return_X_y=True)
            X = X.astype(np.float32)
            for depth in (2, 4, None):
                plain = GiniTree(max_depth=depth, random_state=0).fit(X, y)
                dense = GiniTree(max_depth=depth, calibration_X=X, random_state=0).fit(X, y)
                self.assertEqual(dense.n_degenerate_candidates_, 0, f"{depth} {X.shape}")
                self.assertEqual(int(plain.tree.node_count), int(dense.tree.node_count))
                np.testing.assert_array_equal(np.asarray(plain.tree.feature), np.asarray(dense.tree.feature))
                np.testing.assert_array_equal(np.asarray(plain.tree.threshold), np.asarray(dense.tree.threshold))
                np.testing.assert_array_equal(np.asarray(plain.tree.n_node_samples),
                                              np.asarray(dense.tree.n_node_samples))

    def test_calibration_rows_are_never_fitted_into_the_tree(self):
        rng = np.random.default_rng(8)
        X = rng.normal(size=(90, 2)).astype(np.float32)
        y = rng.integers(0, 2, size=90)
        tree = GiniTree(calibration_X=rng.normal(size=(400, 2)), random_state=0).fit(X, y)
        leaves = np.flatnonzero(np.asarray(tree.tree.children_left) == -1)
        self.assertEqual(int(np.asarray(tree.tree.n_node_samples)[leaves].sum()), len(X))

    def test_mismatched_calibration_width_is_refused(self):
        rng = np.random.default_rng(8)
        with self.assertRaises(ValueError):
            GiniTree(calibration_X=np.zeros((10, 3))).fit(rng.normal(size=(30, 2)), rng.integers(0, 2, 30))


class TestCost(unittest.TestCase):
    def test_the_criterion_does_not_blow_up_the_fit(self):
        import time
        rng = np.random.default_rng(7)
        n, p = 6000, 10
        y = (rng.random(n) < 0.5).astype(int)
        X = rng.normal(size=(n, p)).astype(np.float32) + (y[:, None] - 0.5)
        cal = rng.normal(size=(n // 3, p)).astype(np.float32)
        t0 = time.perf_counter(); GiniTree(random_state=0).fit(X, y); plain = time.perf_counter() - t0
        t0 = time.perf_counter(); GiniTree(random_state=0, calibration_X=cal).fit(X, y); masked = time.perf_counter() - t0
        print(f"\n  unmasked {plain:.3f}s | masked {masked:.3f}s | ratio {masked / plain:.1f}x")
        self.assertLess(masked, 4.0 * plain + 0.5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
