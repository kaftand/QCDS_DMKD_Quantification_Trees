# -- frozen port -------------------------------------------------------------------
# Ported from upstream `new_experiment/run_tree_matrix.py` of `quantification_paper` (read-only source tree) for
# the Phase-1 `paper-frozen` baseline of REPRODUCTION_PLAN.md.  This file is generated
# by scripts/port_engine.py: upstream text + ONLY the declared rewrites of that script.
# Source: worktree (modified vs HEAD, mtime 2026-06-13T06:31:24+00:00)
# Upstream sha256: 78ed2f453dbafbcf833aae16a6178462c809edf6f92a43161906e891168de00b
# Ported   sha256: 0d7de23a7b28858accd6744a9149d71f69bf18e86010d21a6c980521d09731a8
# Do not hand-edit; extend REWRITES in scripts/port_engine.py instead.
# -----------------------------------------------------------------------------------
import argparse
import os
import sys
from datetime import datetime
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.base import BaseEstimator, ClassifierMixin
from copy import deepcopy
from leafem.data import helpers
from leafem.experiment.sharding import select_units
from leafem.config import (
    DATASET_INDEX,
    DATASET_LIST,
    RAW_RESULT_FILES_PATH,
    BINARY_MODE_KEY,
    MULTICLASS_MODE_KEY,
    GLOBAL_SEEDS,
    TRAINING_DISTRIBUTIONS,
    TEST_DISTRIBUTIONS,
    TRAIN_TEST_RATIOS,
)
from leafem.trees import (
    ClassificationTree,
    QuantificationErrorBalancingTree,
    ClassificationQuantificationBalancingTree,
)
from leafem.pruning import CalibrationSupportPrunedTree

import quapy as qp
from quapy.method.aggregative import ACC, EMQ, KDEyML, PACC, HDy
from leafem.experiment.kde_bandwidth import THEIR_GRID, parse_bandwidth_grid, select_kde_bandwidth
from leafem.experiment.kde_bandwidth import select_kde_bandwidth_bags

import numpy as np
from sklearn.linear_model import LogisticRegression


def calculate_log_likelihood(model, y_true, X):
    """
    Calculate the log-likelihood of the data given a model.

    Parameters
    ----------
    model : LogisticRegression or PrunedTreeClassifier (PrunedDecisionTree classifier)
        A fitted model that implements predict_proba().
    y_true : array-like of shape (n_samples,)
        True labels. Can be binary or multiclass (integer-encoded).
    X : array-like of shape (n_samples, n_features)
        Feature matrix.

    Returns
    -------
    log_likelihood : float
        The total log-likelihood: sum of log P(y_i | x_i, model) over all samples.
    """
    y_true = np.asarray(y_true)
    X = np.asarray(X)

    # Get predicted probabilities from the model
    proba = model.predict_proba(X)

    # Determine the class-to-column mapping
    # Both LogisticRegression and PrunedTreeClassifier expose classes_
    classes = np.asarray(model.classes_)
    class_to_col = {cls: idx for idx, cls in enumerate(classes)}

    # For each sample, pick the predicted probability of the true class
    n_samples = len(y_true)
    sample_probs = np.zeros(n_samples, dtype=float)

    for i in range(n_samples):
        col = class_to_col.get(y_true[i], None)
        if col is not None:
            sample_probs[i] = proba[i, col]
        else:
            # If the true label wasn't seen during training, assign a tiny probability
            sample_probs[i] = 1e-12

    # Clip to avoid log(0)
    sample_probs = np.clip(sample_probs, 1e-3, 1.0)

    log_likelihood = np.sum(np.log(sample_probs))

    return log_likelihood

# =============================================================================
# Transfer Matrix from Pruned Tree [1][4]
# =============================================================================
def build_transfer_matrix_from_pruned_tree(pruned_tree, X_cal=None, y_cal=None,
                                           alpha=0.0):
    """
    Build the IBU response matrix P(E_j | C_i) from calibration data on a
    CalibrationSupportPrunedTree, where E_j is a pruned leaf (effect bin)
    and C_i is a class (cause). Each column sums to 1 [1].

    Two modes are supported:

      1. Pass `X_cal` and `y_cal` to recompute leaf assignments by traversing
         the (mutated) pruned tree. Use this when you want to build the matrix
         from a calibration set different from the one used during pruning.

      2. Omit `X_cal` and `y_cal` to use the calibration labels that were
         already aggregated per pruned leaf during construction
         (`pruned_tree._pruned_leaf_cal_labels`). This is the default and
         cheaper path; it is exact in the sense that it uses the same
         calibration data that defined the pruning frontier.

    Parameters
    ----------
    pruned_tree : CalibrationSupportPrunedTree
        A pruned tree with `pruned_leaf_ids_`, `n_classes_`, and either
        `_pruned_leaf_cal_labels` (mode 2) or `apply()` (mode 1) available.
    X_cal, y_cal : array-like, optional
        Calibration features and labels. If both are provided, leaf
        assignments are recomputed via `pruned_tree.apply(X_cal)`.
    alpha : float, default=0.0
        Dirichlet smoothing strength (per leaf, per column). `alpha=0.0` gives
        the raw MLE; `alpha=1.0` gives Laplace smoothing. Smoothing is the
        standard remedy for zero-count cells in the response matrix [1].

    Returns
    -------
    P : np.ndarray of shape (n_leaves, n_classes)
        Response matrix; column k is P(E_j | C_i = k) for j = 0..n_leaves-1.
    leaf_to_row : dict[int, int]
        Mapping from pruned-leaf id to row index in P.
    classes : np.ndarray of shape (n_classes,)
        Class index array, [0, 1, ..., n_classes-1].
    """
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
# =============================================================================
# EM Solver [1][4]
# =============================================================================

