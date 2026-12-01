"""Issues **M-01** / **M-06** / **P-01** — dead weight in the runners, now removed, still pinned.

Phase 1 froze this file's assertions around the dead code's *presence and boundary*: "``hdx_estimate``
is defined but its only caller is unreachable" is the truth, and asserting the weaker "``hdx_estimate``
is not called" would have been false.  Phase 2 W1 (M-01) removed it.  The test did not go away — it
changed direction, and both halves still matter:

* the dead things must **stay** gone, including the expensive ones (a second full prune per unit and
  a LogisticRegression fit per tree×min_cal, neither of which produced a row);
* the **live** things must stay live and unchanged: quapy `HDy` as the matrix runner's `hdx` row, the
  ensemble runner's separate custom implementation (**M-06**: one column name, two estimators), the
  estimator list, and the rule that ``TreeBinQuantifier`` never enters the production path (**S-02**).

The removals are declared rewrites/drops in ``scripts/port_engine.py``, so they are applied by the
port from upstream sources rather than being a hand edit — and a drop that left a reference behind
is refused by the tool, which is the property that makes an AST assertion here belt-and-braces
rather than the only line of defence.
"""

from __future__ import annotations

import argparse
import ast
import sys
from unittest import mock
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from leafem import fixes  # noqa: E402
from leafem.experiment import resilience  # noqa: E402

MATRIX_PATH = REPO / "src" / "leafem" / "experiment" / "runner_matrix.py"
ENSEMBLE_PATH = REPO / "src" / "leafem" / "experiment" / "runner_ensemble.py"

# Names M-01 removed from the matrix runner.  Each had a measured reason, recorded in the port
# table; `cal_scores_val`/`raw_scores_val` went with the block that produced them.
REMOVED = ("_FittedHDXEstimator", "_FittedACCEstimator", "hdx_estimate",
           "build_score_histograms", "cal_scores_val", "raw_scores_val")
# Not dead, only hidden: raw_2026-06-05 has leaf_em_dynamic_pruning rows, so the second prune is
# now built lazily instead of being deleted.  It must stay out of the default path.
LAZY = "leaf_em_dynamic_pruning"


def _calls(tree: ast.AST) -> set[str]:
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            if isinstance(n.func, ast.Name):
                out.add(n.func.id)
            elif isinstance(n.func, ast.Attribute):
                out.add(n.func.attr)
    return out


def _names(tree: ast.AST) -> set[str]:
    """Every identifier the file mentions, in any position."""
    return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}


def _list_literal(tree: ast.AST, name: str) -> list[str]:
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in n.targets):
            if isinstance(n.value, ast.List):
                return [e.value for e in n.value.elts if isinstance(e, ast.Constant)]
    raise AssertionError(f"{name} is not a plain list literal any more")


