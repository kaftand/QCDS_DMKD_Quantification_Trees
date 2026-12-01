"""T-T1 / T-T2 — the tree builders, as behaviour (plan §7).

T-T1 asks the question the whole reproduction turns on: *do the quantification-error
builders actually build a different tree than the Gini tree, and do they do it
deterministically?*  Both halves matter.  "Different" is what makes `tree` a real factor of
the experiment (and what makes an accidental engine swap catastrophic — see
`tests/unit/test_pruning_invariants.py`, which pins which engine a row came from);
"deterministic" is what allows a golden file to exist at all.

T-T2 freezes **C-01**: ``ConditionNumberTree`` computes the parent's condition number and
then never compares against it, and its transfer matrix comes from a round-robin fallback
that does not depend on the validation split.  The paper's KNN-κ row cannot come from this
class — which is a scope statement, and this test is the evidence for it: the registry
entry C-01 in `src/leafem/fixes.py` says so, and says it is not fixed.
"""

from __future__ import annotations

import ast
import inspect
import sys
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from leafem.trees import (  # noqa: E402
    ClassificationQuantificationBalancingTree,
    ClassificationTree,
    QuantificationErrorBalancingTree,
)
from leafem._frozen import tree_variants as tv  # noqa: E402

MAX_DEPTH = 2
MIN_LEAF = 2


def scene(kind):
    """Fixed data.  Seeded explicitly — these numbers are goldens, not samples."""
    rng = np.random.default_rng(7)
    if kind == "overlapping":          # the criteria agree here (control)
        X = np.vstack([rng.normal(0, 1.4, (50, 2)), rng.normal(1.0, 1.4, (50, 2))])
        y = np.r_[np.zeros(50), np.ones(50)]
    elif kind == "imbalanced_overlap":  # and here they do not
        X = np.vstack([rng.normal(0, 1.0, (70, 2)), rng.normal(1.5, 2.0, (30, 2))])
        y = np.r_[np.zeros(70), np.ones(30)]
    else:
        raise KeyError(kind)
    return X, y.astype(int)


def fit(cls, X, y):
    kwargs = dict(max_depth=MAX_DEPTH, min_samples_leaf=MIN_LEAF)
    if cls is ClassificationTree:
        kwargs["random_state"] = 0
    tree = cls(**kwargs)
    tree.fit(X, y)
    return tree


def root_split(tree):
    """(feature, threshold) of the root split, for either tree representation."""
    t = tree.tree_
    if isinstance(t, dict):
        return int(t["feature"]), round(float(t["threshold"]), 6)
    return int(t.tree_.feature[0]), round(float(t.tree_.threshold[0]), 6)


def structure(tree):
    """Whole tree as a comparable nested tuple; identical iff the trees are identical."""
    def rec(node):
        if node["is_leaf"]:
            return ("leaf", int(node["n"]), int(node["prediction"]))
        return ("node", int(node["feature"]), round(float(node["threshold"]), 9),
                rec(node["left"]), rec(node["right"]))
    t = tree.tree_
    if isinstance(t, dict):
        return rec(t)
    # the thin sklearn wrapper: rebuild the same shape from its arrays
    ch = t.tree_
    classes = t.classes_

    def rec_sklearn(i):
        if ch.children_left[i] == -1:
            return ("leaf", int(ch.n_node_samples[i]),
                    int(classes[int(np.argmax(ch.value[i][0]))]))
        return ("node", int(ch.feature[i]), round(float(ch.threshold[i]), 9),
                rec_sklearn(ch.children_left[i]), rec_sklearn(ch.children_right[i]))
    return rec_sklearn(0)