def em_estimate_prevalence(counts_vec, P, init_pi=None, tol=1e-8, max_iter=500):
    """
    EM optimization: given test leaf counts and P(leaf|class), estimate prevalence. [1]
    """
    n_leaves, n_classes = P.shape
    total = counts_vec.sum()

    if total <= 0:
        return np.ones(n_classes, dtype=float) / n_classes

    if init_pi is None:
        pi = np.ones(n_classes, dtype=float) / n_classes
    else:
        pi = np.asarray(init_pi, dtype=float).copy()
        pi = np.clip(pi, 1e-12, None)
        pi /= pi.sum()

    for _ in range(1, max_iter + 1):
        mix = P @ pi
        mix = np.clip(mix, 1e-12, None)
        R = (P * pi[None, :]) / mix[:, None]
        pi_new = (counts_vec[:, None] * R).sum(axis=0) / total
        pi_new = np.clip(pi_new, 1e-12, None)
        pi_new /= pi_new.sum()

        if np.sum(np.abs(pi_new - pi)) < tol:
            return pi_new
        pi = pi_new

    return pi


# =============================================================================
# ACC Solver [4]
# =============================================================================

def acc_estimate_prevalence(counts_vec, P):
    """
    Adjusted Classify & Count via least squares on P(leaf|class). [4]
    """
    n_leaves, n_classes = P.shape
    total = counts_vec.sum()

    if total <= 0:
        return np.ones(n_classes, dtype=float) / n_classes

    observed = counts_vec / total

    try:
        result, _, _, _ = np.linalg.lstsq(P, observed, rcond=None)
        result = np.clip(result, 0.0, None)
        if result.sum() > 0:
            result /= result.sum()
        else:
            result = np.ones(n_classes, dtype=float) / n_classes
    except np.linalg.LinAlgError:
        result = np.ones(n_classes, dtype=float) / n_classes

    return result


# =============================================================================
# HDX (Hellinger Distance) Estimator [1]
# =============================================================================


# =============================================================================
# Platt Calibration [1][4]
# =============================================================================

class PlattCalibrator:
    """Per-class Platt scaling using logistic regression on raw posteriors."""

    def __init__(self, random_state=None):
        self.random_state = random_state
        self.calibrators_ = None

    def fit(self, probs_val, y_val, classes):
        probs_val = np.asarray(probs_val, dtype=float)
        y_val = np.asarray(y_val)
        self.classes_ = np.asarray(classes)
        self.calibrators_ = []

        for idx, cls in enumerate(self.classes_):
            y_bin = (y_val == cls).astype(int)
            if np.unique(y_bin).size < 2:
                self.calibrators_.append(None)
                continue
            cal = LogisticRegression(
                max_iter=1000, solver="lbfgs", random_state=self.random_state
            )
            cal.fit(probs_val[:, [idx]], y_bin)
            self.calibrators_.append(cal)
        return self

    def transform(self, probs):
        probs = np.asarray(probs, dtype=float)
        calibrated = np.zeros_like(probs)
        for idx, cal in enumerate(self.calibrators_):
            if cal is None:
                calibrated[:, idx] = probs[:, idx]
            else:
                calibrated[:, idx] = cal.predict_proba(probs[:, [idx]])[:, 1]
        row_sums = calibrated.sum(axis=1, keepdims=True)
        row_sums[row_sums <= 0] = 1.0
        return calibrated / row_sums


# =============================================================================
# Fitted Estimator Wrappers
# All use pruned_tree.get_leaf_indices() for consistency [4]
# =============================================================================

class _FittedEMEstimator:
    """EM quantifier on leaf counts. Uses pruned tree for leaf assignment. [4]"""

    def __init__(self, pruned_tree, P, leaf_to_row):
        self.pruned_tree = pruned_tree
        self.P = P
        self.leaf_to_row = leaf_to_row

    def quantify(self, X_test):
        leaf_ids = self.pruned_tree.apply(X_test)
        n_rows = self.P.shape[0]
        counts = np.zeros(n_rows, dtype=float)
        for lid in leaf_ids:
            row = self.leaf_to_row.get(int(lid), None)
            if row is not None:
                counts[row] += 1.0

        return em_estimate_prevalence(counts, self.P)


class _FittedQuaPyEstimator:
    """Wrapper for a fitted QuaPy quantifier."""

    def __init__(self, quapy_model, classes):
        self.quapy_model = quapy_model
        self.classes = classes

    def quantify(self, X_test):
        return self.quapy_model.quantify(X_test)


# =============================================================================
# QuaPy fitting helpers
# =============================================================================

def _fit_quapy_acc(clf, X_val, y_val, classes):
    """Fit QuaPy ACC with confusion matrix estimated from val data."""
    acc = ACC(
        classifier=clf,
        fit_classifier=False,
        val_split=(X_val, y_val),
        solver='minimize',
        norm='clip',
    )
    acc.fit(X_val, y_val)
    return acc

def _fit_quapy_pacc(clf, X_val, y_val, classes):
    """Fit QuaPy PACC with confusion matrix estimated from val data."""
    pacc = PACC(
        classifier=clf,
        fit_classifier=False,
        val_split=(X_val, y_val),
        solver='minimize',
        norm='clip',
    )
    pacc.fit(X_val, y_val)
    return pacc


def _fit_quapy_emq(clf, X_train, y_train, classes, val_split=None):
    """
    Fit QuaPy EMQ (SLD) — plain, no calibration, no val_split.
    Uses exact training prevalence and classifier posteriors directly.
    """
    calib = "ts" if val_split is not None else None
    emq = EMQ(
        classifier=clf,
        fit_classifier=False,
        exact_train_prev=True,
        val_split=val_split,
        calib=calib
    )
    emq.fit(X_train, y_train)
    return emq


def _fit_quapy_kdey(clf, X_val, y_val, classes, bandwidth=0.05, random_state=None):
    """Fit QuaPy KDEyML."""
    kdey = KDEyML(
        classifier=clf,
        fit_classifier=False,
        val_split=(X_val, y_val),
        bandwidth=bandwidth,
        random_state=random_state,
    )
    kdey.fit(X_val, y_val)
    return kdey


# =============================================================================
# Utility
# =============================================================================

def _align_probabilities_to_classes(probs, model_classes, expected_classes):
    probs = np.asarray(probs, dtype=float)
    model_classes = np.asarray(model_classes)
    expected_classes = np.asarray(expected_classes)
    aligned = np.zeros((probs.shape[0], len(expected_classes)), dtype=float)
    class_to_col = {cls: idx for idx, cls in enumerate(model_classes)}
    for idx, cls in enumerate(expected_classes):
        col = class_to_col.get(cls, None)
        if col is not None and col < probs.shape[1]:
            aligned[:, idx] = probs[:, col]
    return aligned


