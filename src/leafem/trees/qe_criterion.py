"""CQB/CEB trees built so calibration-degenerate leaves never appear (W-02).

Two independent things collapse a QE tree, and this class is the answer to the first while
staying compatible with the second:

  * **Cause 1 — calibration support.**  The paper's path builds a tree on the fitting split and
    then hands it to ``CalibrationSupportPrunedTree``, which merges every leaf holding fewer than
    ``min_calibration_samples`` calibration rows.  If enough leaves are thin, the whole tree
    collapses to one leaf.  Gini suffers exactly the same way, and ``leafem.trees.criterion``
    answers it for gini by making the search aware of the calibration split.
  * **Cause 2 — no split creates two distinct predictions.**  QE scores a split from FP/FN of
    hard branch predictions, so a split whose children predict the same class reproduces the
    parent's confusion exactly: its gain is identically zero and the strict ``delta > best_delta``
    against ``best_delta = 0`` rejects it.  Nothing here changes that; ``qe_weights.py`` does.

The criterion is the gini rule transplanted, including its most important subtlety: insufficient
calibration support is applied as a **gain rule, not a veto**.  A candidate whose children cannot
both hold ``min_calibration_support`` calibration rows is credited gain zero rather than removed
from the search.  In gini that choice keeps degenerate candidates rankable; in QE the consequence
is exact — the builder's stop rule is already "no positive gain ⇒ leaf", so a node whose only
candidates are degenerate becomes a leaf, and a node with one supported candidate takes it.

Like :mod:`leafem.trees.criterion`, calibration rows decide *admissibility only*; they are never
fitted into the tree, never used for class counts, and never reach the pruner's own counting,
which stays exactly as the frozen pipeline does it.

Parity is the safety net for this being a reimplementation rather than a rewrite of the frozen
builder: with ``min_calibration_support=0`` and ``sample_weight=None`` the tree must be
structurally identical to ``_frozen.tree_variants._build_qe_tree_optimized``'s, and
``tests/unit/test_qe_calibration_admissible_splits.py`` asserts that over many scenes.
"""
from __future__ import annotations

import numpy as np

__all__ = ["CalibrationAdmissibleQETree", "CalibrationAdmissibleQEBTree",
           "CalibrationAdmissibleCQBTree", "build_calibration_admissible_qe_tree"]


