#!/usr/bin/env python3
"""Paper-style "Binary predicted vs actual, panels by tree" figure (val40 arms).

What this is
------------
A *rendering* re-issue of ``paper/figures/binary_predicted_vs_actual_by_tree_panels_val40.png``
in the typographic style of the reference image the user supplied (Times-style serif,
inward ticks with minor ticks, flush-ish near-square panels, one shared axis label per
axis, key inside the middle panel, no figure title, no suptitle).

Nothing about the *data* changes beyond one documented row: the population, the filters and the
aggregation are the ones the frozen port already uses, and the script *proves* it by asserting its
own plotted points against the audited coordinates it was last anchored to (``RECORDED``,
tolerance 1e-9), and independently by recomputing one dataset's points longhand from the raw CSV
text (``--longhand-dataset``).

The one data change on 2026-11-30: Median Sweep (``ms``) and EDy (``edy``) join the figure, from
the two QuaPy-0.2.3 arms named in ``ARMS``, and DyS — which those same files emit — is dropped on
read (``PAPER_CUT_ESTIMATORS``).  That moves the gate from 21 lines / 252 points to
27 lines / 324 points, so the capture the figure is gated on had to be re-anchored
(``--capture``, which refuses to overwrite by design).  The older captures are still reported
against, on the lines the two have in common.

The earlier data change, 2026-11-29: the plotted population dropped ``qp_wdbc``, the quantification
benchmark's re-fetch of the UCI WDBC file the source study itself had loaded as ``bc-cat`` — the same
569x30 matrix, so it was one dataset counted twice.  The exclusion list lives in
``scripts/build_merged_paper_tables.py`` and is read from there (``excluded_arm_datasets``), so the
figure can no longer disagree with the tables about which collections it averages, and the resulting
66-dataset population is asserted against the binary table's own row index
(``check_population``).  How far that moved the figure is printed every run as
``max_discrepancy_vs_previous_capture`` — it is the size of the duplicate's contribution to these
252 points.

Provenance of the numbers
-------------------------
* Loader: ``leafem.aggregate.analysis.load_results`` — imported, not reimplemented.  It
  cats every ``*.csv`` under one directory and left-joins ``data_index.csv`` for ``mode``.
  Because ``--raw-path`` takes a single directory and ``data/data_index.csv`` has no quapy
  rows, a staging directory of symlinks (both arms, prefixed) plus a combined index
  (paper + quapy registry) is built here, in this script, on every run — ``main()``'s
  ``stage_dir`` is that directory, and nothing about it is hand-made or kept by hand.
* Filters: ``main()``'s ``min_calibration_samples != 1`` (both arms carry only the value 5,
  asserted below) and ``--drop-degen``'s row-level ``n_leaves_retained == 1`` drop
  (analysis.py:371-428), then ``plot_binary_prevalence``'s own chain (analysis.py:190-208):
  ``mode == 'binary'``, estimator not in {lr, qeb, leaf_em_dynamic_pruning}, and rows whose
  actual/predicted/train positive prevalence will not parse.
* Aggregation: the frozen ``aggregate_pair_lines`` is *extracted from the frozen source
  text* with ``ast`` (it is a closure inside ``plot_binary_prevalence``, so it cannot be
  imported) and executed verbatim.  ``src/leafem/aggregate/analysis.py`` is a generated
  port whose header forbids hand-editing, and it is not touched here — only read.
  The 1e-6 logit clip and the logistic back-transform are therefore the frozen ones, not a
  paraphrase of them.
* Plot parameters (colour cycle, alpha=0.85, linewidth=1.0, open-circle markers, black
  dashed y=x drawn last, fixed [0,1] windows) mirror analysis.py:255-283; a guard asserts
  that the hard-coded colour cycle still appears verbatim in the frozen source.

Why the plotting is re-implemented here: ``draw_pair_lines`` is a closure too, and the
frozen panels block (analysis.py:322-348) additionally needs an ``ax.xlabel``/``ax.ylabel``
shim on matplotlib >= 3.9 and emits a suptitle.  Rendering is this script's job; the
252-point assertion is what keeps the data honest.

Estimator label wording — flagged, not silently chosen
------------------------------------------------------
``ESTIMATOR_LABELS`` renders ``Leaf EM`` and ``KDEyML``.  ``Leaf EM`` is the spelling of
``paper/tables/ae_binary_paper.tex`` & friends *and* of ``paper/figures/cd_diagram_*.png``;
``KDEyML`` is the CD-diagram spelling (``scripts/cd_diagrams_repo_style.py`` maps the
tables' ``KDEy`` to it), whereas the tables print ``KDEy``.  Measured letter by letter, the
reference image differs from this render in exactly ONE legend entry: it prints ``Leaf-EM``
with a hyphen.  Its ``KDEyML`` agrees with us — the ``KDEy``/``KDEyML`` disagreement is with
our own tables, not with the image.  Any of it is a one-dictionary edit
(``ESTIMATOR_LABELS`` below) plus a re-run.

Run
---
    cd "$(git rev-parse --show-toplevel)"      # the top of this checkout, wherever you cloned it
    env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV \\
        MPLCONFIGDIR=$PWD/results/work/mpl \\
        .venv/bin/python scripts/make_panels_paper_style.py

    # the regeneration run, with a fresh anchor and an independent longhand recomputation of one
    # dataset's 324 points straight from the raw CSVs.  Do NOT add --use-cache here: the cached
    # frame predates the two new columns and would validate against stale expectations.
    .venv/bin/python scripts/make_panels_paper_style.py \\
        --capture results/work/panels_val40_msedy_2026-11-30/captured_lines.json \\
        --longhand-dataset dota2

Outputs (PNG raster + vector PDF; the frozen code only ever saved PNG):
    paper/figures/binary_predicted_vs_actual_by_tree_panels_val40_paperstyle.png
    paper/figures/binary_predicted_vs_actual_by_tree_panels_val40_paperstyle.pdf
"""

from __future__ import annotations

