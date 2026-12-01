"""T-X3 — the dataset sampler's asymmetry, and what it did to the published rows.

``synthetic_draw`` builds each unit: how many samples per class in train, how many in test,
then the index lists.  Its two guards are not symmetric, and this repo's reproduction of
the paper's *test prevalences* depends on knowing that:

* the training side **raises** if a class would receive zero samples;
* the test side **does not**: ``test_cts = (n * dt[1] * test_distr).astype(int)`` truncates,
  so an extreme test distribution on a small dataset silently produces no samples for a
  class — the unit runs, and its true prevalence is a vector with a 0.000000 in it.

Every extreme-prevalence row in the published tables (``[0.99, 0.01]``, ``[0.95, 0.05]``,
``[1.0, 0.0]``) therefore means "whatever survived truncation on that dataset", not the
distribution its column header names.  Freezing this is not an excuse for it: errata
**P1-02** owns the fix, and a Phase-2 PR that changes truncation to rounding changes which
units exist at all.
"""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from leafem.data.helpers import get_draw_size, synthetic_draw  # noqa: E402

UPSTREAM_RAW = os.environ.get(
    "LEAFEM_RAW_DIR", str(REPO.parent / "quantification_paper" / "results" / "raw_2026-06-05")
)


def two_class_toy(n_per_class=50):
    y_idx = [np.arange(0, n_per_class), np.arange(n_per_class, 2 * n_per_class)]
    return np.array([n_per_class, n_per_class]), y_idx


