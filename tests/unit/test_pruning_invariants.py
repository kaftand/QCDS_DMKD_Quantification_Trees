"""L0 pruning invariants — plan §7.1 ``T-P1`` / ``T-P2`` / ``T-P3`` (issue **S-03**).

``CalibrationSupportPrunedTree`` (``leafem/_frozen/tree.py``, re-exported by
``leafem.pruning``) is the *only* pruner on the production path
(``runner_matrix.py`` → ``build_transfer_matrix_from_pruned_tree`` → EM/ACC).  What must
never regress (T-P1 / T-P2 — these pass today):

* every instance — calibration *and* test — lands in a retained (post-pruning) leaf, so
  ``Σ counts == len(X_test)``: pruning *merges* leaves, it never deletes data.  This is
  the property the class-based ``TreeBinQuantifier`` path violates (S-02, locked in
  ``test_solver_contract.py``); the contrast between the two paths is the whole point of
  W3.
* every retained leaf carries at least ``min_samples_per_leaf`` calibration labels, and
  the per-leaf label lists are a partition of the calibration set;
* every column of the response matrix sums to 1 (with ``alpha=1`` and with ``alpha=0``),
  for gini / qeb / qcqb and for ``min_cal ∈ {0,1,5,20}``, binary and 3-class.

Locked known-wrong behaviour (⚑, T-P3 / S-03 — Phase 2 / W3 owns the fix):

* raw labels outside ``{0..K-1}`` are silently dropped from the response matrix and from
  the leaf posteriors (``if 0 <= lbl < self.n_classes_``); the matrix column that lost all
  of its counts falls back to *exactly uniform*, no error is raised, and the run continues
  with an EM estimate that is materially wrong.  ``calibration_leaf_label_counts`` is the
  one method that does *not* guard, so the same tree raises ``IndexError`` there —
  inconsistent guards, both frozen here.
* built without ``y_train`` (an allowed call shape — it is an optional keyword), the
  wrapper sets ``classes_ = sorted(np.unique(None)) == [None]``, so the leaf→label mapping
  is a one-element list; ``predict()`` then dies with ``IndexError: index 1 is out of
  bounds for axis 0 with size 1`` while pruning itself looks perfectly healthy.
  For dict-backed trees the same missing ``y_train`` silently swaps
  ``DictTreeAdapter.populate_from_training_data`` for the lossy one-hot
  ``_populate_training_counts_fallback``, which changes the merged-leaf posteriors.
"""

from __future__ import annotations