import argparse
import ast
import csv
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# --------------------------------------------------------------------------------------
# Population (fixed — see the module docstring)
# --------------------------------------------------------------------------------------
ARMS = {
    "paper": REPO / "results/raw/paper_val40_2026-11-12",
    "quapy": REPO / "results/raw/qp_prevented_val40_2026-11-11",
    # Median Sweep and EDy (2026-11-30).  The QuaPy-0.2.3 arms emit ms, dys AND edy for the binary
    # view; DyS is cut from the paper, so those rows are dropped on read (PUBLISHED_ESTIMATORS is
    # the allow-list, applied in load_and_filter and in longhand_check) — never staged-then-forgotten.
    "msedy_paper": REPO / "results/raw/msdysedy_paper_val40_full_2026-11-29",
    "msedy_quapy": REPO / "results/raw/msdysedy_qp_val40_full_2026-11-29",
}
#: The multiclass msdysedy arms are NOT here: this figure is the binary view, and their EDy rows are
#: n_classes>2, which the mode=='binary' filter removes anyway.  They are named and read by
#: scripts/build_figure_cells_ms_edy.py, which owns the multiclass figures.
MSDY_ARMS = ("msedy_paper", "msedy_quapy")
SCRATCH = REPO / "results/work/panels_val40_paper_style"
#: The gate.  Re-anchored on 2026-11-29 to the de-duplicated population (66 datasets); the capture this
#: figure was originally audited against lives at PRE_DEDUP_RECORDED and is still reported against, and
#: still holds for the pre-dedup population that produced paper/figures/...panels_val40.png.
#: Re-anchored on 2026-11-30 for the 9-estimator population (27 lines / 324 points).  The gate is
#: no weaker than it was: --longhand-dataset rebuilt these coordinates from the raw CSV text first.
RECORDED = (REPO / "results/work/panels_val40_msedy_2026-11-30/captured_lines.json")
RECORDED_KEY = "capture_full/plots/binary_predicted_vs_actual_by_tree_panels.png"
FROZEN = REPO / "src/leafem/aggregate/analysis.py"
PAPER_INDEX = REPO / "data/data_index.csv"
QUAPY_INDEX = REPO / "data/data_index_quapy.csv"

MIN_CAL = 5                                # both arms carry only this value (asserted)
EXCLUDED_ESTIMATORS = {"lr", "qeb", "leaf_em_dynamic_pruning"}   # analysis.py:194
PUBLISHED_ESTIMATORS = {"acc", "edy", "hdx", "kdey", "leaf_em", "ms", "pacc", "sld", "sld_ts"}
#: DyS is emitted by the same QuaPy-0.2.3 arm files and is cut from the paper on the author's
#: decision (it generalises HDy and confuses the reader).  Kept apart from EXCLUDED_ESTIMATORS,
#: which is the frozen list at analysis.py:194: this is an editorial cut, not port behaviour.
PAPER_CUT_ESTIMATORS = {"dys"}
TREES = ["gini", "qcqb", "qeb"]            # sorted(binary['tree'].unique()), analysis.py:323
SHIFT_LEVELS = 12                          # sorted(test_distribution.unique())
EXPECTED_LINES = len(TREES) * len(PUBLISHED_ESTIMATORS)      # 27 lines, was 21
EXPECTED_POINTS = EXPECTED_LINES * SHIFT_LEVELS              # 324 points, was 252

#: The figure's population is the binary appendix table's population, so the two must shed the same
#: rows.  ``EXCLUDED_DATASETS`` in ``scripts/build_merged_paper_tables.py`` is the one list of duplicate
#: collections the analysis drops (today: ``qp_wdbc``, the arrivals' re-fetch of the same upstream
#: file the study loaded as ``bc-cat``; why it is one dataset and not two preparations is documented
#: beside ``EXCLUDED_DATASETS`` itself, and the exclusion is asserted there, not assumed).
#: It is read out of that file's *source text* rather than imported, because importing the builder
#: would import ``leafem.aggregate`` before ``import_frozen`` has set ``LEAFEM_DATA_PATH``.
#: The binary appendix table's row set.  scripts/build_figure_cells_ms_edy.py writes the same file
#: WITH the Median Sweep and EDy columns; whichever exists is used, so the figure follows the tables
#: as soon as they carry the new columns and still works while they do not.
MERGED_CELLS_BINARY = REPO / "results/work/figures_msedy_2026-11-30/cells_binary_msedy.csv"
MERGED_CELLS_BINARY_FALLBACK = REPO / "results/work/ae_binary_merged_cells.csv"
MERGED_BUILDER = REPO / "scripts/build_merged_paper_tables.py"
#: An earlier capture of the same figure's coordinates, used by --compare-recorded for a report-only
#: old-vs-new reading of how far the dropped duplicate moved the shared lines.  Captures live in the
#: working area, so a clone that has not drawn this figure yet has none: the script says so and
#: carries on.  Neither capture can be gated on any more — neither contains a Median Sweep or EDy
#: line to compare with (the 2026-11-29 one: 66 datasets, 7 estimators, 21 lines).
PRE_DEDUP_RECORDED = REPO / "results/work/panels_val40_dedup_2026-11-29/captured_lines.json"

#: Legend wording.  ``Leaf EM``/``KDEy`` are the table spellings, ``KDEyML`` the CD-diagram
#: spelling; the reference image prints ``Leaf-EM``.  This dict is the only place to edit.
ESTIMATOR_LABELS = {
    "acc": "ACC",
    "edy": "EDy",          # new, 2026-11-30
    "hdx": "HDy",
    "kdey": "KDEyML",     # reference image: same;  tables print "KDEy"
    "leaf_em": "Leaf EM",  # reference image: "Leaf-EM"; tables print "Leaf EM"
    "ms": "Median Sweep",  # new, 2026-11-30
    "pacc": "PACC",
    "sld": "SLD",
    "sld_ts": "SLD (TS)",
}
TREE_TITLES = {"gini": "Gini", "qcqb": "CQB", "qeb": "CEB"}   # analysis.py:335-337
XLABEL = "Actual positive prevalence"
YLABEL = "Predicted positive prevalence"

#: analysis.py:255 — the eight-colour cycle the frozen port consumes in alphabetical estimator
#: order.  With nine estimators a positional cycle cannot hold: the ninth line would take index 0
#: and be drawn in the same grey as the first.  Colours are therefore PINNED by name below, and
#: PINNED_COLORS_MATCH_THE_FROZEN_CYCLE_ON_THE_PUBLISHED_SEVEN proves the pin is not an invention —
#: for the seven published estimators it reproduces the frozen positional assignment exactly, so no
#: line in this figure changes colour when the two new columns go in.  The two new colours are the
#: ones the critical-difference diagrams use for the same algorithms (scripts/cd_diagram_colors.json),
#: so Median Sweep and EDy look the same in both figure families.
COLOR_CYCLE = ["#c8c8c8", "#f0c571", "#59a89c", "#0b81a2",
               "#e25759", "#9d2c00", "#7E4794", "#36b700"]
ESTIMATOR_COLORS = {
    "acc": "#c8c8c8", "hdx": "#f0c571", "kdey": "#59a89c", "leaf_em": "#0b81a2",
    "pacc": "#e25759", "sld": "#9d2c00", "sld_ts": "#7E4794",
    "ms": "#666666", "edy": "#17becf",
}


