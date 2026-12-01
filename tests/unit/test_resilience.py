"""P1-02 / P1-03 (W1): a task should not lose work it already did.

The runner accumulates every unit's rows and writes one CSV after the loop.  Two consequences,
both measured against upstream's surviving output in Phase 1 (errata P1-02, P1-03):

* one unit raising (e.g. `synthetic_draw` overflowing on an extreme prevalence, D-02) discards
  every *completed* unit in that task — which is why some array indices wrote nothing;
* a cancel or a node eviction discards everything not yet written, up to the whole task.

The tests here are two-sided, because the identity property is the thing that makes the fix safe
to land: with the switches off, the frozen failure mode must still be reachable — `paper-frozen`
tables came from tasks that happened not to raise.
"""

from __future__ import annotations

import glob
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

from leafem import fixes  # noqa: E402
from leafem.experiment import resilience  # noqa: E402


def fake_units(n_fail_at: int | None = 2):
    """A stand-in for run_single_unit: two rows per unit, and an optional raise."""
    calls = {"n": 0}

    def run_single_unit(**kwargs):
        calls["n"] += 1
        if n_fail_at is not None and calls["n"] == n_fail_at:
            raise ValueError(f"synthetic_draw overflow on unit {calls['n']}")
        return [{"dataset": kwargs["dta_name"], "seed": kwargs["seed"],
                 "unit": calls["n"], "AE": 0.01 * calls["n"]},
                {"dataset": kwargs["dta_name"], "seed": kwargs["seed"],
                 "unit": calls["n"], "AE": 0.02 * calls["n"]}]

    return run_single_unit, calls


def loop(guarded, n_units: int = 5):
    for i in range(n_units):
        guarded(dta_name="bike", seed=4711, dt_ratio=[0.5, 0.5], train_distr=[0.5, 0.5],
                test_distr=[0.5, 0.5])


class TestFrozenDefault(unittest.TestCase):
    def test_guard_is_the_identity_and_no_sink_opens(self):
        fn, _ = fake_units()
        with fixes.active(None):
            self.assertIs(resilience.guard_unit(fn), fn)
            with tempfile.TemporaryDirectory() as tmp:
                self.assertIsNone(resilience.begin_task(0, tmp))
                self.assertEqual(list(pathlib.Path(tmp).iterdir()), [],
                                 "a frozen run must not create a partial file at all")

    def test_the_raise_still_kills_the_task(self):
        """Upstream's failure mode must remain reachable, or the frozen baseline is a lie."""
        fn, _ = fake_units(n_fail_at=2)
        with fixes.active(None):
            guarded = resilience.guard_unit(fn)
            with self.assertRaises(ValueError):
                loop(guarded, n_units=3)


class TestP1_03IsolatesARaisingUnit(unittest.TestCase):
    def test_unit_exception_is_isolated_and_recorded(self):
        fn, calls = fake_units(n_fail_at=2)
        with tempfile.TemporaryDirectory() as tmp, fixes.active(["P1-03"]):
            guarded = resilience.guard_unit(fn)
            sink = resilience.begin_task(7, tmp)
            try:
                loop(guarded, n_units=4)                    # must not raise
            finally:
                resilience.finish_task()
            self.assertEqual(calls["n"], 4)                 # the loop continued past the failure
            self.assertEqual(len(sink.failures), 1)
            self.assertEqual(sink.failures[0]["error"], "ValueError")
            self.assertIn("overflow", sink.failures[0]["message"])
            sidecar = pathlib.Path(glob.glob(str(pathlib.Path(tmp) / "*.failures.json"))[0])
            self.assertIn("unit", sidecar.read_text(encoding="utf-8"))