def leaf_vector(tree, X):
    """Leaf identity per row, for either tree representation."""
    t = tree.tree_
    X = np.asarray(X, dtype=np.float64)
    if isinstance(t, dict):
        out = np.empty(len(X), dtype=object)

        def rec(node, idx, path):
            if node["is_leaf"]:
                out[idx] = path
                return
            go_left = X[idx, node["feature"]] <= node["threshold"]
            rec(node["left"], idx[go_left], path + "L")
            rec(node["right"], idx[~go_left], path + "R")
        rec(t, np.arange(len(X)), "")
        return out.astype(str)
    return np.array([str(v) for v in t.tree_.apply(np.asarray(X, dtype=np.float32))])


def transfer_matrix(lv, y):
    """P(leaf | class), the object every solver in this repo consumes."""
    leaves = np.unique(lv)
    y = np.asarray(y)
    classes = np.unique(y)
    P = np.zeros((len(leaves), classes.size))
    for i, leaf in enumerate(leaves):
        for k, c in enumerate(classes):
            denom = int((y == c).sum())
            P[i, k] = int(((lv == leaf) & (y == c)).sum()) / float(denom) if denom else 0.0
    return P


def class_errors(tree, X, y):
    """Per-class training error, using each leaf's own majority prediction."""
    t = tree.tree_
    X = np.asarray(X, dtype=np.float64)
    if isinstance(t, dict):
        pred = np.empty(len(X), dtype=int)

        def rec(node, idx):
            if node["is_leaf"]:
                pred[idx] = int(node["prediction"])
                return
            go_left = X[idx, node["feature"]] <= node["threshold"]
            rec(node["left"], idx[go_left])
            rec(node["right"], idx[~go_left])
        rec(t, np.arange(len(X)))
    else:
        leaf = t.tree_.apply(np.asarray(X, dtype=np.float32))  # sklearn wants f32 here
        pred = t.classes_[np.argmax(t.tree_.value[leaf][:, 0, :], axis=1)].astype(int)
    err = pred != np.asarray(y)
    return {int(c): float(err[np.asarray(y) == c].mean()) for c in np.unique(y)}


