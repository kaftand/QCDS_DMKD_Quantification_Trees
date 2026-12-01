#!/usr/bin/env python
"""Print which upstream engine state this checkout is running, and why it matters.

The QE-tree builder exists in two states in the upstream repository — the working tree
(last run 2026-06-13 02:28) and the commit of the same morning (2385e40) — and they grow
materially different trees from the same data.  Any number produced here is meaningless
without saying which one made it, so every job script calls this before it computes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from leafem._frozen import tree_variants as engine  # noqa: E402

manifest = Path(__file__).resolve().parents[1] / "src" / "leafem" / "PORT_MANIFEST.json"
entry = {}
if manifest.is_file():
    for f in json.loads(manifest.read_text())["files"]:
        if f["ported"].endswith("_frozen/tree_variants.py"):
            entry = f

state = "last-run (upstream working tree)" if hasattr(engine, "_build_qe_tree_global") \
    else "committed blob (2385e40)"
print(f"engine : {state}")
print(f"source : {entry.get('origin', 'unknown')}")
print(f"sha256 : {entry.get('sha_in', 'unknown')[:16]}")
print(f"notes  : docs/provenance.md section 2 (why both states are pinned by "
      f"tests/unit/test_pruning_invariants.py)")