import contextlib
import io
import sys
import unittest
from copy import deepcopy
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(REPO_ROOT), str(REPO_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402
from sklearn.datasets import make_classification  # noqa: E402

from leafem._frozen.tree import CalibrationSupportPrunedTree  # noqa: E402
from leafem.experiment.runner_matrix import (  # noqa: E402
    build_transfer_matrix_from_pruned_tree,
)
from leafem.pruning import DictTreeAdapter, SklearnTreeAdapter  # noqa: E402
from leafem.solvers import em_estimate_prevalence  # noqa: E402
from leafem._frozen import tree_variants as tv_last_run  # working tree: the last-run state  # noqa: E402
from leafem._frozen import tree_variants_committed as tv_head  # committed blob  # noqa: E402
from leafem.trees import (  # noqa: E402
    ClassificationQuantificationBalancingTree,
    ClassificationTree,
    QuantificationErrorBalancingTree,
)

__all__ = [
    "TestPruningRetainsEveryInstance",
    "TestPruningResponseMatrix",
    "TestPruningSilentLabelLoss",
]

MIN_CAL_GRID = (0, 1, 5, 20)


@contextlib.contextmanager
def quiet():
    """QEB/QCQB print progress lines from ``fit`` (frozen behaviour); keep the log clean."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        yield buf


#: Two builds of the QE tree exist upstream and they are *not* equivalent
#: `last_run` is the upstream working tree — the state that
#: produced results/raw and therefore this repo's frozen baseline; `head_committed` is the
#: commit made an hour earlier, whose QE builder grows a materially shallower tree.
#: T-P1 pins both so the divergence is a measured fact in the test suite, not a footnote.
ENGINES = {
    "last_run": tv_last_run,        # upstream working tree, mtime 2026-06-13 02:28
    "head_committed": tv_head,      # upstream HEAD, committed 2026-06-13 00:50
}


def tree_factories(engine="last_run"):
    """The three tree types the matrix runner can be configured with (T-P1)."""
    tv = ENGINES[engine]
    return {
        "gini": lambda: ClassificationTree(min_samples_leaf=1, random_state=0),
        "qeb": lambda: tv.QuantificationErrorBalancingTree(min_samples_leaf=1, random_state=0),
        "qcqb": lambda: tv.ClassificationQuantificationBalancingTree(
            min_samples_leaf=1, random_state=0),
    }


_CACHE = {}


def binary_scene():
    """Synthetic 2-class blobs: 150 train / 90 calibration / 60 test (seed 7)."""
    if "binary" not in _CACHE:
        X, y = make_classification(
            n_samples=300, n_features=4, n_informative=3, n_redundant=0,
            n_classes=2, weights=[0.6, 0.4], random_state=7)
        _CACHE["binary"] = (
            X[:150], y[:150], X[150:240], y[150:240], X[240:], y[240:], 2)
    return _CACHE["binary"]


def multiclass_scene():
    """Synthetic 3-class blobs: 180 train / 100 calibration / 80 test (seed 11)."""
    if "multi" not in _CACHE:
        X, y = make_classification(
            n_samples=360, n_features=6, n_informative=4, n_redundant=0,
            n_classes=3, n_clusters_per_class=1, weights=[0.5, 0.3, 0.2],
            random_state=11)
        _CACHE["multi"] = (
            X[:180], y[:180], X[180:280], y[180:280], X[280:], y[280:], 3)
    return _CACHE["multi"]


_FITTED = {}


def fitted_tree(scene, tree_name, engine="last_run"):
    """Fit each tree once per (scene, type) and hand out deep copies.

    ``CalibrationSupportPrunedTree`` mutates the tree it prunes (``collapse_to_leaf``
    overwrites the children arrays), so the cached fitted tree must never be handed out
    directly — the runner does the same thing (``tree=deepcopy(raw_tree)``).
    """
    key = (scene, tree_name, engine)
    if key not in _FITTED:
        X_tr, y_tr = binary_scene()[:2] if scene == "binary" else multiclass_scene()[:2]
        with quiet():
            tree = tree_factories(engine)[tree_name]()
            tree.fit(X_tr, y_tr)
        _FITTED[key] = tree
    return _FITTED[key]


def prune(scene, tree_name, min_cal, *, y_cal_shift=0, pass_y_train=True,
          n_classes="auto", engine="last_run"):
    """Build a pruned tree the way ``runner_matrix.py`` does."""
    X_tr, y_tr, X_cal, y_cal, X_te, y_te, K = (
        binary_scene() if scene == "binary" else multiclass_scene())
    n_classes = K if n_classes == "auto" else n_classes
    kwargs = {}
    if pass_y_train:
        # the runner passes both; the S-03 test omits them to reproduce the bug
        kwargs = {"X_train": X_tr, "y_train": y_tr}
    with quiet():
        return CalibrationSupportPrunedTree(
            tree=deepcopy(fitted_tree(scene, tree_name, engine)),
            X_cal=X_cal,
            y_cal=np.asarray(y_cal) + y_cal_shift,
            min_samples_per_leaf=min_cal,
            n_classes=n_classes,
            **kwargs,
        )


class TestPruningRetainsEveryInstance(unittest.TestCase):
    """T-P1: pruning merges leaves, it never loses instances."""

    def test_tp1_every_test_instance_lands_in_a_retained_leaf(self):
        for scene in ("binary", "multi"):
            X_te = binary_scene()[4] if scene == "binary" else multiclass_scene()[4]
            X_cal = binary_scene()[2] if scene == "binary" else multiclass_scene()[2]
            for tree_name in tree_factories():
                for min_cal in MIN_CAL_GRID:
                    with self.subTest(scene=scene, tree=tree_name, min_cal=min_cal):
                        pt = prune(scene, tree_name, min_cal)
                        retained = {int(x) for x in pt.pruned_leaf_ids_}
                        self.assertGreater(len(retained), 0)
                        self.assertEqual(pt.n_leaves_retained_, len(retained))
                        leaf_ids = np.asarray(pt.apply(X_te), dtype=int)
                        # no test instance may fall outside the pruned frontier
                        outside = [int(l) for l in leaf_ids if int(l) not in retained]
                        self.assertEqual(
                            outside, [],
                            msg=f"{tree_name}/min_cal={min_cal}: {len(outside)} test "
                                f"instances landed outside the retained leaves; the "
                                f"EM/ACC count vector would silently lose them (S-02)",
                        )
                        # ... equivalently: the histogram over retained leaves is the
                        # whole test set (this is the Σcounts == len(X_test) invariant)
                        self.assertEqual(int(np.bincount(leaf_ids).sum()), len(X_te))
                        cal_ids = np.asarray(pt.apply(X_cal), dtype=int)
                        self.assertEqual(int(np.bincount(cal_ids).sum()), len(X_cal))
                        self.assertTrue(all(int(l) in retained for l in cal_ids))

    def test_tp1_retained_leaves_meet_the_calibration_support_bound(self):
        for scene in ("binary", "multi"):
            X_cal = binary_scene()[2] if scene == "binary" else multiclass_scene()[2]
            for tree_name in tree_factories():
                for min_cal in MIN_CAL_GRID:
                    with self.subTest(scene=scene, tree=tree_name, min_cal=min_cal):
                        pt = prune(scene, tree_name, min_cal)
                        support = {int(l): len(v)
                                   for l, v in pt._pruned_leaf_cal_labels.items()}
                        self.assertEqual(set(support), set(int(x) for x in pt.pruned_leaf_ids_))
                        if min_cal > 0:
                            self.assertGreaterEqual(min(support.values()), min_cal,
                                                    msg=f"{tree_name}: a retained bin has "
                                                        f"fewer than min_cal cal samples")
                        # T-P2 companion: the per-leaf label lists partition the cal set
                        self.assertEqual(sum(support.values()), len(X_cal))
                        # and they agree with a fresh apply() on the pruned tree
                        cal_ids = np.asarray(pt.apply(X_cal), dtype=int)
                        uniq, cts = np.unique(cal_ids, return_counts=True)
                        recount = dict(zip(uniq.tolist(), cts.tolist()))
                        for leaf, n in support.items():
                            self.assertEqual(int(recount.get(leaf, 0)), n,
                                             msg=f"{tree_name}/min_cal={min_cal}: stored "
                                                 f"support for leaf {leaf} != recount")

    def test_tp1_pruning_actually_reduces_the_leaf_count(self):
        """Sanity: the grid really does exercise the pruning machinery (not a no-op)."""
        for tree_name in tree_factories():
            counts = []
            for min_cal in MIN_CAL_GRID:
                counts.append(prune("binary", tree_name, min_cal).n_leaves_retained_)
            with self.subTest(tree=tree_name, frontier=counts):
                self.assertEqual(len(counts), len(MIN_CAL_GRID))
                self.assertEqual(counts, sorted(counts, reverse=True))
                self.assertGreater(counts[0], counts[-1])
                self.assertGreaterEqual(counts[-1], 1)

    def test_tp1_frontier_sizes_are_frozen_goldens(self):
        """Pinned leaf counts (sklearn 1.8.0, seeds above): the exact pruning frontier.

        Both QE-tree states are pinned, because upstream changed the builder *and* left
        the change uncommitted: `last_run` is the working tree (the state that produced
        `results/raw`, and therefore the frozen baseline of this repo), `head_committed` the
        commit of the same morning.  On identical data and seed the two disagree by up to
        4x in retained leaves, which is why neither may move silently and why "which
        engine?" is a question every number from this code has to be able to answer.
        """
        goldens = {
            ("head_committed", "binary", "gini"): [14, 7, 3, 2],
            ("head_committed", "binary", "qeb"): [7, 7, 5, 2],
            ("head_committed", "binary", "qcqb"): [8, 6, 4, 2],
            ("head_committed", "multi", "gini"): [19, 13, 5, 2],
            ("head_committed", "multi", "qeb"): [8, 8, 6, 2],
            ("head_committed", "multi", "qcqb"): [8, 8, 7, 2],
            ("last_run", "binary", "gini"): [14, 7, 3, 2],
            ("last_run", "binary", "qeb"): [25, 16, 6, 2],
            ("last_run", "binary", "qcqb"): [25, 16, 6, 2],
            ("last_run", "multi", "gini"): [19, 13, 5, 2],
            ("last_run", "multi", "qeb"): [33, 21, 6, 2],
            ("last_run", "multi", "qcqb"): [23, 15, 5, 2],
        }
        for (engine, scene, tree_name), expected in goldens.items():
            got = [
                prune(scene, tree_name, mc, engine=engine).n_leaves_retained_
                for mc in MIN_CAL_GRID
            ]
            with self.subTest(engine=engine, scene=scene, tree=tree_name,
                              min_cal=list(MIN_CAL_GRID)):
                self.assertEqual(
                    got, expected,
                    msg=f"{engine}/{scene}/{tree_name} frontier moved: expected {expected} "
                        f"retained leaves for min_cal={list(MIN_CAL_GRID)}",
                )

    def test_tp1_the_two_qe_builds_disagree_by_design(self):
        """The divergence itself, as an assertion — nobody may 'resync' them silently."""
        for scene in ("binary", "multi"):
            for tree_name in ("qeb", "qcqb"):
                a = [prune(scene, tree_name, mc, engine="head_committed").n_leaves_retained_
                     for mc in MIN_CAL_GRID]
                b = [prune(scene, tree_name, mc, engine="last_run").n_leaves_retained_
                     for mc in MIN_CAL_GRID]
                with self.subTest(scene=scene, tree=tree_name):
                    self.assertNotEqual(
                        a, b,
                        msg=f"the two QE builders produced the identical frontier {a}; if "
                            "that ever becomes true, the engine provenance of every older row has to be restated",
                    )


class TestPruningResponseMatrix(unittest.TestCase):
    """T-P2: the IBU response matrix is column-stochastic on every configuration."""

    def test_tp2_columns_sum_to_one(self):
        for scene in ("binary", "multi"):
            for tree_name in tree_factories():
                for min_cal in MIN_CAL_GRID:
                    with self.subTest(scene=scene, tree=tree_name, min_cal=min_cal):
                        pt = prune(scene, tree_name, min_cal)
                        M, leaves = pt.get_calibration_response_matrix(alpha=1.0)
                        self.assertEqual(len(leaves), M.shape[0])
                        self.assertEqual(M.shape[1], pt.n_classes_)
                        np.testing.assert_allclose(
                            M.sum(axis=0), np.ones(M.shape[1]), rtol=0, atol=1e-12)
                        self.assertTrue((M >= 0).all())
                        # the runner's own builder, both smoothing settings
                        for alpha in (0.0, 1.0):
                            P, leaf_to_row, classes = build_transfer_matrix_from_pruned_tree(
                                pt, alpha=alpha)
                            with self.subTest(alpha=alpha):
                                np.testing.assert_allclose(
                                    P.sum(axis=0), np.ones(P.shape[1]),
                                    rtol=0, atol=1e-12,
                                    err_msg=f"{tree_name}/min_cal={min_cal}: column "
                                            f"sum != 1 at alpha={alpha}")
                                self.assertEqual(
                                    sorted(leaf_to_row), sorted(int(x) for x in leaves))
                                self.assertEqual(len(classes), P.shape[1])
                        # the two code paths agree at alpha=1 (mode 2 == the stored labels)
                        np.testing.assert_allclose(M, build_transfer_matrix_from_pruned_tree(
                            pt, alpha=1.0)[0], rtol=0, atol=0)

    def test_tp2_mode1_recomputed_from_calibration_matches(self):
        """``build_transfer_matrix_from_pruned_tree(pt, X_cal, y_cal)`` (mode 1) too."""
        _, _, X_cal, y_cal, _, _, K = binary_scene()
        pt = prune("binary", "gini", 5)
        P2, row2, _ = build_transfer_matrix_from_pruned_tree(pt, alpha=1.0)
        P1, row1, _ = build_transfer_matrix_from_pruned_tree(
            pt, X_cal=X_cal, y_cal=y_cal, alpha=1.0)
        np.testing.assert_allclose(P1, P2, rtol=0, atol=1e-15)
        self.assertEqual(row1, row2)
        np.testing.assert_allclose(P1.sum(axis=0), np.ones(K), rtol=0, atol=1e-12)
        # counts are conserved in both modes
        self.assertEqual(sum(len(v) for v in pt._pruned_leaf_cal_labels.values()),
                         len(X_cal))

    def test_tp2_em_on_a_pruned_tree_recovers_a_separable_case(self):
        """End-to-end smoke: pruned tree -> matrix -> EM, on separable blobs."""
        rng = np.random.RandomState(3)
        X_tr = np.vstack([rng.normal(-4.0, 0.4, (120, 2)), rng.normal(4.0, 0.4, (120, 2))])
        y_tr = np.array([0] * 120 + [1] * 120)
        X_cal = np.vstack([rng.normal(-4.0, 0.4, (60, 2)), rng.normal(4.0, 0.4, (60, 2))])
        y_cal = np.array([0] * 60 + [1] * 60)
        X_te = np.vstack([rng.normal(-4.0, 0.4, (30, 2)), rng.normal(4.0, 0.4, (70, 2))])
        pi_true = np.array([0.3, 0.7])
        tree = ClassificationTree(min_samples_leaf=1, random_state=0).fit(X_tr, y_tr)
        for min_cal in (0, 5):
            with self.subTest(min_cal=min_cal):
                pt = CalibrationSupportPrunedTree(
                    tree=deepcopy(tree), X_cal=X_cal, y_cal=y_cal,
                    min_samples_per_leaf=min_cal, n_classes=2,
                    X_train=X_tr, y_train=y_tr)
                P, leaf_to_row, _ = build_transfer_matrix_from_pruned_tree(pt, alpha=1.0)
                rows = np.array([leaf_to_row[int(l)] for l in pt.apply(X_te)])
                self.assertEqual(int(np.bincount(rows, minlength=P.shape[0]).sum()),
                                 len(X_te))
                pi = em_estimate_prevalence(rows2counts(rows, P), P)
                self.assertAlmostEqual(float(pi.sum()), 1.0, places=12)
                self.assertLess(float(np.abs(pi - pi_true).max()), 0.05,
                                msg=f"min_cal={min_cal}: EM on the pruned tree lost the "
                                    f"separable answer - the count vector is no longer "
                                    f"the full test set")


def rows2counts(rows, P):
    return np.bincount(np.asarray(rows, dtype=int), minlength=P.shape[0])


class TestPruningSilentLabelLoss(unittest.TestCase):
    """T-P3 (⚑, issue S-03): out-of-range labels and a missing ``y_train``."""

    def test_tp_s3_out_of_range_labels_silently_uniform_column(self):
        """⚑ locks known-wrong behaviour (S-03): no error, uniform column, wrong answer.

        Same tree, same calibration instances, labels shifted to {1, 2} (the shape a
        caller gets back from a dataframe whose classes are coded 1..K).  Frozen results
        on the binary scene at ``min_samples_per_leaf=1``:
          * construction and matrix build both succeed (no exception, no warning);
          * 90 calibration labels go in, only **56** reach the matrix — 34 are dropped by
            the ``0 <= lbl < n_classes_`` guard;
          * column 0 has zero counts, so it comes back **exactly uniform**: 1/7 =
            0.14285714285714285 per leaf, and the column still *sums to 1* (T-P2 holds —
            that is why nothing downstream notices);
          * 3 retained leaves (ids 18, 20, 21) whose support is entirely label 2 get
            exactly-uniform posteriors [0.5, 0.5] — pure prior, despite having support.
        """
        pt_ok = prune("binary", "gini", 1)
        pt_bad = prune("binary", "gini", 1, y_cal_shift=1)
        X_cal = binary_scene()[2]

        self.assertEqual(pt_bad.n_leaves_retained_, 7)
        self.assertEqual(pt_bad.n_leaves_retained_, pt_ok.n_leaves_retained_,
                         msg="support counting ignores the label values, so pruning "
                             "itself is unaffected - only the matrix is poisoned")

        total = sum(len(v) for v in pt_bad._pruned_leaf_cal_labels.values())
        in_support = sum(1 for v in pt_bad._pruned_leaf_cal_labels.values()
                         for lbl in v if 0 <= lbl < pt_bad.n_classes_)
        self.assertEqual((total, in_support), (90, 56))   # frozen: 34 labels dropped
        self.assertEqual(len(X_cal), total)

        M, leaves = pt_bad.get_calibration_response_matrix(alpha=1.0)
        n_leaves = len(leaves)
        self.assertAlmostEqual(float(M[0, 0]), 1.0 / n_leaves, places=15)
        np.testing.assert_allclose(M[:, 0], np.full(n_leaves, 1.0 / n_leaves),
                                   rtol=0, atol=0)
        # the garbage matrix still passes the column-stochastic invariant (T-P2) ...
        np.testing.assert_allclose(M.sum(axis=0), np.ones(2), rtol=0, atol=1e-12)
        # ... while the correctly-labelled tree gives a clearly different, non-uniform one
        M_ok, _ = pt_ok.get_calibration_response_matrix(alpha=1.0)
        self.assertGreater(float(np.abs(M[:, 0] - M_ok[:, 0]).max()), 0.1)
        self.assertFalse(np.allclose(M_ok[:, 0], 1.0 / n_leaves))

        posteriors = pt_bad.get_calibration_leaf_posteriors(alpha=1.0)
        uniform_with_support = sorted(
            leaf for leaf in pt_bad.pruned_leaf_ids_
            if np.allclose(posteriors[int(leaf)], 0.5)
            and len(pt_bad._pruned_leaf_cal_labels[int(leaf)]) > 0
        )
        self.assertEqual(uniform_with_support, [18, 20, 21])   # frozen ids
        for leaf in uniform_with_support:
            self.assertTrue(all(lbl == 2 for lbl in
                                pt_bad._pruned_leaf_cal_labels[int(leaf)]))

        # and the estimate is materially wrong, silently.  Frozen estimates on the 60
        # test instances (true prevalence [0.5666667, 0.4333333]):
        #   labels {0,1} (correct):  [0.5984659960720589, 0.40153400392794114]
        #   labels {1,2} (shifted):  [0.5058573775356765, 0.4941426224643235]
        # i.e. the poisoned run is ~2x further from the truth, with no diagnostic.
        pi_bad = em_estimate_prevalence(*_em_args(pt_bad))
        pi_ok = em_estimate_prevalence(*_em_args(pt_ok))
        y_te = binary_scene()[5]
        pi_true = np.array([np.mean(y_te == 0), np.mean(y_te == 1)])
        self.assertAlmostEqual(float(pi_bad.sum()), 1.0, places=12)
        self.assertAlmostEqual(float(pi_bad[0]), 0.5058573775356765, places=12)
        self.assertAlmostEqual(float(pi_ok[0]), 0.5984659960720589, places=12)
        self.assertGreater(float(np.abs(pi_bad - pi_ok).max()), 0.05)
        self.assertGreater(float(np.abs(pi_bad - pi_true).max()),
                           float(np.abs(pi_ok - pi_true).max()))

    def test_tp_s3_guard_is_inconsistent_counts_method_raises(self):
        """⚑ same labels: ``calibration_leaf_label_counts`` is the one method that does
        *not* guard ``0 <= lbl < n_classes`` → IndexError where everything else is silent."""
        pt_bad = prune("binary", "gini", 1, y_cal_shift=1)
        X_cal = binary_scene()[2]
        with self.assertRaises(IndexError) as ctx:
            pt_bad.calibration_leaf_label_counts(X_cal)
        self.assertIn("out of bounds", str(ctx.exception))
        # every other accessor accepts the same tree happily
        M, leaves = pt_bad.get_calibration_response_matrix(alpha=1.0)
        self.assertEqual(len(leaves), 7)
        self.assertEqual(len(pt_bad.get_calibration_leaf_posteriors(alpha=1.0)), 7)
        pt_bad.predict_calibration_proba(X_cal[:5], alpha=1.0)
        pt_bad.apply(X_cal)

    def test_tp_s3_classes_is_a_lone_none_without_y_train(self):
        """⚑ locks known-wrong behaviour (S-03): ``classes_ == [None]``.

        ``y_train`` is an optional keyword of ``CalibrationSupportPrunedTree``; when it is
        omitted line 502 runs ``sorted(np.unique(None))`` — numpy turns ``None`` into a
        1-element object array, so the label table becomes ``[None]`` and pruning
        continues as if nothing happened.  Frozen consequences, for both adapters:
          * ``classes_ == [None]`` (length 1) whatever the real labels are;
          * ``n_classes_``/pruning/response matrix are all *fine* (they come from
            ``y_cal``) — nothing in the matrix path notices;
          * ``predict()`` then indexes ``np.array([None])[argmax]`` and dies with
            ``IndexError: index 1 is out of bounds for axis 0 with size 1`` as soon as one
            test instance predicts class 1.
        """
        X_te = binary_scene()[4]
        for tree_name in ("gini", "qeb"):
            with self.subTest(tree=tree_name):
                pt = prune("binary", tree_name, 1, pass_y_train=False)
                self.assertEqual(pt.classes_, [None])
                self.assertEqual(len(pt.classes_), 1)
                self.assertEqual(pt.n_classes_, 2)          # still right: derived from y_cal
                self.assertGreater(pt.n_leaves_retained_, 1)
                M, _ = pt.get_calibration_response_matrix(alpha=1.0)
                np.testing.assert_allclose(M.sum(axis=0), np.ones(2), rtol=0, atol=1e-12)
                with self.assertRaises(IndexError) as ctx:
                    pt.predict(X_te)
                self.assertIn("out of bounds", str(ctx.exception))

    def test_tp_s3_dict_adapter_without_y_train_uses_the_lossy_fallback(self):
        """⚑ S-03 second half: the dict-tree adapter silently degrades without y_train.

        ``_make_adapter`` only calls ``DictTreeAdapter.populate_from_training_data`` when
        both ``X_train`` and ``y_train`` arrive; otherwise it runs
        ``_populate_training_counts_fallback``, which writes a **one-hot** count vector
        (majority class only) into every original leaf — the exact behaviour its own
        docstring calls "lossy".  Pinned for both QE-tree builds, because the damage
        scales with tree depth: 0.399 on the committed build, 0.0516 on the last-run one.
        """
        for engine in ("head_committed", "last_run"):
            with self.subTest(engine=engine):
                self._fallback_case(engine)

    def _fallback_case(self, engine):
        X_tr, y_tr, X_cal, y_cal, X_te, _, _ = binary_scene()
        # per-engine expectations: the committed builder makes a *shallower*
        # tree, so the one-hot fallback destroys proportionally more information there —
        # 0.399 vs 0.0516 max posterior error on the same scene.
        expected = {
            "head_committed": {"leaves": 7, "mixed_exact": 4, "posterior_err": 0.399},
            "last_run": {"leaves": 25, "mixed_exact": 2, "posterior_err": 0.05163157894736847},
        }
        with quiet():
            qeb = ENGINES[engine].QuantificationErrorBalancingTree(
                min_samples_leaf=1, random_state=0)
            qeb.fit(X_tr, y_tr)

        pt_fallback = CalibrationSupportPrunedTree(
            tree=deepcopy(qeb), X_cal=X_cal, y_cal=y_cal, min_samples_per_leaf=1)
        pt_exact = CalibrationSupportPrunedTree(
            tree=deepcopy(qeb), X_cal=X_cal, y_cal=y_cal, min_samples_per_leaf=1,
            n_classes=2, X_train=X_tr, y_train=y_tr)

        self.assertIsInstance(pt_fallback.adapter, DictTreeAdapter)
        self.assertIsInstance(pt_exact.adapter, DictTreeAdapter)
        self.assertEqual(pt_fallback.classes_, [None])
        self.assertEqual(list(pt_exact.classes_), [0, 1])

        # original leaves: one-hot under the fallback, full counts under the exact path.
        # Frozen on this scene: 25 original leaves, 150 training instances both ways -
        # the *total* is preserved, only the class split is thrown away.
        def leaf_counts(adapter):
            return [adapter._registry[nid]["training_class_counts"]
                    for nid in adapter._original_leaf_ids]

        fallback = leaf_counts(pt_fallback.adapter)
        exact = leaf_counts(pt_exact.adapter)
        self.assertEqual(len(fallback), expected[engine]["leaves"])
        self.assertEqual(len(exact), expected[engine]["leaves"])
        self.assertTrue(all(int((c > 0).sum()) == 1 for c in fallback),
                        msg="fallback leaf counts must be one-hot (majority class only)")
        self.assertEqual(
            sum(int((c > 0).sum()) > 1 for c in exact), expected[engine]["mixed_exact"],
                         msg="the exact path must keep mixed-class leaf counts here, "
                             "otherwise this scene no longer separates the two paths")
        self.assertAlmostEqual(float(sum(c.sum() for c in fallback)),
                               float(len(y_tr)), places=9)
        self.assertAlmostEqual(float(sum(c.sum() for c in exact)),
                               float(len(y_tr)), places=9)

        p_fb = pt_fallback.predict_proba(X_te)
        p_ex = pt_exact.predict_proba(X_te)
        self.assertTrue(np.allclose(p_fb.sum(axis=1), 1.0))
        self.assertAlmostEqual(float(np.abs(p_fb - p_ex).max()),
                               expected[engine]["posterior_err"], places=12)
        self.assertGreater(float(np.abs(p_fb - p_ex).max()), 0.01,
                           msg="the fallback is only interesting because it moves the "
                               "posteriors; if it stopped mattering, re-check this scene")

        # A sklearn-backed tree is NOT affected: SklearnTreeAdapter reads tree_.value,
        # which sklearn already populated with the cumulative class counts.
        st_fb = prune("binary", "gini", 1, pass_y_train=False)
        st_ex = prune("binary", "gini", 1)
        np.testing.assert_array_equal(st_fb.predict_proba(X_te), st_ex.predict_proba(X_te))
        self.assertEqual(st_fb.classes_, [None])   # ... but classes_ is still [None]

    def test_tp_s3_sklearn_adapter_is_selected_for_a_bare_clf(self):
        """``_make_adapter`` dispatch (frozen): sklearn clf / wrapper / dict tree."""
        from sklearn.tree import DecisionTreeClassifier

        X_tr, y_tr, X_cal, y_cal, _, _, _ = binary_scene()
        clf = DecisionTreeClassifier(min_samples_leaf=4, random_state=0).fit(X_tr, y_tr)
        pt = CalibrationSupportPrunedTree(
            tree=clf, X_cal=X_cal, y_cal=y_cal, min_samples_per_leaf=1,
            n_classes=2, X_train=X_tr, y_train=y_tr)
        self.assertIsInstance(pt.adapter, SklearnTreeAdapter)
        self.assertEqual(list(pt.classes_), [0, 1])
        leaf_ids = np.asarray(pt.apply(binary_scene()[4]), dtype=int)
        self.assertEqual(int(np.bincount(leaf_ids).sum()), len(binary_scene()[4]))
        M, _ = pt.get_calibration_response_matrix(alpha=1.0)
        np.testing.assert_allclose(M.sum(axis=0), np.ones(2), rtol=0, atol=1e-12)

        # Dispatch failures, frozen: the constructor probes for ``apply`` /
        # ``get_leaf_indices`` BEFORE it reaches ``_make_adapter``, so an object with
        # neither dies with AttributeError; only an object that can apply but has no
        # adapter reaches ``_make_adapter``'s TypeError.
        class _NoApi:
            pass

        with self.assertRaises(AttributeError):
            CalibrationSupportPrunedTree(
                tree=_NoApi(), X_cal=X_cal, y_cal=y_cal, min_samples_per_leaf=1)

        class _AppliesButIsNotATree:
            def apply(self, X):
                return np.zeros(len(X), dtype=int)

        with self.assertRaises(TypeError) as ctx:
            CalibrationSupportPrunedTree(
                tree=_AppliesButIsNotATree(), X_cal=X_cal, y_cal=y_cal,
                min_samples_per_leaf=1)
        self.assertIn("No adapter available", str(ctx.exception))

        # Length mismatch between X_cal and y_cal is the one loud guard that exists.
        with self.assertRaises(ValueError):
            CalibrationSupportPrunedTree(
                tree=deepcopy(clf), X_cal=X_cal, y_cal=y_cal[:3], min_samples_per_leaf=1)


def _em_args(pt):
    """(counts_vec, P) for the whole binary test set, via the runner's own builder."""
    X_te = binary_scene()[4]
    P, leaf_to_row, _ = build_transfer_matrix_from_pruned_tree(pt, alpha=1.0)
    rows = np.array([leaf_to_row[int(l)] for l in pt.apply(X_te)])
    return rows2counts(rows, P), P


if __name__ == "__main__":  # pragma: no cover
    unittest.main(verbosity=2)
