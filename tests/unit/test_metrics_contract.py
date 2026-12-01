"""L0 metric contract — plan §7.1 ``T-M1`` / ``T-M2`` (issue **A-01**).

What this locks
---------------
``leafem.metrics`` is the single implementation of AE / RAE / KLD / NKLD for the whole
pipeline (plan §4).  Two things must stay true, and one *known-wrong* thing must stay
exactly as wrong as it is today:

* **T-M2** — the smoothing helper and RAE agree with quapy 0.2.0 bit-for-bit, on binary
  *and* 3-class pairs.  (quapy 0.2.0 keeps ``ae``/``rae``/``nkld`` in ``quapy.error``,
  not in ``quapy.functional`` — ``quapy.functional`` only exposes ``get_divergence`` /
  ``HellingerDistance`` / ``TopsoeDistance``; noted because plan §7.1 points at the
  wrong module.)  quapy's measures are vectorised over the class axis, so a 3-class pair
  needs no special case and no ``unittest.skipIf``.
* **T-M1 (⚑)** — NKLD is *not* quapy's NKLD: ``kld`` uses ``log2`` (bits) while ``nkld``
  exponentiates with ``exp`` (nats), i.e. ours is ``tanh(K_bits / 2)`` where the
  literature/quapy value is ``tanh(K_nats / 2) = tanh(ln2 * K_bits / 2)``.  The exact
  numbers below are frozen into the paper's tables; Phase 2 (W2) changes them and must
  update this golden in the same commit.
* The metrics must remain AST-identical to the copies the runners carry inline
  (``_ae`` / ``_kld`` / ``_nkld`` / ``_rae`` / ``_calc_eps`` / ``_smooth_probs`` /
  ``_evaluate`` in ``runner_matrix.py`` and ``runner_ensemble.py``), so that the shared
  module can replace them without moving a number (W1).

Honest deviation from the plan: **AE does not match quapy 0.2.0.**  Ours is
``sum |p - p_hat|`` (the Herrera/Maathuis convention the paper's tables use);
``quapy.error.ae`` is the *mean* over classes, so ours is exactly ``K`` times quapy's.
``test_tm2_ae_agrees_with_quapy`` therefore skips with that message instead of silently
passing a different claim; ``test_tm2_ae_is_k_times_quapy_ae`` locks the real relation.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(REPO_ROOT), str(REPO_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402

import quapy.error as qp_error  # noqa: E402
from leafem import metrics as M  # noqa: E402
from tests._ast_contract import (  # noqa: E402
    RUNNERS,
    SRC_ROOT,
    dump_function,
    short_diff,
)

__all__ = ["TestMetricsAgainstQuapy", "TestMetricsAreFrozenRunnerCode"]

# Fixed reference pairs (no RNG anywhere in this module).
PAIRS = [
    ("binary-symmetric", [0.5, 0.5], [0.6, 0.4]),
    ("binary-skewed", [0.3, 0.7], [0.45, 0.55]),
    ("three-class", [0.2, 0.3, 0.5], [0.4, 0.4, 0.2]),
]

METRIC_FUNCTIONS = ["calc_eps", "smooth_probs", "ae", "kld", "nkld", "rae", "evaluate"]

#: Functions whose *strict* (rename-only) AST comparison against the runners differs.
#: Pinned: these — and only these — carry type hints / a return annotation that the
#: frozen runner text does not have.  Bodies are identical (see the normalised test).
STRICT_MISMATCHES = {
    ("calc_eps", "runner_matrix"),
    ("calc_eps", "runner_ensemble"),
    ("smooth_probs", "runner_matrix"),
    ("smooth_probs", "runner_ensemble"),
    ("evaluate", "runner_matrix"),
    ("evaluate", "runner_ensemble"),
}

LN2 = 0.6931471805599453


def _ref_nkld(p_true, p_hat, eps):
    """Independent re-derivation of the frozen formula, straight from the source text.

    ``E = exp(sum(p * log2(p / q)))`` with both vectors run through
    ``smooth_probs(., eps)``;  ``NKLD = max(0, 2E / (1 + E) - 1)``.
    """
    ps = (eps + np.asarray(p_true, dtype=float)) / (eps * len(p_true) + 1)
    qs = (eps + np.asarray(p_hat, dtype=float)) / (eps * len(p_hat) + 1)
    exp_kld = np.exp(np.sum(ps * np.log2(ps / qs)))
    return max(0.0, 2 * exp_kld / (1 + exp_kld) - 1)


class TestMetricsAgainstQuapy(unittest.TestCase):
    """T-M2 / T-M1: our metrics vs the quapy 0.2.0 reference implementations."""

    def test_tm2_smoothing_matches_quapy_smooth(self):
        """T-M2: ``smooth_probs`` is quapy's ``smooth`` (same eps convention)."""
        for name, p, q in PAIRS:
            for v in (p, q):
                K = len(v)
                for eps in (M.calc_eps(K), 1e-8, 0.05):
                    ours = M.smooth_probs(np.asarray(v, dtype=float), eps)
                    theirs = qp_error.smooth(np.asarray(v, dtype=float), eps)
                    np.testing.assert_allclose(
                        ours, theirs, rtol=0.0, atol=0.0,
                        err_msg=f"smoothing differs for {name} @ eps={eps}",
                    )
                self.assertAlmostEqual(M.calc_eps(K), 1.0 / (2 * K), places=15)

    def test_tm2_rae_matches_quapy_convention(self):
        """T-M2: RAE (incl. the K=3 case) is identical to ``quapy.error.rae``."""
        for name, p, q in PAIRS:
            p = np.asarray(p, dtype=float)
            q = np.asarray(q, dtype=float)
            eps = M.calc_eps(len(p))
            ours = float(M.rae(p, q, eps=eps))
            theirs = float(qp_error.rae(p, q, eps=eps))
            with self.subTest(pair=name):
                self.assertEqual(ours, theirs)          # bit-for-bit, not just close
                self.assertAlmostEqual(ours, theirs, places=15)
        # golden: binary-symmetric @ eps=calc_eps(2)=0.25
        self.assertAlmostEqual(
            float(M.rae(np.array([0.5, 0.5]), np.array([0.6, 0.4]), eps=0.25)),
            0.1333333333333333,
            places=15,
        )

    def test_tm2_ae_is_k_times_quapy_ae(self):
        """T-M2 (finding): our AE is the **sum** convention, quapy 0.2.0's is the **mean**.

        ``leafem.metrics.ae`` = ``sum |p - q|`` (paper tables); ``quapy.error.ae`` =
        ``mean |p - q|``.  So ours is exactly ``K`` x quapy, for K = 2 and K = 3.
        ``quapy.error.mae`` (mean over pairs of that mean) is quoted as well.
        """
        for name, p, q in PAIRS:
            p = np.asarray(p, dtype=float)
            q = np.asarray(q, dtype=float)
            K = len(p)
            ours = float(M.ae(p, q))
            theirs = float(qp_error.ae(p, q))
            mae = float(qp_error.mae(p[None, :], q[None, :]))
            with self.subTest(pair=name):
                self.assertEqual(ours, K * theirs)
                self.assertEqual(theirs, mae)
                self.assertAlmostEqual(ours / theirs, float(K), places=15)
        # golden (binary-symmetric): 0.19999999999999996 vs quapy 0.09999999999999998
        self.assertEqual(float(M.ae(np.array([0.5, 0.5]), np.array([0.6, 0.4]))),
                         0.19999999999999996)
        self.assertEqual(float(qp_error.ae(np.array([0.5, 0.5]), np.array([0.6, 0.4]))),
                         0.09999999999999998)

    @unittest.skip(
        "plan §7.1 T-M2 predicted AE agreement with quapy; it does NOT hold with "
        "quapy 0.2.0: quapy.error.ae is mean|p-q| over classes while "
        "leafem.metrics.ae is sum|p-q| (binary-symmetric pair: ours "
        "0.19999999999999996 vs quapy 0.09999999999999998, factor K=2).  Nothing here "
        "was 'fixed' - the real relation is pinned by "
        "test_tm2_ae_is_k_times_quapy_ae.  Decision needed in Phase 2 (W2): either "
        "rename our column (e.g. SAE) or divide by K, which changes every AE cell."
    )
    def test_tm2_ae_agrees_with_quapy(self):  # pragma: no cover - skipped by design
        """Documented-known-false expectation, kept as an explicit skip (see reason)."""
        for name, p, q in PAIRS:
            self.assertAlmostEqual(float(M.ae(p, q)), float(qp_error.ae(p, q)), places=12)

    def test_tm1_kld_unit_mismatch_is_exactly_one_over_ln2(self):
        """T-M1 (⚑, issue A-01): our KLD is quapy's KLD expressed in bits.

        ``kld`` uses ``log2``; quapy uses ``log`` — the *only* difference, so the ratio
        is exactly ``1 / ln 2 = 1.4426950408889634``.  ⚑ frozen value: bits/nats mix
        (A-01) — Phase 2 PR updates this golden.
        """
        for name, p, q in PAIRS:
            p = np.asarray(p, dtype=float)
            q = np.asarray(q, dtype=float)
            eps = M.calc_eps(len(p))
            bits = float(M.kld(p, q, eps=eps))
            nats = float(qp_error.kld(p, q, eps=eps))
            with self.subTest(pair=name):
                self.assertAlmostEqual(bits / nats, 1.0 / LN2, places=12)
        # golden (binary-symmetric @ eps=0.25): 0.01293931591280266 bits vs
        #                                      0.008968850343333598 nats
        self.assertAlmostEqual(
            float(M.kld(np.array([0.5, 0.5]), np.array([0.6, 0.4]), eps=0.25)),
            0.01293931591280266,
            places=15,
        )

    def test_tm1_nkld_formula_is_tanh_of_exp_of_log2_kld(self):
        """T-M1 (⚑, issue A-01): the frozen formula, written out and re-derived.

        ``nkld(p, q, eps) == max(0, 2E/(1+E) - 1)`` with
        ``E = exp(sum(smooth(p) * log2(smooth(p) / smooth(q))))``, ``eps = calc_eps(K)``.
        Equivalently ``tanh(K_bits / 2)`` — a nats formula fed a bits-valued KLD.
        ⚑ locks known-wrong behaviour (A-01); Phase 2 PR updates this golden.
        """
        for name, p, q in PAIRS:
            p = np.asarray(p, dtype=float)
            q = np.asarray(q, dtype=float)
            K = len(p)
            eps = M.calc_eps(K)
            ours = float(M.nkld(p, q, eps=eps))
            with self.subTest(pair=name):
                # (a) re-derivation straight from the source text
                self.assertAlmostEqual(ours, _ref_nkld(p, q, eps), places=15)
                # (b) the "tanh-ish of exp(log2-KLD)" shape, stated two ways
                k_bits = float(M.kld(p, q, eps=eps))
                exp_kld = np.exp(k_bits)
                self.assertAlmostEqual(ours, 2 * exp_kld / (1 + exp_kld) - 1, places=15)
                self.assertAlmostEqual(ours, float(np.tanh(k_bits / 2.0)), places=14)
                # (c) the clamp never fires: log2-KLD of two distributions is >= 0,
                #     so E >= 1 and 2E/(1+E)-1 >= 0.  (A-04-adjacent: it also hides a
                #     negative value should one ever appear.)
                self.assertGreaterEqual(exp_kld, 1.0)
                # (d) literature/quapy NKLD is tanh(K_nats / 2) -> smaller, always
                quapy_val = float(qp_error.nkld(p, q, eps=eps))
                self.assertGreater(ours, quapy_val)
                self.assertAlmostEqual(
                    quapy_val, float(np.tanh(np.log(2.0) * k_bits / 2.0)), places=14
                )

    def test_tm1_nkld_frozen_golden_versus_quapy(self):
        """T-M1 (⚑, issue A-01): the exact divergent numbers baked into the tables.

        ⚑ locks known-wrong behaviour — frozen values: bits/nats mix (A-01) — Phase 2 PR
        updates this golden.  Ratios are ~1/ln2 for small divergences and drift below it
        as the divergence grows (the tanh saturates at different points).
        """
        expected = {
            # name: (ours, quapy, ours/quapy)
            "binary-symmetric": (0.0064695676922224, 0.004484395111208572, 1.4426845832678672),
            "binary-skewed": (0.014723376257933962, 0.010205849909892262, 1.4426408763529808),
            "three-class": (0.07121341859193997, 0.049404822765559464, 1.4414264560743140),
        }
        for name, p, q in PAIRS:
            p = np.asarray(p, dtype=float)
            q = np.asarray(q, dtype=float)
            eps = M.calc_eps(len(p))
            ours = float(M.nkld(p, q, eps=eps))
            theirs = float(qp_error.nkld(p, q, eps=eps))
            want_ours, want_quapy, want_ratio = expected[name]
            with self.subTest(pair=name):
                # frozen value: bits/nats mix (A-01) — Phase 2 PR updates this golden
                self.assertAlmostEqual(ours, want_ours, places=15)
                self.assertAlmostEqual(theirs, want_quapy, places=15)
                # frozen ratio for the reference pair (A-01)
                self.assertAlmostEqual(ours / theirs, want_ratio, places=12)

    def test_tm1_evaluate_uses_calc_eps_for_rae_and_nkld(self):
        """``evaluate`` is the row the tables read: AE unsmoothed, RAE/NKLD at eps=1/2K."""
        p = np.array([0.5, 0.5])
        q = np.array([0.6, 0.4])
        out = M.evaluate(p, q)
        self.assertEqual(sorted(out), ["AE", "NKLD", "RAE"])
        self.assertEqual(float(out["AE"]), float(M.ae(p, q)))
        self.assertEqual(float(out["RAE"]), float(M.rae(p, q, eps=M.calc_eps(2))))
        self.assertEqual(float(out["NKLD"]), float(M.nkld(p, q, eps=M.calc_eps(2))))
        # frozen value: A-01 propagates into every NKLD column of every table
        self.assertAlmostEqual(float(out["NKLD"]), 0.0064695676922224, places=15)