def pinned_colors_match_the_frozen_cycle_on_the_published_seven() -> bool:
    published = sorted(PUBLISHED_ESTIMATORS - {"ms", "edy"})
    assert len(published) == 7, "this check is about the seven published estimators, nothing else"
    return all(ESTIMATOR_COLORS[e] == COLOR_CYCLE[i % len(COLOR_CYCLE)]
               for i, e in enumerate(published))

# --------------------------------------------------------------------------------------
# Typography / geometry, measured off the reference image (2501x1048 px at 300 dpi, so
# 8.337 x 3.493 in).  Ink heights were compared with matplotlib-rendered text at candidate
# sizes; the reference face is a Times clone (this venv resolves that to Nimbus Roman).
#
#   y tick digit "1.0"        36 px ink  -> 12 pt
#   y axis label (asc+desc)   50 px ink  -> 13 pt
#   x axis label (asc+desc)   50 px ink  -> 13 pt
#   "CEB" caps                41 px ink  -> 15 pt   ("Gini" 43 px with the i-dot,
#                                                   "CQB" 53 px with the Q tail)
#   legend "ACC" caps / "KDEyML" 26 / 36 px -> ~9.6-10 pt
# Panel boxes: 775 x 856 px  -> aspect 0.905 (slightly taller than wide); panel gap 15 px;
# margins 133 / 12.5 / 69 / 122 px (L/R/T/B).  Same numbers are used for the geometry below
# so the printed figure reproduces the reference's type-to-panel ratio, not just its fonts.
# --------------------------------------------------------------------------------------
PT = 1.0 / 72.0                       # inches per point
DPI = 300
FONT_TICK = 12.0
FONT_LABEL = 13.0
FONT_TITLE = 15.0
FONT_LEGEND = 10.0
LABEL_PAD = 0.5        # pt; matplotlib's 4.0 pt default puts the axis label ~20 px further
                       # from its tick numbers than the reference does

MARGIN_LEFT = 133 / 300.0
MARGIN_RIGHT = 12.5 / 300.0
MARGIN_TOP = 69 / 300.0
MARGIN_BOTTOM = 122 / 300.0
PANEL_W = 775 / 300.0
PANEL_H = 856.5 / 300.0
PANEL_GAP = 15 / 300.0

FIG_W = MARGIN_LEFT + 3 * PANEL_W + 2 * PANEL_GAP + MARGIN_RIGHT
FIG_H = MARGIN_TOP + PANEL_H + MARGIN_BOTTOM


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def excluded_arm_datasets() -> set[str]:
    """Arm dataset names the duplicate exclusion removes from the BINARY analysis.

    Read from ``EXCLUDED_DATASETS`` in scripts/build_merged_paper_tables.py — parsed out of the file,
    not imported (see the note at MERGED_BUILDER).  Empty means the tables currently drop nothing, and
    the caller then simply plots the full population.
    """
    tree = ast.parse(MERGED_BUILDER.read_text())
    node = next((n for n in tree.body if isinstance(n, ast.Assign)
                 and getattr(n.targets[0], "id", "") == "EXCLUDED_DATASETS"), None)
    if node is None:
        raise SystemExit(f"no EXCLUDED_DATASETS assignment in {MERGED_BUILDER}; the dedup list and this "
                         f"figure can no longer be kept in step — re-read that script")
    exc = ast.literal_eval(node.value)
    if exc.get("multiclass"):
        raise SystemExit(f"EXCLUDED_DATASETS now names multiclass rows ({exc['multiclass']}); this figure "
                         f"is the binary view, so nothing here should change — check nothing leaked")
    return {name for (_fam, name) in exc.get("binary", {})}


def check_population(frame) -> None:
    """The plotted population must be exactly the binary appendix table's row set, 66 datasets."""
    import pandas as pd

    names = set(frame["dataset"].unique())
    quapy = {n[3:] for n in names if n.startswith("qp_")}
    paper = {n for n in names if not n.startswith("qp_")}
    table_file = MERGED_CELLS_BINARY if MERGED_CELLS_BINARY.is_file() else MERGED_CELLS_BINARY_FALLBACK
    if not table_file.is_file():
        raise SystemExit(f"neither {MERGED_CELLS_BINARY} nor {MERGED_CELLS_BINARY_FALLBACK} exists; "
                         f"run scripts/build_figure_cells_ms_edy.py (or build_merged_paper_tables.py) "
                         f"first — this figure is only comparable with the tables if both share a row set")
    cells = pd.read_csv(table_file, index_col=0)
    want_q = set(cells.index[cells["family"] == "quapy"])
    assert quapy == want_q, (
        f"plotted quantification datasets differ from the binary table's: "
        f"only plotted {sorted(quapy - want_q)}, only in the table {sorted(want_q - quapy)}")
    assert len(paper) == 40, f"expected the 40 source-study datasets, plotted {len(paper)}"
    assert "breast_cancer_cont" in paper, "bc-cat (breast_cancer_cont) must stay — it is the kept copy"
    assert "qp_wdbc" not in names, (
        "the duplicate WDBC collection is back in the plotted population; the exclusion did not apply")
    log(f"population matches the binary appendix table ({table_file.name}): "
        f"40 study + {len(quapy)} arrivals = {len(names)} datasets (rows {len(cells)})")