class TestM01DeadWeightsAreGone(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matrix_src = MATRIX_PATH.read_text(encoding="utf-8")
        cls.matrix = ast.parse(cls.matrix_src)

    def test_no_trace_of_the_removed_code(self):
        mentioned = sorted(n for n in _names(self.matrix) if n in REMOVED)
        in_text = sorted(w for w in REMOVED if w in self.matrix_src)
        self.assertEqual(mentioned, [], f"still referenced as identifiers: {mentioned}")
        self.assertEqual(in_text, [], f"still mentioned in the file: {in_text}")

    def test_the_second_prune_is_lazy_not_deleted(self):
        """The correction: it is real published output, so it stays — behind an `if`.

        Phase 2 first deleted it, claiming the branch was unreachable and therefore worthless.
        The canonical table has its rows; the honest statement is "not reachable *by default*",
        which is now enforced by the guard rather than by deleting the estimator.
        """
        src = self.matrix_src
        self.assertIn(f'if "{LAZY}" in estimators:', src)
        self.assertIn("pruned_tree_dynamic = None", src)
        guard = src.index(f'if "{LAZY}" in estimators:')
        build = src.index("pruned_tree_dynamic = CalibrationSupportPrunedTree(")
        self.assertGreater(build, guard, "the second prune must be inside the guard")
        self.assertLess(guard - src.index("pruned_tree = CalibrationSupportPrunedTree("), 2000,
                        msg="the guarded prune drifted far from the main one; re-check which "
                            "tree each estimator consumes")
        self.assertIn("_FittedEMEstimator(pruned_tree, P, leaf_to_row)", src,
                      msg="the default path must still consume the *main* pruned tree")

    def test_the_eighth_estimator_is_reachable_from_the_cli_but_not_by_default(self):
        from leafem.experiment import runner_matrix as rm
        base = ["runner", "--dataset", "bike", "--manifest", "x", "--task-id", "0",
                "--n-tasks", "1"]
        with mock.patch.object(sys, "argv", base + ["--estimators", "leaf_em", LAZY]):
            args = rm.parse_args()
        self.assertEqual(args.estimators, ["leaf_em", LAZY])
        with mock.patch.object(sys, "argv", base):
            no_args = rm.parse_args()
        self.assertNotIn(LAZY, no_args.estimators)
        self.assertEqual(len(no_args.estimators), 7, "the default seven are the paper's default")

    def test_the_platt_fit_for_hdx_is_gone(self):
        """The expensive one: a LogisticRegression fit per tree × min_cal whose result had one
        consumer, in a class nobody constructed."""
        self.assertNotIn("cal_scores_val", self.matrix_src)
        self.assertNotIn("### Platt calibrator for HDX", self.matrix_src)
        # …while the platt_sld branch keeps its own calibrator (it is a different estimator).
        self.assertIn("platt_lr = PlattCalibrator(random_state=seed)", self.matrix_src)

    def test_the_removals_are_declared_where_parity_is_checked(self):
        table = (REPO / "scripts/port_engine.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(table.count('"M-01'), 4,
                                "each removal needs its own reason in the port table")
        manifest = (REPO / "src/leafem/PORT_MANIFEST.json").read_text(encoding="utf-8")
        self.assertIn("M-01", manifest, "the artefact a run records must carry the same reasons")


class TestInertFlagsAreRefused(unittest.TestCase):
    """`--hdx-bins` / `--hdx-grid-size` are threaded through six call layers and read by nothing."""

    def _args(self, **kw):
        ns = argparse.Namespace(hdx_bins=resilience.HDX_BINS_DEFAULT,
                                hdx_grid_size=resilience.HDX_GRID_SIZE_DEFAULT)
        for k, v in kw.items():
            setattr(ns, k, v)
        return ns

    def test_frozen_default_stays_silent(self):
        with fixes.active(None):
            resilience.reject_inert_args(self._args(hdx_bins=17))     # must not raise

    def test_setting_an_inert_control_now_fails_loudly(self):
        with fixes.active(["M-01"]), self.assertRaises(SystemExit) as cm:
            resilience.reject_inert_args(self._args(hdx_bins=17))
        msg = str(cm.exception)
        self.assertIn("--hdx-bins=17", msg)
        self.assertIn("quapy HDy", msg)
        with fixes.active(["M-01"]), self.assertRaises(SystemExit):
            resilience.reject_inert_args(self._args(hdx_grid_size=11))
        with fixes.active(["M-01"]):
            resilience.reject_inert_args(self._args())                # defaults still fine

    def test_the_flags_are_still_accepted_by_the_parser(self):
        """Deleting the flags would break the cluster templates and docs that pass them; the seam
        refuses a *non-default value*, which is the only case that means anything."""
        src = MATRIX_PATH.read_text(encoding="utf-8")
        self.assertIn('"--hdx-bins"', src)
        self.assertIn('"--hdx-grid-size"', src)


class TestLivePathsUnchanged(unittest.TestCase):
    """The other half: what must not have moved while the dead code was being cut."""

    @classmethod
    def setUpClass(cls):
        cls.matrix = ast.parse(MATRIX_PATH.read_text(encoding="utf-8"))
        cls.ensemble = ast.parse(ENSEMBLE_PATH.read_text(encoding="utf-8"))

    def test_estimator_default_list_is_the_paper_frozen_one(self):
        self.assertEqual(
            _list_literal(self.matrix, "ESTIMATOR_CHOICES"),
            ["leaf_em", "pacc", "acc", "kdey", "sld_ts", "sld", "hdx"],
            "the *default* estimator list is the shape of every results table; widening the CLI "
            "choices must not have widened what a default run produces")

    def test_gini_is_requestable_but_not_the_default(self):
        """Same defect as --estimators: raw_2026-06-05 has 1,985,934 gini cells, and
        TREE_CHOICES had gini in a comment, so no launcher could ask for it."""
        from leafem.experiment import runner_matrix as rm
        self.assertEqual(rm.TREE_CHOICES, ["qeb", "qcqb"],
                         msg="the default tree list is the shape of every table; widening the "
                             "CLI must not widen what a plain run produces")
        self.assertEqual(rm.REQUESTABLE_TREES, ["qeb", "qcqb", "gini"])
        with mock.patch.object(sys, "argv", ["r", "--trees", "gini", "qeb", "qcqb"]):
            self.assertEqual(rm.parse_args().trees, ["gini", "qeb", "qcqb"])
        with mock.patch.object(sys, "argv", ["r"]):
            self.assertEqual(rm.parse_args().trees, ["qeb", "qcqb"])
        src = MATRIX_PATH.read_text(encoding="utf-8")
        self.assertNotIn('#"lr","gini",', src, "the commented menu is what hid gini")
        self.assertIn("501,600", src,
                      msg="lr has published cells and no builder; the hole has to be written "
                          "down beside the choice list that refuses it, not only in a doc")

    def test_quapy_hdy_is_still_the_matrix_runners_hdx(self):
        self.assertIn("HDy", _calls(self.matrix),
                      msg="the live 'hdx' path disappeared — that column would vanish, not "
                          "change value, and L1/L2 would not say why")

    def test_custom_hdx_remains_live_in_the_ensemble_runner(self):
        """M-06: the same column name means another estimator over there, and the drop was
        deliberately per-file.  If this ever fails, the two runners agree again and errata M-06
        must be retired rather than left to lie."""
        self.assertIn("hdx_estimate", _calls(self.ensemble))
        self.assertIn("_FittedHDXEstimator", _names(self.ensemble))
        self.assertNotIn("HDy", _calls(self.ensemble))

    def test_tree_bin_quantifier_is_still_not_on_the_runner_path(self):
        """S-02: it silently drops instances whose leaf is unsupported, so it stays out of the
        production path whatever else gets refactored."""
        self.assertNotIn("TreeBinQuantifier", _names(self.matrix))
        frozen = (REPO / "src/leafem/_frozen/quantifier.py").read_text(encoding="utf-8")
        self.assertIn("class TreeBinQuantifier", frozen)     # still there, still unused


if __name__ == "__main__":
    unittest.main()