class TestTX3SyntheticDraw(unittest.TestCase):
    def setUp(self):
        self.y_cts, self.y_idx = two_class_toy()

    def test_validation_of_the_distribution_arguments(self):
        dt = np.array([0.5, 0.5])
        good = np.array([0.5, 0.5])
        with self.assertRaises(ValueError):
            synthetic_draw(100, 2, self.y_cts, self.y_idx, dt, good, np.array([0.5, 0.5, 0.0]), 42)
        with self.assertRaises(ValueError):
            synthetic_draw(100, 2, np.array([50, 50, 0]), self.y_idx, dt, good, good, 42)
        with self.assertRaises(ValueError):
            synthetic_draw(100, 2, self.y_cts, self.y_idx, np.array([0.5, 0.4]), good, good, 42)
        with self.assertRaises(ValueError):
            synthetic_draw(100, 2, self.y_cts, self.y_idx, dt, np.array([0.6, 0.5]), good, 42)

    def test_training_side_raises_when_a_class_would_be_lost(self):
        dt = np.array([0.9, 0.1])
        with self.assertRaises(ValueError) as ctx:
            synthetic_draw(100, 2, self.y_cts, self.y_idx, dt,
                           np.array([0.99, 0.01]), np.array([0.5, 0.5]), seed=42)
        self.assertIn("would miss in training", str(ctx.exception))

    def test_test_side_silently_drops_the_rare_class(self):
        """⚑ The asymmetry, pinned.

        ``dt=[0.5,0.5]``, ``train=[0.5,0.5]`` (safe), ``test=[0.99,0.01]``: ``n`` comes out
        at 67, so the test counts are ``int(33.5 * 0.99) = 33`` and ``int(33.5 * 0.01) = 0``.
        No exception; the second class simply has no test rows.
        """
        dt = np.array([0.5, 0.5])
        n = get_draw_size(self.y_cts, dt, np.array([0.5, 0.5]), np.array([0.99, 0.01]), C=100)
        self.assertEqual(int(n), 67, "the arithmetic below is stated in the docstring")
        train_index, test_index, stats = synthetic_draw(
            100, 2, self.y_cts, self.y_idx, dt,
            np.array([0.5, 0.5]), np.array([0.99, 0.01]), seed=42,
        )
        self.assertEqual(len(test_index), 33, "33 test rows, all of them class 0")
        counts = {0: 0, 1: 0}
        for i in test_index:
            counts[0 if i < 50 else 1] += 1
        self.assertEqual(counts[1], 0, "the rare class should have silently vanished")
        # stats_vec = [M, n_train, n_test, r_train, r_test] + train_cts + train_ratios
        #             + test_cts + test_ratios
        self.assertEqual([int(v) for v in stats[-4:-2]], [33, 0])
        self.assertEqual(int(stats[1]), len(train_index))
        self.assertEqual(int(stats[2]), len(test_index))
        self.assertEqual(int(stats[0]), len(train_index) + len(test_index))
        self.assertEqual(float(stats[4]), len(test_index) / float(stats[0]))

    def test_the_draw_is_seeded_and_therefore_reproducible(self):
        args = (100, 2, self.y_cts, self.y_idx, np.array([0.5, 0.5]),
                np.array([0.5, 0.5]), np.array([0.7, 0.3]))
        a = synthetic_draw(*args, seed=1337)
        b = synthetic_draw(*args, seed=1337)
        np.testing.assert_array_equal(a[0], b[0])
        np.testing.assert_array_equal(a[1], b[1])
        c = synthetic_draw(*args, seed=42)
        self.assertFalse(np.array_equal(a[1], c[1]),
                         msg="different seed must give a different draw, or the seed is not "
                             "reaching the sampler (R-STEP-4 depends on this)")

    @unittest.skipUnless(Path(UPSTREAM_RAW).is_dir(), "canonical raw dir not mounted")
    def test_the_asymmetry_is_visible_in_the_published_rows(self):
        """Not a hypothetical: the canonical directory contains the consequence.

        Two kinds of zero in a published ``true_prevalence`` must be told apart:

        * **designed** — the test distribution itself has a 0.0 component
          (``[1. 0.]``, ``[0.  0.05 0.95]``, ``[0.2  0.  0.  0.8]`` …); the class is
          supposed to be absent, and the row means what it says;
        * **truncated** — the distribution has no zero (``[0.99 0.01]``) and the unit still
          came out with ``0.000000`` for a class.  Those rows are the sampler's asymmetry
          reaching the tables: the AE of a two-class unit whose test set is one class is a
          different quantity from the one its column header names.

        Measured over a 60-file sample of ``raw_2026-06-05`` (deduplicated to one row per
        dataset × test distribution): every binary distribution is clean except
        ``[0.99 0.01]``, which contributes truncated rows at roughly 2.5% — small, nonzero,
        and included in the published means.
        """
        files = sorted(glob.glob(str(Path(UPSTREAM_RAW) / "tree_matrix_task_*.csv")))[:60]
        self.assertTrue(files, "no tree_matrix_*.csv under the anchor dir")
        d = pd.concat(
            [pd.read_csv(f, usecols=["dataset", "test_distribution", "true_prevalence"])
             for f in files],
            ignore_index=True,
        ).drop_duplicates(subset=["dataset", "test_distribution"])

        # "[0.   0.05 0.95]" -> True when the design itself puts zero mass on a class
        designed = d["test_distribution"].astype(str).apply(
            lambda s: any(abs(float(x)) < 1e-12 for x in s.strip("[]").split())
        )
        tp = d["true_prevalence"].astype(str).str.split(";", expand=True).astype(float)
        degenerate = (tp == 0.0).any(axis=1)

        truncated = d[degenerate & ~designed]
        share = len(truncated) / max(int((~designed).sum()), 1)
        self.assertGreater(len(truncated), 0,
                           "no truncated unit found; if synthetic_draw now rounds instead of "
                           "truncating, P1-02 is fixed and this test, docs/errata.md and the "
                           "extreme-distribution rows of every table need revisiting")
        self.assertLess(share, 0.05,
                        f"{len(truncated)}/{int((~designed).sum())} non-designed rows are "
                        f"degenerate ({share:.1%}) — far above the measured ~2.5%; check the "
                        "provenance audit before trusting these tables")
        self.assertTrue(
            truncated["test_distribution"].astype(str).str.contains("0.99").all(),
            "the truncation now bites somewhere other than the 0.99/0.01 corner — P1-02's "
            "written consequence has to be restated",
        )


if __name__ == "__main__":
    unittest.main()
