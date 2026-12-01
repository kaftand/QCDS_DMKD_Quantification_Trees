"""``configs/protocol.toml`` must say what the arms actually ran, or it must fail.

The design grid lives in ``configs/experiment.toml``, which is generated and parity-tested.
The *recipe* — the flags and the environment that turn a design cell into a number — was not in
any file: it travelled in ``RUNNER_ARGS`` inside SLURM submissions, and ``run_manifest.json``
records positional argv only.  That gap is measurable.  Replaying units of
``results/raw/paper_val40_2026-11-12`` with the runner's own defaults (val-fraction 0.25, trees
qeb qcqb, min-cal [1,5], no LEAFEM_TREE_CRITERION) gives max |Δ n_leaves| = 165 and max |Δ AE| =
0.351 on 168 rows while ``true_prevalence`` stays bit-exact: same cells, different estimates, and
nothing anywhere complains.

So this test reads the recipe out of protocol.toml and re-derives it from the arms' own records
(``arm_params.json``, ``OWNER``, the CSVs).  It is not a
snapshot test of the file: it is the claim "these numbers came from these flags", checked against
the files that were written next to the numbers.  Perturb one value in the TOML and the
corresponding assertion fires — which is the point of ``test_perturbation_is_caught`` here rather
than in a human's review.
"""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "results" / "raw"
PROTOCOL = REPO / "configs" / "protocol.toml"
sys.path.insert(0, str(REPO / "scripts"))

import protocol as P  # noqa: E402


def _load(path: Path = PROTOCOL) -> dict:
    with open(path, "rb") as fh:
        return tomllib.load(fh)


def _records(arm_dir: Path) -> dict | None:
    """What the arm says about itself: arm_params.json if it has one, else its OWNER file.

    Two of the four canonical arms (paper_val40_2026-11-12, qp_prevented_val40_2026-11-11) have
    no OWNER file at all — their provenance is the JSON sidecar the launcher wrote.  The 2026-11-29
    arms have both, and say the same thing.  This function normalises the two shapes so the
    assertions below are one code path.
    """
    sidecar = arm_dir / "arm_params.json"
    if sidecar.is_file():
        d = json.loads(sidecar.read_text(encoding="utf-8"))
        return {"flags": d.get("runner_args", ""),
                "env": dict(d.get("env_flags") or {}),
                "manifest": d.get("manifest"),
                "estimators": d.get("estimators"),
                "bw": (d.get("bandwidth_protocol") or {}).get("selection", ""),
                "source": sidecar.name}
    owner = arm_dir / "OWNER"
    if owner.is_file():
        text = owner.read_text(encoding="utf-8", errors="replace")
        # OWNER wraps: the flags: clause continues on indented lines, and stopping at the first
        # one loses --val-fraction and the whole env list — a truncation that reads as "the arm
        # did not use it".
        flags = ""
        m = re.search(r"^flags:\s*((?:.|\n(?=\s{2,}))*?)(?=\n\S|\n(?=\s*$))", text, re.MULTILINE)
        if m:
            flags = " ".join(m.group(1).split())
        env = dict(re.findall(r"(LEAFEM_[A-Z_]+)=(\S+)", flags + text))
        quapy = re.search(r"quapy[:= ]+\**([0-9.]+)", text)
        pybin = re.search(r"PYTHON_BIN=([^\s,]+)", text)
        return {"flags": flags, "env": env,
                "manifest": None, "estimators": None, "bw": "",
                "quapy": quapy.group(1) if quapy else None,
                "python_bin": pybin.group(1) if pybin else None,
                "source": owner.name}
    return None


def _sample_csv(arm_dir: Path):
    """One unit's CSV, or None.  A unit carries every tree × estimator × min-cal row it computed,
    which is what makes one file enough to attest the arm's emitted set."""
    import csv as _csv
    for f in sorted(arm_dir.glob("tree_matrix_task_*.csv"))[:3]:
        with open(f, newline="", encoding="utf-8") as fh:
            rows = list(_csv.DictReader(fh))
        if rows:
            return rows, f
    return None