def _prevalence(y, classes):
    counts = np.array([np.sum(y == c) for c in classes], dtype=float)
    if counts.sum() == 0:
        return np.ones(len(classes)) / len(classes)
    return counts / counts.sum()


# =============================================================================
# Metrics
# =============================================================================

def _calc_eps(n):
    return 1.0 / (2 * n)


def _smooth_probs(p, eps):
    return (eps + p) / (eps * len(p) + 1)


def _ae(p_true, p_hat):
    return np.sum(np.abs(p_true - p_hat))


def _kld(p_true, p_hat, eps=1e-8):
    if eps > 0.0:
        p_true = _smooth_probs(p_true, eps)
        p_hat = _smooth_probs(p_hat, eps)
    return np.sum(p_true * np.log2(p_true / p_hat))


def _nkld(p_true, p_hat, eps=1e-8):
    exp_kld = np.exp(_kld(p_true, p_hat, eps=eps))
    return max(0.0, 2 * exp_kld / (1 + exp_kld) - 1)


def _rae(p_true, p_hat, eps=1e-8):
    if eps > 0.0:
        p_true = _smooth_probs(p_true, eps)
        p_hat = _smooth_probs(p_hat, eps)
    return (np.abs(p_true - p_hat) / p_true).mean(axis=-1)


def _evaluate(p_true, p_hat):
    n_classes = len(p_true)
    return {
        "AE": _ae(p_true, p_hat),
        "RAE": _rae(p_true, p_hat, eps=_calc_eps(n_classes)),
        "NKLD": _nkld(p_true, p_hat, eps=_calc_eps(n_classes)),
    }


# =============================================================================
# Constants
# =============================================================================

TREE_CHOICES = ["qeb", "qcqb"]                 # the frozen default: what a plain run produces
# 'gini' is buildable by _build_tree and holds 1,985,934 cells of raw_2026-06-05, but the commented
# menu above made it unrequestable from a launcher.  'lr' stays out: 501,600 published cells have
# no builder anywhere in the ported tree module (R-STEP-1 exclusion), so asking for it must fail at
# the argument parser rather than silently producing a partial grid.
REQUESTABLE_TREES = TREE_CHOICES + ["gini"]
ESTIMATOR_CHOICES = ["leaf_em", "pacc", "acc", "kdey", "sld_ts", "sld", "hdx"]#, "leaf_em_dynamic_pruning", "hdx", "sld"]


# =============================================================================
# Argument parsing
# =============================================================================

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-d", "--datasets", nargs="*", type=str,
        choices=DATASET_LIST, default=DATASET_LIST,
    )
    parser.add_argument(
        "--modes", nargs="+",
        choices=[BINARY_MODE_KEY, MULTICLASS_MODE_KEY],
        default=[BINARY_MODE_KEY, MULTICLASS_MODE_KEY],
    )
    parser.add_argument("--seeds", nargs="+", type=int, default=GLOBAL_SEEDS)
    parser.add_argument("--trees", nargs="+", choices=REQUESTABLE_TREES, default=TREE_CHOICES)
    # The default stays the frozen seven; the published table has eight.  raw_2026-06-05
    # carries leaf_em_dynamic_pruning rows, which this choices list made unrequestable — widening
    # `choices` (not `default`) is what makes that cell reproducible again (errata M-01/E-04).
    parser.add_argument("--estimators", nargs="+",
                        choices=ESTIMATOR_CHOICES + ["leaf_em_dynamic_pruning"],
                        default=ESTIMATOR_CHOICES)
    parser.add_argument("--min-calibration-samples", nargs="+", type=int, default=[1, 5])
    parser.add_argument("--val-fraction", type=float, default=0.25,
                        help="Share of the TRAINING portion held out as the calibration split, so the "
                             "fitting/calibration split is (1-val_fraction)/val_fraction and the calibration "
                             "set holds val_fraction x train_fraction x n_rows rows. Default 0.25 is the "
                             "value the runner hardcoded at the call site; 0.40 gives 60/40. Passed through "
                             "RUNNER_ARGS it does not appear in run_manifest.json argv, which records "
                             "positional arguments only, so record it in the arm's arm_params.json.")
    parser.add_argument("--max-depth", type=int, default=None)
    parser.add_argument("--min-samples-leaf", type=int, default=1)
    parser.add_argument("--qeb-max-features", type=float, default=None)
    parser.add_argument("--qeb-max-thresholds", type=int, default=None)
    parser.add_argument("--qe-weighting", choices=["none", "inverse_train_prevalence"], default="none",
                        help="opt-in QEB/CQB split-objective weighting; fitting labels only")
    parser.add_argument("--qe-min-calibration-support", type=int, default=0,
                        help="opt-in QEB/CQB fit-time calibration-support floor (0 = frozen make-then-prune)")
    parser.add_argument("--kde-bandwidth", type=float, default=0.05)
    # Off by default: an arm that silently re-tuned a hyperparameter would not be the same experiment as the
    # frozen one, so the fixed-width path has to stay reachable and stay the default.
    parser.add_argument("--kde-bandwidth-selection", choices=("fixed", "cv_mae", "bag_mae"), default="fixed",
                        help="cv_mae: folds over the calibration set. bag_mae: the model selection of Moreo et al. "
                             "2024 section 5.3 -- bags drawn at prevalences independent of the calibration set.")
    parser.add_argument("--kde-bw-grid", type=str, default="",
                        help="comma list of widths; empty means the KDEy paper's own grid 0.01..0.20. Wide widths "
                             "are not innocent: measured past about 0.2 the estimate collapses onto a vertex of "
                             "the simplex, and scott/silverman land there by construction.")
    parser.add_argument("--kde-bw-folds", type=int, default=5)
    parser.add_argument("--kde-bw-pool", type=int, default=2000)
    parser.add_argument("--kde-bw-merge-train", action="store_true",
                        help="also fit the class-conditional KDE mixture on training scores; the held-out "
                             "folds are calibration rows either way")
    parser.add_argument("--em-alpha", type=float, default=1.0)
    parser.add_argument("--hdx-bins", type=int, default=300)
    parser.add_argument("--hdx-grid-size", type=int, default=1001)
    parser.add_argument("--load-from-disk", action="store_true")
    parser.add_argument("--minsize", type=int, default=None)
    parser.add_argument("--maxsize", type=int, default=None)
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--dt", type=int, nargs="+", default=None)
    parser.add_argument("--manifest", type=str, default=None)
    parser.add_argument("--task-id", type=int, default=None)
    parser.add_argument("--n-tasks", type=int, default=None)
    args = parser.parse_args()
    if not 0.0 < args.val_fraction < 1.0:
        # _split_train_val answers an out-of-range fraction by handing the SAME rows to fitting and
        # calibration instead of failing. That would not crash -- it would calibrate every tree on its own
        # fitting data and still write a full, plausible-looking CSV, the same silent-substitution shape as
        # LEAFEM_TREE_SUPPORT without LEAFEM_TREE_CRITERION. Refuse at the door.
        parser.error("--val-fraction must be strictly between 0 and 1 "
                     f"(got {args.val_fraction}); 0 does not mean 'no calibration split', it means "
                     "'fit and calibrate on identical data'")
    return args


