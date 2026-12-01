# -- frozen port -------------------------------------------------------------------
# Ported from upstream `new_experiment/impl/tree_variants.py` of `quantification_paper` (read-only source tree) for
# the Phase-1 `paper-frozen` baseline of REPRODUCTION_PLAN.md.  This file is generated
# by scripts/port_engine.py: upstream text + ONLY the declared rewrites of that script.
# Source: worktree (modified vs HEAD, mtime 2026-06-13T06:28:03+00:00)
# Upstream sha256: c2882e9ec9582f710ce7512dfe24a69989065df66405c440f5a7f6ce0d112d7a
# Ported   sha256: 36baebf919e13ad1da0ccd8e18b37f630111b2e87f30e105d1219d401c7aae38
# Do not hand-edit; extend REWRITES in scripts/port_engine.py instead.
# -----------------------------------------------------------------------------------
import numpy as np
from collections import Counter
from .tree import ClassificationTree
from .estimators import HoldoutTransferMatrixEstimator
from .solvers import EMQuantificationSolver
from copy import deepcopy
import os
import subprocess
import tempfile
import json
from .weka_tree import parse_j48_tree, predict_leaves


def _majority_label(y):
    if len(y) == 0:
        return None
    return Counter(y).most_common(1)[0][0]

def _build_qe_tree_global(X, y, max_depth, min_samples_leaf, squared=False,
                          max_features=None, max_thresholds=None, rng=None):
    """QE tree with tree-global error state, matching Java [1] / Algorithms 1-2 [3]."""
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y)
    classes = np.unique(y)
    n_classes = len(classes)
    n_samples, n_features = X.shape

    class_to_index = {label: i for i, label in enumerate(classes)}
    y_encoded = np.array([class_to_index[v] for v in y], dtype=np.int32)

    # Pre-sort feature columns
    sorted_indices = np.empty((n_features, n_samples), dtype=np.intp)
    sorted_X = np.empty((n_features, n_samples), dtype=np.float64)
    for feat in range(n_features):
        order = np.argsort(X[:, feat], kind='mergesort')
        sorted_indices[feat] = order
        sorted_X[feat] = X[order, feat]

    # Tree-global FP/FN state. Mutated as splits are accepted.
    global_FP = np.zeros(n_classes, dtype=np.int64)
    global_FN = np.zeros(n_classes, dtype=np.int64)

    def leaf_contribution(class_counts):
        """FP, FN contributions of a leaf with given class counts."""
        cc = np.asarray(class_counts, dtype=np.int64)
        p = int(np.argmax(cc))
        total = int(cc.sum())
        FP = np.zeros(n_classes, dtype=np.int64)
        FN = np.zeros(n_classes, dtype=np.int64)
        # Leaf predicts p; everyone in the leaf is predicted as p.
        FP[p] = total - cc[p]              # non-p samples are FP for p
        FN[:] = cc                         # all true-class counts are FN candidates
        FN[p] = 0                          # except those correctly predicted as p
        return FP, FN

    def qe_norm(FP, FN, squared_mode):
        FPf = FP.astype(np.float64)
        FNf = FN.astype(np.float64)
        if squared_mode:
            E = np.abs(FPf * FPf - FNf * FNf)
        else:
            E = np.abs(FPf - FNf)
        return float(np.sqrt(np.dot(E, E)))

    # Initialize global state: tree starts as a single leaf = the root.
    root_counts = np.bincount(y_encoded, minlength=n_classes)
    root_FP, root_FN = leaf_contribution(root_counts)
    global_FP += root_FP
    global_FN += root_FN

    def build(indices, depth, leaf_FP, leaf_FN):
        """
        Build a node. `leaf_FP`, `leaf_FN` are this node's *current* contribution
        to the global vector (i.e., what would be subtracted if we split it).
        """
        nonlocal global_FP, global_FN

        n_node = len(indices)
        y_node = y_encoded[indices]
        class_counts = np.bincount(y_node, minlength=n_classes)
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

        # Current global norm (with this node still a leaf)
        parent_norm = qe_norm(global_FP, global_FN, squared)

        # Choose features to evaluate
        if max_features is None:
            feature_indices = list(range(n_features))
        else:
            nonlocal rng
            if rng is None:
                rng = np.random.RandomState(0)
            if 0 < max_features <= 1:
                count = max(1, int(round(max_features * n_features)))
            else:
                count = int(max_features)
            count = max(1, min(count, n_features))
            feature_indices = list(rng.choice(n_features, size=count, replace=False))

        node_set = set(indices.tolist())

        best_delta = 0.0
        best_feat = -1
        best_threshold = None
        best_lc = None
        best_rc = None
        best_left_FP = best_left_FN = None
        best_right_FP = best_right_FN = None

        # Tentatively remove this leaf's contribution from global state
        # so we evaluate splits against "tree without this leaf"
        global_FP -= leaf_FP
        global_FN -= leaf_FN

        for feat in feature_indices:
            if n_node < n_samples * 0.5:
                node_feat_vals = X[indices, feat]
                local_order = np.argsort(node_feat_vals, kind='mergesort')
                local_sorted_indices = indices[local_order]
                local_sorted_vals = node_feat_vals[local_order]
            else:
                feat_sorted_idx = sorted_indices[feat]
                feat_sorted_vals = sorted_X[feat]
                mask_in_node = np.array([idx in node_set for idx in feat_sorted_idx], dtype=bool)
                local_sorted_indices = feat_sorted_idx[mask_in_node]
                local_sorted_vals = feat_sorted_vals[mask_in_node]

            n_local = len(local_sorted_indices)
            if n_local <= 1 or local_sorted_vals[0] == local_sorted_vals[-1]:
                continue

            y_local = y_encoded[local_sorted_indices]
            cum_counts = np.zeros((n_local, n_classes), dtype=np.int64)
            cum_counts[0, y_local[0]] = 1
            for i in range(1, n_local):
                cum_counts[i] = cum_counts[i - 1]
                cum_counts[i, y_local[i]] += 1

            valid_positions = [i for i in range(n_local - 1)
                               if local_sorted_vals[i] < local_sorted_vals[i + 1]]
            if not valid_positions:
                continue
            if max_thresholds is not None and len(valid_positions) > max_thresholds:
                step = len(valid_positions) / max_thresholds
                valid_positions = [valid_positions[int(j * step)] for j in range(max_thresholds)]

            for pos in valid_positions:
                left_n = pos + 1
                right_n = n_local - left_n
                if left_n < min_samples_leaf or right_n < min_samples_leaf:
                    continue

                lc = cum_counts[pos]
                rc = class_counts - lc

                lFP, lFN = leaf_contribution(lc)
                rFP, rFN = leaf_contribution(rc)

                # Hypothetical global state if we split here
                trial_FP = global_FP + lFP + rFP
                trial_FN = global_FN + lFN + rFN
                child_norm = qe_norm(trial_FP, trial_FN, squared)
                delta = parent_norm - child_norm

                if delta > best_delta:
                    best_delta = delta
                    best_feat = feat
                    best_threshold = (local_sorted_vals[pos] + local_sorted_vals[pos + 1]) / 2.0
                    best_lc, best_rc = lc.copy(), rc.copy()
                    best_left_FP, best_left_FN = lFP, lFN
                    best_right_FP, best_right_FN = rFP, rFN

        if best_delta <= 0 or best_feat < 0:
            # No useful split — restore this node's contribution and stay a leaf
            global_FP += leaf_FP
            global_FN += leaf_FN
            return node

        # Accept the split: commit children's contributions to global state
        global_FP += best_left_FP + best_right_FP
        global_FN += best_left_FN + best_right_FN

        left_mask = X[indices, best_feat] <= best_threshold
        left_indices = indices[left_mask]
        right_indices = indices[~left_mask]

        node['is_leaf'] = False
        node['feature'] = int(best_feat)
        node['threshold'] = best_threshold
        node['left']  = build(left_indices,  depth + 1, best_left_FP,  best_left_FN)
        node['right'] = build(right_indices, depth + 1, best_right_FP, best_right_FN)
        return node

    all_indices = np.arange(n_samples, dtype=np.intp)
    tree = build(all_indices, 0, root_FP, root_FN)
    return tree, classes

