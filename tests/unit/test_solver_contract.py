"""L0 solver contract — plan §7.1 ``T-S1`` / ``T-S2`` / ``T-S3`` / ``T-S4`` (issues S-01, S-02).

Two solver APIs live in this repo and they are *not* the same code:

``leafem.solvers.em_estimate_prevalence`` / ``acc_estimate_prevalence``
    the functions the production runners actually call (verbatim copies of the inline
    text in ``runner_matrix.py`` / ``runner_ensemble.py`` — locked by
    ``TestSharedSolversMatchRunnerCode`` below).
``leafem._frozen.solvers.EMQuantificationSolver`` / ``ACCQuantificationSolver``
    the older class API, reachable only through the reference quantifier
    ``leafem._frozen.quantifier.TreeBinQuantifier``.

Locked known-wrong behaviour (⚑, do not "fix" here — Phase 2 / W3 owns it):

* **S-01 / T-S1** — ``EMQuantificationSolver`` prints ``"Warning: EMQuantificationSolver
  did not converge within max_iter"`` on *every* call: upstream wrote ``converged =
  True`` *after* the ``break``, so it is dead code and the flag stays ``False``.
  Every row of every table that went through the class API therefore carried that line on
  stdout (it pollutes logs; it does not move a number).
* **S-02 / T-S4** — ``TreeBinQuantifier.quantify`` maps test leaves to response-matrix
  rows with ``leaf_to_row`` and silently drops whatever is missing
  (``rows = rows[rows >= 0]``); a test instance whose leaf was never seen in calibration
  never enters ``N`` at all, so the solver normalises over a smaller sample with no
  signal of any kind.  The production pruned-tree path cannot produce such instances
  (see ``test_pruning_invariants.TestPruningRetainsEveryInstance``); the class-based
  reference quantifier can.
"""

from __future__ import annotations

