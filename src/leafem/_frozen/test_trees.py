# -- frozen port -------------------------------------------------------------------
# Ported from upstream `new_experiment/impl/test_trees.py` of `quantification_paper` (read-only source tree) for
# the Phase-1 `paper-frozen` baseline of REPRODUCTION_PLAN.md.  This file is generated
# by scripts/port_engine.py: upstream text + ONLY the declared rewrites of that script.
# Source: worktree (untracked, mtime 2026-06-11T04:42:10+00:00)
# Upstream sha256: 3302cd64b39d4269082adc0d9d78c05fae28746a38a570f750033eca89da71ea
# Ported   sha256: 3302cd64b39d4269082adc0d9d78c05fae28746a38a570f750033eca89da71ea
# Do not hand-edit; extend REWRITES in scripts/port_engine.py instead.
# -----------------------------------------------------------------------------------
import numpy as np
import unittest
from copy import deepcopy
from sklearn.tree import DecisionTreeClassifier
from sklearn.datasets import make_classification

# Import the trees under test. Adjust these imports to your project layout.
from .tree import (
    CalibrationSupportPrunedTree,
    SklearnTreeAdapter,
    DictTreeAdapter,
    ClassificationTree,
)
from .tree_variants import (
    QuantificationErrorBalancingTree,
    ClassificationQuantificationBalancingTree,
)


# ======================================================================
# Tree-factory definitions
# ======================================================================
# Each factory returns a fitted tree-like object. We keep the depth/leaf
# parameters modest so that pruning has something to do (i.e., calibration
# support varies enough across leaves that some leaves are below threshold).
def _make_sklearn_tree(X_train, y_train):
    return DecisionTreeClassifier(random_state=0).fit(X_train, y_train)


def _make_classification_tree_wrapper(X_train, y_train):
    return ClassificationTree(
        max_depth=None, min_samples_leaf=1, random_state=0
    ).fit(X_train, y_train)


def _make_qeb_tree(X_train, y_train):
    return QuantificationErrorBalancingTree(
        max_depth=6, min_samples_leaf=1, random_state=0
    ).fit(X_train, y_train)


def _make_qcqb_tree(X_train, y_train):
    return ClassificationQuantificationBalancingTree(
        max_depth=6, min_samples_leaf=1, random_state=0
    ).fit(X_train, y_train)


# Each entry: (name, factory, is_sklearn_backed)
# `is_sklearn_backed` controls whether sklearn-internal invariants apply
# (specifically: the `value`-array correctness test for merged leaves).
TREE_FACTORIES = [
    ("sklearn_dt",        _make_sklearn_tree,                True),
    ("classification_tr", _make_classification_tree_wrapper, True),
    ("qeb",               _make_qeb_tree,                    False),
    ("qcqb",              _make_qcqb_tree,                   False),
]


