"""CCsEM / ACC solvers — one implementation of the prevalence estimators (plan §4).

``em_estimate_prevalence`` and ``acc_estimate_prevalence`` are copied verbatim from
``new_experiment/run_tree_matrix.py``; ``run_tree_matrix_ensemble.py`` carries a
character-identical copy, and
``tests/unit/test_solver_contract.py::test_shared_solvers_match_runner_code`` checks
the three against each other by AST.  Phase-2 W1 deletes the inline copies and makes
the runners import from here.

``EMQuantificationSolver`` / ``ACCQuantificationSolver`` are the older class-based API
from ``new_experiment/impl/solvers.py``: they are exported by the reference quantifier
``TreeBinQuantifier`` but are **not** on the path the runners take (the runners call the
functions below).  Frozen bug **S-01** lives in the class version — it sets
``converged = True`` right after the ``break``-less loop, so the warning prints on
every call; ``T-S1`` locks that until Phase 2.

Frozen bug **S-02**: both functions silently assume ``counts_vec`` already excludes
test instances that fall outside the response matrix; the production pruned-tree path
cannot produce such instances, ``TreeBinQuantifier`` can — locked by ``T-S4``.
"""

from __future__ import annotations

import numpy as np

from leafem._frozen.solvers import ACCQuantificationSolver, EMQuantificationSolver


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


__all__ = [
    "em_estimate_prevalence",
    "acc_estimate_prevalence",
    "EMQuantificationSolver",
    "ACCQuantificationSolver",
]
