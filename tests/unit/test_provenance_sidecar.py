"""Issue **E-03** — every run must arrive with its own provenance, or it is unverifiable.

Upstream's CSVs carry no git sha, no environment, no argv: 20 directories of numbers with
no way to say what made them.  The ported launcher writes a `run_manifest.json` sidecar
instead, and this test keeps the sidecar honest — every field is checked against the live
interpreter and the live source, not against somebody's memory.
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
                             "leaf_em row is bit-exact")



class TestE05E06RecordTheRunShape(unittest.TestCase):
    """E-05/E-06: a results directory that does not say how it was produced cannot be
    compared to anything.  Both findings — the BLAS thread count that moved the last
    decimals, and the array size that never covered the design — had to be reconstructed
    from launcher scripts and file dates, because nothing in the artefacts said so."""

    def test_thread_state_names_the_pinning_or_its_absence(self):
        # Nothing set except one: not a pin.  Upstream's launcher is this case — it set no
        # variables at all and inherited 2 threads from --cpus-per-task=2, which is what moved
        # the last digits.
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
    the ladder reads the measurement rather than a hand-picked number, which is what the
    plumbing test below forces: it points `LEAFEM_THREAD_ENVELOPE` at a synthetic envelope
    and checks that the budgets follow it.  To use a measured envelope of your own instead
    of the declared per-estimator policy, produce one with
    `python scripts/thread_probe.py --envelope` and point `LEAFEM_THREAD_ENVELOPE` at it.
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
