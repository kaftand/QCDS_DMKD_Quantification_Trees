"""Generate ``results/registry.toml`` — the run ledger the plan asks for (§3.6).

Every raw directory that exists (ours or upstream's) gets a row: what produced it, whether
it reproduces anything, and the three hashes needed to recognise it again (row digest,
env hash, data-manifest hash).  Generated, not hand-written, from
``docs/provenance_audit.json`` + ``docs/env_lock.json`` + ``results/data_checksums.sha256``.

    python scripts/make_registry.py [--add NAME=key=value ...]
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
AUDIT = REPO_ROOT / "docs" / "provenance_audit.json"
ENV_LOCK = REPO_ROOT / "docs" / "env_lock.json"
DATA_SUMS = REPO_ROOT / "results" / "data_checksums.sha256"
OUT = REPO_ROOT / "results" / "registry.toml"

#: What each surviving upstream directory is, in words.  Derived in docs/provenance.md;
#: kept here so the ledger reads as prose instead of a table of hashes.
ROLES = {
    "raw_2026-06-05": (
        "canonical — the paper\'s data (L3 anchor)",
        "Reproduces results/presented_results/summary*.csv (2026-06-10) — the paper\'s "
        "tables — on all 1317 keys to 2.2e-16, and 12 of 15 published artefacts byte-for-"
        "byte under the ported aggregation.  Its own code state is unrecoverable: the "
        "commit in force during the run cannot emit the pacc/sld_ts rows it contains "
        "(errata E-04), so this directory anchors the aggregation layer only.",
    ),
    "raw": (
        "L1 anchor — the closed loop",
        "2026-06-13 06:45 run of the upstream *working tree* (uncommitted QE-tree rewrite, "
        "TREE_CHOICES=[qeb,qcqb]), i.e. the code state this repo ports.  Reproduced here: "
        "n_leaves_retained and true_prevalence bit-exact over 552 golden rows, AE/RAE/NKLD "
        "exact except kdey (1.9e-5) and pacc (2.0e-10).  Not the paper\'s data.",
    ),
    "raw_one_more_fix": ("superseded", "near-duplicate of `raw` (0.28 AE max diff)."),
    "raw_bugged": ("failed run", "2 of 8 estimators; abandoned."),
    "raw_bugged_agin": ("failed run", "leaf_em missing, dynamic-pruning variant present."),
    "raw_debug": ("debug subset", "1 dataset; not a grid."),
    "raw_em_alpha_1": ("aborted", "no pacc/kdey/sld_ts."),
    "raw_ensemble": (
        "ensemble (partial — the only anchor it has)",
        "The ensemble runner's only surviving output: 2,971 files, 620,442 rows with "
        "`ensemble_splits`. Internally clean (one row per join key, no conflicting AEs), "
        "but it covers ~9.9% of the manifest: --n-tasks 30000 against --array=0-3999 "
        "bounds coverage at 13.3% and 1,019 of those 4,000 tasks wrote nothing (P0-01, "
        "E-06; test_run_integrity). The runner itself has never been committed, so its "
        "2026-06-04 code state is unrecoverable in the E-04 sense as well.",
    ),

    "raw_ensemble_stopped": ("ensemble (aborted)", "stopped early; 263k rows."),
    "raw_error_with_sld": ("failed run", "em/em_smooth estimator names, no leaf_em."),
    "raw_heavensent": ("superseded", "no hdx rows."),
    "raw_hope": ("superseded", "no hdx rows, ~1/3 of the grid."),
    "raw_missing_some_lr": ("superseded", "no sld_ts, 4.1M rows."),
    "raw_no_pacc": ("aborted", "pacc missing."),
    "raw_old": ("stale", "min_cal {0,5} only, 817k rows, em/em_smooth names."),
    "raw_partial_hdy_fail": ("failed run", "hdx partially failed."),
    "raw_redir": ("stale", "pre-leaf_em redirect-style pruner output."),
    "raw_sad_alpha0": ("superseded", "no hdx/pacc."),
    "raw_stillbugged": ("aborted", "no lr tree, 3.3M rows."),
    "raw_stopped_for_runtime": ("aborted", "killed on wall time; no sld_ts."),
}


def _numlist(v):
    """Fingerprint value columns are stored as strings; keep them numeric when possible."""
    vals = v if isinstance(v, list) else sorted({str(x) for x in ([v] if not isinstance(v, list) else v)})
    try:
        return sorted(int(x) for x in vals)
    except (TypeError, ValueError):
        return sorted(str(x) for x in vals)


def toml_str(x) -> str:
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, (int, float)):
        return repr(x)
    if isinstance(x, list):
        return "[" + ", ".join(toml_str(v) for v in x) + "]"
    return '"' + str(x).replace("\\", "\\\\").replace('"', '\\"') + '"'


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--add",
        action="append",
        default=[],
        help="extra run: NAME=key=value,key=... (for runs this repo produced)",
    )
    args = ap.parse_args()

    audit = json.loads(AUDIT.read_text())
    env = json.loads(ENV_LOCK.read_text())
    data_hash = hashlib.sha256(DATA_SUMS.read_bytes()).hexdigest()[:16] if DATA_SUMS.is_file() else "missing"

    lines = [
        "# results/registry.toml — every run this reproduction knows about.",
        "# GENERATED by scripts/make_registry.py; do not hand-edit (add a ROLES entry or",
        "# pass --add instead).  One [[run]] block per directory.",
        "",
        "[meta]",
        f'generated = {toml_str(_dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"))}',
        f'env_hash = {toml_str(env["env_hash"])}',
        f'python = {toml_str(env["python"])}',
        f'uv_lock_sha256 = {toml_str(env["uv_lock_sha256"])}',
        f'data_manifest = {toml_str("results/data_checksums.sha256")}',
        f'data_manifest_sha256 = {toml_str(data_hash)}',
        f'upstream_root = {toml_str(audit[next(iter(audit))]["fingerprint"]["path"].split("/results/")[0])}',
        f'upstream_git_head = {toml_str("2385e409b0fdff0800bb846ff797e9838bcc0187")}',
        'upstream_dirty_tracked = ["new_experiment/impl/tree_variants.py", '
        '"new_experiment/run_tree_matrix.py"]',
        'upstream_untracked_used = ["analysis.py", "create_latex.py", "create_latex_rank.py", '
        '"schumacher_stats.py", "new_experiment/run_tree_matrix_ensemble.py", '
        '"new_experiment/impl/test_trees.py"]',
        'canonical_raw_dir = "raw_2026-06-05"',
        '# Which upstream state the port was cut from, and why that is not simply "HEAD":',
        'code_state = "upstream working tree (last run 2026-06-13 02:28 / 02:31)"',
        'code_state_rationale = "the only state whose own output (results/raw) this repo '
        'reproduces bit-exactly; the paper\'s per-unit rows came from an uncommitted state '
        'that the next two commits overwrote (errata E-04), so no revision regenerates them"',
        'commit_in_force_during_canonical_run = "35cef34 (2026-05-29)"',
        'l1_anchor_raw_dir = "raw"             # per-unit reproduction: the closed loop',
        'l3_anchor_raw_dir = "raw_2026-06-05"  # published tables: the aggregation layer',
        'engine_variants = ["_frozen/tree_variants.py = working tree", '
        '"_frozen/tree_variants_head_2385e40.py = committed"]',
        "",
    ]

    for name in sorted(audit):
        fp = audit[name]["fingerprint"]
        role, note = ROLES.get(name, ("unknown", ""))
        comp = audit[name].get("comparison", {})
        repro = sorted(
            k
            for k, v in comp.items()
            if v.get("keys_common") == v.get("keys_reference")
            and v.get("max_abs_diff", 1) <= 1e-12
        )
        lines += [
            "[[run]]",
            f'name = {toml_str(name)}',
            'origin = "upstream"',
            f'role = {toml_str(role)}',
            f'path = {toml_str(fp["path"])}',
            f'n_files = {toml_str(fp["n_files"])}',
            f'n_rows = {toml_str(fp["n_rows"])}',
            f'trees = {toml_str(sorted(fp["tree"]))}',
            f'estimators = {toml_str(sorted(fp["estimator"]))}',
            f'min_calibration_samples = {toml_str(_numlist(fp["min_calibration_samples"]))}',
            f'seeds = {toml_str(_numlist(fp["seed"]))}',
            f'has_ensemble_splits = {toml_str(bool(fp["has_ensemble_splits"]))}',
            f'row_digest = {toml_str(fp["row_digest"])}',
            f'reproduces = {toml_str(repro)}',
            f'best_jaccard = {toml_str(round(max((v.get("jaccard", 0) for v in comp.values()), default=0.0), 4))}',
            f'note = {toml_str(note)}',
            "",
        ]

    for spec in args.add:
        name, _, kv = spec.partition("=")
        lines += ["[[run]]", f'name = {toml_str(name)}', 'origin = "this-repo"']
        for pair in kv.split(","):
            k, _, v = pair.partition("=")
            lines.append(f"{k.strip()} = {toml_str(v.strip())}")
        lines.append("")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    tomllib.loads(OUT.read_text())  # fail loudly rather than ship a broken ledger
    print(f"wrote {OUT} ({len(audit)} upstream runs, {len(args.add)} ours)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