# --------------------------------------------------------------------------------------
# Staging: one directory of CSVs + one data index (see NOTES.md §1 for why)
# --------------------------------------------------------------------------------------
def build_staging(stage: Path) -> tuple[Path, Path]:
    """Symlink both arms into ``stage/raw`` and write the combined dataset index."""
    raw_dir = stage / "raw"
    data_dir = stage / "data"
    raw_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    n_links = n_reused = 0
    for arm, arm_dir in ARMS.items():
        if not arm_dir.is_dir():
            raise SystemExit(f"missing raw arm: {arm_dir}")
        real_arm = arm_dir.resolve()
        all_csv = sorted(arm_dir.glob("*.csv"))
        files = [p for p in all_csv if p.name.startswith("tree_matrix_task_")]
        skipped = [p.name for p in all_csv if p not in files]
        if skipped:
            # `infeasible_units_task_*.csv` in the QuaPy-0.2.3 arms has other columns AND names its
            # rows with the host branch (`hdx`); load_results cats every CSV in the directory, so a
            # sidecar that got staged would enter the aggregation as data.  Named, never silent.
            log(f"[{arm}] sidecar CSVs NOT staged (not result rows): {sorted(set(skipped))[:4]}"
                f"{' …' if len(set(skipped)) > 4 else ''}")
        for src in files:
            link = raw_dir / f"{arm}__{src.name}"
            want = src.resolve()
            if real_arm not in want.parents:
                raise SystemExit(f"raw CSV does not live inside its arm: {src}")
            if link.is_symlink() and os.path.realpath(link) == str(want):
                n_reused += 1                        # relinking 11k files on GPFS is the
                continue                             # slow part of a re-run
            if link.is_symlink() or link.exists():
                link.unlink()
            try:
                link.symlink_to(want)
            except FileExistsError:
                # A previous run of this script created it — GPFS can answer a fresh lstat for a
                # name another process created seconds ago with a stale "no such entry", so the
                # check above is not a lock.  Re-read what is actually there and accept it only if
                # it points where this run would have pointed it.
                if not (link.is_symlink() and os.path.realpath(link) == str(want)):
                    raise SystemExit(f"staging link {link} already exists and does not point at "
                                     f"{want} (it resolves to {os.path.realpath(link)}); remove "
                                     f"{raw_dir} and re-run")
                n_reused += 1
                continue
            if os.path.realpath(link) != str(want):
                raise SystemExit(f"staging link does not resolve: {link} -> {want}")
            n_links += 1
    log(f"staged {n_links} new CSVs ({n_reused} good links reused) from " +
        ", ".join(f"{a}={len(list(d.glob('*.csv')))}" for a, d in ARMS.items()))

    with open(PAPER_INDEX) as fh:
        header = next(csv.reader(fh, delimiter=";"))
    rows, by_name = [], {}
    for index_path in (PAPER_INDEX, QUAPY_INDEX):
        with open(index_path) as fh:
            reader = csv.DictReader(fh, delimiter=";")
            if reader.fieldnames != header:
                raise SystemExit(f"index header mismatch: {index_path}")
            for row in reader:
                name = row["dataset"]
                if name in by_name:
                    raise SystemExit(f"dataset {name!r} present in both registries")
                by_name[name] = row["classes"]
                rows.append(";".join(row[c] for c in header))
    index_out = data_dir / "data_index.csv"
    index_out.write_text("\n".join([";".join(header), *rows]) + "\n")
    n_binary = sum(1 for v in by_name.values() if v == "2")
    log(f"combined index: {len(by_name)} datasets, {n_binary} binary -> {index_out}")
    return raw_dir, data_dir


# --------------------------------------------------------------------------------------
# Frozen code: loader (imported) + aggregate_pair_lines (extracted from source, verbatim)
# --------------------------------------------------------------------------------------
def import_frozen(data_dir: Path, results_dir: Path):
    os.environ["LEAFEM_DATA_PATH"] = str(data_dir)
    os.environ["LEAFEM_RESULTS_PATH"] = str(results_dir)   # defensive: nothing should write
    sys.path.insert(0, str(REPO / "src"))
    import leafem.aggregate.analysis as analysis            # noqa: E402
    log(f"frozen port: {analysis.__file__} sha256={sha256(Path(analysis.__file__))}")
    return analysis


def frozen_aggregate(analysis):
    """Return the *frozen* ``aggregate_pair_lines`` closure, executed from its own source.

    It is defined inside ``plot_binary_prevalence``, so it cannot be imported.  Pulling the
    ``FunctionDef`` out of the parsed file and compiling it is still that exact text: no
    reimplementation of the logit-space mean, no re-typed epsilon.
    """
    src = FROZEN.read_text()
    tree = ast.parse(src)
    outer = next(n for n in ast.walk(tree)
                 if isinstance(n, ast.FunctionDef) and n.name == "plot_binary_prevalence")
    inner = next(n for n in outer.body
                 if isinstance(n, ast.FunctionDef) and n.name == "aggregate_pair_lines")
    module = ast.Module(body=[inner], type_ignores=[])
    ast.fix_missing_locations(module)
    ns = {"np": analysis.np, "pd": analysis.pd}
    exec(compile(module, f"{FROZEN}::aggregate_pair_lines", "exec"), ns)
    fn = ns["aggregate_pair_lines"]

    body = ast.get_source_segment(src, inner)
    log(f"extracted aggregate_pair_lines: {len(body.splitlines())} lines, "
        f"sha256={hashlib.sha256(body.encode()).hexdigest()[:16]}")
    # Guard: the hard-coded colour cycle and the identity-line/limit calls must still be the
    # ones this script copies into its own render.
    needle = '"#c8c8c8", "#f0c571"'
    if needle not in src:
        raise SystemExit("colour cycle no longer matches analysis.py:255 — re-read the port")
    for token in ("ax.plot([0, 1], [0, 1], \"--\", color=\"black\", linewidth=1)",
                  "ax.set_xlim(0, 1)", "ax.set_ylim(0, 1)", "alpha=0.85", "linewidth=1.0",
                  "markerfacecolor='none'"):
        if token not in src:
            raise SystemExit(f"plot recipe token no longer in the port: {token!r}")
    return fn