def build_calibration_admissible_qe_tree(
        X, y, max_depth, min_samples_leaf, squared=False,
        max_features=None, max_thresholds=None, rng=None, sample_weight=None,
        X_cal=None, min_calibration_support=0):
    """QE tree search (Milli et al.) with calibration-admissible splits.

    Identical to the frozen optimised builder — per-class error vector from FP/FN of hard branch
    predictions, QEB ``E_c = |FP_c - FN_c|``, CQB ``E_c = |FP_c^2 - FN_c^2|``, gain as the single
    2-norm of the combined two-branch error vector — plus one rule: a candidate whose left or
    right child would receive fewer than ``min_calibration_support`` calibration rows is credited
    zero gain.

    ``min_calibration_support = 0`` disables the rule and the calibration rows are not read at
    all, which is what makes the frozen-path parity test meaningful.
    """
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y)
    classes = np.unique(y)
    n_classes = len(classes)
    n_samples, n_features = X.shape
    if sample_weight is None:
        sample_weight = np.ones(n_samples, dtype=np.float64)
    else:
        sample_weight = np.asarray(sample_weight, dtype=np.float64)
        if sample_weight.ndim != 1 or len(sample_weight) != n_samples:
            raise ValueError("sample_weight must be one-dimensional with one value per fitting row")
        if not np.isfinite(sample_weight).all() or np.any(sample_weight <= 0):
            raise ValueError("sample_weight must be finite and strictly positive")

    need = int(min_calibration_support)
    if need < 0:
        raise ValueError("min_calibration_support must be >= 0 (0 disables the criterion)")
    if need > 0:
        if X_cal is None:
            raise ValueError(
                "min_calibration_support > 0 needs the calibration split: call set_calibration "
                "(or pass X_cal) before fit. The criterion counts calibration rows per child; "
                "without them there is nothing to look ahead at.")
        X_cal = np.ascontiguousarray(np.asarray(X_cal, dtype=np.float64))
        if X_cal.shape[1] != n_features:
            raise ValueError(f"calibration split has {X_cal.shape[1]} columns, X has {n_features}")
    else:
        X_cal = None

    class_to_index = {label: i for i, label in enumerate(classes)}
    y_encoded = np.array([class_to_index[v] for v in y], dtype=np.int32)

    # Pre-sort each feature column (as the frozen builder does)
    sorted_indices = np.empty((n_features, n_samples), dtype=np.intp)
    sorted_X = np.empty((n_features, n_samples), dtype=np.float64)
    for feat in range(n_features):
        order = np.argsort(X[:, feat], kind='mergesort')
        sorted_indices[feat] = order
        sorted_X[feat] = X[order, feat]

    def qe_vector_from_branches(branch_class_counts, squared_mode):
        """Per-class error vector from class mass, each branch predicting its own argmax class.

        Mass, not counts: raw counts under the frozen default, weighted counts under W-01.  Ties
        go to the lowest class index, matching Weka's Distribution.maxClass [1].
        """
        bcc = np.asarray(branch_class_counts, dtype=np.float64)
        n_branches = bcc.shape[0]
        branch_pred = np.argmax(bcc, axis=1)

        FP = np.zeros(n_classes, dtype=np.float64)
        FN = np.zeros(n_classes, dtype=np.float64)
        for j in range(n_branches):
            pj = branch_pred[j]
            row = bcc[j]
            total_j = row.sum()
            FP[pj] += total_j - row[pj]
            FN += row
            FN[pj] -= row[pj]

        if squared_mode:
            return np.abs(FP * FP - FN * FN)   # CQB
        return np.abs(FP - FN)                 # CEB

    def qe_norm_from_branches(branch_class_counts, squared_mode):
        E = qe_vector_from_branches(branch_class_counts, squared_mode)
        return float(np.sqrt(np.dot(E, E)))

    stats = {"degenerate_candidates": 0, "nodes": 0, "nodes_saved_as_leaf": 0}

    def build(indices, depth, cal_indices):
        n_node = len(indices)
        stats["nodes"] += 1
        y_node = y_encoded[indices]
        class_counts = np.bincount(y_node, weights=sample_weight[indices], minlength=n_classes)
        maj_idx = int(np.argmax(class_counts))
        prediction = classes[maj_idx]

        node = {
            'n': n_node,
            'prediction': prediction,
            'is_leaf': True,
            'left': None,
            'right': None,
        }

        if (max_depth is not None and depth >= max_depth) or n_node <= min_samples_leaf:
            return node

        parent_branches = class_counts.reshape(1, -1)
        parent_norm = qe_norm_from_branches(parent_branches, squared)
        if parent_norm <= 0:
            return node

        node_set = set(indices)
        n_cal = 0 if cal_indices is None else int(len(cal_indices))

        if max_features is None:
            feature_indices = range(n_features)
        else:
            nonlocal rng          # as in the frozen builder: the drawn subset persists per node
            if rng is None:
                rng = np.random.RandomState(0)
            if 0 < max_features <= 1:
                count = max(1, int(round(max_features * n_features)))
            else:
                count = int(max_features)
            count = max(1, min(count, n_features))
            feature_indices = rng.choice(n_features, size=count, replace=False)

        best_delta = 0.0
        best_feat = -1
        best_threshold = None
        had_only_degenerate = need > 0 and n_cal > 0

        for feat in feature_indices:
            feat_sorted_idx = sorted_indices[feat]
            feat_sorted_vals = sorted_X[feat]

            if n_node < n_samples * 0.5:
                node_feat_vals = X[indices, feat]
                local_order = np.argsort(node_feat_vals, kind='mergesort')
                local_sorted_indices = indices[local_order]
                local_sorted_vals = node_feat_vals[local_order]
            else:
                mask_in_node = np.array([idx in node_set for idx in feat_sorted_idx], dtype=bool)
                local_sorted_indices = feat_sorted_idx[mask_in_node]
                local_sorted_vals = feat_sorted_vals[mask_in_node]

            n_local = len(local_sorted_indices)
            if n_local <= 1 or local_sorted_vals[0] == local_sorted_vals[-1]:
                continue

            y_local = y_encoded[local_sorted_indices]
            weight_local = sample_weight[local_sorted_indices]
            cum_counts = np.zeros((n_local, n_classes), dtype=np.float64)
            cum_counts[0, y_local[0]] = weight_local[0]
            for i in range(1, n_local):
                cum_counts[i] = cum_counts[i - 1]
                cum_counts[i, y_local[i]] += weight_local[i]

            valid_positions = [i for i in range(n_local - 1)
                               if local_sorted_vals[i] < local_sorted_vals[i + 1]]
            if not valid_positions:
                continue
            if max_thresholds is not None and len(valid_positions) > max_thresholds:
                step = len(valid_positions) / max_thresholds
                valid_positions = [valid_positions[int(j * step)] for j in range(max_thresholds)]

            degenerate = None
            if need > 0:
                # Look ahead at the calibration split: how many calibration rows would follow the
                # SAME routing rule the child will use (value <= threshold goes left)?  Sorted once
                # per feature per node so the whole candidate sweep costs a searchsorted each.
                cal_vals = np.sort(X_cal[cal_indices, feat]) if n_cal else np.empty(0)
                thresholds = (local_sorted_vals[valid_positions]
                              + local_sorted_vals[np.asarray(valid_positions) + 1]) / 2.0
                cnt_left = np.searchsorted(cal_vals, thresholds, side="right")
                degenerate = (cnt_left < need) | (n_cal - cnt_left < need)
                stats["degenerate_candidates"] += int(degenerate.sum())
                if not degenerate.all():
                    had_only_degenerate = False

            for k, pos in enumerate(valid_positions):
                left_n = pos + 1
                right_n = n_local - left_n
                if left_n < min_samples_leaf or right_n < min_samples_leaf:
                    continue

                lc = cum_counts[pos]            # left branch class mass
                rc = class_counts - lc          # right branch class mass

                child_branches = np.vstack([lc, rc])
                child_norm = qe_norm_from_branches(child_branches, squared)
                delta = parent_norm - child_norm
                if degenerate is not None and degenerate[k]:
                    # Gain rule, not a veto: the candidate stays in the sweep with zero gain, so it
                    # loses to any supported candidate and ties with none (best_delta starts at 0).
                    delta = 0.0

                if delta > best_delta:
                    best_delta = delta
                    best_feat = feat
                    best_threshold = (local_sorted_vals[pos] + local_sorted_vals[pos + 1]) / 2.0

        if best_delta <= 0 or best_feat < 0:
            if had_only_degenerate:
                stats["nodes_saved_as_leaf"] += 1
            return node

        left_mask = X[indices, best_feat] <= best_threshold
        left_indices = indices[left_mask]
        right_indices = indices[~left_mask]
        if X_cal is None:
            cal_left = cal_right = None
        else:
            cal_left_mask = X_cal[cal_indices, best_feat] <= best_threshold
            cal_left = cal_indices[cal_left_mask]
            cal_right = cal_indices[~cal_left_mask]

        node['is_leaf'] = False
        node['feature'] = int(best_feat)
        node['threshold'] = float(best_threshold)
        node['left'] = build(left_indices, depth + 1, cal_left)
        node['right'] = build(right_indices, depth + 1, cal_right)
        return node

    all_indices = np.arange(n_samples, dtype=np.intp)
    cal_all = None if X_cal is None else np.arange(X_cal.shape[0], dtype=np.intp)
    tree = build(all_indices, 0, cal_all)
    return tree, classes, stats


