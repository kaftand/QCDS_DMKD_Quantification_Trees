"""Look-ahead construction for the Gini tree path.

Why this exists
---------------
The Gini tree is sklearn's ``DecisionTreeClassifier`` — greedy splitting on training impurity, in
compiled C.  What the experiment then reports is not that tree: ``CalibrationSupportPrunedTree``
walks it top-down and collapses every node whose left or right subtree holds fewer than
``min_samples_per_leaf`` *calibration* samples (``_frozen/tree.py``:555-575).  When the very first
split separates a slice of the calibration set that happens to be empty, the whole tree collapses
to a single node — the ``n_leaves_retained == 1`` rows that E-09's filter removes, and which on
small collections are 42% of the grid (72% at ``dt_ratio = 0.1``).

The cause is structural: sklearn chooses the split that best separates the *training* rows and has
no idea whether that split will be admissible once the calibration split is consulted.  This module
adds a second path in which a split is chosen among the ones that survive that consultation.

How the runtime is protected
----------------------------
Fitting is *always* the ordinary sklearn call — the C path is never replaced.  Afterwards this
module recomputes calibration support over the fitted structure (one traversal of the calibration
rows), and only for nodes that would be collapsed does it search for a better split.  Big
collections have almost no such nodes, so their cost is one extra pass; small collections have many,
but they are also small.  Two guards bound the worst case: ``max_repair_nodes`` and
``max_repair_rows`` — a node above the row budget is left exactly as sklearn built it, so a
pathological dataset degrades to today's behaviour rather than to a slow one.

Two operations only
-------------------
The repair never grows the tree, because sklearn's node array was allocated for the fitted shape:
it either **retargets** an internal node (new ``feature``/``threshold``, structure untouched) or
**collapses** it to a leaf.  Both are writes into ``tree_.tree_``, which sklearn's own pruner
already does, and both leave ``apply()``/``get_n_leaves()`` consistent.
"""
from __future__ import annotations

import numpy as np
from sklearn.tree import DecisionTreeClassifier
from sklearn.tree._tree import TREE_LEAF

__all__ = ["LookAheadClassificationTree", "repair_with_lookahead", "calibration_support"]


# ---------------------------------------------------------------------------------------------
# Support bookkeeping
# ---------------------------------------------------------------------------------------------
def _node_row_ids(tree, X):
    """node id -> row indices, for every node, by a single traversal."""
    n_nodes = tree.node_count
    out = {0: np.arange(X.shape[0], dtype=np.int64)}
    stack = [0]
    while stack:
        nid = stack.pop()
        rows = out[nid]
        if tree.children_left[nid] == TREE_LEAF:
            continue
        f = tree.feature[nid]
        thr = tree.threshold[nid]
        # NB: route the NODE's rows, not all of X — the boolean must be the same length as `rows`.
        go_left = X[rows, f] <= thr if np.isfinite(thr) else np.zeros(rows.size, dtype=bool)
        out[tree.children_left[nid]] = rows[go_left]
        out[tree.children_right[nid]] = rows[~go_left]
        stack += [tree.children_left[nid], tree.children_right[nid]]
    return out


def calibration_support(tree, X_cal, min_support):
    """Boolean mask over nodes: does this node's SUBTREE hold >= min_support calibration rows?

    Mirrors the pruner's notion of support (it collapses a node when either child's subtree is
    under-supported), so what this calls inadmissible is exactly what the pruner would collapse.
    """
    # Unwrap as far as the node array: the argument may be the tree wrapper, the sklearn estimator,
    # or the Tree itself, and each level adds a .tree_.
    t, holder = tree, tree
    while hasattr(t, "tree_"):
        holder, t = t, t.tree_
    leaf_ids = holder.apply(X_cal) if hasattr(holder, "apply") else t.apply(X_cal)
    counts = np.bincount(leaf_ids, minlength=t.node_count)
    child_l, child_r = t.children_left, t.children_right
    subtree = counts.astype(np.int64).copy()
    # Post-order by node index: sklearn stores nodes in pre-order, so children have larger ids.
    for nid in range(t.node_count - 1, -1, -1):
        if child_l[nid] != TREE_LEAF:
            subtree[nid] = subtree[child_l[nid]] + subtree[child_r[nid]]
    return subtree >= min_support, subtree


