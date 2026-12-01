"""M-03: no artefact path may depend on the working directory.

Upstream read and wrote a handful of paths relative to CWD — `manifest.txt`,
`quantifier_index.csv`, the plotting helper's side effects — so the same command produced
different files depending on where it was launched, and `newplot.py` wrote into the tree on
import.  This is registered as an issue and resolved as **rejected**: the call sites live in
files the port does not carry (the QFY/LeQua scripts and the plotting helpers, all out of scope
per R-STEP-1), and the ported ones were rewritten to repo-rooted defaults during Phase 1.

Which is exactly the kind of claim that goes stale.  So the test does not read the errata — it
scans the shipped package for the pattern, and fails if anyone reintroduces it.  A rejected issue
with an enforced invariant is better than an open issue with a patch nobody needs.
"""

from __future__ import annotations

import ast
import pathlib
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
SRC = REPO / "src" / "leafem"
sys.path.insert(0, str(SRC.parent))

SKIP = {"_frozen/test_trees.py"}          # upstream's own test file, run verbatim


class TestPathsAreExplicit(unittest.TestCase):
    def _files(self):
        for f in sorted(SRC.rglob("*.py")):
            if str(f.relative_to(REPO)) in SKIP or "__pycache__" in f.parts:
                continue
            yield f

    def test_no_cwd_relative_artefact_paths(self):
        """A literal relative path handed to open()/read_csv/to_csv/Path() is the bug: it makes
        the artefact depend on where the process was started."""
        offenders = []
        for f in self._files():
            tree = ast.parse(f.read_text(encoding="utf-8"), filename=str(f))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                # Only path-as-*argument* forms are the bug.  p.read_text()/p.glob("*.csv") carry
                # their location in the receiver, which other checks cover; flagging them would
                # drown the real signal in 30 legitimate calls.
                attr = getattr(node.func, "attr", None)
                bare = isinstance(node.func, ast.Name)
                fname = attr or (node.func.id if bare else "")
                if fname in {"read_text", "write_text"}:
                    continue
                if fname == "glob" and not bare and getattr(node.func.value, "id", "") != "glob":
                    continue                       # dir_path.glob("*.csv") is rooted by the dir
                if fname not in {"open", "read_csv", "to_csv", "glob"}:
                    continue
                for a in list(node.args) + [kw.value for kw in node.keywords]:
                    if (isinstance(a, ast.Constant) and isinstance(a.value, str)
                            and "/" not in a.value and a.value.endswith((".csv", ".txt", ".json"))):
                        offenders.append(f"{f.relative_to(REPO)}:{node.lineno}: {fname}({a.value!r})")
        self.assertEqual(offenders, [],
                         "artefact path that depends on the working directory (M-03):\n  "
                         + "\n  ".join(offenders))

    def test_no_getcwd_in_the_package(self):
        hits = [f"{f.relative_to(REPO)}" for f in self._files()
                if "os.getcwd" in f.read_text(encoding="utf-8")
                or "Path.cwd()" in f.read_text(encoding="utf-8")]
        self.assertEqual(hits, [], "CWD consulted for an artefact location: " + ", ".join(hits))

    def test_the_rejection_is_recorded_where_people_look(self):
        """`--fixes M-03` must say 'deliberately not fixed', not silently do nothing."""
        from leafem import fixes
        self.assertEqual(fixes.REGISTRY["M-03"]["status"], "rejected")
        with self.assertRaises(SystemExit) as cm:
            fixes._parse("M-03")
        self.assertIn("not fixed", str(cm.exception))
        errata = (REPO / "docs" / "errata.md").read_text(encoding="utf-8")
        row = [ln for ln in errata.splitlines() if ln.startswith("| **M-03**")]
        self.assertTrue(row and "resolved by the port" in row[0],
                        "the errata row must say why there is no patch")


if __name__ == "__main__":
    unittest.main()