import ast
import contextlib
import io
import sys
import unittest
from copy import deepcopy
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(REPO_ROOT), str(REPO_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402

from leafem._frozen.estimators import HoldoutTransferMatrixEstimator  # noqa: E402
from leafem._frozen.quantifier import TreeBinQuantifier  # noqa: E402
from leafem._frozen.solvers import (  # noqa: E402
    ACCQuantificationSolver,
    EMQuantificationSolver,
)
from leafem._frozen.tree import ClassificationTree  # noqa: E402
from leafem.solvers import (  # noqa: E402
    acc_estimate_prevalence,
    em_estimate_prevalence,
)
from tests._ast_contract import (  # noqa: E402
    RUNNERS,
    SRC_ROOT,
    dump_function,
    short_diff,
)

__all__ = [
    "TestSolverExactRecovery",
    "TestEMSolverConvergenceWarningIsFrozen",
    "TestQuantifierDropsUnseenLeaves",
    "TestSharedSolversMatchRunnerCode",
]

SOLVER_WARNING = "Warning: EMQuantificationSolver did not converge within max_iter"

#: Exact-recovery spec case (plan §7.1 T-S2): a symmetric 2-leaf response matrix.
P_SPEC = np.array([[0.9, 0.1], [0.1, 0.9]])
PI_SPEC = [np.array([0.5, 0.5]), np.array([0.3, 0.7])]
N_SPEC = 100_000


def _spec_counts(pi_true, n=N_SPEC):
    """Noiseless leaf counts generated *by* the model: counts = (P @ pi) * N."""
    return np.rint(P_SPEC @ pi_true * n).astype(int)


def _uniform(lo, hi, n, seed):
    return np.random.RandomState(seed).uniform(lo, hi, size=(n, 1))


def _covariate_shift_setup():
    """Data + fitted tree for which some test leaves are absent from calibration.

    class 0 ~ U[0.0, 0.6], class 1 ~ U[0.4, 1.0]; the two classes overlap on [0.4, 0.6],
    which is where an unrestricted sklearn tree keeps splitting, and the 50-instance
    calibration draw leaves several of those fine leaves empty.  Test instances that land
    in such a leaf have no row in the holdout response matrix — that is the S-02 trigger.
    (Measured: the drops are all inside [0.4, 0.6]; the x > 0.8 region is a single pure
    leaf that calibration *does* cover, so nothing is dropped there.)
    """
    X_tr = np.vstack([_uniform(0.0, 0.6, 60, 1), _uniform(0.4, 1.0, 60, 2)])
    y_tr = np.array([0] * 60 + [1] * 60)
    X_val = np.vstack([_uniform(0.0, 0.6, 25, 11), _uniform(0.4, 0.8, 25, 12)])
    y_val = np.array([0] * 25 + [1] * 25)
    X_test = np.vstack([_uniform(0.0, 0.6, 30, 21), _uniform(0.4, 1.0, 70, 22)])
    y_test = np.array([0] * 30 + [1] * 70)
    tree = ClassificationTree(min_samples_leaf=1, random_state=0)
    with contextlib.redirect_stdout(io.StringIO()):
        tree.fit(X_tr, y_tr)
    return X_tr, y_tr, X_val, y_val, X_test, y_test, tree


class TestSolverExactRecovery(unittest.TestCase):
    """T-S2 / T-S3: exact recovery on the noiseless spec cases (must pass today)."""

    def test_tm2_em_recovers_spec_prevalence(self):
        """T-S2: EM (shared function *and* class API) recovers pi within 1e-3."""
        for pi_true in PI_SPEC:
            counts = _spec_counts(pi_true)
            with self.subTest(pi=str(pi_true), counts=str(counts.tolist())):
                self.assertAlmostEqual(counts.sum(), N_SPEC, delta=1.0)
                pi_fn = em_estimate_prevalence(counts, P_SPEC)
                with contextlib.redirect_stdout(io.StringIO()):
                    pi_cls = EMQuantificationSolver().estimate_prevalence(counts, P_SPEC)
                for label, pi in (("em_estimate_prevalence", pi_fn),
                                  ("EMQuantificationSolver", pi_cls)):
                    with self.subTest(solver=label):
                        self.assertEqual(pi.shape, pi_true.shape)
                        self.assertAlmostEqual(float(pi.sum()), 1.0, places=12)
                        self.assertLess(float(np.abs(pi - pi_true).max()), 1e-3)
                # The class API is the looser implementation (default tol=1e-6 on the L1
                # step, and it normalises after clipping).  Frozen errors on the
                # asymmetric spec case:
                #   em_estimate_prevalence  err = 1.8595093798090545e-09
                #   EMQuantificationSolver  err = 1.7918441541642238e-07
                if pi_true[0] != 0.5:
                    self.assertGreater(
                        float(np.abs(pi_cls - pi_true).max()),
                        float(np.abs(pi_fn - pi_true).max()),
                        msg="class API is the looser implementation; if it ever becomes "
                            "the tighter one, re-check which one the tables used",
                    )
                    # frozen goldens (exact doubles, measured under sklearn 1.8.0)
                    self.assertAlmostEqual(float(pi_fn[0]), 0.30000000185950937, places=15)
                    self.assertAlmostEqual(float(pi_cls[0]), 0.3000001791844154, places=15)
                else:
                    np.testing.assert_array_equal(pi_fn, pi_true)
                    np.testing.assert_array_equal(pi_cls, pi_true)
        # and once more outside the loop, so a regression names the solver it broke
        pi_fn = em_estimate_prevalence(_spec_counts(PI_SPEC[1]), P_SPEC)
        self.assertAlmostEqual(float(pi_fn[0]), 0.30000000185950937, places=15)
        with contextlib.redirect_stdout(io.StringIO()):
            pi_cls = EMQuantificationSolver().estimate_prevalence(
                _spec_counts(PI_SPEC[1]), P_SPEC)
        self.assertAlmostEqual(float(pi_cls[0]), 0.3000001791844154, places=15)

    def test_tm3_acc_recovers_spec_prevalence(self):
        """T-S3: ACC recovers pi exactly (function: 1e-16; class: 3.2e-09 today)."""
        for pi_true in PI_SPEC:
            counts = _spec_counts(pi_true)
            pi_fn = acc_estimate_prevalence(counts, P_SPEC)
            with contextlib.redirect_stdout(io.StringIO()):
                pi_cls = ACCQuantificationSolver().estimate_prevalence(counts, P_SPEC)
            for label, pi, tol in (("acc_estimate_prevalence", pi_fn, 1e-12),
                                   ("ACCQuantificationSolver", pi_cls, 1e-6)):
                with self.subTest(pi=str(pi_true), solver=label, tol=tol):
                    self.assertAlmostEqual(float(pi.sum()), 1.0, places=12)
                    self.assertLess(float(np.abs(pi - pi_true).max()), tol)
        # Measured today (frozen, for the record — plan §7.1 said "verified 2e-9"):
        #   acc_estimate_prevalence   max err = 1.1102230246251565e-16 (both spec cases)
        #   ACCQuantificationSolver   max err = 3.1250000365190544e-09 (asymmetric case;
        #                               exactly 0.0 at pi=[.5,.5])
        # The class residual is the 1e-8 ridge it adds to P^T P before solving, plus its
        # simplex projection; 1e-6 is therefore the defensible tolerance for it.
        counts = _spec_counts(PI_SPEC[1])
        pi_fn = acc_estimate_prevalence(counts, P_SPEC)
        with contextlib.redirect_stdout(io.StringIO()):
            pi_cls = ACCQuantificationSolver().estimate_prevalence(counts, P_SPEC)
        self.assertAlmostEqual(float(pi_fn[0]), 0.30000000000000004, places=15)
        self.assertAlmostEqual(float(pi_cls[0]), 0.300000003125, places=15)
        self.assertAlmostEqual(float(pi_cls[1]), 0.6999999968749999, places=15)
        self.assertLess(float(np.abs(pi_cls - PI_SPEC[1]).max()), 1e-8)
        self.assertLess(float(np.abs(pi_fn - PI_SPEC[1]).max()), 1e-15)

    def test_tm2_tm3_degenerate_counts_fall_back_to_uniform(self):
        """Empty-count edge case: both APIs return the uniform prevalence (no nan)."""
        for P in (P_SPEC, np.full((3, 3), 1.0 / 3)):
            k = P.shape[1]
            zero = np.zeros(P.shape[0], dtype=int)
            np.testing.assert_allclose(em_estimate_prevalence(zero, P), np.full(k, 1 / k))
            np.testing.assert_allclose(acc_estimate_prevalence(zero, P), np.full(k, 1 / k))
            with contextlib.redirect_stdout(io.StringIO()):
                np.testing.assert_allclose(
                    EMQuantificationSolver().estimate_prevalence(zero, P), np.full(k, 1 / k))
                np.testing.assert_allclose(
                    ACCQuantificationSolver().estimate_prevalence(zero, P), np.full(k, 1 / k))


class TestEMSolverConvergenceWarningIsFrozen(unittest.TestCase):
    """T-S1 (⚑, issue S-01): the class EM solver always claims it did not converge."""

    def test_tm_s1_warning_printed_on_trivially_converged_input(self):
        """⚑ locks known-wrong behaviour (S-01); Phase-2 PR flips this assertion.

        counts = P @ [.5,.5] * N is the exact fixed point, so EM converges on the first
        iteration and returns — yet the warning is still printed.  The shared function
        (the one the runners use) prints nothing, which is what the class *should* do.
        """
        counts = _spec_counts(PI_SPEC[0])          # [50000, 50000]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            pi = EMQuantificationSolver().estimate_prevalence(counts, P_SPEC)
        out = buf.getvalue()
        self.assertIn("did not converge", out)
        self.assertEqual(out, SOLVER_WARNING + "\n")     # frozen text, once, per call
        np.testing.assert_allclose(pi, PI_SPEC[0], atol=1e-12)

        # ... and it is *converged*, not merely close: one step is a fixed point.
        with contextlib.redirect_stdout(io.StringIO()):
            again = EMQuantificationSolver(tol=0.0, max_iter=1).estimate_prevalence(
                counts, P_SPEC)
        np.testing.assert_array_equal(again, PI_SPEC[0])

        # The shared function is silent on the same input (frozen contrast).
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            em_estimate_prevalence(counts, P_SPEC)
        self.assertEqual(buf2.getvalue(), "")

        # Repeat calls: the warning is emitted once per call, always (it is not sticky
        # state — it is reprinted, which is what floods the Phase-1 logs).
        buf3 = io.StringIO()
        with contextlib.redirect_stdout(buf3):
            for _ in range(3):
                EMQuantificationSolver().estimate_prevalence(counts, P_SPEC)
        self.assertEqual(buf3.getvalue().count("did not converge"), 3)

    def test_tm_s1_mechanism_is_dead_code_after_break(self):
        """AST lock for S-01: ``converged = True`` sits *after* the ``break``."""
        path = SRC_ROOT / "leafem" / "_frozen" / "solvers.py"
        tree = ast.parse(path.read_text(encoding="utf-8"))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef))
        # The EM solver is the first class in the file; make that assumption explicit.
        self.assertEqual(cls.name, "EMQuantificationSolver")
        fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef)
                  and n.name == "estimate_prevalence")

        breaks, assigns_after = [], []
        for node in ast.walk(fn):
            if isinstance(node, (ast.If, ast.For, ast.While, ast.Try)):
                for stmt in getattr(node, "body", []):
                    if isinstance(stmt, ast.Break):
                        idx = node.body.index(stmt)
                        follows = node.body[idx + 1:]
                        breaks.append(stmt)
                        assigns_after.extend(
                            s for s in follows
                            if isinstance(s, ast.Assign)
                            and any(isinstance(t, ast.Name) and t.id == "converged"
                                    for t in s.targets)
                        )
        self.assertTrue(breaks, "no break statement found - S-01 was fixed?")
        self.assertTrue(
            assigns_after,
            "expected the frozen `converged = True` to still be placed AFTER the "
            "`break` inside the same block (dead code); if you moved it above the "
            "break, T-S1 must be updated together with the Phase-2 fix.",
        )
        # and the flag is never set anywhere else -> the `if not converged` branch is live
        sets_true = [
            n for n in ast.walk(fn)
            if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "converged" for t in n.targets)
            and getattr(n.value, "value", None) is True
        ]
        self.assertEqual(len(sets_true), 1, "exactly one `converged = True`, unreachable")