def _supported_children(t, subtree, min_support):
    """For each internal node: are BOTH children's subtrees supported?"""
    ok = np.ones(t.node_count, dtype=bool)
    for nid in range(t.node_count):
        l, r = t.children_left[nid], t.children_right[nid]
        if l != TREE_LEAF:
            ok[nid] = (subtree[l] >= min_support) and (subtree[r] >= min_support)
    return ok


# ---------------------------------------------------------------------------------------------
# The search
# ---------------------------------------------------------------------------------------------
def _gini_from_counts(counts):
    n = counts.sum(axis=1, keepdims=True)
    p = counts / np.where(n > 0, n, 1)
    return 1.0 - (p * p).sum(axis=1)


def _best_admissible_split(X_tr, y_tr, X_cal, min_support, min_leaf, max_features,
                           max_thresholds, rng):
    """Best (feature, threshold) by training Gini decrease, restricted to splits that leave at
    least ``min_support`` calibration rows and ``min_leaf`` training rows on each side.

    Candidate thresholds are the midpoints between consecutive *distinct calibration* values.  That
    is deliberate and it is what keeps this cheap: a split's calibration support changes only at
    those points, so any threshold in the same interval is equivalent for admissibility, and we
    never enumerate the training data's (possibly huge) set of midpoints.
    """
    n_cal = X_cal.shape[0]
    if n_cal < 2 * min_support or X_tr.shape[0] < 2 * min_leaf:
        return None
    classes = np.unique(y_tr)
    k = classes.size
    cls_index = np.searchsorted(classes, y_tr)
    features = np.arange(X_tr.shape[1])
    if max_features and features.size > max_features:
        features = rng.choice(features, size=max_features, replace=False)

    best = None
    for f in features:
        cal_vals = np.unique(X_cal[:, f])
        if cal_vals.size < 2:
            continue
        mids = (cal_vals[1:] + cal_vals[:-1]) * 0.5
        if mids.size > max_thresholds:                     # quantile-capped: bounded per feature
            q = np.linspace(0, 100, max_thresholds + 2)[1:-1]
            mids = np.unique(np.percentile(X_cal[:, f], q))
            mids = mids[(mids > cal_vals.min()) & (mids < cal_vals.max())]
            if mids.size == 0:
                continue
        cal_left = (X_cal[:, f][:, None] <= mids[None, :]).sum(axis=0)
        admissible = (cal_left >= min_support) & (n_cal - cal_left >= min_support)
        if not admissible.any():
            continue
        tr_sorted_idx = np.argsort(X_tr[:, f], kind="stable")
        tr_sorted = X_tr[tr_sorted_idx, f]
        pos = np.searchsorted(tr_sorted, mids, side="right")          # rows going left, per mid
        ok = admissible & (pos >= min_leaf) & (pos <= X_tr.shape[0] - min_leaf)
        if not ok.any():
            continue
        # class counts on the left, per candidate, from cumulative class histograms over the
        # train rows sorted by this feature (one pass, then indexed by pos)
        cum = np.zeros((X_tr.shape[0], k), dtype=np.float64)
        cum[np.arange(X_tr.shape[0]), cls_index[tr_sorted_idx]] = 1.0
        cum = np.cumsum(cum, axis=0)
        left_counts = cum[pos[ok] - 1] if pos[ok].size else np.empty((0, k))
        total = np.bincount(cls_index, minlength=k).astype(np.float64)
        right_counts = total[None, :] - left_counts
        n = X_tr.shape[0]
        # 1-D weights throughout: (m,1) * (m,) would broadcast to an (m,m) matrix and silently
        # score the wrong thing.
        nl = pos[ok].astype(np.float64)
        parent = _gini_from_counts(total[None, :])[0]
        gain = (parent - (nl / n) * _gini_from_counts(left_counts)
                - ((n - nl) / n) * _gini_from_counts(total[None, :] - left_counts))
        j = int(np.argmax(gain))
        if best is None or gain[j] > best[0]:
            best = (float(gain[j]), int(f), float(mids[ok][j]))
    if best is None:
        return None
    return best[1], best[2]