# =============================================================================
# Tree construction
# =============================================================================

def _build_tree(tree_name, max_depth, min_samples_leaf, random_state,
                qeb_max_features=None, qeb_max_thresholds=None,
                look_ahead=None, look_ahead_min_support=5,
                qe_min_calibration_support=0):
    if tree_name == "gini":
        # LEAFEM_TREE_LOOK_AHEAD=1 selects the admissible-split path (leafem.trees.lookahead):
        # sklearn still does the fit, but splits that the calibration-support pruner would destroy
        # are retargeted or collapsed at build time, so far fewer trees arrive at n_leaves==1.
        # Default off, exactly like LEAFEM_INCLUDE_QUAPY: the paper's numbers are the frozen path.
        if look_ahead is None:
            look_ahead = os.environ.get("LEAFEM_TREE_LOOK_AHEAD", "0") == "1"
        if os.environ.get("LEAFEM_TREE_CRITERION", "") == "degeneracy":
            # Variant of the construction: instead of fitting an ordinary gini tree and pruning away
            # the leaves its calibration support cannot sustain, build the tree so those leaves never
            # appear -- a split whose child would hold fewer than LEAFEM_TREE_SUPPORT calibration rows
            # is credited zero information gain (leafem.trees.criterion / trees.cart).  Emits the
            # dict-tree format, so pruning, leaf EM and scoring downstream are untouched.  Takes
            # precedence over the repair path above, since the two are alternative constructions.
            from leafem.trees.criterion import DegeneracyGiniTree
            return DegeneracyGiniTree(
                max_depth=max_depth, min_samples_leaf=min_samples_leaf,
                random_state=random_state,
                min_calibration_support=int(os.environ.get("LEAFEM_TREE_SUPPORT", "1")))
        if look_ahead:
            from leafem.trees.lookahead import LookAheadClassificationTree
            return LookAheadClassificationTree(
                max_depth=max_depth, min_samples_leaf=min_samples_leaf,
                random_state=random_state, look_ahead=True,
                look_ahead_min_support=int(look_ahead_min_support))
        return ClassificationTree(
            max_depth=max_depth, min_samples_leaf=min_samples_leaf,
            random_state=random_state,
        )
    if tree_name in ("qeb", "qcqb") and int(qe_min_calibration_support) > 0:
        # Cause 1 for QE trees, the same rule leafem.trees.criterion applies to gini: a candidate
        # whose child would hold fewer than this many CALIBRATION rows is credited zero gain, so the
        # search retargets to a split calibration can support instead of building a tree the pruner
        # will merge back into a stump.  Cause 2 (no split creating two predictions) is untouched
        # here -- qe_weights.py addresses that, and the two compose.  Default 0 keeps the frozen path.
        from leafem.trees.qe_criterion import (
            CalibrationAdmissibleCQBTree,
            CalibrationAdmissibleQEBTree,
        )
        cls = (CalibrationAdmissibleQEBTree if tree_name == "qeb"
               else CalibrationAdmissibleCQBTree)
        return cls(
            max_depth=max_depth, min_samples_leaf=min_samples_leaf,
            max_features=qeb_max_features, max_thresholds=qeb_max_thresholds,
            random_state=random_state,
            min_calibration_support=int(qe_min_calibration_support),
        )
    if tree_name == "qeb":
        return QuantificationErrorBalancingTree(
            max_depth=max_depth, min_samples_leaf=min_samples_leaf,
            max_features=qeb_max_features, max_thresholds=qeb_max_thresholds,
            random_state=random_state,
        )
    if tree_name == "qcqb":
        return ClassificationQuantificationBalancingTree(
            max_depth=max_depth, min_samples_leaf=min_samples_leaf,
            max_features=qeb_max_features, max_thresholds=qeb_max_thresholds,
            random_state=random_state,
        )
    raise ValueError(f"Unknown tree: {tree_name}")


# =============================================================================
# Stratified train/val split
# =============================================================================

def _split_train_val(X_train, y_train, val_fraction, seed):
    from sklearn.model_selection import train_test_split
    if val_fraction <= 0 or val_fraction >= 1.0:
        return X_train, y_train, X_train, y_train
    try:
        X_tr, X_val, y_tr, y_val = train_test_split(
            X_train, y_train, test_size=val_fraction,
            stratify=y_train, random_state=seed
        )
    except ValueError:
        X_tr, y_tr = X_train, y_train
        X_val, y_val = X_train, y_train
    return X_tr, y_tr, X_val, y_val


# =============================================================================
# Run a single work unit
# =============================================================================

_INFEASIBLE_UNITS = []


