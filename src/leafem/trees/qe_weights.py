"""Explicit, fit-side class weighting policies for QEB/CQB tree objectives.

These weights are deliberately limited to the QE split objective.  They do not
change raw structural support, calibration pruning, calibration transfer-matrix
counts, training posteriors, or the downstream quantifier.  That isolates the
hypothesis that objective reweighting changes the geometry of a QE tree.
"""
from __future__ import annotations

import numpy as np

INVERSE_TRAIN_PREVALENCE = "inverse_train_prevalence"
NONE = "none"


def inverse_train_prevalence_weights(y, n_classes: int) -> np.ndarray:
    """Return mean-one inverse-observed-prevalence weights for fitting labels.

    For every observed class c, each of its rows receives N/(K_obs*n_c).
    Therefore each observed class contributes total effective mass N/K_obs,
    while the global mean weight remains one.  Labels must be contiguous class
    indices in ``[0, n_classes)``; this is the matrix runner's existing
    contract.  No held-out calibration or test label is accessed.
    """
    y = np.asarray(y, dtype=np.intp)
    if y.ndim != 1 or len(y) == 0:
        raise ValueError("y must be a non-empty one-dimensional label array")
    if n_classes < 1 or np.any(y < 0) or np.any(y >= n_classes):
        raise ValueError("labels must lie in [0, n_classes)")
    counts = np.bincount(y, minlength=n_classes).astype(float)
    observed = counts > 0
    n_observed = int(observed.sum())
    if n_observed == 0:  # defensive; len(y)>0 makes this unreachable
        raise ValueError("no observed classes")
    class_weight = np.zeros(n_classes, dtype=float)
    class_weight[observed] = len(y) / (n_observed * counts[observed])
    weights = class_weight[y]
    if not np.isfinite(weights).all() or np.any(weights <= 0):
        raise ValueError("computed weights must be finite and positive")
    np.testing.assert_allclose(weights.mean(), 1.0, rtol=0, atol=1e-12)
    return weights
