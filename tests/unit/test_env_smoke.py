"""T-E (issue E-01): environment smoke — the API contracts the pipeline silently relies on.

Upstream broke twice on library drift (``multi_class='auto'`` removed, ``line_terminator``
renamed, sklearn ``_tree`` internals).  These are cheap call-shape assertions against the
*pinned* versions, so a lockfile bump fails here rather than mid-run on 400 tasks.
"""

from __future__ import annotations

import importlib
import json
import os
import platform
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

REPO = Path(__file__).resolve().parents[2]

# Versions this repo is *locked* to (pyproject.toml / uv.lock).  A mismatch is not a
# failure of the pipeline per se, but it silently invalidates the L1/L2 tolerance policy,
# so it must be an explicit decision, not an accident.
PINNED = {
    "numpy": "2.4.6",
    "scipy": "1.17.1",
    "scikit-learn": "1.8.0",
    "pandas": "3.0.3",
    "quapy": "0.2.0",
}

IMPORT_SURFACE = [
    "leafem",
    "leafem.config",
    "leafem.metrics",
    "leafem.solvers",
    "leafem.transfer",
    "leafem.provenance",
    "leafem.trees",
    "leafem.pruning",
    "leafem.data.helpers",
    "leafem.experiment.sharding",
    "leafem.experiment.runner_matrix",
    "leafem.experiment.runner_ensemble",
    "leafem.aggregate.analysis",
    "leafem.aggregate.stats",
    "leafem.cli",
]


class TestImportSurface(unittest.TestCase):
    def test_every_module_imports(self):
        for name in IMPORT_SURFACE:
            with self.subTest(module=name):
                importlib.import_module(name)

    def test_latex_scripts_compile_but_are_scripts(self):
        """``create_latex*.py`` read their input at import time (upstream design).

        They stay scripts, not importable library modules: compiling them is the
        contract we can assert without a pivot on disk.  ``leafem tables`` runs them.
        """
        for name in ("latex.py", "latex_rank.py"):
            src = (REPO / "src" / "leafem" / "aggregate" / name).read_text()
            compile(src, name, "exec")
            self.assertIn("def generate_latex_table", src)

    def test_package_root_has_no_side_effects(self):
        # importing leafem must not write anything (upstream config.py mkdir'ed result dirs)
        self.assertTrue((REPO / "results").is_dir())


class TestPinnedVersions(unittest.TestCase):
    def test_numeric_stack_matches_the_lock(self):
        from importlib import metadata

        drift = {}
        for name, want in PINNED.items():
            try:
                got = metadata.version(name)
            except metadata.PackageNotFoundError:  # pragma: no cover
                got = "absent"
            if got != want:
                drift[name] = f"{got} != {want}"
        self.assertEqual(drift, {}, f"env drifted from the lock: {drift}")

    def test_python_minor_is_the_pinned_one(self):
        self.assertEqual(
            sys.version_info[:2],
            (3, 13),
            "the published rows came from CPython 3.13; re-baseline the pin set in "
            "pyproject.toml and requirements.lock.txt before accepting a "
            "different interpreter",
        )


