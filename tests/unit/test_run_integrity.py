"""Which array tasks actually produced files, measured from filenames alone.

A SLURM array writes one CSV per task; a task that fails, is cancelled, or falls outside the
array range writes nothing, and nothing in the results directory says so.  The ensemble
directory is the clearest case — its files carry their task id, the date they were written
and the pid, so the shape of the surviving grid is readable without opening a single CSV:

    tree_matrix_ensemble_task_2474_2026-06-05_11-37-53_pid_3556018.csv

This module freezes that shape, because two Phase-1 claims depend on it:

* **coverage** — the published ensemble table is computed over the files that exist, and
  ~1,000 of the array's task ids have no file at all (errata **E-06**);
* **no double counting** — within what survives, no unit appears twice, so the directory is
  not a pile of re-runs (the single-runner directory is *not* clean on that axis; see
  P0-01 and the duplicate-key count in docs/provenance.md).

Both tests read only filenames, so they cost milliseconds and belong in L0.
"""

from __future__ import annotations

import os
import re
import sys
import unittest
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
UPSTREAM = Path(os.environ.get(
    "LEAFEM_UPSTREAM", str(REPO.parent / "quantification_paper"))).resolve()
ENSEMBLE_DIR = UPSTREAM / "results" / "raw_ensemble"

NAME = re.compile(r"tree_matrix_ensemble_task_(\d+)_(\d{4}-\d\d-\d\d)_.*?pid_(\d+)")


def ensemble_index(directory: Path) -> dict[int, list[tuple[str, str]]]:
    """task id → [(date, pid)] from filenames only."""
    idx: dict[int, list[tuple[str, str]]] = defaultdict(list)
    for p in sorted(directory.glob("tree_matrix_ensemble_task_*.csv")):
        m = NAME.match(p.name)
        if m:
            idx[int(m.group(1))].append((m.group(2), m.group(3)))
    return idx


@unittest.skipUnless(ENSEMBLE_DIR.is_dir(), f"no {ENSEMBLE_DIR}")
class TestEnsembleRunIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = ensemble_index(ENSEMBLE_DIR)

    def test_no_task_wrote_two_files(self):
        """Each unit is owned by one task; a second file for a task id means a re-run landed
        in the same directory, which would double-count every aggregate built on it."""
        twice = {t: v for t, v in self.idx.items() if len(v) > 1}
        self.assertFalse(
            twice,
            f"{len(twice)} task ids have more than one output file (e.g. "
            f"{sorted(twice.items())[:2]}) — the ensemble directory has become a pile of "
            "runs; every published ensemble aggregate over it would double-count",
        )

    def test_the_array_is_incomplete_and_that_is_known(self):
        """⚑ E-06: about a quarter of the ensemble array has no output.

        Measured from the 2,971 surviving files: task ids run 0…3989, which bounds the array
        at ≥3,990 tasks, and only 2,971 of those ids are present — 1,019 missing.  The 282
        files dated a day later are a requeue of ids 2474…3989 that had failed the first
        time, disjoint from the 2,689 of the main run, so the repair added coverage without
        duplicating anything.  What nobody repaired is the ~1,000 ids that never came back:
        each of those owned units of the grid, so the ensemble tables in the paper are means
        over roughly three quarters of the design, and nothing on disk records that.

        The test fails if someone completes the ensemble run — good: that is the moment the
        number in this docstring, docs/errata.md E-06 and any quoted ensemble mean change.
        """
        ids = set(self.idx)
        hi = max(ids)
        missing = (set(range(0, hi + 1)) - ids)
        self.assertGreaterEqual(hi, 3974,
                                f"task ids now stop at {hi}; the array shape changed")
        self.assertGreater(len(missing), 0,
                           "the ensemble array is now complete — E-06 no longer describes "
                           "this directory; re-derive the ensemble coverage before quoting "
                           "its tables, and update this test")
        coverage = len(ids) / (hi + 1)
        self.assertLess(coverage, 0.80,
                        f"coverage is now {coverage:.1%}; E-06's stated gap has moved")
        self.assertGreater(coverage, 0.5,
                           f"coverage {coverage:.1%} is so low that the directory is not a "
                           "usable anchor at all — re-run the provenance audit")

    def test_the_requeue_added_ids_without_reusing_them(self):
        """The day-2 files are missing pieces, not repeats: that is why the first test passes."""
        by_date: dict[str, set[int]] = defaultdict(set)
        for t, entries in self.idx.items():
            for date, _pid in entries:
                by_date[date].add(t)
        if len(by_date) < 2:
            self.skipTest("only one run date present")
        dates = sorted(by_date)
        first, later = dates[0], dates[-1]
        overlap = by_date[first] & by_date[later]
        self.assertFalse(
            overlap,
            f"{len(overlap)} task ids appear on both {first} and {later}; a re-run of an "
            "already-successful task is exactly how double counting starts",
        )


if __name__ == "__main__":
    sys.exit(unittest.main())
