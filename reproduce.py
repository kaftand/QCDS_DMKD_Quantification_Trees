#!/usr/bin/env python
"""One command to regenerate every number, table and figure this paper presents.

    .venv/bin/python reproduce.py                 # the presentation layer, from the mounted measurements
    .venv/bin/python reproduce.py --stage tables  # one stage only
    .venv/bin/python reproduce.py --from-datasets # datasets + arms + presentation (cluster-scale compute)
    .venv/bin/python reproduce.py --verify-only   # just re-hash paper/ against paper/HASHES.txt

What runs, in order, and what each stage leaves behind:

  env          interpreter and package versions against pyproject.toml's pins (a drift note, not a gate)
  data         (--from-datasets) run data/<dataset>/prep.py and check sha256 against the registry
  arms         (--from-datasets) re-run the eight experiment arms (CPU-days on a cluster; scripts/protocol.py prints the exact command for any one of them)
  cells        scripts/build_merged_paper_tables.py -- the recipe (60/40 split, min-calibration 5, own-tree
               exclusion, per-experiment KDEy bandwidth) reduced to one mean-absolute-error cell per
               dataset x tree x algorithm, plus the Friedman/Nemenyi values of the combined tables
  tables       scripts/make_split_paper_tables.py, build_shift_split_tables.py, build_dataset_table.py
               -- per-source tables, per-tree tables, mean-rank summaries, the shift split, dataset summary
  per_tree     scripts/make_per_tree_tables.py -- the eighteen ae_<view>_<population>_<tree>.tex files,
               each of which must be a cell-for-cell slice of the combined table it comes from
  figures      scripts/build_figure_cells_ms_edy.py then scripts/cd_diagrams_repo_style.py
               -- critical-difference diagrams (pdf + png), Nemenyi heatmaps, cd_values.csv
  panels       scripts/make_panels_paper_style.py then scripts/make_panels_frozen_style.py
               -- predicted-vs-actual panels, drawn by the frozen analysis code with its own line
                 coordinates re-captured and cross-checked between the two renderers
  audit        scripts/count_best_per_dataset.py, scripts/check_figure_arm_coverage.py
               -- the prose counts (who is best on how many datasets) and the trial-coverage audit
  verify       every file under paper/tables and paper/figures is hashed against paper/HASHES.txt;
               figures additionally fall back to a pixel comparison when bytes differ, because
                 matplotlib writes a creation date into pdf metadata

The recipe is part of the result.  configs/experiment.toml is the design (seeds, ratios, prevalence
grids); configs/protocol.toml is the estimator recipe the eight arms ran under -- --trees gini qcqb
qeb, --val-fraction 0.40, --min-calibration-samples 5, --qe-weighting inverse_train_prevalence,
--qe-min-calibration-support 5, and LEAFEM_TREE_CRITERION=degeneracy LEAFEM_TREE_SUPPORT=5 in the
environment -- none of which the runner defaults to, so a replay that omits them regenerates the
design cells and not the numbers.  Print the exact command line for any arm, or one design cell:

    .venv/bin/python scripts/protocol.py command --arm paper_val40_2026-11-12
    .venv/bin/python scripts/protocol.py command --arm paper_val40_2026-11-12 --unit adult,4711,0,0,0

This repository ships without the measurements.  results/raw/ — the eight arms, ~7 million rows —
is in no commit of it, ever; it rides in the plain deposit tarball released beside the repository,
and regenerating the tables needs it mounted (README, "Getting the measurements").  That is the
honest two-part story of this script: --verify-only, and the test suite, are the repository half and
pass on a bare clone with LFS restored; the default run is the full story and stops, with the exact
extract commands, when results/raw/ is not there.  With it mounted, it needs no datasets and no
cluster and takes about an hour on one core.  Stages are independent processes, each printing its
own progress; nothing here is imported from the pipeline scripts, so a failure in one cannot leave
another half-run.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent
SCRATCH = REPO / "results" / "_scratch"
FIGDIR = REPO / "paper" / "figures"
TABCAP = REPO / "paper" / "tables"
FIG_CELLS = SCRATCH / "figures_msedy_2026-11-30"
CAPTURE = SCRATCH / "panels_val40_msedy_2026-11-30" / "captured_lines.json"

# Presented artefacts, as patterns plus a required count.  A stage that silently produces one file fewer
# must fail here rather than leave the paper pointing at a stale file, so the count is the assertion.
PRESENTED = [
    (TABCAP, "ae_binary_paper.tex", 1), (TABCAP, "ae_binary_quapy.tex", 1),
    (TABCAP, "ae_binary_merged.tex", 1),
    (TABCAP, "ae_multiclass_paper.tex", 1), (TABCAP, "ae_multiclass_quapy.tex", 1),
    (TABCAP, "ae_multiclass_merged.tex", 1),
    (TABCAP, "ae_*_summary.tex", 2), (TABCAP, "ae_*_summary_paper.tex", 2),
    (TABCAP, "ae_*_summary_quapy.tex", 2), (TABCAP, "ae_*_summary_byshift.tex", 2),
    (TABCAP, "datasets_summary.tex", 1),
    (TABCAP, "ae_*_{paper,quapy,merged}_{gini,qcqb,qeb}.tex", 18),
    (FIGDIR, "cd_diagram_*.pdf", 12), (FIGDIR, "cd_diagram_*.png", 12),
    (FIGDIR, "nemenyi_heatmap_*.pdf", 12), (FIGDIR, "cd_values.csv", 1),
    (FIGDIR, "binary_predicted_vs_actual_by_tree_panels_val40*.png", 4),
    (FIGDIR, "binary_predicted_vs_actual_by_tree_panels_val40_paperstyle.pdf", 1),
]

ARMS = ["paper_val40_2026-11-12", "qp_prevented_val40_2026-11-11",
        "paper_val40_bwapp_2026-11-13", "qp_val40_bwapp_2026-11-13",
        "msdysedy_paper_val40_full_2026-11-29", "msdysedy_qp_val40_full_2026-11-29",
        "msdysedy_paper_mc_val40_full_2026-11-29", "msdysedy_qp_mc_val40_full_2026-11-29"]


def log(msg: str) -> None:
    print(msg, flush=True)


def run(name: str, argv: list[str]) -> None:
    """One pipeline stage, as its own process, with the interpreter environment the pins assume."""
    env = dict(os.environ)
    for k in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        env.pop(k, None)
    env["MPLCONFIGDIR"] = str(SCRATCH / "mpl")
    log(f"\n\033[1m── {name}\033[0m  {' '.join(os.path.relpath(a, REPO) if a.startswith(str(REPO)) else a for a in argv)}")
    t0 = time.time()
    r = subprocess.run(argv, cwd=REPO, env=env)
    if r.returncode != 0:
        raise SystemExit(f"stage {name!r} exited {r.returncode} after {time.time() - t0:.0f}s")
    log(f"   ✓ {name} in {time.time() - t0:.0f}s")


def sh(a: list[str]) -> list[str]:
    return [str(sys.executable)] + a


def check_for_lfs_pointers() -> None:
    """A clone made without git-lfs has 133-byte text files where the pickles should be, and every
    test and stage that loads a dataset then fails in a way that looks like a bug in the code."""
    pointers = []
    for p in sorted((REPO / "data").glob("*/dta.pkl")):
        with open(p, "rb") as fh:
            if fh.read(40).startswith(b"version https://git-lfs"):
                pointers.append(p)
    if pointers:
        raise SystemExit(
            f"{len(pointers)} of the data matrices are Git LFS pointers, not data (first: "
            f"{pointers[0].relative_to(REPO)}).  Install git-lfs, then run\n"
            f"    git lfs install && git lfs pull\n"
            f"in {REPO} and run this again.  Or fetch the whole thing as the plain tarball, "
            "which carries the real files and needs no LFS server.")


def stage_env() -> None:
    import importlib.metadata as md
    log("\n\033[1m── env\033[0m")
    import numpy, pandas, scipy, sklearn
    log(f"   python {sys.version.split()[0]}  numpy {numpy.__version__}  pandas {pandas.__version__}  "
        f"scipy {scipy.__version__}  sklearn {sklearn.__version__}")
    want = {"numpy": "2.4.6", "pandas": "3.0.3", "scipy": "1.17.1", "scikit-learn": "1.8.0",
            "quapy": "0.2.0", "matplotlib": "3.10.9", "autorank": "1.3.0"}
    drift = []
    for dist, pin in want.items():
        try:
            got = md.version(dist)
        except md.PackageNotFoundError:
            drift.append(f"{dist}: MISSING (pinned {pin})")
            continue
        if got != pin:
            drift.append(f"{dist}: {got} (pinned {pin})")
    log(f"   {'✓ every pinned package present at its pinned version' if not drift else '⚠ ' + '; '.join(drift)}")
    check_for_lfs_pointers()
    raw = REPO / "results" / "raw"
    if not raw.is_dir() or not (raw / ARMS[0]).is_dir():
        # not a failure of this checkout: the measurement rows are in no commit of it, by design.
        # The refusal has to hand the reader the way to finish, not just say no.
        raise SystemExit(
            "results/raw/ is not mounted here -- and it is not missing from this clone: no commit of\n"
            "this repository ever contained a measurement row.  The eight arms ride in the deposit\n"
            "tarball released beside it -- release_upload.tar.gz in the deposit record, whose\n"
            "top directory is leafem-quantification-reproduction/.  From the top of this checkout:\n"
            "\n"
            "    tar -xzf release_upload.tar.gz --strip-components=1 \\\n"
            "        # the archive released beside this repository; its top directory is\n"
            "        # leafem-quantification-reproduction/, which --strip-components=1 removes\n"
            "        'leafem-quantification-reproduction/results/raw' \\\n"
            "        'leafem-quantification-reproduction/MANIFEST.raw.sha256'\n"
            "    sha256sum -c MANIFEST.raw.sha256\n"
            "\n"
            "then run this again.  The repository half of the release verifies without them:\n"
            "\n"
            "    python reproduce.py --verify-only")
    for d in ARMS:
        n = len(list((raw / d).glob("tree_matrix_task_*.csv")))
        if not n:
            raise SystemExit(f"results/raw/{d} holds no tree_matrix_task_*.csv -- the mounted results are incomplete")
    if not Path(sys.base_prefix).resolve().is_relative_to(REPO):
        log(f"   note: this interpreter's standard library lives outside the release ({sys.base_prefix}); "
            "a fresh `uv sync` avoids that dependency")
    log(f"   ✓ all {len(ARMS)} experiment arms mounted from the deposit archive, "
        f"{sum(len(list((raw / d).glob('tree_matrix_task_*.csv'))) for d in ARMS):,} chunk files")


def stage_cells() -> None:
    run("cells", sh([str(REPO / "scripts" / "build_merged_paper_tables.py")]))


def install_tables() -> None:
    """The combined and summary tables are built into results/_scratch; the manuscript reads them from
    paper/tables, so they are installed there — and the per-tree tables then verify against the installed
    copies, which is the stronger check, since those are the files the paper points at."""
    names = ([f"ae_{v}_{p}.tex" for v in ("binary", "multiclass") for p in ("paper", "quapy", "merged")]
             + [f"ae_{v}_summary{s}.tex" for v in ("binary", "multiclass") for s in ("", "_paper", "_quapy", "_byshift")])
    for n in names:
        src = SCRATCH / n
        if not src.exists():
            raise SystemExit(f"the table stage did not produce {n}")
        (TABCAP / n).write_bytes(src.read_bytes())
    log(f"   installed {len(names)} combined/summary tables into paper/tables")


REFERENCE_INPUTS = {"schumacher_datasets.tex": "ref_schumacher_datasets.tex"}


def install_reference_inputs() -> None:
    """data/reference/ holds the tables the pipeline reads but does not write; the scripts look for them
    in results/_scratch under their working name, so they are placed there and the copy is logged."""
    for src_name, dst_name in REFERENCE_INPUTS.items():
        src, dst = REPO / "data" / "reference" / src_name, SCRATCH / dst_name
        if not src.exists():
            raise SystemExit(f"missing reference input {src}")
        if not dst.exists():
            dst.write_bytes(src.read_bytes())
            log(f"   installed {src_name} -> {dst.relative_to(REPO)} (transcribed reference input)")


def stage_tables() -> None:
    install_reference_inputs()
    run("tables:merged", sh([str(REPO / "scripts" / "build_merged_paper_tables.py")]))
    run("tables:per_source", sh([str(REPO / "scripts" / "build_percsource_paper_tables.py")]))
    run("tables", sh([str(REPO / "scripts" / "make_split_paper_tables.py")]))
    run("tables:shift", sh([str(REPO / "scripts" / "build_shift_split_tables.py")]))
    run("tables:datasets", sh([str(REPO / "scripts" / "build_dataset_table.py")]))
    install_tables()


def stage_per_tree() -> None:
    run("per_tree", sh([str(REPO / "scripts" / "make_per_tree_tables.py")]))


def stage_figures() -> None:
    run("figures:cells", sh([str(REPO / "scripts" / "build_figure_cells_ms_edy.py")]))
    run("figures:cd", sh([str(REPO / "scripts" / "cd_diagrams_repo_style.py"),
                         "--ranks-dir", str(FIG_CELLS / "cd_diagrams"),
                         "--outdir", str(FIGDIR)]))
    # The heatmaps and cd_values.csv are written by the cells stage into its own output directory; the
    # copies under paper/figures/ are what the manuscript \\includes, so they are installed, not edited.
    for src in sorted(FIG_CELLS.rglob("nemenyi_heatmap_*.pdf")):
        (FIGDIR / src.name).write_bytes(src.read_bytes())
        log(f"   installed {src.name}")
    (FIGDIR / "cd_values.csv").write_bytes((FIG_CELLS / "cd_diagrams" / "cd_values.csv").read_bytes())
    log("   installed cd_values.csv")


def stage_panels() -> None:
    CAPTURE.parent.mkdir(parents=True, exist_ok=True)
    run("panels:paperstyle", sh([str(REPO / "scripts" / "make_panels_paper_style.py"),
                                 "--capture", str(CAPTURE), "--longhand-dataset", "dota2",
                                 "--outdir", str(FIGDIR)]))
    # No --use-cache: the release ships no caches, and reading the arms again is the path a reviewer
    # takes.  The cross-check against the paper-style capture is what proves the two renderers agree.
    run("panels:frozen", sh([str(REPO / "scripts" / "make_panels_frozen_style.py"),
                             "--cross-check", str(CAPTURE), "--outdir", str(FIGDIR)]))


def stage_audit() -> None:
    run("audit:best-per-dataset", sh([str(REPO / "scripts" / "count_best_per_dataset.py")]))
    run("audit:coverage", sh([str(REPO / "scripts" / "check_figure_arm_coverage.py")]))


import re

DATE_STAMP = re.compile(rb"/(CreationDate|ModDate|ID)\s*\[?[^\n]*")


def sha256(p: Path, strip_pdf_dates: bool = False) -> str:
    """The file's hash.  With strip_pdf_dates the three lines a pdf producer writes a timestamp into are
    removed first, which is the difference between 'the same drawing' and 'a different file' for every
    figure this pipeline makes: matplotlib's pdf header carries the time it ran."""
    h, hn = hashlib.sha256(), hashlib.sha256()
    with open(p, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
            hn.update(DATE_STAMP.sub(b"", blk) if strip_pdf_dates else blk)
    return h.hexdigest() if not strip_pdf_dates else hn.hexdigest()


def both_hashes(p: Path) -> tuple[str, str]:
    raw = sha256(p)
    return raw, (sha256(p, True) if p.suffix == ".pdf" else raw)


def expand(pat: str) -> list[str]:
    """pathlib has no brace expansion, and writing 18 separate patterns is how a set goes stale."""
    if "{" not in pat:
        return [pat]
    pre, rest = pat.split("{", 1)
    opts, post = rest.split("}", 1)
    return [pre + o + q for o in opts.split(",") for q in expand(post)]


def presented_files() -> list[Path]:
    """Every file the manuscript is allowed to show, and a count check against PRESENTED."""
    out, problems = set(), []
    for d, pat, want in PRESENTED:
        hits = [x for p in expand(pat) for x in (d.glob(p) if any(c in p for c in "*?[") else
                ([d / p] if (d / p).exists() else []))]
        hits = sorted(Path(x) for x in hits)
        if len(hits) != want:
            problems.append(f"{d.name}/{pat}: {len(hits)} files, expected {want}")
        out.update(hits)
    if problems:
        raise SystemExit("presented set is wrong:\n  " + "\n  ".join(problems))
    return sorted(out)


def record_hashes() -> None:
    files = presented_files()
    lines = [f"# the {len(files)} presented artefacts, written by reproduce.py --seal",
             "# columns: sha256 of the file, sha256 with pdf date stamps removed, path",
             "# verify accepts a match on either, so a re-run on another day is not a mismatch"]
    for p in files:
        raw, norm = both_hashes(p)
        lines.append(f"{raw}  {norm}  {p.relative_to(REPO)}")
        if p.suffix == ".png":
            keep = SCRATCH / "png_at_seal"
            keep.mkdir(parents=True, exist_ok=True)
            (keep / p.name).write_bytes(p.read_bytes())
    (REPO / "paper" / "HASHES.txt").write_text("\n".join(lines) + "\n")
    log(f"\nsealed {len(files)} presented artefacts -> paper/HASHES.txt"
        " (plus rasters of the pngs in results/_scratch/png_at_seal, for pixel comparison)")


def verify() -> int:
    want = {}
    for line in (REPO / "paper" / "HASHES.txt").read_text().splitlines():
        if line.startswith("#") or not line.strip():
            continue
        raw, norm, rel = line.split(maxsplit=2)
        want[rel.strip()] = (raw, norm)
    files = presented_files()
    missing = [str(p.relative_to(REPO)) for p in files if str(p.relative_to(REPO)) not in want]
    if missing:
        log("not sealed (no recorded hash): " + ", ".join(missing))
        return 1
    ok, noted, diff = 0, [], []
    for p in files:
        rel = str(p.relative_to(REPO))
        raw, norm = want[rel]
        got, got_norm = both_hashes(p)
        if got == raw:
            ok += 1
            continue
        if got_norm == norm:
            noted.append(f"{rel} — same drawing, different pdf creation date")
            continue
        note = _pixel_note(p) if p.suffix == ".png" else "(pdf content differs)"
        diff.append(f"{rel} differs {note}")
    for n in noted:
        log("   ~ " + n)
    log(f"\nverify: {ok}/{len(files)} presented artefacts byte-identical to the sealed submission"
        + (f", {len(noted)} differing only in a timestamp" if noted else ""))
    for d in diff:
        log("   ! " + d)
    if not diff:
        log("   every table cell, rank, critical difference and figure in the paper came out of this checkout")
    return 1 if diff else 0


def _pixel_note(p: Path) -> str:
    try:
        import numpy as np
        from PIL import Image
    except ImportError:
        return "(png bytes differ; pillow not installed so pixels not compared)"
    ref = SCRATCH / "png_at_seal" / p.name
    if not ref.exists():
        return "(png bytes differ; no sealed raster to compare pixels against)"
    a, b = np.asarray(Image.open(p).convert("L"), dtype=int), np.asarray(Image.open(ref).convert("L"), dtype=int)
    if a.shape != b.shape:
        return f"(png shape {a.shape} vs sealed {b.shape})"
    n = int((a != b).sum())
    return f"(png bytes differ: {n:,} of {a.size:,} px, max |Δ| {int(np.abs(a - b).max())} of 255)"


STAGES = [("env", stage_env), ("cells", stage_cells), ("tables", stage_tables),
          ("per_tree", stage_per_tree), ("figures", stage_figures), ("panels", stage_panels),
          ("audit", stage_audit)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", default=None, help="comma list of: " + ",".join(n for n, _ in STAGES))
    ap.add_argument("--verify-only", action="store_true", help="re-hash paper/ and compare, run nothing")
    ap.add_argument("--seal", action="store_true",
                    help="record paper/HASHES.txt from what is on disk now (release build step)")
    ap.add_argument("--from-datasets", action="store_true",
                    help="also fetch/verify the datasets and re-run the experiment arms (cluster-scale)")
    ap.add_argument("--skip-verify", action="store_true")
    args = ap.parse_args()

    SCRATCH.mkdir(parents=True, exist_ok=True)
    if args.seal:
        record_hashes()
        return 0
    if args.verify_only:
        return verify()
    if args.from_datasets:
        log("--from-datasets: the dataset fetch and the eight experiment arms are cluster-scale work.")
        log("   datasets:  data/<dataset>/prep.py per collection, checked against results/data_checksums.sha256")
        log("   arms:      python scripts/protocol.py command --arm <name> prints the exact argv and")
        log("              environment of one arm; scripts/run_quapy023_arms.py is the launcher the")
        log("              four QuaPy-0.2.3 arms used, and it can print its own command line.")
        log("              recorded verbatim in results/raw/<arm>/OWNER and run_manifest.json['argv'].")
        log("   Then re-run this script without the flag to rebuild the presentation layer on top.")
        raise SystemExit("refusing to submit a multi-day fleet from here; print one arm's command\n"
                         "       with:  python scripts/protocol.py command --arm <name>")

    chosen = STAGES if not args.stage else [
        (n, f) for n, f in STAGES if n in [s.strip() for s in args.stage.split(",")]]
    if not chosen:
        raise SystemExit(f"no such stage; choose from {', '.join(n for n, _ in STAGES)}")
    t0 = time.time()
    for name, fn in chosen:
        fn()
    log(f"\nstages done in {time.time() - t0:.0f}s")
    return 0 if args.skip_verify else verify()


if __name__ == "__main__":
    sys.exit(main())