class TestQuantifierDropsUnseenLeaves(unittest.TestCase):
    """T-S4 (⚑, issue S-02): val-unseen test leaves silently shrink N."""

    @classmethod
    def setUpClass(cls):
        (cls.X_tr, cls.y_tr, cls.X_val, cls.y_val,
         cls.X_test, cls.y_test, cls.tree) = _covariate_shift_setup()
        cls.pi_true = np.array([np.mean(cls.y_test == 0), np.mean(cls.y_test == 1)])
        cls.n_test = len(cls.X_test)

    def _fit_quantifier(self, solver, min_calibration_samples):
        q = TreeBinQuantifier(
            deepcopy(self.tree),
            HoldoutTransferMatrixEstimator(),
            solver,
            min_calibration_samples=min_calibration_samples,
        )
        with contextlib.redirect_stdout(io.StringIO()):
            q.fit(self.X_tr, self.y_tr, self.X_val, self.y_val)
        return q

    def _row_map(self, q):
        """Re-implementation of ``TreeBinQuantifier.quantify``'s leaf -> row mapping.

        Deliberately a *copy* of the frozen logic (including the redirect lookup) so the
        counts can be inspected independently of ``quantify``.
        """
        leaf_ids = q.tree.get_leaf_indices(self.X_test)
        rows = np.empty(len(leaf_ids), dtype=int)
        for i, leaf in enumerate(leaf_ids):
            row = q.leaf_to_row.get(leaf, -1)
            if row >= 0:
                rows[i] = row
            else:
                redirected = q.leaf_redirect_.get(leaf, None)
                rows[i] = q.leaf_to_row.get(redirected, -1) if redirected is not None else -1
        return rows

    def test_tm_s4_unseen_leaf_instances_never_enter_N(self):
        """⚑ locks known-wrong behaviour (S-02): dropped, counted as nothing.

        The 50-instance calibration draw never visits some of the fine leaves the tree
        builds inside the class-overlap band x in [0.4, 0.6]; test instances that land
        there have no row in the response matrix and are dropped from ``counts`` (and
        hence from ``N``) without a word.

        Frozen values (this exact scene; seeds fixed, sklearn 1.8.0 pinned):
          min_calibration_samples=0 : 10 / 100 dropped, N = 90, P_ is 11x2,
                                      pi_hat = [0.23249378917085808, 0.7675062108291419]
          min_calibration_samples=5 : 10 / 100 dropped, N = 90, P_ is 3x2,
                                      pi_hat = [0.15796914711938048, 0.8420308528806194]
        The same 10 instances (indices 30,38,49,62,67,77,78,86,91,93) are dropped in both
        settings: ``min_calibration_samples`` adds a redirect map for the 8 leaves that
        calibration *did* see but under-supported, and that map rescues the other 19
        borderline instances — a leaf calibration never visited has no redirect entry, so
        those 10 stay invisible to the solver either way.
        """
        for min_cal, expected_dropped, expected_n, expected_pi in [
            (0, 10, 90, (0.23249378917085808, 0.7675062108291419)),
            (5, 10, 90, (0.15796914711938048, 0.8420308528806194)),
        ]:
            with self.subTest(min_calibration_samples=min_cal):
                q = self._fit_quantifier(EMQuantificationSolver(), min_cal)
                rows = self._row_map(q)
                dropped = int((rows < 0).sum())
                self.assertEqual(
                    dropped, expected_dropped,
                    msg="the number of test instances whose leaf is absent from the "
                        "holdout matrix changed; re-measure before updating the golden",
                )
                counts = np.bincount(rows[rows >= 0], minlength=q.P_.shape[0])
                # (1) the dropped instances are not in N - nothing normalises over them
                self.assertEqual(int(counts.sum()), expected_n)
                self.assertLess(int(counts.sum()), self.n_test)
                self.assertEqual(int(counts.sum()), self.n_test - dropped)
                # (2) quantify() is *exactly* the solver applied to the retained counts,
                #     i.e. the dropped instances contribute literally nothing
                with contextlib.redirect_stdout(io.StringIO()):
                    pi = q.quantify(self.X_test)
                    manual = q.solver.estimate_prevalence(counts, q.P_)
                np.testing.assert_array_equal(pi, manual)
                # (3) ... and the result still looks like a valid prevalence vector
                self.assertAlmostEqual(float(pi.sum()), 1.0, places=12)
                self.assertTrue((pi >= 0).all())
                self.assertAlmostEqual(float(pi[0]), expected_pi[0], places=10)
                self.assertAlmostEqual(float(pi[1]), expected_pi[1], places=10)
                # (4) silent: no exception, and the estimate is materially wrong
                #     (true test prevalence is [0.3, 0.7]; |err|_max = 0.0675 @ min_cal=0,
                #      0.1420 @ min_cal=5)
                self.assertGreater(float(np.abs(pi - self.pi_true).max()), 0.05)

    def test_tm_s4_which_instances_are_dropped(self):
        """S-02 detail: the victims are the overlap-band instances, silently.

        All 10 dropped test instances carry the *same* true label (class 1) and all sit
        inside the class-overlap band - a clean, checkable statement of "the sample the
        solver normalises over is not the test set".  Raising
        ``min_calibration_samples`` to 5 does not rescue a single one of them (its
        redirect map only knows leaves calibration *did* visit).
        """
        expected_idx = np.array([30, 38, 49, 62, 67, 77, 78, 86, 91, 93])
        q0 = self._fit_quantifier(EMQuantificationSolver(), 0)
        rows0 = self._row_map(q0)
        dropped0 = rows0 < 0
        self.assertEqual(int(dropped0.sum()), 10)
        np.testing.assert_array_equal(np.flatnonzero(dropped0), expected_idx)
        np.testing.assert_array_equal(np.unique(self.y_test[dropped0]), np.array([1]))
        self.assertTrue(((self.X_test[dropped0, 0] > 0.4)
                         & (self.X_test[dropped0, 0] < 0.6)).all())
        # min_cal=0: no pruning, no redirects - the matrix rows are exactly the calib leaves
        self.assertEqual(q0.pruned_leaves_, [])
        self.assertEqual(q0.leaf_redirect_, {})
        self.assertEqual(sorted(int(x) for x in q0.leaf_to_row),
                         sorted(set(int(x) for x in q0.tree.get_leaf_indices(self.X_val))))

        q5 = self._fit_quantifier(EMQuantificationSolver(), 5)
        rows5 = self._row_map(q5)
        dropped5 = rows5 < 0
        self.assertEqual(len(q5.leaf_redirect_), 8)
        self.assertEqual(len(q5.pruned_leaves_), 8)
        np.testing.assert_array_equal(np.flatnonzero(dropped5), expected_idx)
        np.testing.assert_array_equal(np.bincount(self.y_test[dropped5], minlength=2),
                                      np.array([0, 10]))
        # the redirect map does rescue the 19 *other* borderline instances
        self.assertEqual(int(((rows0 >= 0) & (rows5 >= 0)).sum()), 90)
        self.assertEqual(int((rows0 < 0).sum() - (rows5 < 0).sum()), 0)

    def test_tm_s4_also_holds_for_the_acc_solver(self):
        """S-02 is solver-independent (it happens while building ``counts``)."""
        q = self._fit_quantifier(ACCQuantificationSolver(), 0)
        rows = self._row_map(q)
        counts = np.bincount(rows[rows >= 0], minlength=q.P_.shape[0])
        self.assertEqual(int(counts.sum()), 90)
        with contextlib.redirect_stdout(io.StringIO()):
            pi = q.quantify(self.X_test)
        self.assertAlmostEqual(float(pi.sum()), 1.0, places=12)
        # frozen values (ACC, dropped N=90): true prevalence is [0.3, 0.7],
        # |err|_max = 0.1857050261791889
        self.assertAlmostEqual(float(pi[0]), 0.11429497382081108, places=10)
        self.assertAlmostEqual(float(pi[1]), 0.8857050261791889, places=10)
        self.assertGreater(float(np.abs(pi - self.pi_true).max()), 0.15)

    def test_tm_s4_shared_solver_cannot_see_the_loss(self):
        """S-02 in the shared functions: they normalise over ``counts_vec.sum()`` only.

        ``em_estimate_prevalence`` has no way to know that 10 of the 100 test instances
        vanished - scaling the counts changes nothing, N is whatever it is handed.
        """
        q = self._fit_quantifier(EMQuantificationSolver(), 0)
        rows = self._row_map(q)
        counts = np.bincount(rows[rows >= 0], minlength=q.P_.shape[0])
        pi_small = em_estimate_prevalence(counts, q.P_)
        pi_double = em_estimate_prevalence(2 * counts, q.P_)
        np.testing.assert_allclose(pi_small, pi_double, rtol=1e-9, atol=1e-12)
        self.assertEqual(int(counts.sum()), 90)