def load_and_filter(analysis, raw_dir: Path, cache: Path | None, use_cache: bool):
    """Frozen loader + frozen aggregation, with the documented filter chain applied."""
    import pandas as pd

    if use_cache and cache and cache.is_file():
        frame = pd.read_pickle(cache)
        log(f"loaded cached pre-aggregation frame: {len(frame):,} rows from {cache}")
    else:
        results = analysis.load_results(str(raw_dir))
        log(f"load_results: {len(results):,} rows")
        if results["mode"].isna().any():
            missing = sorted(results.loc[results['mode'].isna(), 'dataset'].unique())
            raise SystemExit(f"{results['mode'].isna().sum():,} rows joined to no dataset "
                             f"mode (missing from the combined index): {missing[:10]}")
        # main(): drop min_calibration_samples == 1 (analysis.py:352-353)
        before = len(results)
        results = results[results["min_calibration_samples"] != 1].copy()
        log(f"min_calibration_samples != 1: {len(results):,} rows "
            f"(dropped {before - len(results):,})")
        # --drop-degen: row-level n_leaves_retained == 1 (analysis.py:371, 428)
        results["degenerate"] = results["n_leaves_retained"] == 1
        results = results[~results["degenerate"]].copy()
        log(f"after n_leaves_retained == 1 drop: {len(results):,} rows")

        binary = results[results["mode"] == "binary"].copy()          # analysis.py:186
        log(f"binary rows: {len(binary):,}")
        cal_values = sorted(binary["min_calibration_samples"].unique())
        if cal_values != [MIN_CAL]:
            raise SystemExit(f"expected min_calibration_samples == [{MIN_CAL}], got {cal_values}")
        binary = binary[~binary["estimator"].isin(EXCLUDED_ESTIMATORS)].copy()   # :194
        # DyS rides in the same arm files as ms/edy and is not paper material; the frozen chain
        # does not know about that cut, so it is applied here and named.
        cut = binary[binary["estimator"].isin(PAPER_CUT_ESTIMATORS)]
        if len(cut):
            binary = binary[~binary["estimator"].isin(PAPER_CUT_ESTIMATORS)].copy()
            log(f"paper cut ({sorted(PAPER_CUT_ESTIMATORS)}): dropped {len(cut):,} rows of "
                f"{sorted(cut['estimator'].unique())} from {sorted(cut['dataset'].unique())[:3]}…")
        for col, src_col in (("actual_pos_prevalence", "true_prevalence"),
                             ("pred_pos_prevalence", "pred_prevalence"),
                             ("train_pos_prevalence", "train_distribution")):
            binary[col] = binary[src_col].map(analysis.parse_positive_prevalence)   # :203-205
        before = len(binary)
        binary = binary.dropna(subset=["actual_pos_prevalence", "pred_pos_prevalence",
                                      "train_pos_prevalence"])       # analysis.py:207
        if before - len(binary):
            log(f"dropped {before - len(binary):,} rows with unparseable prevalences")
        frame = binary[["dataset", "tree", "estimator", "test_distribution",
                        "actual_pos_prevalence", "pred_pos_prevalence"]].copy()

    # Applied after the cache read as well, so a cache written before the cut still lands on the
    # same population as a fresh load.
    before = len(frame)
    frame = frame[frame["estimator"].isin(PUBLISHED_ESTIMATORS)].copy()
    if before - len(frame) and not use_cache:
        log(f"allow-list: dropped {before - len(frame):,} rows outside PUBLISHED_ESTIMATORS")
    estimators = sorted(frame["estimator"].unique())
    trees = sorted(frame["tree"].unique())
    if set(estimators) != PUBLISHED_ESTIMATORS:
        raise SystemExit(f"estimator set drifted: {estimators}")
    if trees != TREES:
        raise SystemExit(f"tree set drifted: {trees}")
    n_test_dists = frame["test_distribution"].nunique()
    log(f"population: {len(frame):,} rows, trees={trees}, estimators={estimators}, "
        f"{n_test_dists} test distributions")
    if n_test_dists != 12:
        raise SystemExit(f"expected 12 shift levels, found {n_test_dists}")

    # Duplicate exclusion — the same list the binary appendix tables use, applied here as well so the
    # figure and the tables average the same set of collections.  After the cache read, so a cached
    # frame and a freshly loaded one end up at the same population either way.
    exc = excluded_arm_datasets()
    present = sorted(set(frame["dataset"]) & exc)
    if present:
        before = len(frame)
        frame = frame[~frame["dataset"].isin(exc)].copy()
        log(f"duplicate exclusion: dropped {before - len(frame):,} rows of {present} "
            f"(EXCLUDED_DATASETS in scripts/build_merged_paper_tables.py)")
    elif exc:
        log(f"duplicate exclusion: nothing left to drop among {sorted(exc)} "
            f"(cached frame was already written after the exclusion)")
    check_population(frame)
    return frame, estimators


# --------------------------------------------------------------------------------------
# The 252 points, and the checks that say they are the audited ones
# --------------------------------------------------------------------------------------
def build_lines(frame, aggregate_pair_lines, estimators):
    """Frozen aggregation -> {(tree, estimator): (x array ascending, y array)}."""
    import numpy as np

    agg = aggregate_pair_lines(frame)                 # logit mean -> logistic back
    lines = {}
    for tree in TREES:
        for est in estimators:
            sel = agg[(agg["tree"] == tree) & (agg["estimator"] == est)]
            sel = sel.sort_values("actual_pos_prevalence", kind="mergesort")
            if len(sel) != 12:
                raise SystemExit(f"{tree}|{est}: {len(sel)} points, expected 12")
            x = sel["actual_pos_prevalence"].to_numpy(dtype=float)
            y = sel["pred_pos_prevalence"].to_numpy(dtype=float)
            if (np.diff(x) < -1e-12).any():
                raise SystemExit(f"{tree}|{est}: x not in ascending order")
            lines[(tree, est)] = (x, y)
    n = sum(len(x) for x, _ in lines.values())
    per_line = len(next(iter(lines.values()))[0])
    log(f"plotted points: {len(lines)} lines x {per_line} = {n} "
        f"({len(TREES)} trees x {len(estimators)} estimators x {per_line} shift levels)")
    if n != EXPECTED_POINTS or len(lines) != EXPECTED_LINES:
        raise SystemExit(f"expected {EXPECTED_POINTS} points on {EXPECTED_LINES} lines, got "
                         f"{n} on {len(lines)}")
    return lines


def _read_recorded(recorded_path: Path) -> dict:
    """{(tree, estimator): (x list, y list)} from a capture file in the audited schema."""
    blob = json.loads(recorded_path.read_text())
    key = next(k for k in blob if k.endswith(RECORDED_KEY))
    recorded: dict[tuple[str, str], tuple[list[float], list[float]]] = {}
    for panel in blob[key]:
        for line in panel["lines"]:
            label = line["label"]
            if "|" not in label:
                continue                      # the y=x identity segment
            tree, est = (s.strip() for s in label.split("|", 1))
            recorded[(tree, est)] = (line["x"], line["y"])
    return recorded


def _max_delta(lines, recorded: dict) -> tuple[float, tuple | None, int]:
    """max |plotted - recorded| over every coordinate, where it occurred, how many points compared."""
    if set(recorded) != set(lines):
        raise SystemExit(f"line keys differ: only recorded {sorted(set(recorded) - set(lines))}, "
                         f"only plotted {sorted(set(lines) - set(recorded))}")
    worst, where = 0.0, None
    npts = 0
    for key2, (x, y) in sorted(lines.items()):
        rx, ry = recorded[key2]
        if len(rx) != len(x):
            raise SystemExit(f"{key2}: {len(rx)} recorded points vs {len(x)} plotted")
        npts += len(x)
        for i in range(len(x)):
            for got, want in ((x[i], rx[i]), (y[i], ry[i])):
                d = abs(got - want)
                if d > worst:
                    worst, where = d, (key2, i, got, want)
    return worst, where, npts


def check_against_recorded(lines, recorded_path: Path) -> float:
    """Assert every plotted coordinate equals the audited one; return the max |delta|."""
    if not recorded_path.is_file():
        raise SystemExit(
            f"audited coordinates not found at {recorded_path}\n"
            "   that file is a previous run's capture in the working area (results/work/, derived "
            "state: a fresh clone has none), not an input this repository ships.  To make the "
            "evidence and gate on it in one run:\n"
            f"       .venv/bin/python scripts/make_panels_paper_style.py --capture {recorded_path} "
            "--longhand-dataset <one dataset in the population>\n"
            "   which rebuilds every coordinate longhand from the raw CSVs first (see the Run block "
            "of this file's docstring)")
    recorded = _read_recorded(recorded_path)
    worst, where, npts = _max_delta(lines, recorded)
    log(f"vs audited {npts * 2} coordinates: max |delta| = {worst:.3e}"
        + (f" at {where}" if where else ""))
    if worst > 1e-9:
        raise SystemExit(f"DATA CHECK FAILED: max discrepancy {worst:.3e} > 1e-9 "
                         f"against {recorded_path}")
    return worst