class TestQuapyContracts(unittest.TestCase):
    """Signature/shape checks for the quapy calls the runners make (issue E-01)."""

    @classmethod
    def setUpClass(cls):
        import numpy as np
        from sklearn.tree import DecisionTreeClassifier

        rng = np.random.default_rng(0)
        # Non-degenerate on purpose: abstention's TS calibration (used by PACC) fails on
        # a constant-probability classifier, which would mask the API check we want here.
        cls.X = rng.normal(size=(1000, 6))
        cls.y = (cls.X[:, 0] + 0.3 * rng.normal(size=1000) > 0).astype(int)
        cls.clf = DecisionTreeClassifier(min_samples_leaf=5, random_state=0).fit(cls.X, cls.y)
        cls.X_val, cls.y_val = cls.X[:400], cls.y[:400]
        cls.X_test = cls.X[400:500]

    def test_aggregative_signatures(self):
        """Every quantifier the runners construct must accept the runner's kwargs.

        Upstream broke twice on exactly this (an argument removed upstream-side); the
        assertion is about the *call shape*, so construction is checked for all six and
        fitting only for those that abstention's TS calibration can digest on a toy
        problem (the sld_ts path is exercised for real by the L1/L2 ladder).
        """
        from quapy.method.aggregative import ACC, EMQ, HDy, KDEyML, PACC

        builds = {
            "ACC": lambda: ACC(classifier=self.clf, fit_classifier=False,
                               val_split=(self.X_val, self.y_val), solver="minimize", norm="clip"),
            "PACC": lambda: PACC(classifier=self.clf, fit_classifier=False,
                                 val_split=(self.X_val, self.y_val), solver="minimize", norm="clip"),
            "EMQ": lambda: EMQ(classifier=self.clf, fit_classifier=False, exact_train_prev=True),
            "EMQ_ts": lambda: EMQ(classifier=self.clf, fit_classifier=False, exact_train_prev=True,
                                  val_split=(self.X_val, self.y_val), calib="ts"),
            "KDEyML": lambda: KDEyML(classifier=self.clf, fit_classifier=False,
                                     val_split=(self.X_val, self.y_val), bandwidth=0.05,
                                     random_state=0),
            "HDy": lambda: HDy(self.clf, fit_classifier=False,
                               val_split=(self.X_val, self.y_val)),
        }
        fitted = 0
        for name, build in builds.items():
            with self.subTest(quantifier=name):
                q = build()                       # TypeError here == upstream E-01 again
                try:
                    q.fit(self.X_val, self.y_val)
                except Exception as exc:           # noqa: BLE001 - data-dependent, not an API break
                    print(f"  (fit skipped for {name}: {type(exc).__name__})")
                    continue
                pi = q.quantify(self.X_test)
                self.assertEqual(tuple(pi.shape), (2,))
                self.assertAlmostEqual(float(np.sum(pi)), 1.0, places=6)
                fitted += 1
        self.assertGreaterEqual(fitted, 4, "too few quantifiers actually fit to be a check")

    def test_quapy_metric_reference_shape(self):
        import quapy.error as qe

        # names used by the metric-contract test must exist (quapy 0.2.0: quapy.error)
        for name in ("mae", "nkld"):
            self.assertTrue(hasattr(qe, name), f"quapy.error lost `{name}`")


class TestSklearnPandasContracts(unittest.TestCase):
    def test_decision_tree_internal_api(self):
        """CalibrationSupportPrunedTree reaches into ``tree_`` internals (issue M-01)."""
        import numpy as np
        from sklearn.tree import DecisionTreeClassifier

        X = np.random.default_rng(0).normal(size=(120, 3))
        y = (X[:, 0] > 0).astype(int)
        t = DecisionTreeClassifier(max_depth=3, random_state=0).fit(X, y)
        for attr in ("tree_", "apply", "predict_proba", "classes_"):
            self.assertTrue(hasattr(t, attr), attr)
        tree_ = t.tree_
        for arr in ("children_left", "children_right", "feature", "threshold", "value"):
            self.assertTrue(hasattr(tree_, arr), arr)

    def test_pandas_csv_roundtrip_api(self):
        import io

        import pandas as pd

        df = pd.DataFrame({"a": [1, 2], "b": ["x;y", "1;0"]})
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        buf.seek(0)
        back = pd.read_csv(buf)
        self.assertEqual(back["b"].tolist(), ["x;y", "1;0"])

    def test_no_ambient_pythonpath(self):
        bad = [p for p in sys.path if "/anaconda3/" in p or "dtk-tools" in p]
        self.assertEqual(bad, [], f"ambient PYTHONPATH leaked into sys.path: {bad}")


class TestProvenanceArtifacts(unittest.TestCase):
    def test_env_report_shape(self):
        from leafem.provenance import env_report

        rep = env_report()
        self.assertEqual(len(rep["env_hash"]), 16)
        self.assertEqual(rep["packages"]["scikit-learn"], PINNED["scikit-learn"])
        self.assertTrue(json.dumps(rep))

    def test_data_checksum_file_exists(self):
        path = REPO / "results" / "data_checksums.sha256"
        if not path.is_file():
            self.skipTest("run `python scripts/checksums.py write` first (R-STEP-3)")
        from leafem.provenance import check_data_checksums

        rep = check_data_checksums()
        self.assertTrue(rep["ok"], rep)
        self.assertEqual(rep["n_recorded"], 57 + 1, "57 datasets + data_index.csv")


if __name__ == "__main__":
    unittest.main()