def _count_leaves(node):
    if node['is_leaf']:
        return 1
    return _count_leaves(node['left']) + _count_leaves(node['right'])


def _assign_leaf_ids(node, next_id=0):
    """Pre-order, left-first leaf ids — the numbering DictTreeAdapter would assign itself."""
    if node['is_leaf']:
        node['_leaf_id'] = next_id
        return next_id + 1
    next_id = _assign_leaf_ids(node['left'], next_id)
    next_id = _assign_leaf_ids(node['right'], next_id)
    return next_id


class CalibrationAdmissibleQETree:
    """QEB/CQB tree with fit-time calibration-admissible splits, shaped like the QE trees the
    calibration-support pruner and the leaf-EM path already consume.

    ``set_calibration`` is called by the runner with the calibration split before ``fit``; those
    rows decide admissibility only.  The emitted structure is the same nested dict the frozen QE
    builders emit, so pruning, transfer matrices, leaf EM and scoring run untouched.

    Two experimental knobs compose: ``min_calibration_support`` (W-02, cause 1) and
    ``sample_weight`` (W-01, cause 2).  Either alone is a different intervention, and
    ``construction_`` records which was used.
    """

    squared = False                      # CEB (qeb); subclass flips it for CQB (qcqb)

    def __init__(self, max_depth=50, min_samples_leaf=1, max_features=None,
                 max_thresholds=None, random_state=None, min_calibration_support=0):
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features
        self.max_thresholds = max_thresholds
        self.random_state = random_state
        self.min_calibration_support = int(min_calibration_support)
        self.calibration_X_ = None

    def set_calibration(self, X_cal, y_cal=None):
        """Called by the runner before fit.  ``y_cal`` is accepted and ignored: the criterion
        counts calibration ROWS per child, over all classes, so it needs no calibration labels."""
        self.calibration_X_ = np.ascontiguousarray(np.asarray(X_cal, dtype=np.float64))
        return self

    def fit(self, X, y, sample_weight=None):
        rng = None if self.random_state is None else np.random.RandomState(self.random_state)
        self.tree_, self.classes_, stats = build_calibration_admissible_qe_tree(
            X, y,
            max_depth=self.max_depth,
            min_samples_leaf=self.min_samples_leaf,
            squared=self.squared,
            max_features=self.max_features,
            max_thresholds=self.max_thresholds,
            rng=rng,
            sample_weight=sample_weight,
            X_cal=self.calibration_X_,
            min_calibration_support=self.min_calibration_support,
        )
        self.weighting_ = "inverse_train_prevalence" if sample_weight is not None else "none"
        self.n_leaves_ = _count_leaves(self.tree_)
        _assign_leaf_ids(self.tree_)
        self.n_degenerate_candidates_ = stats["degenerate_candidates"]
        self.n_degenerate_nodes_as_leaf_ = stats["nodes_saved_as_leaf"]
        self.n_nodes_ = stats["nodes"]
        # Provenance, in the artefact rather than in the environment the job ran under.
        self.construction_ = "qe_calsupport_s%d" % self.min_calibration_support
        if self.weighting_ == "inverse_train_prevalence":
            self.construction_ = "qe_invprev_calsupport_s%d" % self.min_calibration_support
        return self

    def get_leaf_indices(self, X):
        X = np.asarray(X, dtype=np.float64)
        out = np.full(len(X), -1, dtype=np.int64)
        stack = [(self.tree_, np.arange(len(X), dtype=np.intp))]
        while stack:
            node, sel = stack.pop()
            if node['is_leaf']:
                out[sel] = int(node['_leaf_id'])
                continue
            go_left = X[sel, int(node['feature'])] <= float(node['threshold'])
            stack.append((node['left'], sel[go_left]))
            stack.append((node['right'], sel[~go_left]))
        if (out < 0).any():
            raise RuntimeError(f"{int((out < 0).sum())} rows reached no leaf -- tree walk is broken")
        return out

    def get_n_leaves(self):
        return self.n_leaves_


class CalibrationAdmissibleQEBTree(CalibrationAdmissibleQETree):
    """CEB (``qeb``): E_c = |FP_c - FN_c|, with calibration-admissible splits."""
    squared = False


class CalibrationAdmissibleCQBTree(CalibrationAdmissibleQETree):
    """CQB (``qcqb``): E_c = |FP_c^2 - FN_c^2|, with calibration-admissible splits."""
    squared = True