class TestSharedSolversMatchRunnerCode(unittest.TestCase):
    """W1 precondition: ``leafem.solvers`` == the inline copies in both runners."""

    SOLVERS_PATH = SRC_ROOT / "leafem" / "solvers.py"
    SHARED_FUNCS = ["em_estimate_prevalence", "acc_estimate_prevalence"]

    #: (func, runner) pairs whose *strict* AST still differs.  Pinned finding: the
    #: ensemble runner's copies dropped the one-line docstrings ("EM optimization: ...",
    #: "Adjusted Classify & Count ...") that ``leafem/solvers.py`` and ``runner_matrix.py``
    #: carry.  Bodies are identical - see the normalised test.
    STRICT_MISMATCHES = {
        ("em_estimate_prevalence", "runner_ensemble"),
        ("acc_estimate_prevalence", "runner_ensemble"),
    }

    def test_shared_solvers_are_ast_identical_to_runner_copies(self):
        for fn in self.SHARED_FUNCS:
            shared = dump_function(self.SOLVERS_PATH, fn, rename=(),
                                   strip_annotations=True, strip_docstring=True)
            for runner_key, runner_path in RUNNERS.items():
                with self.subTest(fn=fn, runner=runner_key):
                    inline = dump_function(runner_path, fn, rename=(),
                                           strip_annotations=True, strip_docstring=True)
                    self.assertEqual(
                        shared, inline,
                        msg=f"leafem.solvers.{fn} has drifted from "
                            f"{runner_key}.{fn}; the inline copy must stay a verbatim "
                            f"clone until W1 deletes it:\n{short_diff(shared, inline)}",
                    )

    def test_strict_ast_differences_are_docstrings_only(self):
        """Nothing but the docstrings differs (pinned set - no name/annotation drift)."""
        mismatches = set()
        for fn in self.SHARED_FUNCS:
            shared = dump_function(self.SOLVERS_PATH, fn, rename=(),
                                   strip_annotations=False, strip_docstring=False)
            for runner_key, runner_path in RUNNERS.items():
                inline = dump_function(runner_path, fn, rename=(),
                                       strip_annotations=False, strip_docstring=False)
                if shared != inline:
                    mismatches.add((fn, runner_key))
        self.assertEqual(
            mismatches, self.STRICT_MISMATCHES,
            msg="unexpected strict-AST mismatch set for the solvers; the only known "
                "cosmetic drift is the missing docstring in runner_ensemble.py "
                "(em_estimate_prevalence, acc_estimate_prevalence).",
        )
        # And the *matrix* runner is a byte-level clone: assert that explicitly, since it
        # is the copy the plan calls "character-for-character".
        for fn in self.SHARED_FUNCS:
            self.assertEqual(
                dump_function(self.SOLVERS_PATH, fn, rename=(),
                              strip_annotations=False, strip_docstring=False),
                dump_function(RUNNERS["runner_matrix"], fn, rename=(),
                              strip_annotations=False, strip_docstring=False),
                msg=f"{fn}: runner_matrix copy is no longer byte-identical",
            )


if __name__ == "__main__":  # pragma: no cover
    unittest.main(verbosity=2)