def run_single_unit(
    dta_name, seed, dt_ratio, train_distr, test_distr,
    trees, estimators, min_calibration_samples_list,
    max_depth, min_samples_leaf, kde_bandwidth,
    qeb_max_features, qeb_max_thresholds,
    load_from_disk, em_alpha, hdx_bins, hdx_grid_size, verbose,
    qe_weighting_policy="none",
    qe_min_calibration_support=0,
    val_fraction=0.25,
    kde_bandwidth_selection="fixed",
    kde_bw_grid=None,
    kde_bw_folds=5,
    kde_bw_pool=2000,
    kde_bw_merge_train=False,
):
    """
    Run all tree/estimator/min_cal combinations for a single experimental draw.

    Architecture (matches before.py [4]):
    1. Fit tree on training data
    2. For each min_calibration_samples threshold:
       a. Build CalibrationSupportPrunedTree
       b. Get calibration leaf IDs THROUGH the pruned tree
       c. Build transfer matrix P(leaf|class) from those remapped IDs
       d. Run each estimator using the pruned tree consistently
    """
    X, y, N, Y, n_classes, y_cts, y_idx = helpers.get_xy(
        dta_name, load_from_disk=load_from_disk, binned=False,
    )

    class_list = np.arange(n_classes)
    class_to_idx = {c: i for i, c in enumerate(Y)}

    def _map_labels(arr):
        return np.array([class_to_idx.get(v, v) for v in arr])

    try:
        train_index, test_index, stats_vec = helpers.synthetic_draw(
            N, n_classes, y_cts, y_idx, dt_ratio, train_distr, test_distr, seed
        )
    except ValueError as exc:
        # Absorb ONLY the design-cell infeasibility guard; any other ValueError must still crash,
        # because a broad `except ValueError` here would silently eat real defects as "infeasible".
        if "would miss in training" not in str(exc):
            raise
        _INFEASIBLE_UNITS.append({
            "dataset": dta_name, "seed": seed, "dt_ratio": str(dt_ratio),
            "train_distribution": str(train_distr), "test_distribution": str(test_distr),
            "trees": ",".join(trees), "estimators": ",".join(estimators),
            "min_calibration_samples": str(min_calibration_samples_list),
            "reason": "infeasible_draw", "error": str(exc),
        })
        return []

    if len(train_index) == 0 or len(test_index) == 0:
        if verbose:
            print(f"  Skipping empty draw")
        return []

    X_train_full = X[train_index]
    y_train_full = _map_labels(y[train_index])
    X_test = X[test_index]
    y_test = _map_labels(y[test_index])

    # Split: (1 - val_fraction) for fitting, val_fraction for calibration. val_fraction used to be the
    # literal 0.25 here, which is why no arm built before this parameter exists cannot be re-run at another
    # fraction: the value is in neither the row schema nor run_manifest.json argv, only in the code.
    X_tr, y_tr, X_val, y_val = _split_train_val(
        X_train_full, y_train_full, val_fraction=val_fraction, seed=seed
    )

    pi_true = _prevalence(y_test, class_list)
    pi_train = _prevalence(y_tr, class_list)

    rows = []

    for tree_name in trees:
        if tree_name == "lr":
            lr_model = LogisticRegression(max_iter=1000, solver="lbfgs", random_state=seed)
            lr_model.fit(X_tr, y_tr)
            #ll_lr = calculate_log_likelihood(lr_model, y_test, X_test)

            # Only run estimators that work with a generic classifier
            # Skip leaf_em (requires leaf structure) and hdx (requires leaf posteriors)
            lr_estimators = [e for e in estimators if e not in ("leaf_em", "em", "em_smooth", "hdx")]

            for est_name in lr_estimators:
                # LR doesn't have min_calibration_samples — run once with min_cal=0
                min_cal = 0

                if verbose:
                    print(
                        f"  dt={dt_ratio}, tree={tree_name}, "
                        f"est={est_name}, min_cal={min_cal}"
                    )

                try:
                    if est_name == "acc":
                        from quapy.method.aggregative import ACC
                        acc_model = ACC(
                            classifier=lr_model,
                            fit_classifier=False,
                            val_split=(X_val, y_val),
                            solver='minimize',
                            norm='clip',
                        )
                        acc_model.fit(X_val, y_val)
                        pi_hat = acc_model.quantify(X_test)

                    elif est_name == "pacc":
                        # QuaPy PACC — confusion matrix from val data
                        pacc_model = PACC(
                            classifier=lr_model,
                            fit_classifier=False,
                            val_split=(X_val, y_val),
                            solver='minimize',
                            norm='clip',
                        )
                        pacc_model.fit(X_val, y_val)
                        pi_hat = pacc_model.quantify(X_test)

                    elif est_name == "sld":
                        from quapy.method.aggregative import EMQ
                        emq_model = EMQ(
                            classifier=lr_model,
                            fit_classifier=False,
                            exact_train_prev=True,
                        )
                        emq_model.fit(X_tr, y_tr)
                        pi_hat = emq_model.quantify(X_test)

                    elif est_name == "platt_sld":
                        # LR + Platt calibration + SLD
                        probs_val_lr = _align_probabilities_to_classes(
                            lr_model.predict_proba(X_val), lr_model.classes_, class_list
                        )
                        platt_lr = PlattCalibrator(random_state=seed)
                        platt_lr.fit(probs_val_lr, y_val, classes=class_list)
                        fitted = _FittedLRPlattSLDEstimator(
                            lr_model, platt_lr, class_list, pi_train
                        )
                        pi_hat = fitted.quantify(X_test)

                    elif est_name == "lr_platt_sld":
                        # Same as platt_sld for LR — skip duplicate
                        continue

                    elif est_name == "kdey":
                        from quapy.method.aggregative import KDEyML
                        kdey_model = KDEyML(
                            classifier=lr_model,
                            fit_classifier=False,
                            val_split=(X_val, y_val),
                            bandwidth=kde_bandwidth,
                            random_state=seed,
                        )
                        kdey_model.fit(X_val, y_val)
                        pi_hat = kdey_model.quantify(X_test)

                    else:
                        continue

                except Exception as e:
                    print(f"    ERROR ({est_name}): {e}")
                    continue

                pi_hat = np.asarray(pi_hat, dtype=float)
                if len(pi_hat) != len(pi_true):
                    aligned = np.zeros(len(class_list))
                    aligned[:min(len(pi_hat), len(aligned))] = pi_hat[:len(aligned)]
                    pi_hat = aligned

                metrics = _evaluate(pi_true, pi_hat)

                rows.append({
                    "dataset": dta_name,
                    "seed": seed,
                    "n_classes": n_classes,
                    "dt_ratio": f"{dt_ratio[0]:.1f}/{dt_ratio[1]:.1f}",
                    "train_distribution": str(train_distr),
                    "test_distribution": str(test_distr),
                    "tree": "lr",
                    "estimator": est_name,
                    "min_calibration_samples": int(min_cal),
                    "n_leaves_retained": 0,
                    "AE": metrics["AE"],
                    "RAE": metrics["RAE"],
                    "NKLD": metrics["NKLD"],
                    "true_prevalence": ";".join(f"{v:.6f}" for v in pi_true),
                    "pred_prevalence": ";".join(f"{v:.6f}" for v in pi_hat)
                    #"log_likelihood": ll_lr
                })

            continue

        raw_tree = _build_tree(
            tree_name, max_depth, min_samples_leaf, seed,
            qeb_max_features=qeb_max_features,
            qeb_max_thresholds=qeb_max_thresholds,
            look_ahead_min_support=0,  # fit-time empty-leaf rule; the min_cal sweep stays post-hoc
            qe_min_calibration_support=qe_min_calibration_support,
        )
        # The look-ahead path needs the calibration split before it fits; the frozen
        # ClassificationTree has no such method, so this is a no-op on the paper's path.
        if hasattr(raw_tree, "set_calibration"):
            raw_tree.set_calibration(X_val, y_val)

        # Fit tree ONCE on training data
        qe_weighting = "none"
        if qe_weighting_policy == "inverse_train_prevalence" and tree_name in ("qeb", "qcqb"):
            from leafem.trees.qe_weights import inverse_train_prevalence_weights
            raw_tree.fit(X_tr, y_tr,
                         sample_weight=inverse_train_prevalence_weights(y_tr, n_classes))
            qe_weighting = qe_weighting_policy
        else:
            raw_tree.fit(X_tr, y_tr)
        # Get RAW leaf IDs on calibration data (before pruning)
        for min_cal in min_calibration_samples_list:
            # ==============================================================
            # Build pruned tree [4]
            # ==============================================================
            pruned_tree = CalibrationSupportPrunedTree(
                tree=deepcopy(raw_tree),
                X_cal=X_val,
                y_cal=y_val,
                min_samples_per_leaf=min_cal,
                n_classes=n_classes,
                X_train=X_tr,
                y_train=y_tr
            )

            pruned_tree_dynamic = None
            if "leaf_em_dynamic_pruning" in estimators:
                pruned_tree_dynamic = CalibrationSupportPrunedTree(
                    tree=deepcopy(raw_tree),
                    X_cal=X_val,
                    y_cal=y_val,
                    min_samples_per_leaf=int(round(min_cal * n_classes * 0.5)),
                    n_classes=n_classes,
                    X_train=X_tr,
                    y_train=y_tr
                )

            # ==============================================================
            # Get calibration leaf IDs THROUGH the pruned tree [4]
            # This remaps any unsupported leaves to supported ones
            # ==============================================================
            leaf_ids_val = pruned_tree.apply(X_val)
            leaf_ids_val_dynamic = (
                pruned_tree_dynamic.apply(X_val) if pruned_tree_dynamic is not None else None
            )
            # ==============================================================
            # Build transfer matrix P(leaf | class) using remapped IDs [4]
            # ==============================================================
            P, leaf_to_row, classes = build_transfer_matrix_from_pruned_tree(
                pruned_tree, alpha=em_alpha
            )

            if pruned_tree_dynamic is not None:
                P_dynamic, leaf_to_row_dynamic, classes_dynamic = (
                    build_transfer_matrix_from_pruned_tree(pruned_tree_dynamic, alpha=em_alpha))
            else:
                P_dynamic, leaf_to_row_dynamic, classes_dynamic = None, None, None
            # Leaf posteriors for SLD/HDX/QuaPy methods [4]
            leaf_posteriors = pruned_tree.get_calibration_leaf_posteriors(alpha=0.01)
