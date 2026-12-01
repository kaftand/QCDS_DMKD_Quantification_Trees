"""Response-matrix (transfer matrix) construction — plan §4 ``transfer.py``.

Phase 1 could NOT merge the two upstream builders without changing numbers, so both are
kept here under explicit names and the divergence is *documented* rather than hidden.
Phase-2 issue **A-06** owns replacing the ensemble variant.

``build_transfer_matrix_from_pruned_tree``
    Used by ``run_tree_matrix.py`` (the runner behind every non-ensemble table).
    Counts come from the calibration labels the pruner itself aggregated while it was
    deciding the frontier (``pruned_tree._pruned_leaf_cal_labels``), i.e. mode 2 of the
    upstream docstring; unsupported leaves have already been merged into supported ones
    *inside the tree structure*.

``build_transfer_matrix_from_leaf_assignments``
    Used by ``run_tree_matrix_ensemble.py``.  Counts come from re-applying the (redirect
    style) pruner to the calibration set, so redirected samples are added to the leaf
    they were redirected into.  Same smoothing formula, different support geometry —
    which is why the two runners do not agree on ``n_leaves_retained`` for the same
    configuration (A-06 / M-06).

Both share the frozen Dirichlet convention: column (per-class) smoothing with
``alpha`` — ``--em-alpha 1`` (Laplace) in the single-runner SLURM job, ``--em-alpha 0``
(raw MLE) in the ensemble job — and a uniform column if a class is absent.
"""

from __future__ import annotations

import numpy as np


def build_transfer_matrix_from_pruned_tree(pruned_tree, X_cal=None, y_cal=None,
                                           alpha=0.0):
    """Frozen copy of the single-runner builder (see module docstring, mode 1 + mode 2)."""
    n_classes = pruned_tree.n_classes_
    pruned_leaves = pruned_tree.pruned_leaf_ids_
    n_leaves = len(pruned_leaves)
    leaf_to_row = {int(leaf): i for i, leaf in enumerate(pruned_leaves)}

    # --- Step 1: per-(leaf, class) counts -----------------------------------
    counts = np.zeros((n_leaves, n_classes), dtype=float)

    if X_cal is not None and y_cal is not None:
        # Mode 1: recompute leaf assignments on the mutated pruned tree.
        leaf_ids = pruned_tree.apply(X_cal)
        y_cal = np.asarray(y_cal)
        for lid, lbl in zip(leaf_ids, y_cal):
            row = leaf_to_row.get(int(lid))
            lbl = int(lbl)
            if row is not None and 0 <= lbl < n_classes:
                counts[row, lbl] += 1.0
    elif X_cal is None and y_cal is None:
        # Mode 2: use the labels already aggregated during pruning.
        for leaf_id, labels in pruned_tree._pruned_leaf_cal_labels.items():
            row = leaf_to_row[int(leaf_id)]
            for lbl in labels:
                if 0 <= lbl < n_classes:
                    counts[row, lbl] += 1.0
    else:
        raise ValueError(
            "Pass both X_cal and y_cal, or neither (to use the calibration "
            "labels already stored in the pruned tree)."
        )

    # --- Step 2: per-class normalization with Dirichlet smoothing -----------
    P = np.zeros_like(counts)
    for k in range(n_classes):
        col_sum = counts[:, k].sum()
        if col_sum > 0 or alpha > 0:
            P[:, k] = (counts[:, k] + alpha) / (col_sum + alpha * n_leaves)
        else:
            # Class k is entirely absent and no smoothing requested -> default
            # to uniform over leaves so the column is still a valid distribution.
            P[:, k] = np.ones(n_leaves, dtype=float) / n_leaves

    return P, leaf_to_row, np.arange(n_classes)


def build_transfer_matrix_from_leaf_assignments(pruned_tree, leaf_ids_cal, y_cal, alpha=0.0):
    """Frozen copy of the ensemble-runner builder (redirect-style pruner, see A-06)."""
    n_classes = pruned_tree.n_classes_
    supported_leaves = sorted(pruned_tree.supported_leaf_ids)
    n_leaves = len(supported_leaves)
    leaf_to_row = {leaf: i for i, leaf in enumerate(supported_leaves)}

    counts = np.zeros((n_leaves, n_classes), dtype=float)
    for leaf_id, label in zip(leaf_ids_cal, y_cal):
        lid = int(leaf_id)
        row = leaf_to_row.get(lid, None)
        if row is not None and 0 <= int(label) < n_classes:
            counts[row, int(label)] += 1

    P = np.zeros_like(counts)
    for k in range(n_classes):
        col_sum = counts[:, k].sum()
        if col_sum > 0:
            P[:, k] = (counts[:, k] + alpha) / (col_sum + alpha * n_leaves)
        else:
            P[:, k] = np.ones(n_leaves, dtype=float) / n_leaves

    return P, leaf_to_row, np.arange(n_classes)


__all__ = [
    "build_transfer_matrix_from_pruned_tree",
    "build_transfer_matrix_from_leaf_assignments",
]