# ---------------------------------------------------------------------------------------------
# The repair pass
# ---------------------------------------------------------------------------------------------
def repair_with_lookahead(clf, X_tr, y_tr, X_cal, y_cal, min_support=0, min_samples_leaf=1,
                          max_features=None, max_thresholds=32, max_repair_nodes=256,
                          max_repair_rows=250_000, random_state=None):
    """Retarget or collapse the splits that calibration support would destroy.  Returns a dict of
    what happened, so a run can record how much of the tree look-ahead actually changed.

    ``min_support`` is the FIT-time floor and is deliberately independent of the runner's
    ``min_calibration_samples`` sweep, which stays post-hoc: the tree is fitted once and pruned once
    per min_cal, as in the frozen design.  ``min_support=0`` -- the default, and the only setting the
    runner uses -- is the empty-leaf rule: each child must receive at least ONE calibration row, so a
    split that would leave a calibration-empty subtree is rejected.  It cannot mean ">= 0 rows", which
    would be vacuous, hence the max(1, .).  Larger values add the stronger requirement that both
    sides clear the floor, which is a different experiment: it makes the tree shape depend on which
    min_cal row you are asking about, while the runner fits one tree for all of them.
    """
    t = clf.tree_
    req = max(1, int(min_support))
    rng = np.random.default_rng(random_state)
    tr_rows = _node_row_ids(t, X_tr)
    cal_rows = _node_row_ids(t, X_cal)
    _, subtree = calibration_support(clf, X_cal, req)
    ok = _supported_children(t, subtree, req)

    stats = {"nodes": int((t.children_left != TREE_LEAF).sum()), "retargeted": 0, "collapsed": 0,
             "skipped_budget": 0, "repaired_rows": 0,
             # What happened AT the root is the quantity that predicts n_leaves_retained == 1: a
             # tree collapses to a single node exactly when the root split is the inadmissible one.
             # Retargeted root = a real alternative split was found; collapsed root = none existed,
             # so the tree lost capacity instead of gaining a better split.
             "root_action": "untouched", "root_feature_before": None, "root_feature_after": None,
             "requested_min_support": int(min_support), "effective_support": int(req),
             "actions": []}
    if ok.all():
        stats["unchanged"] = True
        stats["actions"] = []
        return stats                       # <- the common case: nothing to do, one pass taken
    stats["unchanged"] = False

    visited = 0
    stack = [0]                            # pre-order, so a parent is fixed before its children
    while stack:
        nid = stack.pop(0)
        left, right = t.children_left[nid], t.children_right[nid]
        if left == TREE_LEAF:
            continue
        if ok[nid]:
            stack += [left, right]
            continue
        if visited >= max_repair_nodes:
            stats["skipped_budget"] += 1
            continue                       # leave as sklearn built it: today's behaviour
        visited += 1
        rows_tr = tr_rows.get(nid, np.empty(0, dtype=np.int64))
        rows_cal = cal_rows.get(nid, np.empty(0, dtype=np.int64))
        if rows_tr.size > max_repair_rows:
            stats["skipped_budget"] += 1
            continue
        cand = _best_admissible_split(X_tr[rows_tr], y_tr[rows_tr], X_cal[rows_cal],
                                      req, min_samples_leaf, max_features,
                                      max_thresholds, rng)
        if cand is None:
            # No admissible split exists at all: this node has to become a leaf.  The pruner would
            # have collapsed it anyway — doing it here keeps the two paths telling the same story.
            t.children_left[nid] = t.children_right[nid] = TREE_LEAF
            t.feature[nid] = t.threshold[nid] = -2
            stats["collapsed"] += 1
            stats["actions"].append((int(nid), "collapse", None, None))
            if nid == 0:
                stats["root_action"] = "collapsed"
            continue
        f, thr = cand
        old_f = int(t.feature[nid])
        t.feature[nid], t.threshold[nid] = f, thr
        stats["retargeted"] += 1
        stats["actions"].append((int(nid), "retarget", old_f, int(f)))
        if nid == 0:
            stats["root_action"] = "retargeted"
            stats["root_feature_before"], stats["root_feature_after"] = old_f, int(f)
        stats["repaired_rows"] += int(rows_tr.size)
        # The partition below changed, so everything under here is re-derived with the new rows:
        # descendant splits were chosen for the old partition and may now be inadmissible or inert.
        for child in (t.children_left[nid], t.children_right[nid]):
            tr_rows[child] = tr_rows[nid][(X_tr[tr_rows[nid], f] <= thr)] \
                if tr_rows[nid].size else np.empty(0, dtype=np.int64)
        go_left = X_tr[tr_rows[nid], f] <= thr
        tr_rows[t.children_left[nid]] = tr_rows[nid][go_left]
        tr_rows[t.children_right[nid]] = tr_rows[nid][~go_left]
        cal_go_left = X_cal[cal_rows[nid], f] <= thr if cal_rows[nid].size else np.zeros(0, bool)
        cal_rows[t.children_left[nid]] = cal_rows[nid][cal_go_left]
        cal_rows[t.children_right[nid]] = cal_rows[nid][~cal_go_left]
        stack.insert(0, t.children_right[nid])
        stack.insert(0, t.children_left[nid])
        ok = _supported_children(t, calibration_support(clf, X_cal, req)[1], req)

    # node statistics recomputed once, from the final structure, so predict_proba stays sane
    final_rows = _node_row_ids(t, X_tr)
    classes = np.unique(y_tr)
    k = classes.size
    cls = np.searchsorted(classes, y_tr)
    for nid, rows in final_rows.items():
        n = rows.size
        t.n_node_samples[nid] = n
        # sklearn has renamed these across versions (structured-array `weight`/`value` vs the Tree
        # object's `weighted_n_node_samples`/`value`), so write only what this version exposes.
        for attr in ("weighted_n_node_samples", "weight"):
            if hasattr(t, attr):
                getattr(t, attr)[nid] = float(n)
                break
        if hasattr(t, "value"):
            counts = np.bincount(cls[rows], minlength=k).astype(np.float64) if n else np.zeros(k)
            t.value[nid] = (counts / n if n else counts).reshape(1, 1, k)
    return stats