class TestMetricsAreFrozenRunnerCode(unittest.TestCase):
    """W1 precondition: ``leafem.metrics`` == the inline runner copies (by AST)."""

    METRICS_PATH = SRC_ROOT / "leafem" / "metrics.py"

    def test_metrics_bodies_are_identical_to_runner_copies(self):
        """Normalised AST comparison (identifier renaming only) must be exact."""
        for fn in METRIC_FUNCTIONS:
            runner_name = "_" + fn
            shared = dump_function(self.METRICS_PATH, fn)
            for runner_key, runner_path in RUNNERS.items():
                with self.subTest(fn=fn, runner=runner_key):
                    inline = dump_function(runner_path, runner_name)
                    self.assertEqual(
                        shared, inline,
                        msg=f"leafem.metrics.{fn} has drifted from "
                            f"{runner_key}.{runner_name} (bodies must be identical "
                            f"until W1 deletes the inline copy):\n"
                            f"{short_diff(shared, inline)}",
                    )

    def test_metrics_annotation_drift_set_is_exactly_as_documented(self):
        """Strict comparison (no annotation/docstring stripping) — pins the cosmetic drift.

        The port added type hints to ``calc_eps``, ``smooth_probs`` and ``evaluate``
        (``n: int -> float``, ``eps: float``, ``-> dict``); no other text differs.  If a
        future edit changes the *arithmetic* in a runner, the test above fails first; if
        it only adds hints, the set below changes and this test says so.
        """
        mismatches = set()
        for fn in METRIC_FUNCTIONS:
            runner_name = "_" + fn
            shared = dump_function(self.METRICS_PATH, fn,
                                   strip_annotations=False, strip_docstring=False)
            for runner_key, runner_path in RUNNERS.items():
                inline = dump_function(runner_path, runner_name,
                                       strip_annotations=False, strip_docstring=False)
                if shared != inline:
                    mismatches.add((fn, runner_key))
        self.assertEqual(
            mismatches, STRICT_MISMATCHES,
            msg="unexpected strict-AST mismatch set; expected only annotation-only "
                "drift on calc_eps/smooth_probs/evaluate. Re-run with short_diff() to "
                "inspect before updating STRICT_MISMATCHES.",
        )


if __name__ == "__main__":  # pragma: no cover
    unittest.main(verbosity=2)
