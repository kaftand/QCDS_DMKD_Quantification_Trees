"""Fit-time construction: build the tree so degenerate leaves never appear.

The paper's path is make-then-prune: fit an ordinary gini tree on the fitting split, then collapse
leaves whose calibration support is too thin (`CalibrationSupportPrunedTree`).  A tree that has already
been built to keep `min_calibration_support` calibration rows in every child needs no such collapse --
the degenerate structure is never there to remove.  This module is the seam that lets the runner use
that construction inside the existing pipeline without touching the pruning, EM, or scoring code.

The interface is dictated by what the pruning path already accepts.  `_make_adapter` in
`leafem/_frozen/tree.py` dispatches on three shapes: a sklearn estimator, a wrapper holding one at
`.tree_`, or a dict-tree wrapper whose `.tree_` is a nested dict with an `'is_leaf'` key.  The third
option is the one a numpy-built tree can satisfy honestly, so `DegeneracyGiniTree` emits that format.
Sklearn's own `Tree` object would have been prettier, but it exposes no public constructor for a
hand-built structure in this version (`_add_node` is gone), and pretending otherwise would have meant
reaching into a cython class's memory layout -- an undocumented dependency on a private ABI, in a
reproduction whose whole point is that the artefacts be readable.

Two properties the pipeline relies on, both worth stating because neither is checked by the pipeline:

  * `_leaf_id` must be present when the adapter is constructed.  `DictTreeAdapter` initialises
    `_leaf_ids_dirty = False`, so it will never renumber leaves that arrived without ids; a missing id
    surfaces as a KeyError deep inside `predict_proba` rather than here.
  * the class posteriors the EM step consumes come from `training_class_counts`, which the adapter
    recomputes by routing the TRAINING rows through the (possibly collapsed) tree.  So this wrapper's
    own `prediction`/`n` fields are informational; if they disagreed with the routing nothing would
    notice.  They are still computed from the same arrays the routing uses, not invented.
"""
from __future__ import annotations

import numpy as np

from leafem.trees.cart import GiniTree

__all__ = ["DegeneracyGiniTree", "gini_tree_to_dict"]


def gini_tree_to_dict(gini: GiniTree) -> dict:
    """Convert a fitted GiniTree's flat arrays into the nested-dict format DictTreeAdapter reads.

    Pre-order ids in the arrays become nested dicts; `_leaf_id` is assigned in the same left-first
    order the adapter itself would use, so leaf numbering matches a tree that arrived with dirty ids.
    """
    t = gini.tree
    cl = np.asarray(t.children_left)
    cr = np.asarray(t.children_right)
    feat = np.asarray(t.feature)
    thr = np.asarray(t.threshold)
    nns = np.asarray(t.n_node_samples)
    val = np.asarray(t.value).reshape(t.node_count, -1)
    classes = np.asarray(gini.classes_)
    next_leaf = [0]

    def build(nid: int) -> dict:
        if int(cl[nid]) == -1:
            node = {
                "is_leaf": True,
                "left": None,
                "right": None,
                "n": int(nns[nid]),
                "prediction": classes[int(np.argmax(val[nid]))],
                "_leaf_id": next_leaf[0],
            }
            next_leaf[0] += 1
            return node
        return {
            "is_leaf": False,
            "feature": int(feat[nid]),
            "threshold": float(thr[nid]),
            "n": int(nns[nid]),
            "prediction": classes[int(np.argmax(val[nid]))],
            "_leaf_id": None,
            "left": build(int(cl[nid])),
            "right": build(int(cr[nid])),
        }

    root = build(0)
    root["_n_leaves"] = next_leaf[0]
    return root


class DegeneracyGiniTree:
    """GiniTree with the fit-time validation-degeneracy criterion, shaped like the tree wrappers the
    calibration-support pruner already consumes.

    `set_calibration` is called by the runner with the calibration split before `fit`; the rows are used
    ONLY to decide admissibility, never fitted into the tree.  The tree is then emitted as a dict tree,
    so `CalibrationSupportPrunedTree` walks it with `DictTreeAdapter` and the rest of the pipeline --
    pruning, leaf EM, scoring -- runs unchanged.
    """

    def __init__(self, max_depth=None, min_samples_leaf=1, random_state=None,
                 min_calibration_support=1, zero_gain_is_leaf=True):
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.random_state = random_state
        self.min_calibration_support = int(min_calibration_support)
        self.zero_gain_is_leaf = zero_gain_is_leaf
        self.calibration_X_ = None

    def set_calibration(self, X_cal, y_cal=None):
        """Called by the runner before fit.  y_cal is accepted and ignored: the criterion counts rows
        per leaf, over all classes, so it does not need calibration labels."""
        self.calibration_X_ = np.ascontiguousarray(np.asarray(X_cal, dtype=np.float32))
        return self

    def fit(self, X, y):
        self._gini = GiniTree(
            max_depth=self.max_depth, min_samples_leaf=self.min_samples_leaf,
            random_state=self.random_state, calibration_X=self.calibration_X_,
            zero_gain_is_leaf=self.zero_gain_is_leaf,
            min_calibration_support=self.min_calibration_support,
        ).fit(X, y)
        self.classes_ = np.asarray(self._gini.classes_)
        self.n_classes_ = int(self.classes_.size)
        self.n_features_in_ = int(np.asarray(X).shape[1])
        self.tree_ = gini_tree_to_dict(self._gini)
        self.n_leaves_ = int(self.tree_.pop("_n_leaves"))
        self.tree_arrays_ = self._gini.tree          # tests and diagnostics
        self.n_degenerate_candidates_ = self._gini.n_degenerate_candidates_
        self.n_zero_gain_leaves_ = self._gini.n_zero_gain_leaves_
        return self

    # ---- the two methods DictTreeAdapter calls on the wrapper ----------------------
    def get_leaf_indices(self, X):
        """Leaf id for every row, by walking the CURRENT dict tree.

        Walked rather than vectorised over the flat arrays on purpose: the pruner collapses nodes by
        mutating the dicts, and the flat arrays still describe the pre-collapse structure.  Routing on
        the arrays would silently return ids of leaves that no longer exist after a collapse.
        """
        X = np.asarray(X, dtype=np.float64)
        out = np.full(len(X), -1, dtype=np.int64)
        # Row positions, never a boolean mask, all the way down.  Mixing the two is what broke the
        # first version: `np.flatnonzero` applied to an already-materialised index array returns the
        # positions of its NONZERO entries, which is the right length everywhere except at row 0 -- so
        # one row went missing, and it surfaced as "1 rows reached no leaf" on one dataset and as a
        # 45-vs-46 shape mismatch on another.  Same bug, two faces, both silent-looking.
        stack = [(self.tree_, np.arange(len(X)))]
        while stack:
            node, sel = stack.pop()
            if node["is_leaf"]:
                out[sel] = int(node["_leaf_id"])
                continue
            go_left = X[sel, int(node["feature"])] <= float(node["threshold"])
            stack.append((node["left"], sel[go_left]))
            stack.append((node["right"], sel[~go_left]))
        if (out < 0).any():
            raise RuntimeError(f"{int((out < 0).sum())} rows reached no leaf -- tree walk is broken")
        return out

    def get_n_leaves(self):
        return self.n_leaves_