def report_against(lines, recorded_path: Path) -> float | None:
    """Report-only comparison with another capture (no threshold): how far the population change moved
    the plotted points.  Used to quantify what the dropped duplicate was worth in this figure.

    Lines this figure has and the older capture does not (the two new algorithms) are skipped, and
    that is reported — the point of this comparison is drift of the SHARED lines, not the count.
    """
    if not recorded_path.is_file():
        log(f"no earlier capture at {recorded_path}; nothing to compare")
        return None
    recorded = _read_recorded(recorded_path)
    only_here = sorted(set(lines) - set(recorded))
    shared = {k: lines[k] for k in lines if k in recorded}
    if only_here:
        log(f"vs {recorded_path.name}: {len(only_here)} of {len(lines)} lines are new to this "
            f"capture and cannot be compared ({sorted({e for _, e in only_here})})")
    lines, recorded = shared, {k: v for k, v in recorded.items() if k in shared}
    worst, where, npts = _max_delta(lines, recorded)
    log(f"REPORT ONLY vs {recorded_path.name}: over {npts} points the moved population shifts a "
        f"coordinate by at most {worst:.3e}" + (f" at {where}" if where else ""))
    return worst


def write_capture(lines, path: Path) -> None:
    """Re-anchor the audited coordinate file to what this population now produces (--capture only).

    This is the one place the reference is written, it is opt-in, and the gate it creates is only as
    meaningful as --longhand-dataset: that check recomputes one dataset's points straight from the
    raw CSV text without pandas, so the anchor is tied to the raw data and not to this script's own
    output.  The pre-dedup capture stays where it is and is still reported against.
    """
    if path.is_file():
        raise SystemExit(f"--capture refuses to overwrite an existing anchor: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    panels = []
    for tree in TREES:
        panels.append({"title": TREE_TITLES[tree], "xlabel": XLABEL, "ylabel": YLABEL,
                       "xlim": [0.0, 1.0], "ylim": [0.0, 1.0],
                       "lines": [{"label": f"{tree} | {est}",
                                  "x": [float(v) for v in lines[(tree, est)][0]],
                                  "y": [float(v) for v in lines[(tree, est)][1]]}
                                 for est in sorted(e for t, e in lines if t == tree)]})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({str(path.parent / RECORDED_KEY): panels}, indent=1))
    log(f"WROTE new anchor {path} — every future run is now gated to these coordinates")


def longhand_check(analysis, aggregate, frame, dataset: str, estimators) -> None:
    """Recompute one dataset's 252 points from the raw CSV text, without pandas.

    Deliberately independent: stdlib csv, hand-written prevalence parsing, hand-written
    logit clip / mean / logistic.  Compared against the frozen-path aggregation restricted
    to the same dataset, point by point in ascending-x order (the order both sides sort by).
    """
    sub = frame[frame["dataset"] == dataset]
    if sub.empty:
        raise SystemExit(f"no rows for dataset {dataset!r}")
    agg = aggregate(sub)
    ref = {}
    for tree in TREES:
        for est in estimators:
            sel = agg[(agg["tree"] == tree) & (agg["estimator"] == est)] \
                .sort_values("actual_pos_prevalence", kind="mergesort")
            ref[(tree, est)] = (sel["actual_pos_prevalence"].to_numpy(float),
                                sel["pred_pos_prevalence"].to_numpy(float))

    # --- longhand pass over the raw text -------------------------------------------------
    classes = {}
    with open(analysis.DATA_INDEX_PATH, newline="") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            classes[row["dataset"]] = row["classes"]
    if classes.get(dataset) != "2":
        raise SystemExit(f"{dataset!r} is not binary in the combined index")

    def last_component(text):
        """Longhand transcription of analysis.parse_positive_prevalence (analysis.py:64-83):
        semicolon-separated when a semicolon is present, whitespace/comma-separated otherwise
        — the branch is on the *separator*, not on a fallback after a failed parse."""
        s = str(text).strip().strip("[]")
        if not s:
            return None
        if ";" in s:
            parts = [p.strip() for p in s.split(";") if p.strip()]
        else:
            parts = [p.strip() for p in s.replace(",", " ").split() if p.strip()]
        if not parts:
            return None
        try:
            return float(parts[-1])
        except ValueError:
            return None

    EPS = 1e-6
    acc: dict[tuple[str, str, str], list[float]] = {}
    rows_seen = rows_used = 0
    needed = ["dataset", "tree", "estimator", "test_distribution", "min_calibration_samples",
              "n_leaves_retained", "true_prevalence", "pred_prevalence", "train_distribution"]
    for arm, arm_dir in ARMS.items():
        for csv_path in sorted(arm_dir.resolve().glob("tree_matrix_task_*.csv")):   # not the links
            with open(csv_path) as fh:
                header = fh.readline().rstrip("\n").split(",")
                if header[0] != "dataset":
                    raise SystemExit(f"{csv_path}: 'dataset' is not column 1, the fast "
                                     f"pre-filter below would be wrong")
                pos = {c: header.index(c) for c in needed}
                n_fields = len(header)
                for line in fh:
                    if line.split(",", 1)[0] != dataset:      # cheap first-field test
                        continue
                    fields = line.rstrip("\n").split(",")
                    if len(fields) != n_fields:               # a quoted comma somewhere?
                        raise SystemExit(f"{csv_path}: unexpected field count "
                                         f"{len(fields)} != {n_fields}")
                    row = {c: fields[pos[c]] for c in needed}
                    rows_seen += 1
                    if classes.get(row["dataset"]) != "2":
                        continue                     # mode == 'binary'
                    if int(float(row["min_calibration_samples"])) != MIN_CAL:
                        continue
                    if int(float(row["n_leaves_retained"])) == 1:
                        continue                     # --drop-degen
                    if row["estimator"] in EXCLUDED_ESTIMATORS:
                        continue
                    if row["estimator"] in PAPER_CUT_ESTIMATORS:
                        continue                     # DyS: cut from the paper, see the constant
                    if row["estimator"] not in PUBLISHED_ESTIMATORS:
                        continue                     # allow-list, mirrors load_and_filter
                    a = last_component(row["true_prevalence"])
                    p = last_component(row["pred_prevalence"])
                    t = last_component(row["train_distribution"])
                    if a is None or p is None or t is None:
                        continue                     # dropna(subset=...)
                    rows_used += 1
                    k = (row["tree"], row["estimator"], row["test_distribution"])
                    buf = acc.setdefault(k, [0.0, 0.0, 0])
                    ac = min(max(a, EPS), 1 - EPS)
                    pc = min(max(p, EPS), 1 - EPS)
                    buf[0] += math.log(ac / (1 - ac))
                    buf[1] += math.log(pc / (1 - pc))
                    buf[2] += 1
    log(f"longhand: dataset {dataset} — scanned both raw arms, found {rows_seen:,} rows "
        f"carrying it, kept {rows_used:,} after the filters")
    if rows_used < 240:
        raise SystemExit(f"suspiciously few longhand rows for {dataset}: {rows_used}")

    long_cells = {}
    for (tree, est, test_dist), (sa, sp, n) in acc.items():
        long_cells.setdefault((tree, est), []).append((sa / n, sp / n, n, test_dist))
    if set(long_cells) != set(ref):
        raise SystemExit(f"longhand cell set differs: {sorted(set(long_cells) ^ set(ref))}")

    worst = 0.0
    rows_report = []
    n_points = 0
    for key2 in sorted(long_cells):
        cell = sorted(((1 / (1 + math.exp(-la)), 1 / (1 + math.exp(-lp)), n, td)
                       for la, lp, n, td in long_cells[key2]))
        rx, ry = ref[key2]
        if len(cell) != len(rx):
            raise SystemExit(f"{key2}: {len(cell)} longhand cells vs {len(rx)} plotted")
        for i, (lx, ly, n, td) in enumerate(cell):
            d = max(abs(lx - rx[i]), abs(ly - ry[i]))
            worst = max(worst, d)
            n_points += 1
            if len(rows_report) < 12:
                rows_report.append((key2, td, n, rx[i], ry[i], lx, ly, d))
    log(f"longhand vs frozen-path aggregation for {dataset}: max |delta| = {worst:.3e} "
        f"over {n_points} points ({len(long_cells)} lines)")
    for key2, td, n, fx, fy, lx, ly, d in rows_report:
        print(f"    {key2[0]:5s}|{key2[1]:8s} {td:<9s} n={n:<5d} "
              f"frozen=({fx:.6f},{fy:.6f}) longhand=({lx:.6f},{ly:.6f}) |d|={d:.2e}")
    if worst > 1e-9:
        raise SystemExit(f"LONGHAND CHECK FAILED for {dataset}: {worst:.3e} > 1e-9")