class TestP1_02BoundsLoss(unittest.TestCase):
    def test_chunked_flush_bounds_loss(self):
        fn, _ = fake_units(n_fail_at=None)
        with tempfile.TemporaryDirectory() as tmp, fixes.active(["P1-02"]):
            guarded = resilience.guard_unit(fn)
            sink = resilience.begin_task(3, tmp)
            sink.flush_every = 2
            loop(guarded, n_units=5)
            partial = sink.partial_path
            self.assertTrue(partial.exists(),
                            "five units done with flush_every=2 and nothing on disk")
            rows = partial.read_text(encoding="utf-8").strip().splitlines()
            self.assertGreaterEqual(len(rows), 1 + 4,        # header + at least 4 rows
                                    "the flush must have written completed work, not waited")
            self.assertTrue(partial.name.endswith(resilience.PARTIAL_SUFFIX))
            # The safety property that matters most: the aggregation layer globs *.csv, so a
            # truncated task must be invisible to it.  A partial run is evidence, not an input.
            self.assertEqual(glob.glob(str(pathlib.Path(tmp) / "*.csv")), [])
            self.assertEqual(sink.failures, [])
            resilience.finish_task()
            self.assertFalse(partial.exists(),
                             "no failures and a canonical CSV exist, so the partial must go")

    def test_clean_finish_retires_the_partial_file(self):
        fn, _ = fake_units(n_fail_at=None)
        with tempfile.TemporaryDirectory() as tmp, fixes.active(["P1-02"]):
            guarded = resilience.guard_unit(fn)
            sink = resilience.begin_task(4, tmp)
            sink.flush_every = 1
            loop(guarded, n_units=3)
            partial = sink.partial_path
            self.assertTrue(partial.exists())
            resilience.finish_task()
            self.assertFalse(partial.exists(),
                             "the canonical CSV is the artefact; the partial must not linger "
                             "and be mistaken for a second copy of the same task")


CHILD = r'''
import sys, time
sys.path.insert(0, {src!r})
from leafem.experiment import resilience
sink = resilience.begin_task(9, {tmp!r})
sink.flush_every = 1
guarded = resilience.guard_unit(lambda **kw: [{{"unit": kw["u"], "AE": 0.5}}])
for u in range(200):
    guarded(u=u)
    time.sleep(0.05)
'''


class TestSigtermFlushes(unittest.TestCase):
    def test_sigterm_writes_what_finished(self):
        """SLURM's cancel is SIGTERM first.  Whatever completed must be on disk when we die."""
        with tempfile.TemporaryDirectory() as tmp, fixes.active(["P1-02"]):
            script = CHILD.format(src=str(REPO / "src"), tmp=tmp)
            proc = subprocess.Popen([sys.executable, "-c", script],
                                    env={**os.environ, "LEAFEM_FIXES": "P1-02"},
                                    stderr=subprocess.DEVNULL)
            # Ceilings are wide on purpose. The child imports sklearn off a shared filesystem, and while a cluster
            # array of mine was running (311 concurrent tasks importing this same venv, load average 37 on the
            # session's 4 cpus) that import alone took long enough to blow a 20 s budget and turn the suite red for
            # an entirely environmental reason. What this test claims is that SIGTERM flushes finished work and the
            # process exits non-zero -- not that startup is fast. Isolated runtime of this whole module is ~3 s, so
            # these ceilings still leave an order of magnitude of headroom over the real cost.
            deadline = time.time() + 120
            partials = []
            while time.time() < deadline and not partials:
                partials = glob.glob(str(pathlib.Path(tmp) / f"*{resilience.PARTIAL_SUFFIX}"))
                time.sleep(0.1)
            self.assertTrue(partials, "child never flushed anything")
            partial_file = pathlib.Path(partials[0])
            before = len(partial_file.read_text().strip().splitlines())
            os.kill(proc.pid, signal.SIGTERM)
            proc.wait(timeout=180)
            after = len(partial_file.read_text().strip().splitlines())
            self.assertGreaterEqual(after, before,
                                    "SIGTERM handler ran but wrote no more of the finished work")
            self.assertNotEqual(proc.returncode, 0, "a cancelled job must not report success")


if __name__ == "__main__":
    unittest.main()