class LookAheadClassificationTree:
    """Same surface as ``_frozen.tree.ClassificationTree``, plus ``look_ahead``.

    ``fit(X, y)`` keeps its signature — the calibration split is handed over once, before fitting,
    because the runner already has it in scope and the pruner is built from the same arrays.  With
    ``look_ahead=False`` this is the ordinary sklearn path with nothing added, which is what the
    parity tests pin.
    """

    def __init__(self, max_depth=None, min_samples_leaf=1, criterion="gini", random_state=None,
                 look_ahead=False, look_ahead_min_support=0, look_ahead_max_features=None,
                 look_ahead_max_thresholds=32, look_ahead_max_repair_nodes=256,
                 look_ahead_max_repair_rows=250_000):
        self.max_depth = max_depth
        self.min_leaf_size = min_samples_leaf
        self.criterion = criterion
        self.random_state = random_state
        self.look_ahead = bool(look_ahead)
        self.look_ahead_min_support = int(look_ahead_min_support)
        self.look_ahead_max_features = look_ahead_max_features
        self.look_ahead_max_thresholds = int(look_ahead_max_thresholds)
        self.look_ahead_max_repair_nodes = int(look_ahead_max_repair_nodes)
        self.look_ahead_max_repair_rows = int(look_ahead_max_repair_rows)
        self.look_ahead_stats = None
        self._cal = None
        self.tree_ = DecisionTreeClassifier(
            criterion=self.criterion, max_depth=self.max_depth,
            min_samples_leaf=self.min_leaf_size, random_state=self.random_state)

    def set_calibration(self, X_cal, y_cal):
        """Called by the runner before fit; a no-op for the non-look-ahead path."""
        self._cal = (X_cal, y_cal)

    def fit(self, X, y):
        X = np.ascontiguousarray(X, dtype=np.float64)
        y = np.asarray(y)
        self.tree_.fit(X, y)
        self.classes_ = self.tree_.classes_
        self.n_classes_ = len(self.classes_)
        if self.look_ahead and self._cal is not None:
            X_cal, y_cal = self._cal
            self.look_ahead_stats = repair_with_lookahead(
                self.tree_, X, y, np.ascontiguousarray(X_cal, dtype=np.float64), y_cal,
                min_support=self.look_ahead_min_support, min_samples_leaf=self.min_leaf_size,
                max_features=self.look_ahead_max_features,
                max_thresholds=self.look_ahead_max_thresholds,
                max_repair_nodes=self.look_ahead_max_repair_nodes,
                max_repair_rows=self.look_ahead_max_repair_rows, random_state=self.random_state)
        else:
            self.look_ahead_stats = None
        self.n_leaves_ = len(np.unique(self.tree_.apply(X)))
        return self

    def get_leaf_indices(self, X):
        return self.tree_.apply(X)

    def apply(self, X):
        return self.tree_.apply(X)