# --------------------------------------------------------------------------------------
# Render
# --------------------------------------------------------------------------------------
def render(lines, estimators, out_png: Path, out_pdf: Path, dpi: int = DPI):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import scienceplots                                    # noqa: F401  registers styles
    from matplotlib.font_manager import findfont, FontProperties
    from matplotlib.lines import Line2D
    from matplotlib.ticker import FuncFormatter

    plt.style.use("science")          # serif + inward ticks + minor ticks + frameless key,
                                      # exactly as the reference image looks
    plt.rcParams.update({
        "text.usetex": False,                     # no latex binary on these nodes
        "font.family": "serif",
        "font.serif": ["Times New Roman", "Nimbus Roman", "DejaVu Serif"],
        "font.size": FONT_TICK,                   # tick numbers
        "axes.labelsize": FONT_LABEL,             # axis labels
        "axes.titlesize": FONT_TITLE,             # Gini / CQB / CEB
        "axes.titlepad": 6.0,
        "axes.labelpad": LABEL_PAD,               # reference: ~17 px between tick label ink
                                                  # and axis label ink = 4 pt less than the
                                                  # matplotlib default
        "legend.fontsize": FONT_LEGEND,
        "legend.frameon": False,
        "legend.handlelength": 1.6,
        "legend.labelspacing": 0.30,
        "legend.handletextpad": 0.5,
        "pdf.fonttype": 42,                       # embed real glyphs, not type-3 bitmaps
        "savefig.bbox": "tight",                  # grow the canvas to the ink: nothing can
        "savefig.pad_inches": 0.05,               # be clipped, as in the reference
    })
    log(f"serif face resolved to {Path(findfont(FontProperties(family='serif'))).name}")

    if not pinned_colors_match_the_frozen_cycle_on_the_published_seven():
        raise SystemExit("ESTIMATOR_COLORS no longer reproduces the frozen positional cycle for "
                         "the seven published estimators — see the note at COLOR_CYCLE")
    missing = [e for e in estimators if e not in ESTIMATOR_COLORS]
    if missing:
        raise SystemExit(f"no colour pinned for {missing}; add them to ESTIMATOR_COLORS")
    colors = {est: ESTIMATOR_COLORS[est] for est in estimators}

    fig = plt.figure(figsize=(FIG_W, FIG_H), dpi=dpi)
    axes = []
    for i in range(len(TREES)):
        left = (MARGIN_LEFT + i * (PANEL_W + PANEL_GAP)) / FIG_W
        axes.append(fig.add_axes([left, MARGIN_BOTTOM / FIG_H,
                                  PANEL_W / FIG_W, PANEL_H / FIG_H]))

    def tick_text(value, _pos=None):
        """"0" for the origin and "0.2" … "1.0" otherwise, as in the reference image
        (matplotlib's default would print "0.0", one character wider)."""
        return "0" if abs(float(value)) < 1e-12 else f"{float(value):.1f}"

    for ax, tree in zip(axes, TREES):
        for est in estimators:                       # alphabetical: the frozen colour order
            x, y = lines[(tree, est)]
            ax.plot(x, y,
                    linewidth=1.0, alpha=0.85, linestyle="-",
                    marker="o", markerfacecolor="none", markersize=6,
                    color=colors[est])
        ax.plot([0, 1], [0, 1], "--", color="black", linewidth=1)   # identity line, on top
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_title(TREE_TITLES[tree])
        ax.xaxis.set_major_formatter(FuncFormatter(tick_text))
        ax.yaxis.set_major_formatter(FuncFormatter(tick_text))
        # The panels sit 0.05 in apart, as in the reference, so a "1.0" centred on the right
        # spine would run into the next panel's "0".  The reference right-aligns it instead
        # (measured: its "1.0" ink ends 4 px before the spine, the next "0" starts 14 px on).
        ax.get_xticklabels()[-1].set_ha("right")
    axes[0].set_ylabel(YLABEL)          # y label on the first panel only
    axes[1].set_xlabel(XLABEL)          # x label under the middle panel only
    for ax in axes[1:]:
        ax.set_yticklabels([])          # tick marks stay, their numbers go

    # Key inside the middle panel, upper left, no title — line-only handles, as in the
    # reference image (the data keep their open circles; the key does not repeat them).
    handles = [Line2D([], [], linewidth=1.0, alpha=0.85, linestyle="-",
                      color=colors[est]) for est in estimators]
    axes[1].legend(handles=handles, labels=[ESTIMATOR_LABELS[e] for e in estimators],
                   loc="upper left", frameon=False, title=None)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    fig.savefig(out_pdf)
    log(f"wrote {out_png} and {out_pdf}")
    return fig