class TestTT1QuantificationErrorBuilders(unittest.TestCase):
    def test_builders_are_deterministic(self):
        """Same data, same seed-less builder, same tree — twice in one process."""
        for kind in ("overlapping", "imbalanced_overlap"):
            X, y = scene(kind)
            for cls in (ClassificationTree, QuantificationErrorBalancingTree,
                        ClassificationQuantificationBalancingTree):
                with self.subTest(scene=kind, tree=cls.__name__):
                    a = structure(fit(cls, X, y))
                    b = structure(fit(cls, X, y))
                    self.assertEqual(a, b, f"{cls.__name__} is not reproducible run to run; "
                                           "no golden row can depend on it")

    def test_qe_builders_move_the_split_and_agree_with_each_other(self):
        """T-T1 proper: the QE criterion changes the tree, in a predictable direction.

        On both scenes the QE builders choose the *same* root split as each other and a
        *lower* threshold than the Gini tree: pushing the boundary down leaves class 1 on
        both sides, which is what balancing the per-class errors asks for.  (The control
        one would like — a scene where all three agree — does not exist here: no seed in
        0..39 of the balanced overlapping scene produced agreement, which is the honest way
        to say that the criterion difference is systematic, not incidental.)
        """
        for kind in ("overlapping", "imbalanced_overlap"):
            X, y = scene(kind)
            with self.subTest(scene=kind):
                gini = fit(ClassificationTree, X, y)
                qeb = fit(QuantificationErrorBalancingTree, X, y)
                qcqb = fit(ClassificationQuantificationBalancingTree, X, y)
                self.assertEqual(root_split(qeb), root_split(qcqb),
                                 "the two QE variants disagree with each other")
                self.assertNotEqual(root_split(qeb), root_split(gini),
                                    "the QE criterion did not move the split — either the "
                                    "builder changed or the scene "
                                    "lost its bite")
                self.assertLess(root_split(qeb)[1], root_split(gini)[1],
                                msg="QE moved the split the wrong way; on this data the "
                                    "expected effect is a lower threshold, leaving both "
                                    "classes present on both sides")
                self.assertEqual(root_split(qeb)[0], root_split(gini)[0],
                                 "both builders should split on the informative feature")

    def test_the_qe_tree_produces_bins_with_support_in_every_class(self):
        """The mechanism behind T-T1 — and the paper's premise, measured.

        Leaves are the measurement bins, so a bin containing only one class is useless to
        EM/ACC: it contributes a row of ``P`` that is a unit vector.  On imbalanced
        overlapping data the Gini tree leaves 3 bins of which 2 are shared, while both QE
        builders leave 4 bins, all 4 shared; on the balanced scene QE doubles the smallest
        class-conditional bin mass (0.06 → 0.12).  This is what the builders optimise, and
        it is the reason `tree` is a factor of the experiment at all.
        """
        X, imb = scene("imbalanced_overlap")
        gini = fit(ClassificationTree, X, imb)
        qeb = fit(QuantificationErrorBalancingTree, X, imb)
        Pg = transfer_matrix(leaf_vector(gini, X), imb)
        Pq = transfer_matrix(leaf_vector(qeb, X), imb)
        shared_g = int(((Pg > 0).all(axis=1)).sum())
        shared_q = int(((Pq > 0).all(axis=1)).sum())
        with self.subTest(gini_leaves=Pg.shape[0], qeb_leaves=Pq.shape[0]):
            self.assertGreater(shared_q, shared_g,
                               "the QE tree no longer produces more two-class bins than "
                               "Gini — the premise of using leaves as bins has gone")
            self.assertEqual(shared_q, Pq.shape[0],
                             "a QE bin has no support in one class")

        X, bal = scene("overlapping")
        Pg = transfer_matrix(leaf_vector(fit(ClassificationTree, X, bal), X), bal)
        Pq = transfer_matrix(leaf_vector(fit(QuantificationErrorBalancingTree, X, bal), X), bal)
        smallest_gini = min(Pg[:, k][Pg[:, k] > 0].min() for k in range(Pg.shape[1]))
        smallest_qeb = min(Pq[:, k][Pq[:, k] > 0].min() for k in range(Pq.shape[1]))
        self.assertGreaterEqual(smallest_qeb + 1e-12, smallest_gini,
                                f"QE no longer raises the smallest class-conditional bin "
                                f"({smallest_qeb:.4f} vs {smallest_gini:.4f})")

    def test_the_qe_criterion_is_not_an_accuracy_criterion(self):
        """Pinned so nobody reads the `tree` column as a classifier-quality comparison.

        On the same imbalanced scene the QE tree's per-class *classification* error is the
        further apart of the two (0.114/0.267 vs Gini's 0.114/0.200): the QE criterion
        balances the transfer matrix, and gives up accuracy balance to do it.  Both facts
        are true at once, and a table that shows only AE per tree invites the wrong one.
        """
        X, y = scene("imbalanced_overlap")
        eg = class_errors(fit(ClassificationTree, X, y), X, y)
        eq = class_errors(fit(QuantificationErrorBalancingTree, X, y), X, y)
        imb_g, imb_q = abs(eg[0] - eg[1]), abs(eq[0] - eq[1])
        self.assertGreater(imb_q, imb_g,
                           "the QE tree now also balances classification error — if that "
                           "is deliberate, C-01/C-02 in src/leafem/fixes.py and every `tree` "
                           "comparison in the paper's prose need re-reading, not just this test")

    def test_qe_builder_is_called_and_the_global_one_is_not(self):
        """C-02: the paper-named builder exists in every state and runs in none of them."""
        self.assertTrue(hasattr(tv, "_build_qe_tree_optimized"))
        src = inspect.getsource(tv.QuantificationErrorBalancingTree.fit)
        self.assertIn("_build_qe_tree_optimized", src)
        self.assertNotIn("_build_qe_tree_global(", src,
                         msg="the global builder became reachable — that is a different "
                             "tree than the one behind every published row (C-02)")