#_build_qe_tree_optimized = _build_qe_tree_global  # For now, we only have the global version implemented in Python.
def _build_qe_tree_optimized(X, y, max_depth, min_samples_leaf, squared=False,
                              max_features=None, max_thresholds=None, rng=None, sample_weight=None):
    """QE tree building, faithful to Milli et al. [3]:
       - Per-class error vector E_c uses FP_c and FN_c induced by the candidate split.
       - QEB:  E_c = |FP_c - FN_c|
       - QCQB: E_c = |FP_c^2 - FN_c^2|
       - Gain = ||QE_parent||_2 - ||QE_child||_2  (single norm of combined vector,
         NOT a size-weighted average of child norms).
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

    class_to_index = {label: i for i, label in enumerate(classes)}
    y_encoded = np.array([class_to_index[v] for v in y], dtype=np.int32)

    # Pre-sort each feature column (unchanged)
    sorted_indices = np.empty((n_features, n_samples), dtype=np.intp)
    sorted_X = np.empty((n_features, n_samples), dtype=np.float64)
    for feat in range(n_features):
        order = np.argsort(X[:, feat], kind='mergesort')
        sorted_indices[feat] = order
        sorted_X[feat] = X[order, feat]

    # ---- NEW: paper-correct error vector + norm ----
    def qe_vector_from_branches(branch_class_counts, squared_mode):
        """
        branch_class_counts: int array, shape (n_branches, n_classes).
            Entry [j, c] = # of training samples of true class c in branch j.

        Each branch predicts its own majority class (ties -> lowest index,
        matching Weka's Distribution.maxClass behavior [1]).

        Returns the per-class error vector E of length n_classes:
            QEB:  E[c] = |FP_c - FN_c|
            QCQB: E[c] = |FP_c^2 - FN_c^2|
        """
        bcc = np.asarray(branch_class_counts, dtype=np.float64)
        n_branches = bcc.shape[0]
        branch_pred = np.argmax(bcc, axis=1)  # majority class per branch

        FP = np.zeros(n_classes, dtype=np.float64)
        FN = np.zeros(n_classes, dtype=np.float64)
        for j in range(n_branches):
            pj = branch_pred[j]
            row = bcc[j]
            total_j = row.sum()
            # Branch j predicts pj for everyone in it:
            #   FP_pj += samples in branch j whose true class != pj
            #   FN_c  += row[c] for every c != pj
            FP[pj] += total_j - row[pj]
            FN += row
            FN[pj] -= row[pj]

        FPf = FP.astype(np.float64)
        FNf = FN.astype(np.float64)
        if squared_mode:
            return np.abs(FPf * FPf - FNf * FNf)   # QCQB
        else:
            return np.abs(FPf - FNf)               # QEB

    def qe_norm_from_branches(branch_class_counts, squared_mode):
        E = qe_vector_from_branches(branch_class_counts, squared_mode)
        return float(np.sqrt(np.dot(E, E)))
    # ------------------------------------------------

    def build(indices, depth):
        n_node = len(indices)
        y_node = y_encoded[indices]
        raw_class_counts = np.bincount(y_node, minlength=n_classes)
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

        # ---- CHANGED: parent objective via the "single-branch" degenerate split ----
        parent_branches = class_counts.reshape(1, -1)             # (1, n_classes)
        parent_norm = qe_norm_from_branches(parent_branches, squared)
        # NOTE: at the parent (one branch predicting its majority class),
        # FN_maj = 0 and FP_c = 0 for c != maj, so this reduces to the same
        # numbers your old code used for the parent. The real change is at the
        # children, where we now combine FP/FN across both branches into ONE
        # vector before taking the norm.
        if parent_norm <= 0:
            return node
        # ---------------------------------------------------------------------------

        node_set = set(indices)

        if max_features is None:
            feature_indices = range(n_features)
        else:
            nonlocal rng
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

            # Build cumulative class counts once per feature; we'll reuse them
            # whether we sweep all positions or a subsampled set.
            y_local = y_encoded[local_sorted_indices]
            weight_local = sample_weight[local_sorted_indices]
            cum_counts = np.zeros((n_local, n_classes), dtype=np.float64)
            cum_counts[0, y_local[0]] = weight_local[0]
            for i in range(1, n_local):
                cum_counts[i] = cum_counts[i - 1]
                cum_counts[i, y_local[i]] += weight_local[i]

            # Decide which split positions to evaluate
            valid_positions = [i for i in range(n_local - 1)
                               if local_sorted_vals[i] < local_sorted_vals[i + 1]]
            if not valid_positions:
                continue
            if max_thresholds is not None and len(valid_positions) > max_thresholds:
                step = len(valid_positions) / max_thresholds
                valid_positions = [valid_positions[int(j * step)] for j in range(max_thresholds)]

            for pos in valid_positions:
                left_n = pos + 1
                right_n = n_local - left_n
                if left_n < min_samples_leaf or right_n < min_samples_leaf:
                    continue

                lc = cum_counts[pos]            # left branch class counts
                rc = class_counts - lc          # right branch class counts

                # ---- CHANGED: combined two-branch vector, single norm ----
                child_branches = np.vstack([lc, rc])          # (2, n_classes)
                child_norm = qe_norm_from_branches(child_branches, squared)
                delta = parent_norm - child_norm
                # ----------------------------------------------------------

                if delta > best_delta:
                    best_delta = delta
                    best_feat = feat
                    best_threshold = (local_sorted_vals[pos] + local_sorted_vals[pos + 1]) / 2.0

        if best_delta <= 0 or best_feat < 0:
            return node

        left_mask = X[indices, best_feat] <= best_threshold
        left_indices = indices[left_mask]
        right_indices = indices[~left_mask]

        node['is_leaf'] = False
        node['feature'] = int(best_feat)
        node['threshold'] = best_threshold
        node['left'] = build(left_indices, depth + 1)
        node['right'] = build(right_indices, depth + 1)
        return node

    all_indices = np.arange(n_samples, dtype=np.intp)
    tree = build(all_indices, 0)
    return tree, classes

def _count_leaves(node):
    if node['is_leaf']:
        return 1
    return _count_leaves(node['left']) + _count_leaves(node['right'])


def _assign_leaf_ids(node, next_id=0):
    if node['is_leaf']:
        node['_leaf_id'] = next_id
        return next_id + 1
    next_id = _assign_leaf_ids(node['left'], next_id)
    next_id = _assign_leaf_ids(node['right'], next_id)
    return next_id


def _apply_leaf_id(node, x):
    if node['is_leaf']:
        return node['_leaf_id']
    if x[node['feature']] <= node['threshold']:
        return _apply_leaf_id(node['left'], x)
    return _apply_leaf_id(node['right'], x)


def _get_leaf_indices_batch(tree, X):
    """Vectorized leaf index assignment for all samples."""
    n = X.shape[0]
    result = np.empty(n, dtype=np.int32)
    # Use iterative traversal with stack to avoid Python recursion overhead per sample
    # Process all samples together through the tree
    _assign_leaves_recursive(tree, np.arange(n, dtype=np.intp), X, result)
    return result


def _assign_leaves_recursive(node, sample_indices, X, result):
    """Recursively assign leaf IDs to batches of samples."""
    if node['is_leaf']:
        result[sample_indices] = node['_leaf_id']
        return
    if len(sample_indices) == 0:
        return
    feat = node['feature']
    threshold = node['threshold']
    vals = X[sample_indices, feat]
    left_mask = vals <= threshold
    left_samples = sample_indices[left_mask]
    right_samples = sample_indices[~left_mask]
    _assign_leaves_recursive(node['left'], left_samples, X, result)
    _assign_leaves_recursive(node['right'], right_samples, X, result)


class QuantificationErrorBalancingTree:
    """Optimized greedy QEB tree."""
    def __init__(self, max_depth=50, min_samples_leaf=1, max_features=None,
                 max_thresholds=None, random_state=None):
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features
        self.max_thresholds = max_thresholds
        self.random_state = random_state

    def fit(self, X, y, sample_weight=None):
        rng = None if self.random_state is None else np.random.RandomState(self.random_state)
        self.tree_, self.classes_ = _build_qe_tree_optimized(
            X, y,
            max_depth=self.max_depth,
            min_samples_leaf=self.min_samples_leaf,
            squared=False,
            max_features=self.max_features,
            max_thresholds=self.max_thresholds,
            rng=rng,
            sample_weight=sample_weight,
        )
        self.weighting_ = "inverse_train_prevalence" if sample_weight is not None else "none"
        self.n_leaves_ = _count_leaves(self.tree_)
        _assign_leaf_ids(self.tree_)
        return self

    def get_leaf_indices(self, X):
        X = np.asarray(X, dtype=np.float64)
        return _get_leaf_indices_batch(self.tree_, X)


class ClassificationQuantificationBalancingTree(QuantificationErrorBalancingTree):
    """Optimized greedy QCQB tree."""
    def __init__(self, max_depth=50, min_samples_leaf=1, max_features=None,
                 max_thresholds=None, random_state=None, jar_path=None):
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features
        self.max_thresholds = max_thresholds
        self.random_state = random_state
        self.jar_path = jar_path

    def fit(self, X, y, sample_weight=None):
        rng = None if self.random_state is None else np.random.RandomState(self.random_state)
        self.tree_, self.classes_ = _build_qe_tree_optimized(
            X, y,
            max_depth=self.max_depth,
            min_samples_leaf=self.min_samples_leaf,
            squared=True,
            max_features=self.max_features,
            max_thresholds=self.max_thresholds,
            rng=rng,
            sample_weight=sample_weight,
        )

        self.weighting_ = "inverse_train_prevalence" if sample_weight is not None else "none"
        self.n_leaves_ = _count_leaves(self.tree_)
        _assign_leaf_ids(self.tree_)
        return self


class ConditionNumberTree:
    """Greedy tree that selects splits minimizing condition number."""
    def __init__(self, max_depth=50, min_samples_leaf=1):
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf

    def fit(self, X, y, X_val=None, y_val=None):
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y)
        if X_val is None or y_val is None:
            X_val = X
            y_val = y
        X_val = np.asarray(X_val, dtype=np.float64)
        y_val = np.asarray(y_val)

        def build(mask, depth):
            node = {}
            y_node = y[mask]
            node['n'] = mask.sum()
            node['prediction'] = _majority_label(y_node)
            node['is_leaf'] = True
            node['left'] = None
            node['right'] = None
            if depth >= self.max_depth or mask.sum() <= self.min_samples_leaf:
                return node
            best = None
            parent_leaves = [mask]
            parent_P = _compute_transfer_matrix(parent_leaves, X_val, y_val)
            parent_cond = _cond(parent_P)
            for feat in range(X.shape[1]):
                vals = np.unique(X[mask, feat])
                if vals.size <= 1:
                    continue
                thresholds = (vals[:-1] + vals[1:]) / 2.0
                for t in thresholds:
                    left_mask = mask & (X[:, feat] <= t)
                    right_mask = mask & (X[:, feat] > t)
                    if left_mask.sum() < self.min_samples_leaf or right_mask.sum() < self.min_samples_leaf:
                        continue
                    leaves = [left_mask, right_mask]
                    P = _compute_transfer_matrix(leaves, X_val, y_val)
                    cond = _cond(P)
                    if best is None or cond < best[0]:
                        best = (cond, feat, t, left_mask, right_mask)
            if best is None:
                return node
            _, feat, t, left_mask, right_mask = best
            node['is_leaf'] = False
            node['feature'] = feat
            node['threshold'] = t
            node['left'] = build(left_mask, depth + 1)
            node['right'] = build(right_mask, depth + 1)
            return node

        root_mask = np.ones(X.shape[0], dtype=bool)
        self.tree_ = build(root_mask, 0)
        self.X_ = X
        self.y_ = y
        self.n_leaves_ = self._count_leaves(self.tree_)
        self.classes_ = np.unique(y)
        return self

    def _count_leaves(self, node):
        if node['is_leaf']:
            return 1
        return self._count_leaves(node['left']) + self._count_leaves(node['right'])

    def _apply_node(self, node, x):
        if node['is_leaf']:
            return id(node)
        if x[node['feature']] <= node['threshold']:
            return self._apply_node(node['left'], x)
        else:
            return self._apply_node(node['right'], x)

    def get_leaf_indices(self, X):
        X = np.asarray(X)
        ids = [self._apply_node(self.tree_, X[i]) for i in range(X.shape[0])]
        uniq = {}
        out = np.zeros(len(ids), dtype=int)
        for i, v in enumerate(ids):
            if v not in uniq:
                uniq[v] = len(uniq)
            out[i] = uniq[v]
        return out


def _compute_transfer_matrix(leaves_masks, X_val, y_val):
    X_val = np.asarray(X_val)
    y_val = np.asarray(y_val)
    n_leaves = len(leaves_masks)
    classes = np.unique(y_val)
    P = np.zeros((n_leaves, classes.size), dtype=float)

    if leaves_masks and len(leaves_masks[0]) == len(X_val):
        for j, lm in enumerate(leaves_masks):
            for k, c in enumerate(classes):
                denom = (y_val == c).sum()
                if denom == 0:
                    P[j, k] = 0.0
                else:
                    P[j, k] = ((lm) & (y_val == c)).sum() / float(denom)
        return P

    for i in range(X_val.shape[0]):
        j = i % n_leaves
        k = np.where(classes == y_val[i])[0][0]
        P[j, k] += 1
    for idx, c in enumerate(classes):
        col_sum = P[:, idx].sum()
        if col_sum > 0:
            P[:, idx] /= col_sum
    return P


def _cond(M):
    try:
        s = np.linalg.svd(M, compute_uv=False)
        if s.size == 0:
            return np.inf
        if np.min(s) <= 0:
            return np.inf
        return float(np.max(s) / np.min(s))
    except Exception:
        return np.inf


class RandomForestTree:
    """Random forest of ClassificationTree wrappers."""
    def __init__(self, n_estimators=50, max_depth=3, min_samples_leaf=1,
                 max_features='sqrt', mode='per_tree', random_state=None):
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features
        self.mode = mode
        self.random_state = random_state
        self.trees = []
        self.matrix_estimators = []

    def fit(self, X_train, y_train, X_val, y_val):
        X_train = np.asarray(X_train)
        y_train = np.asarray(y_train)
        rng = np.random.RandomState(self.random_state)
        self.classes_ = np.unique(y_train)
        for i in range(self.n_estimators):
            idx = rng.randint(0, X_train.shape[0], size=X_train.shape[0])
            Xb = X_train[idx]
            yb = y_train[idx]
            tree = ClassificationTree(max_depth=self.max_depth,
                                      min_samples_leaf=self.min_samples_leaf,
                                      random_state=rng.randint(0, 2**31 - 1))
            tree.fit(Xb, yb)
            est = HoldoutTransferMatrixEstimator()
            leaf_indices_val = tree.get_leaf_indices(X_val)
            est.fit(leaf_indices_val, y_val)
            self.trees.append(tree)
            self.matrix_estimators.append(est)
        return self

    def quantify(self, X_test, solver=None):
        if solver is None:
            solver = EMQuantificationSolver()
        X_test = np.asarray(X_test)
        if self.mode == 'per_tree':
            pis = []
            for tree, est in zip(self.trees, self.matrix_estimators):
                rows = np.array([est.leaf_to_row.get(l, -1)
                                 for l in tree.get_leaf_indices(X_test)])
                mask = rows >= 0
                counts = np.bincount(rows[mask], minlength=est.P_.shape[0])
                try:
                    pi = solver.estimate_prevalence(counts, est.P_)
                except TypeError:
                    pi = solver.estimate_prevalence(counts, est.P_, None)
                pis.append(pi)
            return np.mean(np.vstack(pis), axis=0)
        else:
            P_list = []
            counts_list = []
            for tree, est in zip(self.trees, self.matrix_estimators):
                rows = np.array([est.leaf_to_row.get(l, -1)
                                 for l in tree.get_leaf_indices(X_test)])
                mask = rows >= 0
                counts = np.bincount(rows[mask], minlength=est.P_.shape[0])
                P_list.append(est.P_)
                counts_list.append(counts)
            P_big = np.vstack(P_list)
            counts_big = np.concatenate(counts_list)
            try:
                pi = solver.estimate_prevalence(counts_big, P_big)
            except TypeError:
                pi = solver.estimate_prevalence(counts_big, P_big, None)
            return pi