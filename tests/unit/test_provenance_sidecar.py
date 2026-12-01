"""Issue **E-03** — every run must arrive with its own provenance, or it is unverifiable.

Upstream's CSVs carry no git sha, no environment, no argv: 20 directories of numbers with
no way to say what made them (that absence is what R-STEP-0 had to reconstruct, twice).
The ported launcher writes a `run_manifest.json` sidecar instead, and this test is what
keeps the sidecar honest — including the claim in `docs/env_lock.json`, which is checked
here against the live interpreter rather than against somebody's memory.
"""

from __future__ import annotations

import json
import os
import pathlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from leafem import fixes  # noqa: E402
from leafem import provenance as P  # noqa: E402


class TestRunManifest(unittest.TestCase):
    def test_run_manifest_records_the_provenance_triple(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            (out / "tree_matrix_task_0.csv").write_text("dataset\nbike\n", encoding="utf-8")
            m = P.run_manifest(out, "leafem.experiment.runner_matrix",
                               ["--seeds", "42", "--trees", "qeb"], extra={"units": 1})
            self.assertEqual(m["runner"], "leafem.experiment.runner_matrix")
            self.assertEqual(m["runner_version"], "paper-frozen")
            self.assertEqual(m["argv"], ["--seeds", "42", "--trees", "qeb"])
            self.assertEqual(m["n_csv"], 1, "must count what it claims to have produced")
            self.assertEqual(m["units"], 1, "extra= must survive")
            self.assertEqual(m["env_hash"], P.env_hash())
            sidecar = out / "run_manifest.json"
            self.assertTrue(sidecar.is_file())
            self.assertEqual(json.loads(sidecar.read_text())["env_hash"], m["env_hash"])

    def test_env_hash_matches_the_documented_lock(self):
        """docs/env_lock.json is a claim about this interpreter, so verify it here."""
        lock = REPO / "docs" / "env_lock.json"
        if not lock.is_file():
            self.skipTest("no docs/env_lock.json yet (scripts/checksums.py env)")
        documented = json.loads(lock.read_text())
        self.assertEqual(
            documented["env_hash"], P.env_hash(),
            "the lockfile drifted from the interpreter that is actually running — "
            "rerun `python scripts/checksums.py env` and re-run the ladder",
        )

    def test_data_checksums_roundtrip(self):
        """`check` must accept what `write` produced, and reject a mutated entry."""
        manifest = REPO / "results" / "data_checksums.sha256"
        if not manifest.is_file():
            self.skipTest("no data checksum registry")
        report = P.check_data_checksums(manifest)
        self.assertTrue(report["ok"], msg=str(report["mismatch"]))
        self.assertEqual(report["missing"], [])
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.sha256"
            lines = manifest.read_text().splitlines()
            head, first, *rest = lines
            digest, name = first.split(None, 1)
            flipped = ("%x" % (int(digest[-1], 16) ^ 1)) + ""
            bad.write_text(
                "\n".join([head, f"{digest[:-1]}{flipped}  {name}"] + rest) + "\n",
                encoding="utf-8",
            )
            broken = P.check_data_checksums(bad)
            self.assertFalse(broken["ok"])
            self.assertEqual(broken["missing"], [], "one entry corrupted, none lost")
            self.assertEqual(broken["mismatch"], [name.strip()])

    def test_float_repr_policy_is_what_the_ladder_assumes(self):
        """The tolerance ladder compares prevalence strings; that only works because of
        the print format recorded here — if the runner starts writing more digits, the
        exact-string comparison becomes stricter than intended and this says so."""
        policy = P.float_repr_policy()
        self.assertIn("%.6f", policy)
        sys.path.insert(0, str(REPO / "scripts"))
        import ladder

        self.assertEqual(ladder.ESTIMATOR_ATOL.get("kdey"), 1e-4)
        self.assertNotIn("leaf_em", ladder.ESTIMATOR_ATOL,
                         msg="a loosened tolerance for the paper's own estimator — every "
                             "leaf_em row is bit-exact (docs/provenance.md §4)")



class TestE05E06RecordTheRunShape(unittest.TestCase):
    """E-05/E-06 (W1): a results directory that does not say how it was produced cannot be
    compared to anything — the thread-count finding (docs/P.md §4) and the ensemble
    coverage finding (E-06) were both reconstructed from launcher scripts and file dates, because
    nothing in the artefacts said so."""

    def test_thread_state_names_the_pinning_or_its_absence(self):
        # Nothing set except one: not a pin.  Upstream's launcher is this case — it set no
        # variables at all and inherited 2 threads from --cpus-per-task=2, which is what moved
        # the digits in docs/provenance.md §4.
        with mock.patch.dict(os.environ, {}, clear=True):
            os.environ["OMP_NUM_THREADS"] = "1"
            st = P.thread_state()
        self.assertEqual(st["omp_num_threads"], "1")
        self.assertFalse(st["fully_pinned"], "one variable set is not a pin")
        # OpenBLAS/MKL still take their default from --cpus-per-task: this is precisely the
        # half-pinned shape that E-05 turned into digit differences against upstream.
        self.assertEqual(st["pinned_vars"], ["OMP_NUM_THREADS"])
        self.assertFalse(st["unpinned"])

        with mock.patch.dict(os.environ, {v: "1" for v in P.THREAD_VARS}, clear=True):
            st = P.thread_state()
        self.assertTrue(st["fully_pinned"])
        self.assertFalse(st["unpinned"])

        with mock.patch.dict(os.environ, {}, clear=True):
            st = P.thread_state()
        self.assertTrue(st["unpinned"], "an unpinned environment is exactly what E-05 is about")
        self.assertIsNone(st["slurm_cpus_per_task"])

    def test_array_state_catches_both_published_misuses(self):
        base = {"SLURM_ARRAY_TASK_ID": "0", "SLURM_ARRAY_TASK_MAX": "399"}
        with mock.patch.dict(os.environ, base, clear=False):
            # The single runner's launch: 400 array indices, 399 units per task ⇒ overlap.
            st = P.array_state(["--array=0-399", "--n-tasks", "399"])
            self.assertEqual(st["array_vs_n_tasks"], "overlap-or-gap")
            self.assertLess(st["coverage_of_design"], 1.0)
            # The ensemble launch: 4,000 indices for a 30,000-unit design ⇒ mostly never run.
            with mock.patch.dict(os.environ, {"SLURM_ARRAY_TASK_MAX": "3999"}):
                st = P.array_state(["--n-tasks", "30000"])
        self.assertEqual(st["array_vs_n_tasks"], "incomplete-array")
        self.assertAlmostEqual(st["coverage_of_design"], 4000 / 30000, places=4)
        self.assertIn("P0-01", st["warning"])
        with mock.patch.dict(os.environ, {"SLURM_ARRAY_TASK_ID": "0",
                                          "SLURM_ARRAY_TASK_MAX": "397"}, clear=False):
            st = P.array_state(["--n-tasks", "398"])
            self.assertEqual(st["array_vs_n_tasks"], "match")
            self.assertNotIn("warning", st)
        with mock.patch.dict(os.environ, {}, clear=True):
            st = P.array_state([])                      # a local run: nothing to declare
            self.assertNotIn("array_vs_n_tasks", st)

    def test_the_manifest_carries_both(self):
        with tempfile.TemporaryDirectory() as d:
            m = P.run_manifest(d, runner="test", argv=["--n-tasks", "2"])
        self.assertIn("threads", m)
        self.assertIn("array", m)
        self.assertEqual(m["fixes"], "none", "a default run must announce itself as frozen")

    def test_the_runner_writes_it_through_a_declared_seam(self):
        """The sidecar comes from the runner itself, not from a wrapper we control — otherwise a
        run launched straight from SLURM has no provenance at all."""
        runner = (REPO / "src/leafem/experiment/runner_matrix.py").read_text(encoding="utf-8")
        self.assertIn("_resilience.write_provenance(out_path, sys.argv)", runner)
        table = (REPO / "scripts/port_engine.py").read_text(encoding="utf-8")
        self.assertIn("E-05/E-06", table)
        from leafem.experiment import resilience
        with tempfile.TemporaryDirectory() as d:
            target = pathlib.Path(d) / "tree_matrix_task_0_x.csv"
            target.write_text("dataset\n")
            with fixes.active(None):
                resilience.write_provenance(target, ["--n-tasks", "2"])
            self.assertFalse((pathlib.Path(d) / "run_manifest.json").exists(),
                             "with the switches off the file set must be exactly frozen's")
            with fixes.active(["E-05"]):
                resilience.write_provenance(target, ["--n-tasks", "2"])
            self.assertTrue((pathlib.Path(d) / "run_manifest.json").exists())


if __name__ == "__main__":
    unittest.main()


class TestThreadEnvelopeIsTheToleranceSource(unittest.TestCase):
    """E-05 — the ladder's per-estimator budgets come from measured arithmetic, not taste.

    Upstream ran with two threads per task (`--cpus-per-task=2`, no thread variables); this
    repo pins one.  Whatever difference that leaves is the BLAS reduction order, and
    `scripts/thread_probe.py --envelope` measures it per estimator.  The gate is only honest
    if the ladder actually reads the measurement, which is what the plumbing test below
    forces; the file test asserts the *shape* of the measurement — zero for the estimators
    whose matrices are too small for reduction order to matter, nonzero for the three where
    the ACC adjustment divides by (p_k − q_k) or a density is fitted.
    """

    def test_ladder_reads_the_envelope_when_present(self):
        import json as _json
        import os as _os
        import tempfile

        import numpy as _np
        import pandas as _pd

        sys.path.insert(0, str(REPO / "scripts"))
        import ladder

        payload = {"spread": {"kdey": {"AE": 1e-5, "RAE": 4e-4, "NKLD": 5e-5},
                              "leaf_em": {"AE": 0.0, "RAE": 0.0, "NKLD": 0.0}}}
        with tempfile.TemporaryDirectory() as td:
            f = _os.path.join(td, "env.json")
            with open(f, "w") as fh:
                _json.dump(payload, fh)
            old, ladder._ENVELOPE_CACHE = ladder._ENVELOPE_CACHE, None
            oldenv = _os.environ.get("LEAFEM_THREAD_ENVELOPE")
            _os.environ["LEAFEM_THREAD_ENVELOPE"] = f
            try:
                joined = _pd.DataFrame({"estimator": ["kdey", "leaf_em", "sld"]})
                tol = ladder._row_tol(joined, "AE", 1e-10)
                self.assertAlmostEqual(tol[0], 2.0 * 1e-5, places=18)
                self.assertAlmostEqual(tol[1], 1e-10, places=18)
                self.assertAlmostEqual(tol[2], 1e-10, places=18)
                rae = ladder._row_tol(joined, "RAE", 1e-10)
                self.assertAlmostEqual(rae[0], 2.0 * 4e-4, places=18)
                prov = ladder._tolerance_provenance("AE")
                self.assertEqual(prov["envelope"].get("kdey"), 1e-5)
            finally:
                ladder._ENVELOPE_CACHE = old
                if oldenv is None:
                    _os.environ.pop("LEAFEM_THREAD_ENVELOPE", None)
                else:
                    _os.environ["LEAFEM_THREAD_ENVELOPE"] = oldenv

    @unittest.skipUnless((REPO / "results" / "thread_envelope.json").is_file(),
                         "run scripts/thread_probe.py --envelope (or cluster/"
                         "thread_envelope.slurm) first")
    def test_the_measured_envelope_has_the_expected_shape(self):
        import json as _json

        payload = _json.loads((REPO / "results" / "thread_envelope.json").read_text())
        spread = payload["spread"]
        self.assertEqual(payload["threads"], [1, 2],
                         "the envelope must compare this repo's pinned 1 thread against "
                         "upstream's 2, anything else measures a different question")
        for est in ("leaf_em", "sld", "sld_ts"):
            if est in spread:
                self.assertEqual(
                    spread[est].get("pred_prevalence", 0.0), 0.0,
                    f"{est}'s printed prevalence moved with the thread count while its AE did "
                    "not: the print is no longer a pure function of the solve",
                )
                self.assertEqual(
                    spread[est]["AE"], 0.0,
                    f"{est} is no longer thread-invariant: the matrices in that path grew, "
                    "so the tolerance for it must be re-derived and E-05 restated",
                )
        for est in ("acc", "pacc", "kdey"):
            if est in spread:
                self.assertGreater(spread[est]["AE"], 0.0,
                                   f"{est} measured insensitive to threads; that contradicts "
                                   "the 1-ulp amplification story in E-05 — re-measure before "
                                   "tightening any tolerance")
                # An envelope whose spreads are O(1) is not a measurement of reduction order,
                # it is units compared against each other (the scratch-file race of the first
                # version).  Such a file would make every rung pass vacuously.
                # The ceiling is set by the failure mode, not by the physics: the scratch-file
                # race of the first version produced spreads of 0.4–1.5 per estimator (units
                # compared against *other units*), so anything within two orders of 1.0 is a
                # measurement of reduction order and anything near 1.0 is not.  Measured
                # maximum today: kdey 1.12e-03, on a 4-class unit with an extreme prevalence.
                self.assertLess(spread[est]["AE"], 1e-2,
                                f"{est} spread of {spread[est]['AE']:.2e} is not thread "
                                "sensitivity; the envelope is wrong and the gate is decoration")
        self.assertGreaterEqual(len(payload["units"]), 8,
                                "an envelope over fewer than 8 units does not bound the grid")