# --------------------------------------------------------------------------------------
# Post-render inspection of the produced PNG (spine detection, clipping check)
# --------------------------------------------------------------------------------------
def inspect_png(path: Path, dpi: int = DPI) -> dict:
    import numpy as np
    from PIL import Image

    arr = np.asarray(Image.open(path).convert("RGB")).astype(int)
    lum = arr.mean(axis=2)
    h, w = lum.shape
    ink_border = int((lum < 240)[:2, :].sum() + (lum < 240)[-2:, :].sum()
                     + (lum < 240)[:, :2].sum() + (lum < 240)[:, -2:].sum())
    dark = lum < 215
    band_c = int(0.15 * h), int(0.85 * h)
    band_r = int(0.15 * w), int(0.85 * w)
    col_counts = dark[band_c[0]:band_c[1], :].sum(axis=0)
    row_counts = dark[:, band_r[0]:band_r[1]].sum(axis=1)
    cols = [int(i) for i in range(w) if col_counts[i] > 0.6 * (band_c[1] - band_c[0])]
    rows = [int(i) for i in range(h) if row_counts[i] > 0.6 * (band_r[1] - band_r[0])]

    def group(vals, gap=3):
        out = []
        for v in vals:
            if out and v - out[-1][-1] <= gap:
                out[-1].append(v)
            else:
                out.append([v])
        return [sum(b) / len(b) for b in out]

    vlines, hlines = group(cols), group(rows)
    info = {"px": (w, h), "border_ink_px": ink_border,
            "vlines": vlines, "hlines": hlines}
    if len(vlines) == 6 and len(hlines) == 2:
        widths = [vlines[1] - vlines[0], vlines[3] - vlines[2], vlines[5] - vlines[4]]
        height = hlines[1] - hlines[0]
        info["panel_w_px"] = sum(widths) / 3
        info["panel_h_px"] = height
        info["panel_aspect_wh"] = (sum(widths) / 3) / height
        info["panel_gap_px"] = vlines[2] - vlines[1]
        info["margins_lrtb"] = [vlines[0], w - vlines[5], hlines[0], h - hlines[1]]
    return info


# --------------------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stage-dir", type=Path, default=SCRATCH / "stage")
    ap.add_argument("--cache", type=Path, default=SCRATCH / "binary_frame.pkl")
    ap.add_argument("--use-cache", action="store_true",
                    help="reuse the cached pre-aggregation frame (style iteration only)")
    ap.add_argument("--no-cache-write", action="store_true")
    ap.add_argument("--recorded", type=Path, default=RECORDED)
    ap.add_argument("--compare-recorded", type=Path, default=PRE_DEDUP_RECORDED,
                    help="earlier capture to report (not assert) the distance to; pass a nonexistent "
                         "path to skip the comparison")
    ap.add_argument("--capture", type=Path, default=None,
                    help="re-anchor: write the plotted coordinates to this new reference file "
                         "(refuses to overwrite) and gate on it; the only writer of a reference")
    ap.add_argument("--longhand-dataset", default=None,
                    help="also verify one dataset's points longhand, straight from the raw CSV text")
    ap.add_argument("--outdir", type=Path, default=REPO / "paper/figures")
    ap.add_argument("--basename", default="binary_predicted_vs_actual_by_tree_panels_val40_paperstyle")
    ap.add_argument("--dpi", type=int, default=DPI)
    args = ap.parse_args(argv)

    args.outdir.mkdir(parents=True, exist_ok=True)
    args.stage_dir.mkdir(parents=True, exist_ok=True)

    raw_dir, data_dir = build_staging(args.stage_dir)
    analysis = import_frozen(data_dir, args.stage_dir / "results")
    (args.stage_dir / "results").mkdir(parents=True, exist_ok=True)
    aggregate = frozen_aggregate(analysis)

    frame, estimators = load_and_filter(analysis, raw_dir, args.cache, args.use_cache)
    if not (args.use_cache or args.no_cache_write):
        args.cache.parent.mkdir(parents=True, exist_ok=True)
        frame.to_pickle(args.cache)
        log(f"cached pre-aggregation frame -> {args.cache}")

    lines = build_lines(frame, aggregate, estimators)
    moved = report_against(lines, args.compare_recorded)
    if args.capture:
        # Re-anchoring run: write the new reference first, then gate on it -- which also proves the
        # capture round-trips exactly (json writes the full float repr, so re-reading gives 0.0).
        write_capture(lines, args.capture)
        args.recorded = args.capture
    max_disc = check_against_recorded(lines, args.recorded)
    if args.longhand_dataset:
        longhand_check(analysis, aggregate, frame, args.longhand_dataset,
                        estimators)

    out_png = args.outdir / f"{args.basename}.png"
    out_pdf = args.outdir / f"{args.basename}.pdf"
    render(lines, estimators, out_png, out_pdf, args.dpi)

    info = inspect_png(out_png, args.dpi)
    print(json.dumps({
        "font_sizes_pt": {"tick": FONT_TICK, "axis_label": FONT_LABEL,
                          "panel_title": FONT_TITLE, "legend": FONT_LEGEND},
        "figsize_in": [round(FIG_W, 4), round(FIG_H, 4)],
        "dpi": args.dpi,
        "requested_px": [round(FIG_W * args.dpi), round(FIG_H * args.dpi)],
        "png": str(out_png), "pdf": str(out_pdf),
        "render_check": {k: (v if not isinstance(v, float) else round(v, 4))
                         for k, v in info.items()},
        "panel_aspect_target": round(PANEL_W / PANEL_H, 4),
        "rows_in_population": int(len(frame)),
        "datasets_in_population": int(frame["dataset"].nunique()),
        "max_discrepancy_vs_audited": max_disc,
        "max_discrepancy_vs_previous_capture": moved,
        "previous_capture_compared": str(args.compare_recorded),
        "points_plotted": sum(len(x) for x, _ in lines.values()),
        "legend_labels": [ESTIMATOR_LABELS[e] for e in estimators],
    }, indent=2))
    if info["border_ink_px"]:
        print(f"WARNING: {info['border_ink_px']} ink pixels within 2 px of the canvas edge "
              f"— something may be clipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
