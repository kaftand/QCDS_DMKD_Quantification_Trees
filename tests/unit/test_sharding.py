"""T-X1 (issue P0-01): shard integrity.

The stride function itself is fine; the bug was in the SLURM header that called it with
``--array=0-399`` (400 ids) and ``--n-tasks 399``.  These tests pin the *function*
(frozen upstream semantics) and the *launcher contract* that Phase 2 must not break.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from leafem.experiment.sharding import covered_indices, select_units  # noqa: E402


class TestShardingFrozenSemantics(unittest.TestCase):
    def test_stride_is_the_upstream_slice(self):
        units = list(range(1000))
        for task_id, n_tasks in [(0, 7), (3, 7), (6, 7), (0, 1), (12, 13)]:
            with self.subTest(task_id=task_id, n_tasks=n_tasks):
                self.assertEqual(select_units(units, task_id, n_tasks), units[task_id::n_tasks])

    def test_full_array_covers_every_unit_exactly_once(self):
        n_units, n_tasks = 125_400, 1000
        covered = covered_indices(n_units, list(range(n_tasks)), n_tasks)
        self.assertEqual(len(covered), n_units)
        self.assertEqual(sorted(covered), list(range(n_units)))
        self.assertEqual(len(set(covered)), len(covered), "duplicated unit")


class TestUpstreamLauncherBugIsDocumented(unittest.TestCase):
    """The two P0-01 misconfigurations, as executable evidence."""

    def test_upstream_single_array_reproduces_the_314_duplicates(self):
        n_units = 125_400
        # upstream run_tree_matrix_500seeds.slurm: --array=0-399 with --n-tasks 399
        covered = covered_indices(n_units, list(range(400)), 399)
        self.assertEqual(len(covered) - len(set(covered)), 314)
        self.assertEqual(len(set(covered)), n_units, "still complete, just duplicated")

    def test_upstream_ensemble_array_only_reaches_part_of_the_manifest(self):
        n_units = 125_400
        # upstream ensemble header: --array=0-3999 with --n-tasks 30000
        covered = set(covered_indices(n_units, list(range(4000)), 30_000))
        coverage = len(covered) / n_units
        self.assertLess(coverage, 0.16)
        self.assertGreater(coverage, 0.13)

    def test_fixed_template_derives_array_size_from_n_tasks(self):
        template = (Path(__file__).resolve().parents[2] / "cluster" / "run_units.slurm").read_text()
        self.assertIn("N_TASKS", template)
        self.assertIn('if [ "$TASK" -ge "$N_TASKS" ]', template)


if __name__ == "__main__":
    unittest.main()
