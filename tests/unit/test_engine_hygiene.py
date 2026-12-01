"""M-02 (W1): stdout hygiene in the frozen engine — no numbers may move, so this test's whole
job is to prove that nothing but the printing changed.

Upstream's two QE builders ended `fit()` with `print(self.n_leaves_)`.  Harmless in a notebook,
not in a grid: 125,400 fits per arm print 125,400 integers, which is what the SLURM output file
consists of, and it buries the warnings that actually matter (the EM non-convergence warning in
particular is invisible in practice — issue S-01).

The safe direction of a hygiene fix is the one that keeps the *computation*: `n_leaves_` is a
column in every results table, so "remove the print" must not become "remove the line".
"""

from __future__ import annotations

import io
import contextlib
import pathlib
import sys
import unittest

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from leafem.trees import (  # noqa: E402
    ClassificationTree,
    ClassificationQuantificationBalancingTree,
    QuantificationErrorBalancingTree,
)

TREE_VARIANTS = (REPO / "src/leafem/_frozen/tree_variants.py").read_text(encoding="utf-8")


def _data():
    rng = np.random.default_rng(5)
    X = np.vstack([rng.normal(-1, 1, (40, 3)), rng.normal(1, 1, (40, 3))])
    y = np.array([0] * 40 + [1] * 40)
    return X, y


class TestM02EngineIsSilent(unittest.TestCase):
    def test_no_bare_prints_left_in_the_engine(self):
        """The literal upstream statement is gone from the ported file."""
        self.assertEqual(TREE_VARIANTS.count("print(self.n_leaves_)"), 0)

    def test_fit_prints_nothing(self):
        X, y = _data()
        for cls in (ClassificationTree, QuantificationErrorBalancingTree,
                    ClassificationQuantificationBalancingTree):
            with self.subTest(cls.__name__):
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    cls(max_depth=4, min_samples_leaf=2, random_state=0).fit(X, y)
                self.assertEqual(buf.getvalue(), "",
                                 f"{cls.__name__}.fit wrote {buf.getvalue()!r} to stdout")

    def test_n_leaves_is_still_computed(self):
        """The fix is the print, not the value: `n_leaves_` is a column of every results CSV, and
        a silently-deleted line would have taken it with it (AttributeError deep inside a run)."""
        X, y = _data()
        for cls in (QuantificationErrorBalancingTree,
                    ClassificationQuantificationBalancingTree):
            with self.subTest(cls.__name__):
                tree = cls(max_depth=4, min_samples_leaf=2, random_state=0).fit(X, y)
                self.assertIsInstance(tree.n_leaves_, int)
                self.assertGreaterEqual(tree.n_leaves_, 2)
                # ...and it still agrees with the geometry it claims to count.
                leaf_ids = np.asarray(tree.get_leaf_indices(X)).ravel()
                self.assertLessEqual(len(set(leaf_ids.tolist())), tree.n_leaves_ + 1)

    def test_the_fix_is_declared_where_parity_is_checked(self):
        """A ported file may only differ from upstream through the rewrite table, so the reason
        for this one is auditable from the parity tool rather than from git blame."""
        table = (REPO / "scripts/port_engine.py").read_text(encoding="utf-8")
        self.assertEqual(table.count("M-02:"), 2)          # one per builder
        manifest = (REPO / "src/leafem/PORT_MANIFEST.json").read_text(encoding="utf-8")
        self.assertIn("M-02", manifest)                     # recorded in the artefact too


if __name__ == "__main__":
    unittest.main()
