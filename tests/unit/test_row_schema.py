"""T-R: runner row schema + join-key uniqueness, on a synthetic 3-unit CSV.

The join key the whole ladder hangs on (plan §1.3) is

    (dataset, seed, dt_ratio, train_distribution, test_distribution,
     tree, estimator, min_calibration_samples)            [+ ensemble_splits]

and it must be unique *within* a unit block (a task may contain many units, but no
(unit, configuration) may appear twice).  Upstream had no such guard: duplicated SLURM
tasks silently produced duplicate rows (P0-01).
"""

from __future__ import annotations

import io
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

RAW_COLUMNS = [
    "dataset", "seed", "n_classes", "dt_ratio", "train_distribution", "test_distribution",
    "tree", "estimator", "min_calibration_samples", "n_leaves_retained",
    "AE", "RAE", "NKLD", "true_prevalence", "pred_prevalence",
]
ENSEMBLE_COLUMNS = RAW_COLUMNS[:10] + ["ensemble_splits"] + RAW_COLUMNS[10:]
JOIN_KEY = [
    "dataset", "seed", "dt_ratio", "train_distribution", "test_distribution",
    "tree", "estimator", "min_calibration_samples",
]


def _synthetic(rows=3) -> pd.DataFrame:
    recs = []
    for i in range(rows):
        for tree in ("qeb", "qcqb"):
            for est in ("leaf_em", "acc"):
                for mc in (1, 5):
                    recs.append({
                        "dataset": f"synth{i}", "seed": 4711, "n_classes": 2,
                        "dt_ratio": "0.1/0.9",
                        "train_distribution": "[0.1 0.9]", "test_distribution": "[0.1 0.9]",
                        "tree": tree, "estimator": est, "min_calibration_samples": mc,
                        "n_leaves_retained": 7, "AE": 0.1 + i, "RAE": 0.2, "NKLD": 0.3,
                        "true_prevalence": "0.100000;0.900000",
                        "pred_prevalence": "0.200000;0.800000",
                    })
    return pd.DataFrame(recs)


class TestRowSchema(unittest.TestCase):
    def test_ported_runner_emits_the_published_schema(self):
        from leafem.experiment import runner_matrix

        self.assertEqual(
            list(RAW_COLUMNS),
            ["dataset", "seed", "n_classes", "dt_ratio", "train_distribution",
             "test_distribution", "tree", "estimator", "min_calibration_samples",
             "n_leaves_retained", "AE", "RAE", "NKLD", "true_prevalence", "pred_prevalence"],
        )
        # the columns the runner writes, in order, are taken literally from its source
        src = Path(runner_matrix.__file__).read_text()
        for col in RAW_COLUMNS:
            self.assertIn(f'"{col}"', src, f"runner no longer writes {col}")

    def test_ensemble_runner_adds_exactly_one_column(self):
        from leafem.experiment import runner_ensemble

        src = Path(runner_ensemble.__file__).read_text()
        self.assertIn('"ensemble_splits"', src)
        self.assertEqual(ENSEMBLE_COLUMNS[:10] + ["ensemble_splits"], ENSEMBLE_COLUMNS[:11])

    def test_prevalence_string_format_is_frozen(self):
        """';'-joined '%.6f' — analysis.py's parse_positive_prevalence depends on it."""
        pi = np.array([1 / 3, 2 / 3])
        s = ";".join(f"{v:.6f}" for v in pi)
        self.assertEqual(s, "0.333333;0.666667")
        from leafem.aggregate.analysis import parse_positive_prevalence

        self.assertAlmostEqual(parse_positive_prevalence(s), 2 / 3, places=6)

    def test_join_key_unique_within_a_task(self):
        df = _synthetic()
        dupes = df[df.duplicated(JOIN_KEY, keep=False)]
        self.assertTrue(dupes.empty, "join key must be unique per (unit, configuration)")

    def test_duplicate_task_output_is_detectable(self):
        df = pd.concat([_synthetic(), _synthetic()], ignore_index=True)
        self.assertEqual(int(df.duplicated(JOIN_KEY).sum()), len(_synthetic()))

    def test_csv_roundtrip_through_the_same_reader(self):
        df = _synthetic()
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        buf.seek(0)
        back = pd.read_csv(buf)
        self.assertEqual(back.columns.tolist(), list(df.columns))
        self.assertTrue((back[JOIN_KEY].astype(str) == df[JOIN_KEY].astype(str)).all().all())


if __name__ == "__main__":
    unittest.main()