##
            for est_name in estimators:
                # Every row carries the kernel width it was quantified with; the kdey branch below overwrites
                # it when the width was chosen by cross-validation instead of taken from --kde-bandwidth.
                kde_bw_value, kde_bw_status = str(kde_bandwidth), "fixed"
                if verbose:
                    print(
                        f"  dt={dt_ratio}, tree={tree_name}, "
                        f"est={est_name}, min_cal={min_cal}"
                    )

                try:
                    # ==========================================================
                    # FIT + PREDICT
                    # ==========================================================

                    if est_name == "leaf_em":
                        # Custom leaf-count EM [1][4]
                        # Uses pruned_tree.get_leaf_indices() at test time
                        fitted = _FittedEMEstimator(pruned_tree, P, leaf_to_row)
                        pi_hat = fitted.quantify(X_test)

                    elif est_name == "leaf_em_dynamic_pruning":
                        # Custom leaf-count EM [1][4]
                        # Uses pruned_tree.get_leaf_indices() at test time
                        fitted = _FittedEMEstimator(pruned_tree_dynamic, P_dynamic, leaf_to_row_dynamic)
                        pi_hat = fitted.quantify(X_test)

                    elif est_name == "acc":
                        # QuaPy ACC — confusion matrix from val data
                        acc_model = _fit_quapy_acc(pruned_tree, X_val, y_val, class_list)
                        pi_hat = acc_model.quantify(X_test)

                    elif est_name == "pacc":
                        # QuaPy PACC — confusion matrix from val data
                        pacc_model = _fit_quapy_pacc(pruned_tree, X_val, y_val, class_list)
                        pi_hat = pacc_model.quantify(X_test)

                    elif est_name == "sld":
                        # QuaPy EMQ (SLD) — plain, no calibration
                        # Pass training data so it knows training prevalence
                        emq_model = _fit_quapy_emq(pruned_tree, X_tr, y_tr, class_list)
                        pi_hat = emq_model.quantify(X_test)

                    elif est_name == "sld_ts":
                        # Pass training data so it knows training prevalence
                        emq_model = _fit_quapy_emq(pruned_tree, X_tr, y_tr, class_list, val_split=(X_val, y_val))
                        pi_hat = emq_model.quantify(X_test)

                    elif est_name == "hdx":
                        # HDX on Platt-calibrated scores [1]
                        if n_classes != 2:
                            continue
                        hdx_mdl = HDy(pruned_tree, fit_classifier=False, val_split=(X_val, y_val))
                        hdx_mdl.fit(X_val, y_val)
                        pi_hat = hdx_mdl.quantify(X_test)  # Just to trigger any potential errors before building histograms
                        

                    elif est_name == "kdey":
                        # QuaPy KDEyML.  With --kde-bandwidth-selection the width is chosen per unit instead of
                        # taken from --kde-bandwidth.  Either way the classifier arrives already fitted and is
                        # never re-fitted, so the selection cannot substitute a different tree for the one under
                        # study -- the reason this is not QuaPy GridSearchQ, which clones and refits.
                        bw_used = kde_bandwidth
                        if kde_bandwidth_selection != "fixed":
                            # Both criteria share the KDEy authors' admissible range by default. The first probe
                            # of this feature allowed widths up to 0.75 and scott/silverman, and most of the
                            # damage it measured came from that regime rather than from selecting at all.
                            grid_used = kde_bw_grid or THEIR_GRID
                            if kde_bandwidth_selection == "bag_mae":
                                choice = select_kde_bandwidth_bags(
                                    pruned_tree, X_val, y_val, class_list, grid=grid_used,
                                    n_bags=kde_bw_folds, bag_size=kde_bw_pool, random_state=seed)
                            else:
                                choice = select_kde_bandwidth(
                                    pruned_tree, X_tr, y_tr, X_val, y_val, class_list, grid=grid_used,
                                    n_splits=kde_bw_folds, pool_cap=kde_bw_pool, random_state=seed,
                                    merge_train=kde_bw_merge_train)
                            bw_used, kde_bw_status = choice.bandwidth, choice.status
                        kdey_model = _fit_quapy_kdey(
                            pruned_tree, X_val, y_val, class_list,
                            bandwidth=bw_used, random_state=seed,
                        )
                        pi_hat = kdey_model.quantify(X_test)
                        kde_bw_value = str(bw_used)

                    else:
                        raise ValueError(f"Unknown estimator: {est_name}")

                except Exception as e:
                    print(f"    ERROR ({est_name}): {e}")
                    continue

                pi_hat = np.asarray(pi_hat, dtype=float)
                if len(pi_hat) != len(pi_true):
                    aligned = np.zeros(len(class_list))
                    aligned[:min(len(pi_hat), len(aligned))] = pi_hat[:len(aligned)]
                    pi_hat = aligned

                metrics = _evaluate(pi_true, pi_hat)

                rows.append({
                    "dataset": dta_name,
                    "seed": seed,
                    "n_classes": n_classes,
                    "dt_ratio": f"{dt_ratio[0]:.1f}/{dt_ratio[1]:.1f}",
                    "train_distribution": str(train_distr),
                    "test_distribution": str(test_distr),
                    "tree": tree_name,
                    "estimator": est_name,
                    "min_calibration_samples": int(min_cal),
                    # A tuned column that does not record that it is tuned cannot be audited against the untuned
                    # one it is being compared with, so the width and its provenance travel with every row.
                    "kde_bandwidth": kde_bw_value,
                    "kde_bw_status": kde_bw_status,
                    "n_leaves_retained": int(pruned_tree.n_leaves_retained_),
                    "AE": metrics["AE"],
                    "RAE": metrics["RAE"],
                    "NKLD": metrics["NKLD"],
                    "true_prevalence": ";".join(f"{v:.6f}" for v in pi_true),
                    "pred_prevalence": ";".join(f"{v:.6f}" for v in pi_hat),
                    # Which construction produced this tree.  Provenance belongs in the artefact and not
                    # in the environment the job happened to run under: an arm differing from the frozen
                    # one only by an env var is unauditable once that env var is gone, which is exactly
                    # the position the look-ahead probe left behind.  The frozen builder is named by its
                    # class; the fit-time criterion records the support it was built with.
                    "tree_source": (getattr(raw_tree, "construction_", None)
                                    or ("qe_inverse_train_prevalence_" + type(raw_tree).__name__
                                        if getattr(raw_tree, "weighting_", "none") == "inverse_train_prevalence"
                                        else ("degeneracy_s%d" % raw_tree.min_calibration_support
                                              if hasattr(raw_tree, "min_calibration_support")
                                              else type(raw_tree).__name__)))
                    #"log_likelihood": ll_tree
                })

    return rows