class TestProtocolAgreesWithArms(unittest.TestCase):
    """The recipe, value by value, against the file that records it."""

    maxDiff = None

    @classmethod
    def setUpClass(cls):
        if not RAW.is_dir():
            raise unittest.SkipTest("results/raw/ not mounted")
        cls.proto = _load()
        cls.recipe = P.resolved_recipe(cls.proto, {"name": "_", "recipe": "val40"})
        cls.defaults = cls.proto["runner_defaults"]

    # -- the recipe, from the arms that carry arm_params.json --------------------------------
    def test_arm_params_runner_args_carry_every_recipe_flag(self):
        seen = 0
        for name in P.arm_names(self.proto):
            entry = P.arm(self.proto, name)
            if not (RAW / name / "arm_params.json").is_file():
                continue
            rec = _records(RAW / name)
            seen += 1
            r = P.resolved_recipe(self.proto, entry)   # the arm's own overrides, not the block's
            for flag, want in [
                ("--trees", " ".join(r["trees"])),
                ("--min-calibration-samples", " ".join(str(v) for v in r["min_calibration_samples"])),
                ("--val-fraction", f"{float(r['val_fraction']):.2f}"),
                ("--qe-weighting", r["qe_weighting"]),
                ("--qe-min-calibration-support", str(r["qe_min_calibration_support"])),
            ]:
                pat = re.escape(flag) + r"\s+" + re.escape(want)
                self.assertRegex(
                    rec["flags"], pat,
                    f"{name}: {rec['source']} runner_args are {rec['flags']!r}, which does not "
                    f"contain {flag} {want} — protocol.toml says this arm ran it")
            # The same file's structured keys, when it has them — a string match above can be
            # satisfied by an unrelated substring; these cannot.
            side = json.loads((RAW / name / "arm_params.json").read_text())
            for key, want in (("trees", list(r["trees"])),
                              ("min_calibration_samples", list(r["min_calibration_samples"])),
                              ("val_fraction_effective", float(r["val_fraction"]))):
                if key in side:
                    got = side[key]
                    if isinstance(want, float):
                        # sidecars are hand-written enough that 0.40 appears as a float in one
                        # arm and as the string "0.25" in another; compare the numbers.
                        got = float(got)
                    self.assertEqual(got, want,
                                     f"{name}: arm_params.json:{key} is {side[key]!r}, "
                                     f"protocol.toml says {want!r}")
            if side.get("estimators"):
                self.assertEqual(sorted(side["estimators"]), sorted(entry["estimators_emitted"]),
                                 f"{name}: arm_params.json:estimators disagrees with the emitted set")
            for k, v in self.proto["val40"]["env"].items():
                self.assertEqual(
                    rec["env"].get(k), v,
                    f"{name}: {rec['source']} env_flags must carry {k}={v} (protocol.toml says so)")
        self.assertGreaterEqual(seen, 2, "no arm_params.json to check against — nothing was tested")

    def test_owner_flags_carry_every_recipe_flag(self):
        seen = 0
        for name in P.arm_names(self.proto):
            if not (RAW / name / "OWNER").is_file():
                continue
            rec = _records(RAW / name)
            seen += 1
            self.assertRegex(rec["flags"], r"--trees\s+gini qcqb qeb",
                             f"{name}: OWNER flags: line must show the three trees")
            for pat in (r"--min-calibration-samples\s+5", r"--val-fraction\s+0\.40",
                        r"--qe-weighting\s+inverse_train_prevalence",
                        r"--qe-min-calibration-support\s+5"):
                self.assertRegex(rec["flags"], pat, f"{name}: OWNER flags: line lacks {pat}")
            self.assertEqual(rec["env"].get("LEAFEM_TREE_CRITERION"), "degeneracy",
                             f"{name}: OWNER env must show the degeneracy criterion")
            self.assertEqual(rec["env"].get("LEAFEM_TREE_SUPPORT"), "5",
                             f"{name}: OWNER env must show support 5")
        self.assertGreaterEqual(seen, 4, "OWNER files missing — the 2026-11-29 arms are the only ones")

    def test_quapy_pin_matches_the_owner_and_the_interpreter(self):
        for name in P.arm_names(self.proto):
            entry = P.arm(self.proto, name)
            rec = _records(RAW / name) if (RAW / name).is_dir() else None
            if not rec or not rec.get("quapy"):
                continue
            self.assertEqual(entry["quapy_version"], rec["quapy"],
                             f"{name}: protocol says quapy {entry['quapy_version']}, OWNER says "
                             f"{rec['quapy']}")
            if rec.get("python_bin"):
                self.assertEqual(entry.get("interpreter"), rec["python_bin"],
                                 f"{name}: OWNER names {rec['python_bin']} as the interpreter")
        # And the two interpreters really are two environments, or the pin is decoration.
        hashes = {a: P.load and P.arm(self.proto, a).get("env_hash")
                  for a in ("paper_val40_2026-11-12", "msdysedy_paper_val40_full_2026-11-29")}
        self.assertNotEqual(*hashes.values(),
                            f"quapy 0.2.0 and 0.2.3 must not share an env_hash: {hashes}")

    def test_env_hash_matches_the_run_manifest(self):
        seen = 0
        for name in P.arm_names(self.proto):
            man = RAW / name / "run_manifest.json"
            if not man.is_file():
                continue
            entry = P.arm(self.proto, name)
            if "env_hash" not in entry:
                continue
            seen += 1
            self.assertEqual(entry["env_hash"], json.loads(man.read_text())["env_hash"],
                             f"{name}: protocol env_hash must be the arm's own run_manifest value")
        self.assertGreaterEqual(seen, 2)

    def test_manifest_is_the_one_the_arm_ran(self):
        for name in P.arm_names(self.proto):
            if not (RAW / name / "arm_params.json").is_file():
                continue
            entry = P.arm(self.proto, name)
            rec = _records(RAW / name)
            self.assertEqual(entry.get("manifest"), rec["manifest"],
                             f"{name}: protocol manifest must equal arm_params.json:manifest")

    # -- what actually landed in the rows -----------------------------------------------------
    def test_estimators_and_trees_match_the_rows(self):
        seen = 0
        for name in P.arm_names(self.proto):
            if not (RAW / name).is_dir():
                continue
            sample = _sample_csv(RAW / name)
            if not sample:
                continue
            rows, path = sample
            seen += 1
            entry = P.arm(self.proto, name)
            est = sorted({r["estimator"] for r in rows})
            self.assertEqual(
                est, sorted(entry["estimators_emitted"]),
                f"{name}: {path.name} carries estimators {est} but protocol.toml says "
                f"{sorted(entry['estimators_emitted'])} — the emitted set is a fact about the arm, "
                f"not a preference")
            trees = sorted({r["tree"] for r in rows})
            want = sorted(P.resolved_recipe(self.proto, entry).get("trees", self.recipe["trees"]))
            self.assertEqual(trees, want, f"{name}: {path.name} has trees {trees}")
            mcs = sorted({int(r["min_calibration_samples"]) for r in rows})
            self.assertEqual(
                mcs, sorted(int(v) for v in P.resolved_recipe(self.proto, entry)[
                    "min_calibration_samples"]),
                f"{name}: rows carry min_calibration_samples {mcs}")
        self.assertGreaterEqual(seen, 3, "no arm CSVs readable — nothing was tested")

    def test_kdey_in_the_shipped_tables_is_the_tuned_arms(self):
        """The KDEy column must be attributed to the arms that selected a bandwidth per cell."""
        feeders = [n for n in P.arm_names(self.proto)
                   if "kdey" in (P.arm(self.proto, n).get("feeds_shipped_cells") or [])]
        self.assertTrue(feeders, "no arm feeds the shipped kdey column")
        for n in feeders:
            entry = P.arm(self.proto, n)
            self.assertEqual(entry["kdey_bandwidth"], "selected_per_experiment",
                             f"{n} feeds the shipped KDEy column, so it must be a bandwidth-selected "
                             f"arm; protocol.toml says {entry['kdey_bandwidth']!r}")
            rec = _records(RAW / n) if (RAW / n).is_dir() else None
            if rec and rec["bw"]:
                self.assertTrue(rec["bw"].startswith("bag_mae"),
                                f"{n}: arm_params bandwidth_protocol.selection is {rec['bw']!r}")
            sample = _sample_csv(RAW / n) if (RAW / n).is_dir() else None
            if sample:
                rows, path = sample
                self.assertTrue(
                    all(r.get("kde_bw_status") not in (None, "", "fixed") for r in rows),
                    f"{n}: {path.name} kde_bw_status is not a selection status; the shipped KDEy "
                    f"column is supposed to come from a tuned arm")
        # And the arms that do NOT feed it must be the fixed-width ones — i.e. superseded, as
        # protocol.toml claims, rather than silently absent.
        for n in ("paper_val40_2026-11-12", "qp_prevented_val40_2026-11-11"):
            self.assertTrue(P.arm(self.proto, n)["kdey_bandwidth"].startswith("fixed"),
                            f"{n} emits kdey rows at the fixed width; the protocol must say so")

    def test_em_alpha_is_one_and_no_arm_exported_it(self):
        """`--em-alpha 1` is in the recipe, and no arm says it anywhere else.

        The value came from the launcher's default (`EM_ALPHA:-1`), which is why none of the
        arms' own records mention it: the arms inherited it.  That is exactly the kind of
        recipe a reader cannot recover from the measurements, so it is recorded in the
        recipe file — and this test is what stops that record from being an unchecked claim
        or a silently non-uniform one.
        """
        self.assertEqual(self.recipe["em_alpha"], 1.0)
        for name in P.arm_names(self.proto):
            rec = _records(RAW / name) if (RAW / name).is_dir() else None
            if rec:
                self.assertNotIn("EM_ALPHA", rec["env"],
                                 f"{name}: EM_ALPHA appears in this arm's environment, so the recipe is "
                                 f"not the uniform launcher default recorded here")

    def test_inert_variables_stay_out_of_the_recipe(self):
        """Three names are in the arms' records and read by nothing.  They must not come back."""
        inert = set(self.proto["inert"])
        self.assertTrue({"LEAFEM_N_BINS", "LEAFEM_EM_ITERS"} <= inert)
        for name in inert:
            self.assertNotIn(name, self.proto["val40"].get("env", {}),
                             f"{name} is in [inert] AND in [recipe.env]: it cannot be both.  It is "
                             f"read by nothing in src/, so putting it in a command line is how a "
                             f"reader ends up believing a knob was turned")
        read = set()
        for py in (REPO / "src").rglob("*.py"):
            read |= set(re.findall(r'os\.environ\.get\(\s*"(LEAFEM_[A-Z_]+)"', py.read_text(
                encoding="utf-8", errors="replace")))
        self.assertFalse(inert & read, f"[inert] names that are actually read: {inert & read}")

    def test_recipe_is_not_the_runner_defaults(self):
        """The whole reason this file exists: if these agree, the file has stopped recording."""
        for key in ("val_fraction", "min_calibration_samples", "qe_weighting",
                    "qe_min_calibration_support"):
            self.assertNotEqual(self.recipe[key], self.defaults[key],
                                f"[recipe].{key} now equals the runner default ({self.defaults[key]}). "
                                f"Either the arms changed — regenerate this file from their records — "
                                f"or someone 'fixed' the config to match the code, which is the bug "
                                f"this file exists to prevent")
        self.assertTrue(self.proto["val40"]["env"], "the degeneracy env is the recipe's other half")
        self.assertNotIn("LEAFEM_TREE_CRITERION", self.defaults.get("env", {}),
                         "the runner has no criterion default; recording one here would hide that")

    def test_every_shipped_estimator_has_an_arm_that_feeds_it(self):
        """No column of a shipped table may be orphaned — that is how a recipe goes stale."""
        src = (REPO / "scripts" / "build_merged_paper_tables.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        est_lists = {}
        arms_map = None
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and t.id == "EST":
                        est_lists = {k.value: [e.value for e in v.elts]
                                     for k, v in zip(node.value.keys, node.value.values)}
                    if isinstance(t, ast.Name) and t.id == "ARMS":
                        arms_map = node.value
        self.assertTrue(est_lists and arms_map is not None, "builder's EST/ARMS are unparseable")
        shipped = set(est_lists["binary"]) | set(est_lists["multiclass"])
        fed: set[str] = set()
        named_arms: set[str] = set()
        for node in ast.walk(arms_map):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                    and node.value.endswith(("2026-11-11", "2026-11-12", "2026-11-13", "2026-11-29")):
                named_arms.add(node.value)
        for n in named_arms:
            self.assertIn(n, P.arm_names(self.proto),
                          f"{n} feeds a shipped table but protocol.toml does not describe it")
            fed |= set(P.arm(self.proto, n).get("feeds_shipped_cells") or [])
        self.assertFalse(shipped - fed - {"dys"},
                         f"shipped estimators no arm feeds: {shipped - fed - {'dys'}}")

    # -- the config cannot drift silently -----------------------------------------------------
    def test_perturbation_is_caught(self):
        """Proof the file is load-bearing: change one value, watch the check fire.

        0.25 is the runner's default val-fraction — the exact value that makes a replay compute
        the wrong thing while the splits still match, which is the failure this whole file is
        about.  If this test passes, a typo in protocol.toml cannot survive the suite.
        """
        import tempfile

        text = PROTOCOL.read_text(encoding="utf-8").replace("val_fraction = 0.40",
                                                            "val_fraction = 0.25", 1)
        self.assertIn("val_fraction = 0.25", text, "the string the test perturbs has moved")
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "protocol.toml"
            bad.write_text(text, encoding="utf-8")
            proto = _load(bad)
            entry = P.arm(proto, "paper_val40_2026-11-12")
            rec = _records(RAW / "paper_val40_2026-11-12")
            perturbed = float(P.resolved_recipe(proto, entry)["val_fraction"])
            self.assertEqual(perturbed, 0.25)
            self.assertIn("--val-fraction 0.40", rec["flags"],
                          "the arm's own record still says 0.40 — that is the authority, and the "
                          "perturbed file is the error")
            # The same assertion test_arm_params_runner_args_carry_every_recipe_flag makes, run
            # against the perturbed value: it must fail.  This is the drift gate, demonstrated.
            with self.assertRaises(AssertionError):
                self.assertRegex(rec["flags"], re.escape("--val-fraction") + r"\s+"
                                 + re.escape(f"{perturbed:.2f}"))
            # ... and the ladder refuses rather than computing, in both directions: a caller who
            # asks for the arm's real 0.40 now conflicts with a protocol that claims 0.25.
            self.assertTrue(P.conflicts(proto, entry, {"val_fraction": 0.40}),
                            "the gate must fire on the caller side too")

    def test_ladder_refuses_without_the_protocol_or_against_it(self):
        """The refusal is the deliverable, so it is tested rather than only written.

        In-process, because every case must stop before the runner is reached: cmd_golden returns
        2 without loading a dataset, which is exactly the property under test and costs no compute.
        """
        import importlib.util
        spec = importlib.util.spec_from_file_location("ladder_under_test",
                                                      REPO / "scripts" / "ladder.py")
        ladder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ladder)
        from argparse import Namespace

        def args(**over):
            a = Namespace(raw_dir=str(RAW / "paper_val40_2026-11-12"), n=1, units=["adult,4711,0,0,0"],
                          seeds=None, jobs=1, atol=1e-10, out="/tmp/protocol_gate_never_written.csv",
                          trees=None, estimators=None, write=False,
                          protocol=str(PROTOCOL), arm=None, allow_no_protocol=False,
                          val_fraction=None, min_calibration_samples=None, qe_weighting=None,
                          qe_min_calibration_support=None, em_alpha=None)
            for k, v in over.items():
                setattr(a, k, v)
            return a

        cases = {
            "protocol file missing": args(protocol=str(REPO / "configs" / "nope.toml")),
            "raw dir names no arm": args(raw_dir=str(RAW / "some_future_arm")),
            "unknown --arm": args(arm="no_such_arm_2026-13-13"),
            "caller val-fraction": args(val_fraction=0.25),
            "caller trees outside the arm": args(trees=["gini", "lr", "qeb", "qcqb"]),
            "caller min-cal sweep": args(min_calibration_samples=[1, 5]),
            "caller qe weighting": args(qe_weighting="none"),
            "caller qe support": args(qe_min_calibration_support=0),
            "caller em-alpha": args(em_alpha=0.5),
            "arm the port cannot replay": args(arm="msdysedy_paper_val40_full_2026-11-29"),
            "arm that names no recipe": args(arm="L4_full_2026-10-16"),
            "arm with unrequestable columns": args(arm="L4_full_2026-10-16"),
        }
        import io
        from contextlib import redirect_stderr, redirect_stdout
        for what, a in cases.items():
            err, out = io.StringIO(), io.StringIO()
            with redirect_stderr(err), redirect_stdout(out):
                rc = ladder.cmd_golden(a)
            self.assertEqual(rc, 2, f"{what}: expected refusal (2), got {rc}")
            self.assertIn("REFUSING TO COMPUTE", err.getvalue(), what)
            self.assertNotIn("selected ", out.getvalue(),
                             f"{what}: refused after selecting units — too late to be a gate")

    def test_ladder_exit_code_reaches_the_shell(self):
        """One subprocess case, so the refusal is an exit status and not just a return value."""
        r = subprocess.run(
            [sys.executable, str(REPO / "scripts" / "ladder.py"), "golden",
             "--raw-dir", str(RAW / "paper_val40_2026-11-12"),
             "--protocol", str(REPO / "configs" / "nope.toml"),
             "--units", "adult,4711,0,0,0", "--jobs", "1", "--out", "/tmp/never.csv"],
            capture_output=True, text=True, timeout=600, cwd=REPO)
        self.assertEqual(r.returncode, 2, r.stdout[-600:] + r.stderr[-600:])
        self.assertIn("REFUSING TO COMPUTE", r.stderr)

    @unittest.skipUnless(os.environ.get("LEAFEM_RUN_GOLDEN") == "1",
                         "set LEAFEM_RUN_GOLDEN=1: this one computes, ~1 min on one core")
    def test_the_recipe_reproduces_the_arm_it_came_from(self):
        """The point of the whole exercise: with the protocol applied, the rows agree.

        Without it the same four units give max |AE diff| = 0.351 and 160 of 168 rows outside
        tolerance, while true_prevalence stays bit-exact — the numbers recorded in the header
        of configs/protocol.toml, and reproducible by running this comparison yourself:
        the same four units with --allow-no-protocol instead of the arm's recipe.
        """
        r = subprocess.run(
            [sys.executable, str(REPO / "scripts" / "ladder.py"), "golden",
             "--raw-dir", str(RAW / "paper_val40_2026-11-12"),
             "--units", "adult,4711,0,0,0", "--jobs", "1", "--trees", "qeb",
             "--out", str(REPO / "results" / "work" / "protocol_gate.csv")],
            capture_output=True, text=True, timeout=3600, cwd=REPO)
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-1500:])
        self.assertIn("arm paper_val40_2026-11-12", r.stdout)
        self.assertIn("LEAFEM_TREE_CRITERION=degeneracy", r.stdout)
        # Measured on the same unit with the runner's defaults instead of this recipe:
        # n_leaves off by 165, AE off by 0.351, 160/168 rows over tolerance.
        ae = re.search(r"^   AE\s+bit_exact=\w+ +max_abs_diff=([0-9.e+-]+) +within_atol=(\w+)",
                       r.stdout, re.MULTILINE)
        self.assertTrue(ae, "no AE line: " + r.stdout[-1200:])
        self.assertEqual(ae.group(2), "True", "AE is outside tolerance against the shipped arm")
        self.assertLess(float(ae.group(1)), 1e-12,
                        f"AE differs by {ae.group(1)}; the recipe should reproduce this arm to "
                        f"float noise (measured: 7.7e-17)")
        self.assertIn("n_leaves_retained    bit_exact=True", r.stdout,
                      "the trees themselves differ — that is the tree recipe, not the estimator")
        self.assertIn("pred_prevalence      bit_exact=True", r.stdout)


if __name__ == "__main__":
    unittest.main()