# ======================================================================
# Base test class with invariants parametrized over tree type
# ======================================================================
class _PruningInvariantsBase:
    """
    Mixin holding the invariant tests. Concrete subclasses (one per tree
    factory) define `tree_factory_name`, `tree_factory`, and
    `is_sklearn_backed` and inherit the actual test methods from this
    class.

    The tests exercise the same invariants documented in the original
    sklearn-only suite:

      (S)  Structural: every test sample lands in a retained leaf, and
           every retained leaf has >= min_samples_per_leaf calibration
           samples.
      (T)  Training-data posteriors at a merged leaf equal the normalized
           sum of the original leaves' training counts. (Sklearn-backed
           trees only, since this depends on sklearn's `value` invariant.
           For dict-trees, we verify the analogous adapter-level invariant.)
      (C)  Calibration-side estimates aggregate correctly: column sums of
           the response matrix equal 1, conservation of total counts.
      (E)  Edge cases: zero-cal leaves are absorbed, huge threshold
           collapses to root, length-mismatch raises.
      (X)  X-based inference: apply / predict_proba /
           predict_calibration_proba accept feature matrices directly and
           are internally consistent.
      (P)  Sibling pruning: pruning at a parent absorbs both children.
      (I)  Idempotence with min_samples_per_leaf=0: no pruning.
    """

    # ---- Setup ---------------------------------------------------------
    def setUp(self):
        rng = np.random.RandomState(0)
        X, y = make_classification(
            n_samples=600, n_features=10, n_informative=5,
            n_redundant=0, n_classes=3, n_clusters_per_class=2,
            random_state=0,
        )
        idx = rng.permutation(len(X))
        self.X_train = X[idx[:300]]
        self.y_train = y[idx[:300]]
        self.X_cal   = X[idx[300:450]]
        self.y_cal   = y[idx[300:450]]
        self.X_test  = X[idx[450:]]
        self.y_test  = y[idx[450:]]
        self.n_classes = 3

    def _build_tree(self):
        """Return a freshly fitted tree per the subclass's factory."""
        return self.tree_factory(self.X_train, self.y_train)

    def _build_pruned(self, tree, min_samples_per_leaf, **kwargs):
        """
        Build a CalibrationSupportPrunedTree, passing X_train/y_train if
        the tree is dict-backed (so DictTreeAdapter can populate exact
        per-leaf training counts).
        """
        if not self.is_sklearn_backed:
            kwargs.setdefault("X_train", self.X_train)
            kwargs.setdefault("y_train", self.y_train)
        return CalibrationSupportPrunedTree(
            tree, self.X_cal, self.y_cal,
            min_samples_per_leaf=min_samples_per_leaf,
            n_classes=self.n_classes,
            **kwargs,
        )

    # ---- Helpers -------------------------------------------------------
    def _count_original_leaves(self, tree):
        """Count leaves in a tree of either backing type, pre-pruning."""
        if self.is_sklearn_backed:
            # Either a raw DecisionTreeClassifier or a wrapper with .tree_
            sk = tree if isinstance(tree, DecisionTreeClassifier) \
                       else tree.tree_
            return int((sk.tree_.children_left == -1).sum())
        else:
            # Dict-tree wrapper: walk root and count is_leaf nodes.
            count = [0]
            def walk(node):
                if node['is_leaf']:
                    count[0] += 1
                else:
                    walk(node['left'])
                    walk(node['right'])
            walk(tree.tree_)
            return count[0]

    # ---- (I) idempotence ----------------------------------------------
    def test_no_pruning_when_threshold_zero(self):
        tree = self._build_tree()
        original_leaf_count = self._count_original_leaves(tree)
        pruned = self._build_pruned(tree, min_samples_per_leaf=0)
        self.assertEqual(
            pruned.n_leaves_retained_, original_leaf_count,
            f"[{self.tree_factory_name}] Expected no pruning at "
            f"min_samples_per_leaf=0; got {pruned.n_leaves_retained_} "
            f"vs {original_leaf_count} original leaves."
        )

    # ---- (S) structural invariants ------------------------------------
    def test_every_retained_leaf_has_sufficient_support(self):
        m = 10
        pruned = self._build_pruned(self._build_tree(), min_samples_per_leaf=m)
        for lid in pruned.pruned_leaf_ids_:
            cal_count = len(pruned._pruned_leaf_cal_labels[lid])
            self.assertGreaterEqual(
                cal_count, m,
                f"[{self.tree_factory_name}] Leaf {lid} has only "
                f"{cal_count} calibration samples (threshold was {m})."
            )

    def test_test_samples_only_land_in_retained_leaves(self):
        pruned = self._build_pruned(self._build_tree(), min_samples_per_leaf=10)
        landed = set(int(x) for x in pruned.apply(self.X_test))
        retained = set(pruned.pruned_leaf_ids_)
        self.assertTrue(
            landed.issubset(retained),
            f"[{self.tree_factory_name}] Test samples landed in non-"
            f"retained leaves: {landed - retained}"
        )

    # ---- (T) training-data posterior correctness ----------------------
    def test_training_proba_at_merged_leaves(self):
        """
        For every merged leaf, the training-data posterior should equal
        the count-weighted average of the absorbed original leaves'
        posteriors.

        For sklearn-backed trees, we verify this against the
        `tree_.value` array on the preserved original tree, which (in
        sklearn) is normalized per node and weighted by
        `weighted_n_node_samples`.

        For dict-backed trees, we verify against
        `training_class_counts` aggregated by the DictTreeAdapter.
        """
        tree = self._build_tree()
        pruned = self._build_pruned(
            tree, min_samples_per_leaf=15, keep_original=True
        )

        if self.is_sklearn_backed:
            # Resolve to the inner sklearn classifier in both raw and
            # wrapper cases.
            orig_clf = pruned.original_tree_ \
                if isinstance(pruned.original_tree_, DecisionTreeClassifier) \
                else pruned.original_tree_.tree_
            mut_clf = pruned.tree \
                if isinstance(pruned.tree, DecisionTreeClassifier) \
                else pruned.tree.tree_
            orig_t = orig_clf.tree_
            mut_t = mut_clf.tree_

            def collect_descendant_leaves(root, t):
                stack, leaves = [root], []
                while stack:
                    n = stack.pop()
                    if t.children_left[n] == -1:
                        leaves.append(n)
                    else:
                        stack.append(t.children_left[n])
                        stack.append(t.children_right[n])
                return leaves

            for merged_leaf in pruned.pruned_leaf_ids_:
                descendants = collect_descendant_leaves(merged_leaf, orig_t)
                expected_counts = np.zeros(self.n_classes, dtype=float)
                for d in descendants:
                    d_probs = orig_t.value[d].ravel()
                    d_total = orig_t.weighted_n_node_samples[d]
                    expected_counts += d_probs * d_total
                expected_proba = expected_counts / expected_counts.sum()
                actual_proba = mut_t.value[merged_leaf].ravel()
                np.testing.assert_allclose(
                    actual_proba, expected_proba, atol=1e-9,
                    err_msg=(
                        f"[{self.tree_factory_name}] posterior mismatch "
                        f"at merged leaf {merged_leaf}"
                    ),
                )
        else:
            # Dict-backed trees: verify training_class_counts at each
            # pruned leaf equals the bottom-up sum of the absorbed
            # original leaves' counts on the preserved original tree.
            orig_adapter = DictTreeAdapter(
                pruned.original_tree_,
                X_train=self.X_train,
                y_train=self.y_train,
            )

            # Walk both adapters from the root to enumerate ONLY their
            # currently-reachable leaves. (Iterating _registry would hit
            # orphaned descendants of collapsed subtrees, which lack a
            # fresh _leaf_id after pruning.)
            def collect_leaf_counts(adapter):
                counts = {}

                def walk(node):
                    if node['is_leaf']:
                        counts[int(node['_leaf_id'])] = \
                            node['training_class_counts'].copy()
                        return
                    walk(node['left'])
                    walk(node['right'])

                walk(adapter._root)
                return counts

            orig_leaf_counts = collect_leaf_counts(orig_adapter)
            mut_leaf_counts = collect_leaf_counts(pruned.adapter)

            # Discover, for each merged leaf in the mutated tree, which
            # original leaves' samples flow into it.
            mut_leaf_ids = pruned.adapter.apply(self.X_train)
            orig_leaf_ids = orig_adapter.apply(self.X_train)

            from collections import defaultdict
            merged_to_orig = defaultdict(set)
            for m, o in zip(mut_leaf_ids, orig_leaf_ids):
                merged_to_orig[int(m)].add(int(o))

            for merged_lid, orig_lids in merged_to_orig.items():
                expected = sum(orig_leaf_counts[o] for o in orig_lids)
                actual = mut_leaf_counts[merged_lid]
                np.testing.assert_allclose(
                    actual, expected, atol=1e-9,
                    err_msg=(
                        f"[{self.tree_factory_name}] training count "
                        f"mismatch at merged leaf {merged_lid}; "
                        f"absorbed originals: {sorted(orig_lids)}"
                    ),
                )

    def test_predict_proba_is_a_distribution(self):
        pruned = self._build_pruned(self._build_tree(), min_samples_per_leaf=10)
        proba = pruned.predict_proba(self.X_test)
        self.assertEqual(
            proba.shape, (len(self.X_test), self.n_classes),
            f"[{self.tree_factory_name}] predict_proba shape wrong."
        )
        np.testing.assert_allclose(
            proba.sum(axis=1), 1.0, atol=1e-9,
            err_msg=f"[{self.tree_factory_name}] rows don't sum to 1"
        )
        self.assertTrue(
            (proba >= 0).all(),
            f"[{self.tree_factory_name}] negative probabilities"
        )

    # ---- (C) calibration-side estimates --------------------------------
    def test_response_matrix_columns_sum_to_one(self):
        pruned = self._build_pruned(self._build_tree(), min_samples_per_leaf=10)
        M, _ = pruned.get_calibration_response_matrix(alpha=1.0)
        self.assertEqual(
            M.shape, (pruned.n_leaves_retained_, self.n_classes),
            f"[{self.tree_factory_name}] response matrix shape wrong."
        )
        np.testing.assert_allclose(
            M.sum(axis=0), 1.0, atol=1e-9,
            err_msg=f"[{self.tree_factory_name}] columns don't sum to 1"
        )
        self.assertTrue(
            (M > 0).all(),
            f"[{self.tree_factory_name}] response matrix has zeros despite smoothing"
        )

    def test_calibration_posteriors_are_distributions(self):
        pruned = self._build_pruned(self._build_tree(), min_samples_per_leaf=10)
        posts = pruned.get_calibration_leaf_posteriors(alpha=1.0)
        self.assertEqual(
            set(posts.keys()), set(pruned.pruned_leaf_ids_),
            f"[{self.tree_factory_name}] posterior keys don't match retained leaves"
        )
        for lid, p in posts.items():
            self.assertEqual(p.shape, (self.n_classes,))
            self.assertAlmostEqual(p.sum(), 1.0, places=9)
            self.assertTrue((p > 0).all())

    def test_calibration_counts_total_matches_calibration_set(self):
        pruned = self._build_pruned(self._build_tree(), min_samples_per_leaf=10)
        total = sum(len(v) for v in pruned._pruned_leaf_cal_labels.values())
        self.assertEqual(
            total, len(self.y_cal),
            f"[{self.tree_factory_name}] calibration count conservation failed: "
            f"got {total} vs expected {len(self.y_cal)}"
        )

    # ---- (E) edge cases ------------------------------------------------
    def test_huge_threshold_collapses_to_root(self):
        pruned = self._build_pruned(
            self._build_tree(),
            min_samples_per_leaf=len(self.X_cal) + 1,
        )
        self.assertEqual(
            pruned.n_leaves_retained_, 1,
            f"[{self.tree_factory_name}] expected single-leaf tree under "
            f"impossible threshold; got {pruned.n_leaves_retained_} leaves"
        )
        landed = set(int(x) for x in pruned.apply(self.X_test))
        self.assertEqual(
            len(landed), 1,
            f"[{self.tree_factory_name}] all samples should land in the "
            f"single retained leaf; got {landed}"
        )

    def test_zero_cal_sample_leaves_are_absorbed(self):
        pruned = self._build_pruned(self._build_tree(), min_samples_per_leaf=1)
        for lid in pruned.pruned_leaf_ids_:
            self.assertGreaterEqual(
                len(pruned._pruned_leaf_cal_labels[lid]), 1,
                f"[{self.tree_factory_name}] retained leaf {lid} has zero "
                f"calibration samples"
            )
        landed = set(int(x) for x in pruned.apply(self.X_test))
        self.assertTrue(landed.issubset(set(pruned.pruned_leaf_ids_)))

    def test_mismatched_lengths_raises(self):
        with self.assertRaises(ValueError):
            kwargs = {} if self.is_sklearn_backed else {
                "X_train": self.X_train, "y_train": self.y_train
            }
            CalibrationSupportPrunedTree(
                self._build_tree(), self.X_cal, self.y_cal[:-1],
                min_samples_per_leaf=1, n_classes=self.n_classes,
                **kwargs,
            )

    # ---- (X) X-based inference consistency ----------------------------
    def test_calibration_label_counts_match_apply(self):
        pruned = self._build_pruned(self._build_tree(), min_samples_per_leaf=10)
        leaf_ids = pruned.apply(self.X_test)
        per_row_counts = pruned.calibration_leaf_label_counts(self.X_test)
        for k, lid in enumerate(leaf_ids):
            expected = np.zeros(self.n_classes, dtype=np.int64)
            for lbl in pruned._pruned_leaf_cal_labels[int(lid)]:
                expected[lbl] += 1
            np.testing.assert_array_equal(
                per_row_counts[k], expected,
                err_msg=(
                    f"[{self.tree_factory_name}] row {k} counts mismatch "
                    f"for leaf {lid}"
                ),
            )

    def test_predict_calibration_proba_matches_per_leaf_posteriors(self):
        pruned = self._build_pruned(self._build_tree(), min_samples_per_leaf=10)
        alpha = 0.5
        leaf_ids = pruned.apply(self.X_test)
        posts = pruned.get_calibration_leaf_posteriors(alpha=alpha)
        proba = pruned.predict_calibration_proba(self.X_test, alpha=alpha)
        for k, lid in enumerate(leaf_ids):
            np.testing.assert_allclose(
                proba[k], posts[int(lid)],
                err_msg=(
                    f"[{self.tree_factory_name}] row {k} proba does not "
                    f"match per-leaf posterior for leaf {lid}"
                ),
            )

    # ---- (P) sibling pruning ------------------------------------------
    def test_sibling_pruning_when_one_child_unsupported(self):
        """
        Find a parent whose two leaf children have asymmetric calibration
        support, and verify that under pruning the parent itself becomes
        a leaf (absorbing both children).

        This requires walking the original tree to find a candidate
        parent; the walk differs by tree backing.
        """
        tree = self._build_tree()
        threshold = 10

        # Build a snapshot of the original tree to scan for candidates.
        snapshot = deepcopy(tree)

        # Compute per-original-leaf calibration counts.
        if self.is_sklearn_backed:
            apply_fn = (snapshot.apply if isinstance(snapshot, DecisionTreeClassifier)
                        else snapshot.tree_.apply)
            leaf_ids_cal = apply_fn(self.X_cal)
            leaf_counts = {}
            for lid in leaf_ids_cal:
                leaf_counts[int(lid)] = leaf_counts.get(int(lid), 0) + 1

            sk = (snapshot if isinstance(snapshot, DecisionTreeClassifier)
                  else snapshot.tree_)
            st = sk.tree_
            candidate_parent_id = None
            for node in range(st.node_count):
                lc, rc = st.children_left[node], st.children_right[node]
                if lc == -1:
                    continue
                if st.children_left[lc] != -1 or st.children_left[rc] != -1:
                    continue
                l_ok = leaf_counts.get(lc, 0) >= threshold
                r_ok = leaf_counts.get(rc, 0) >= threshold
                if l_ok != r_ok:
                    candidate_parent_id = node
                    break

            if candidate_parent_id is None:
                self.skipTest(
                    f"[{self.tree_factory_name}] no asymmetric-support "
                    f"parent found at threshold={threshold}"
                )

            pruned = self._build_pruned(tree, min_samples_per_leaf=threshold)
            mut_clf = (pruned.tree if isinstance(pruned.tree, DecisionTreeClassifier)
                       else pruned.tree.tree_)
            mt = mut_clf.tree_
            self.assertEqual(mt.children_left[candidate_parent_id], -1,
                f"[{self.tree_factory_name}] parent not collapsed (left)")
            self.assertEqual(mt.children_right[candidate_parent_id], -1,
                f"[{self.tree_factory_name}] parent not collapsed (right)")
        else:
            # Dict-backed: walk the original tree, find a parent whose
            # two leaf children have asymmetric calibration support.
            leaf_ids_cal = snapshot.get_leaf_indices(self.X_cal)
            leaf_counts = {}
            for lid in leaf_ids_cal:
                leaf_counts[int(lid)] = leaf_counts.get(int(lid), 0) + 1

            candidate_parent_dict = [None]
            def walk(node):
                if candidate_parent_dict[0] is not None:
                    return
                if node['is_leaf']:
                    return
                lc, rc = node['left'], node['right']
                if lc['is_leaf'] and rc['is_leaf']:
                    l_ok = leaf_counts.get(int(lc['_leaf_id']), 0) >= threshold
                    r_ok = leaf_counts.get(int(rc['_leaf_id']), 0) >= threshold
                    if l_ok != r_ok:
                        candidate_parent_dict[0] = node
                        return
                walk(lc)
                walk(rc)
            walk(snapshot.tree_)

            if candidate_parent_dict[0] is None:
                self.skipTest(
                    f"[{self.tree_factory_name}] no asymmetric-support "
                    f"parent found at threshold={threshold}"
                )

            # Build pruned tree and verify the corresponding parent (by
            # structural position, not id) is now a leaf. The simplest
            # robust check: walk the *mutated* tree and confirm that the
            # candidate's split feature/threshold no longer appears as
            # an internal node.
            candidate = candidate_parent_dict[0]
            cand_feat = candidate['feature']
            cand_thresh = candidate['threshold']

            pruned = self._build_pruned(tree, min_samples_per_leaf=threshold)

            # Check that no internal node in the mutated tree has this
            # exact (feature, threshold) AND two leaf children -- because
            # the asymmetric pair must have collapsed.
            found_uncollapsed = [False]
            def walk_mut(node):
                if node['is_leaf']:
                    return
                if (node.get('feature') == cand_feat
                        and node.get('threshold') == cand_thresh
                        and node['left']['is_leaf']
                        and node['right']['is_leaf']):
                    found_uncollapsed[0] = True
                    return
                walk_mut(node['left'])
                walk_mut(node['right'])
            walk_mut(pruned.tree.tree_)

            self.assertFalse(
                found_uncollapsed[0],
                f"[{self.tree_factory_name}] candidate parent split "
                f"(feature={cand_feat}, threshold={cand_thresh}) still "
                f"present as an internal node with two leaf children "
                f"after pruning."
            )


# ======================================================================
# Concrete test classes (one per tree factory)
# ======================================================================
def _make_test_class(name, factory, is_sklearn_backed):
    """Dynamically build a unittest.TestCase subclass for a tree factory."""
    cls_name = f"TestPruning_{name}"
    cls = type(
        cls_name,
        (_PruningInvariantsBase, unittest.TestCase),
        {
            "tree_factory_name": name,
            "tree_factory": staticmethod(factory),
            "is_sklearn_backed": is_sklearn_backed,
        },
    )
    return cls


# Register the dynamically-built classes in this module's namespace so
# unittest discovery picks them up.
for _name, _factory, _is_sk in TREE_FACTORIES:
    _cls = _make_test_class(_name, _factory, _is_sk)
    globals()[_cls.__name__] = _cls


if __name__ == "__main__":
    unittest.main(argv=["", "-v"], exit=False)