# =============================================================================
# Main
# =============================================================================

# ---- Phase 2 W1 seams: P1-02 / P1-03 (docs/phase2.md) -----------------------------
# Upstream's task loop accumulates every unit's rows and writes one CSV after the loop, so a
# raise in the last unit discards all completed work (P1-03) and a SLURM cancel discards
# whatever had not been written yet (P1-02).  Both are switches: with LEAFEM_FIXES unset,
# guard_unit() returns the function it is handed and begin_task() returns None, so the frozen
# loop — including its failure mode — is exactly what runs.
from leafem.experiment import resilience as _resilience   # noqa: E402

run_single_unit = _resilience.guard_unit(run_single_unit)


def main():
    args = parse_args()
    _resilience.reject_inert_args(args)   # M-01: --hdx-bins/--hdx-grid-size do nothing here

    # ------------------------------------------------------------------
    # MODE 1: Manifest-based parallelization
    # ------------------------------------------------------------------
    if args.manifest is not None:
        assert args.task_id is not None and args.n_tasks is not None

        with open(args.manifest) as f:
            all_units = [line.strip().split(",") for line in f if line.strip()]

        my_units = select_units(all_units, args.task_id, args.n_tasks)
        print(f"Task {args.task_id}/{args.n_tasks}: processing {len(my_units)} work units")

        all_rows = []
        _resilience.begin_task(args.task_id, RAW_RESULT_FILES_PATH)
        for i, unit in enumerate(my_units):
            dta_name, seed_str, dt_idx_str, tr_idx_str, te_idx_str = unit
            seed = int(seed_str)
            dt_ratio = TRAIN_TEST_RATIOS[int(dt_idx_str)]

            n_classes = int(DATASET_INDEX.loc[dta_name, "classes"])
            train_ds = TRAINING_DISTRIBUTIONS[n_classes]
            test_ds = TEST_DISTRIBUTIONS[n_classes]
            train_distr = train_ds[int(tr_idx_str)]
            test_distr = test_ds[int(te_idx_str)]

            if args.verbose:
                print(f"  [{i+1}/{len(my_units)}] {dta_name} seed={seed}")

            rows = run_single_unit(
                dta_name=dta_name, seed=seed, dt_ratio=dt_ratio,
                train_distr=train_distr, test_distr=test_distr,
                trees=args.trees, estimators=args.estimators,
                min_calibration_samples_list=args.min_calibration_samples,
                max_depth=args.max_depth, min_samples_leaf=args.min_samples_leaf,
                kde_bandwidth=args.kde_bandwidth,
                kde_bandwidth_selection=args.kde_bandwidth_selection,
                kde_bw_grid=parse_bandwidth_grid(args.kde_bw_grid),
                kde_bw_folds=args.kde_bw_folds, kde_bw_pool=args.kde_bw_pool,
                kde_bw_merge_train=args.kde_bw_merge_train,
                qeb_max_features=args.qeb_max_features,
                qeb_max_thresholds=args.qeb_max_thresholds,
                load_from_disk=args.load_from_disk, em_alpha=args.em_alpha,
                hdx_bins=args.hdx_bins, hdx_grid_size=args.hdx_grid_size,
                verbose=args.verbose,
                qe_weighting_policy=args.qe_weighting,
                qe_min_calibration_support=args.qe_min_calibration_support,
                val_fraction=args.val_fraction,
            )
            all_rows.extend(rows)

        if _INFEASIBLE_UNITS:
            pd.DataFrame(_INFEASIBLE_UNITS).to_csv(
                os.path.join(RAW_RESULT_FILES_PATH,
                             f"infeasible_units_task_{args.task_id}.csv"), index=False)
            print(f"Recorded {len(_INFEASIBLE_UNITS)} infeasible units for task {args.task_id} "
                  f"(no rows, by design; see infeasible_units_task_{args.task_id}.csv)")
        if not all_rows:
            print("No results to save.")
            return

        timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
        out_name = f"tree_matrix_task_{args.task_id}_{timestamp}_pid_{os.getpid()}.csv"
        out_path = os.path.join(RAW_RESULT_FILES_PATH, out_name)
        pd.DataFrame(all_rows).to_csv(out_path, index=False)
        print(f"Saved {len(all_rows)} result rows to {out_path}")
        _resilience.finish_task()
        _resilience.write_provenance(out_path, sys.argv)
        return

    # ------------------------------------------------------------------
    # MODE 2: Standard execution
    # ------------------------------------------------------------------
    df_ind = DATASET_INDEX.loc[args.datasets]

    if args.minsize is not None:
        df_ind = df_ind.loc[df_ind["size"] >= args.minsize]
    if args.maxsize is not None:
        df_ind = df_ind.loc[df_ind["size"] <= args.maxsize]
    if MULTICLASS_MODE_KEY not in args.modes:
        df_ind = df_ind.loc[df_ind["classes"] == 2]
    if BINARY_MODE_KEY not in args.modes:
        df_ind = df_ind.loc[df_ind["classes"] > 2]

    datasets = list(df_ind.index)

    if args.dt is not None:
        dt_ratios = [TRAIN_TEST_RATIOS[i] for i in args.dt]
    else:
        dt_ratios = TRAIN_TEST_RATIOS

    all_rows = []
    total_runs = len(datasets) * len(args.seeds)
    run_index = 0

    for dta_name in datasets:
        n_classes = int(df_ind.loc[dta_name, "classes"])
        train_ds = TRAINING_DISTRIBUTIONS[n_classes]
        test_ds = TEST_DISTRIBUTIONS[n_classes]

        for seed in args.seeds:
            run_index += 1
            print(f"Running {dta_name} (seed={seed}) [{run_index}/{total_runs}]")

            for dt_ratio in dt_ratios:
                for train_distr in train_ds:
                    for test_distr in test_ds:
                        rows = run_single_unit(
                            dta_name=dta_name, seed=seed, dt_ratio=dt_ratio,
                            train_distr=train_distr, test_distr=test_distr,
                            trees=args.trees, estimators=args.estimators,
                            min_calibration_samples_list=args.min_calibration_samples,
                            max_depth=args.max_depth,
                            min_samples_leaf=args.min_samples_leaf,
                            kde_bandwidth=args.kde_bandwidth,
                            kde_bandwidth_selection=args.kde_bandwidth_selection,
                            kde_bw_grid=parse_bandwidth_grid(args.kde_bw_grid),
                            kde_bw_folds=args.kde_bw_folds, kde_bw_pool=args.kde_bw_pool,
                            kde_bw_merge_train=args.kde_bw_merge_train,
                            qeb_max_features=args.qeb_max_features,
                            qeb_max_thresholds=args.qeb_max_thresholds,
                            load_from_disk=args.load_from_disk,
                            em_alpha=args.em_alpha,
                            hdx_bins=args.hdx_bins,
                            hdx_grid_size=args.hdx_grid_size,
                            verbose=args.verbose,
                            qe_weighting_policy=args.qe_weighting,
                            qe_min_calibration_support=args.qe_min_calibration_support,
                            val_fraction=args.val_fraction,
                        )
                        all_rows.extend(rows)

    if not all_rows:
        print("No results to save.")
        return

    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    seed_tag = f"seed_{args.seeds[0]}" if len(args.seeds) == 1 else "multi_seed"
    slurm_task_id = os.getenv("SLURM_ARRAY_TASK_ID")
    pid_tag = f"pid_{os.getpid()}"
    if slurm_task_id is not None:
        out_name = f"tree_matrix_{seed_tag}_task_{slurm_task_id}_{timestamp}_{pid_tag}.csv"
    else:
        out_name = f"tree_matrix_{seed_tag}_{timestamp}_{pid_tag}.csv"
    out_path = os.path.join(RAW_RESULT_FILES_PATH, out_name)
    pd.DataFrame(all_rows).to_csv(out_path, index=False)
    print(f"Saved {len(all_rows)} result rows to {out_path}")


if __name__ == "__main__":
    main()