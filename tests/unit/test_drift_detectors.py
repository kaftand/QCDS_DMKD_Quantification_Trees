"""Drift detectors: the docs and the manifest must not drift from the code.

Two claims this repo makes are trivially falsifiable and would rot silently otherwise:

1. *the frozen engine is the engine the goldens were pinned on.*  ``PORT_MANIFEST.json``
   records a sha256 per ported file; if somebody edits ``_frozen/*.py`` by hand (instead of
   adding a declared rewrite) the hash here moves and this test fails before the L0 suite
   can be "fixed" by re-pinning a golden.
2. *every issue in the plan's §8 register is accounted for.*  The errata and the scope
   declaration are the paper's reproducibility appendix; an ID that appears in the plan and
   in neither document is an unowned bug.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

MANIFEST = REPO / "src" / "leafem" / "PORT_MANIFEST.json"
PLAN = REPO / "REPRODUCTION_PLAN.md"


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestFrozenFileHashes(unittest.TestCase):
    def setUp(self):
        if not MANIFEST.is_file():
            self.skipTest("no PORT_MANIFEST.json (run scripts/port_engine.py)")
        self.manifest = json.loads(MANIFEST.read_text())

    def test_ported_files_match_the_manifest(self):
        """Every ported file is (upstream text + declared rewrites), nothing else.

        Two directions of drift, both silent without this test: *upstream moved* (someone
        edits `quantification_paper/`, or commits — then the sha recorded here no longer
        describes the file it was cut from), and *this checkout was hand-edited* (the
        ported body's sha stops matching, which is how a "quick fix" would sneak past a
        green ladder).
        """
        import subprocess

        upstream = Path(self.manifest["upstream_root"])
        drifted = []
        for entry in self.manifest["files"]:
            dest = REPO / entry["ported"]
            if not dest.is_file():
                drifted.append(f"{entry['ported']}: missing")
                continue
            body = dest.read_text(encoding="utf-8")
            if hashlib.sha256(body.encode("utf-8")).hexdigest() != entry["sha_out"]:
                drifted.append(f"{entry['ported']}: hand-edited (sha_out mismatch)")
                continue
            src = upstream / entry["upstream"]
            if entry["origin"].startswith("git:HEAD"):
                r = subprocess.run(
                    ["git", "--no-optional-locks", "-C", str(upstream), "show",
                     f"HEAD:{entry['upstream']}"],
                    capture_output=True,
                )
                if r.returncode != 0:
                    drifted.append(f"{entry['ported']}: {entry['upstream']} not in HEAD")
                    continue
                text = r.stdout.decode("utf-8")
            elif src.is_file():
                text = src.read_text(encoding="utf-8")
            else:
                drifted.append(f"{entry['ported']}: upstream file vanished")
                continue
            if hashlib.sha256(text.encode("utf-8")).hexdigest() != entry["sha_in"]:
                drifted.append(
                    f"{entry['ported']}: upstream moved since the port "
                    f"({entry['upstream']} @ {entry['origin'].split(',')[0]})"
                )
        self.assertEqual(
            drifted, [],
            "re-cut the ports with `python scripts/port_engine.py`, then re-run the ladder "
            "and the goldens — a re-port is a semantic event, not a chore:\n  "
            + "\n  ".join(drifted),
        )

    def test_frozen_engine_rewrites_carry_only_infra_issue_ids(self):
        """Silence in ``_frozen`` was Phase 1's rule ("only import/path lines may be rewritten").
        Phase 2 lets a frozen file carry a rewrite, but only one whose reason names a registered
        issue the registry calls number-neutral — see
        ``test_port_and_config_parity.test_frozen_engine_rewrites_are_infra_only`` for the rule
        and why it is cut there.  This assertion reads the *manifest*, i.e. what a run records,
        so a stale artefact cannot hide a newer edit.

        The mirror-image risk is the opposite one: the frozen engine drifting so far from verbatim
        that "ported" stops meaning anything, hence the ceiling on the total.
        """
        sys.path.insert(0, str(REPO / "src"))
        from leafem import fixes

        frozen_names = ("tree.py", "tree_variants.py", "solvers.py", "quantifier.py",
                        "estimators.py", "weka_tree.py", "tree_variants_head_2385e40.py")
        bad, total = [], 0
        for e in self.manifest["files"]:
            name = Path(e["ported"]).name
            if name not in frozen_names:
                continue
            total += len(e["rewrites"])
            for rw in e["rewrites"]:
                m = re.match(r"\s*([A-Z]{1,2}-?\d{1,2}[a-z]?)\s*:", rw["reason"])
                fid = m.group(1) if m else None
                # Same rule as test_port_and_config_parity: number-neutral fixes, plus the
                # narrow registry-declared opt_in_frozen_rewrite exception (an experimental
                # API seam that cannot be wrapped because it threads through the builder).
                entry = fixes.REGISTRY.get(fid)
                if entry is None or (entry["numbers_change"]
                                     and not entry.get("opt_in_frozen_rewrite", False)):
                    bad.append(f"{name}: {rw['reason'][:60]!r}")
        self.assertEqual(bad, [], "frozen engine carries a rewrite that is not a registered "
                                  "number-neutral fix:\n  " + "\n  ".join(bad))
        # Ceiling shared with test_port_and_config_parity: M-02 hygiene edits plus the
        # registered W-01 objective-weighting seam.  Keep the two ceilings in step.
        self.assertLessEqual(total, 13,
                             f"{total} rewrites inside the frozen engine — wrap a fix in a clean "
                             "module behind leafem.fixes instead of rewriting the engine")

        # the runners must carry *some* declared rewrites (imports, no jar bootstrap, …)
        rewrites = {Path(e["ported"]).name: len(e["rewrites"]) for e in self.manifest["files"]}
        for name in ("runner_matrix.py", "runner_ensemble.py"):
            self.assertGreaterEqual(rewrites.get(name, 0), 3)

    def test_manifest_records_both_engine_states_explicitly(self):
        """The same upstream path is ported twice, and each copy says which state it is."""
        eng = [e for e in self.manifest["files"]
               if e["upstream"] == "new_experiment/impl/tree_variants.py"]
        self.assertEqual(len(eng), 2, "expected a canonical and a post-paper copy")
        origins = sorted(e["origin"] for e in eng)
        self.assertEqual(len([o for o in origins if o.startswith("worktree (modified vs HEAD")]), 1)
        self.assertEqual(len([o for o in origins if o.startswith("git:HEAD")]), 1)
        self.assertEqual(
            [Path(e["ported"]).name for e in eng if e["origin"].startswith("worktree")],
            ["tree_variants.py"],
            msg="the unqualified name must be the last-run state — the one with a closed "
                "loop onto its own output (docs/provenance.md §2 and §4)",
        )
        self.assertEqual(
            [Path(e["ported"]).name for e in eng if e["origin"].startswith("git:HEAD")],
            ["tree_variants_head_2385e40.py"])


class TestIssueRegisterCoverage(unittest.TestCase):
    """Plan §8 IDs vs docs/errata.md + docs/scope.md."""

    ID_RE = re.compile(r"\b([ACPDMSXE]-0\d)\b")
    #: only IDs with a register ROW in the plan's §8 table are claims we must answer;
    #: the PR-mapping table also uses range shorthand (``S-01..S-04``, ``E-01..E-03``,
    #: ``L-01..L-08``) whose upper endpoints have no row and so no describable content.
    ROW_RE = re.compile(r"^\|\s*\*{0,2}([ACPDMSXE]-0\d)\*{0,2}\s*\|", re.M)

    def _plan_ids(self) -> set[str]:
        if not PLAN.is_file():
            self.skipTest("REPRODUCTION_PLAN.md not present")
        return set(self.ROW_RE.findall(PLAN.read_text(encoding="utf-8")))

    def _doc_ids(self, *names: str) -> set[str]:
        out: set[str] = set()
        for n in names:
            p = REPO / "docs" / n
            self.assertTrue(p.is_file(), f"missing docs/{n}")
            out |= set(self.ID_RE.findall(p.read_text(encoding="utf-8")))
        return out

    def test_every_plan_issue_is_owned_by_a_document(self):
        plan = self._plan_ids()
        self.assertGreaterEqual(len(plan), 15, "the plan's register should not shrink")
        owned = self._doc_ids("errata.md", "scope.md")
        unowned = sorted(plan - owned)
        self.assertEqual(
            unowned, [],
            "these plan issues appear in neither errata.md nor scope.md — every §8 ID is "
            "either frozen-and-locked, or declared out of scope:\n  " + "\n  ".join(unowned),
        )

    def test_every_errata_row_names_a_test_or_a_gate(self):
        """A frozen bug with no lock is just a rumour — and a lock pointing at a test that
        does not exist is worse, because it reads like coverage."""
        text = (REPO / "docs" / "errata.md").read_text(encoding="utf-8")
        rows = [ln for ln in text.splitlines() if ln.startswith("| ") and "**" in ln]
        self.assertGreaterEqual(len(rows), 15)

        corpus = "\n".join(
            f.read_text(encoding="utf-8") for f in REPO.joinpath("tests").rglob("*.py")
            if "__pycache__" not in f.parts
        )
        gate_words = ("T-", "R-STEP", "L0", "L1", "L3", "CI", "sbatch", "cluster/")

        def resolves(tok: str) -> bool:
            tok = tok.strip().rstrip("…)").strip()
            if not tok:
                return False
            head = tok.split("::")[0]
            if "/" in head or head.endswith(".py"):            # a path, maybe with a fn after ::
                candidates = [REPO / head] if "/" in head else list(REPO.rglob(head))
                if not any(c.is_file() for c in candidates):
                    return False
                if "::" in tok:                                # file + function inside it
                    fn = tok.split("::", 1)[1].split("[")[0]
                    body = next((c for c in candidates if c.is_file()), None)
                    return body is not None and ("def " + fn) in body.read_text(encoding="utf-8")
                return True
            name = tok.split("[")[0]
            if name.startswith("test_"):
                # either a test function in the corpus, or a test module under tests/
                return name in corpus or any(
                    f.stem == name for f in REPO.joinpath("tests").rglob("*.py"))
            return False

        unbound = []
        for ln in rows:
            eid = ln.split("|")[1].strip()
            toks = re.findall(r"`([^`]+)`", ln)
            if any(resolves(t) for t in toks):
                continue
            if any(w in ln for w in gate_words):
                continue
            unbound.append(f"{eid}: {toks}")
        self.assertEqual(unbound, [], "rows whose named test/gate does not exist:\n  "
                                      + "\n  ".join(unbound))


if __name__ == "__main__":
    unittest.main()
