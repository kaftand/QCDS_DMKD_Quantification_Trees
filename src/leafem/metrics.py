"""Quantification metrics — the one implementation of AE / RAE / KLD / NKLD (plan §4).

Upstream defines these twice, character-for-character, in
``new_experiment/run_tree_matrix.py`` and ``run_tree_matrix_ensemble.py``.  This module
holds *the same code* (verified by
``tests/unit/test_metrics_contract.py::test_metrics_are_the_frozen_runner_code``, which
compares ASTs) so that Phase-2 fixes land in one place.

Frozen behaviour, deliberately NOT fixed here (Phase 2 owns them):

* **A-01** — ``kld`` uses ``log2`` (bits) while ``nkld`` exponentiates with ``exp``
  (nats).  Literature/quapy NKLD is ``tanh(K_nat / 2)``; ours is
  ``tanh(exp(K_bit) / 2)``.  Internally consistent across every row of every table,
  hence "reproducible but not comparable to published NKLDs".  ⚑ locked by ``T-M1``.
* **A-04** — nothing here guards against a ``nan`` estimate; a nan propagates into the
  mean and into the paper's tables as a literal ``nan`` cell.
* **A-08** — ``ae`` returns the *sum* over classes, not the mean: it is ``K`` times the
  AE that quapy 0.2.0 (``quapy.error.ae``) and QuantIFy report.  Identical in binary,
  doubled in 3-class.  ``RAE`` below does use ``.mean(axis=-1)``, so the two columns in
  the same table normalise differently.  ⚑ locked by ``T-M2``.
"""

from __future__ import annotations

import numpy as np


def calc_eps(n: int) -> float:
    return 1.0 / (2 * n)


def smooth_probs(p, eps: float):
    return (eps + p) / (eps * len(p) + 1)


def ae(p_true, p_hat):
    return np.sum(np.abs(p_true - p_hat))


def kld(p_true, p_hat, eps=1e-8):
    if eps > 0.0:
        p_true = smooth_probs(p_true, eps)
        p_hat = smooth_probs(p_hat, eps)
    return np.sum(p_true * np.log2(p_true / p_hat))


def nkld(p_true, p_hat, eps=1e-8):
    exp_kld = np.exp(kld(p_true, p_hat, eps=eps))
    return max(0.0, 2 * exp_kld / (1 + exp_kld) - 1)


def rae(p_true, p_hat, eps=1e-8):
    if eps > 0.0:
        p_true = smooth_probs(p_true, eps)
        p_hat = smooth_probs(p_hat, eps)
    return (np.abs(p_true - p_hat) / p_true).mean(axis=-1)


def evaluate(p_true, p_hat) -> dict:
    n_classes = len(p_true)
    return {
        "AE": ae(p_true, p_hat),
        "RAE": rae(p_true, p_hat, eps=calc_eps(n_classes)),
        "NKLD": nkld(p_true, p_hat, eps=calc_eps(n_classes)),
    }