class TestTT2ConditionNumberTreeIsFrozen(unittest.TestCase):
    """⚑ C-01 — do not "fix" this here; the fix belongs to a Phase-2 PR that owns C-01."""

    def setUp(self):
        if not hasattr(tv, "ConditionNumberTree"):
            self.skipTest("no ConditionNumberTree in this engine state")
        self.X, self.y = scene("overlapping")

    def test_the_transfer_matrix_falls_back_to_round_robin_on_a_real_val_split(self):
        """⚑ The criterion this class optimises is blind, when X_val is an actual split.

        ``_compute_transfer_matrix`` has two paths: if the leaf mask has the same length as
        ``X_val`` it counts properly; otherwise it assigns sample *i* to leaf ``i % n_leaves``
        — leaf membership decided by position, not by the tree.  During ``fit`` the masks are
        over the training rows while ``X_val`` is the validation split, so the second path is
        the one that runs, and it returns the same matrix for *any* candidate partition of
        the same size.  No condition number computed from it can rank two splits.
        """
        X, y = self.X, self.y
        idx = np.arange(len(y))
        train = idx[: len(y) // 2]
        val = idx[len(y) // 2:]
        mask_a = np.isin(idx, train)
        mask_b = ~mask_a                                # a different partition, same size
        P = tv._compute_transfer_matrix([mask_a, mask_b], X[val], y[val])
        mask_c, mask_d = mask_a.copy(), mask_b.copy()
        mask_c[:5], mask_d[:5] = ~mask_c[:5], ~mask_d[:5]   # move rows between the leaves
        P2 = tv._compute_transfer_matrix([mask_c, mask_d], X[val], y[val])
        np.testing.assert_array_equal(
            P, P2,
            err_msg="the fallback now appears to use the partition; C-01 is fixed — update "
                    "its entry in src/leafem/fixes.py before changing this test",
        )
        self.assertTrue(np.allclose(P.sum(axis=0), 1.0), "each class column normalises")
        # and the *correct* branch, when the mask and X_val line up, does depend on the split
        Q1 = tv._compute_transfer_matrix([mask_a[: len(val)], mask_b[: len(val)]], X[val], y[val])
        Q2 = tv._compute_transfer_matrix([mask_b[: len(val)], mask_a[: len(val)]], X[val], y[val])
        self.assertFalse(np.allclose(Q1, Q2),
                         "with aligned masks the counts should swap sides with the partition")

    def test_parent_condition_number_is_computed_and_dropped(self):
        src = inspect.getsource(tv.ConditionNumberTree.fit)
        tree = ast.parse("def _():\n" + "\n".join("    " + l for l in src.splitlines()[1:]))
        uses = [n.id for n in ast.walk(tree) if isinstance(n, ast.Name)]
        self.assertIn("parent_cond", uses,
                      msg="the code no longer even computes parent_cond; check whether "
                          "C-01 was fixed or the class was rewritten")
        self.assertEqual(
            uses.count("parent_cond"), 1,
            "parent_cond is now *read* somewhere — a comparison against the parent's "
            "condition number is exactly the fix C-01 needs, and it would change every "
            "KNN-kappa number ever attributed to this class; do it in a Phase-2 PR that "
            "owns C-01 — and say so in its fixes.py entry.",
        )

    def test_class_is_unreachable_from_the_runners(self):
        """C-07: nothing in the pipeline can produce a row from this class."""
        for name in ("runner_matrix.py", "runner_ensemble.py"):
            src = (REPO / "src" / "leafem" / "experiment" / name).read_text(encoding="utf-8")
            self.assertNotIn("ConditionNumberTree", src)


def structure_of(tree):
    """Structure of a ConditionNumberTree (node dicts, leaf holds n + prediction)."""
    def rec(node):
        if node["is_leaf"]:
            return ("leaf", int(node["n"]), int(node["prediction"]))
        return ("node", int(node["feature"]), round(float(node["threshold"]), 9),
                rec(node["left"]), rec(node["right"]))
    return rec(tree.tree_ if isinstance(tree.tree_, dict) else tree.tree_)
