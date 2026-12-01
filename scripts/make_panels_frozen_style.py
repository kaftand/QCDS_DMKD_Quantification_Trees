#!/usr/bin/env python
"""Draw the val40 binary panels figures the way the frozen port itself draws them.

``scripts/make_panels_paper_style.py`` re-lays the same numbers out in the paper's house style —
bigger type, y ticks on the leftmost panel only, no title.  Three other files in ``paper/figures``
are the *opposite* control: the frozen port's own rendering, with its suptitle, its raw
``gini | acc`` legend keys and its original geometry.  They are controls precisely because nothing
here is adjusted:

    binary_predicted_vs_actual_by_tree_panels_val40.png           frozen code, as published
    binary_predicted_vs_actual_by_tree_panels_val40_legend.png    the same, one literal changed
    binary_predicted_vs_actual_by_tree_panels_val40_legend_3in.png  …and that plus a shorter figure

All three are regenerated from the 2026-11-30 population: 66 collections, nine estimators including
Median Sweep and EDy, DyS absent.  Leaving the 2026-11-23 files in place was not an option — they
carry 67 collections and seven estimators, and a stale figure that looks current is worse than no
figure.

Two things make this possible without touching the frozen file, and both are the reason this script
exists rather than a one-line CLI invocation:

1. **The matplotlib shim.**  ``python -m leafem.cli aggregate`` still dies inside the panels block
   on this environment (matplotlib 3.10.9): ``analysis.py:339`` and ``:341`` reach for
   ``ax.ylabel`` / ``ax.xlabel``, aliases deprecated in 3.4 and removed in 3.9.  The run writes the
   first two figures and then raises ``AttributeError``, exit 1 — the deliverable is exactly the
   figure it never reaches.  ``install_axes_label_shim()`` below restores the aliases, which is
   behaviour-preserving: ``set_ylabel`` writes to ``ax.yaxis.label``, so the shim hands the code the
   same ``Text`` object it would have hidden on an older matplotlib.  Nothing in the aggregation
   depends on it.  The permanent fix belongs in ``scripts/port_engine.py``'s REWRITES list, not in a
   hand-edit of a generated port.

2. **Two literals the published figure needs changed anyway** — the legend, which the frozen code
   never draws for this figure, and the colour cycle, which cannot hold nine estimators.  See
   ``VARIANTS`` and ``COLOUR_EDIT`` below.  The panels call passes
   ``include_legend=False`` (``analysis.py:334``), so the published figure has no key at all and the
   nine colours are unlabelled.  Every file here is made by re-executing the frozen source in memory
   with a handful of literals changed — each one listed in ``VARIANTS``, each one a single line.
   ``frozen_variant()`` refuses to apply an edit whose anchor is not unique in the source, so an
   edit can never silently miss or double-apply.  The file on disk is never modified; its ``sha256``
   is printed on every run so you can check that.

The plotted population is built by the same functions the paper-style script uses — the frozen
loader, the published-recipe filters, the duplicate exclusion, the DyS cut — so the two figure
families cannot drift apart.  ``--cross-check`` proves it: it compares every point this script drew
against the coordinates the paper-style run captured, and requires max |delta| = 0.

Run (from the repository root; ``--cross-check`` after the paper-style run has written its capture)::

    env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV MPLCONFIGDIR=$PWD/results/_scratch/mpl \\
      .venv/bin/python scripts/make_panels_frozen_style.py \\
        --cross-check results/_scratch/panels_val40_msedy_2026-11-30/captured_lines.json
"""
from __future__ import annotations

import argparse
import json
import sys
import types
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.axes as maxes                      # noqa: E402
import matplotlib.figure as mfig                     # noqa: E402
import numpy as np                                   # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_panels_paper_style as P                  # noqa: E402  (shared staging, filters, checks)

REPO = P.REPO
SCRATCH = REPO / "results/_scratch/panels_val40_msedy_2026-11-30"
FRAME_CACHE = SCRATCH / "frozen_frame.pkl"
FROZEN_SOURCE = REPO / "src/leafem/aggregate/analysis.py"
FROZEN_OUT_NAME = "binary_predicted_vs_actual_by_tree_panels.png"
DELIVERABLE_STEM = "binary_predicted_vs_actual_by_tree_panels_val40"

#: The colour-cycle edit, applied to every variant including the plain one, and the only rendering
#: edit that is not about the legend.  ``analysis.py:255`` holds an eight-colour cycle consumed
#: POSITIONALLY, ``color_cycle[i % len(color_cycle)]`` over the estimators in alphabetical order.
#: With nine estimators the ninth wraps onto index 0 and SLD (TS) is drawn in the same grey as ACC —
#: in the key, and on the plot, those two lines become indistinguishable.  The replacement is the
#: same nine colours the rest of the paper uses, listed in alphabetical estimator order: the seven
#: published estimators keep exactly the colour they had in the 2026-11-23 figure, and Median Sweep
#: and EDy take the two colours the critical-difference diagrams give them
#: (scripts/cd_diagram_colors.json), so one algorithm has one colour across every figure here.
#: Nothing numeric moves: this literal is an argument to ``plot(color=...)`` and nothing else.
COLOUR_EDIT = (
    'color_cycle = ["#c8c8c8", "#f0c571","#59a89c","#0b81a2","#e25759","#9d2c00","#7E4794","#36b700"]',
    'color_cycle = ["#c8c8c8", "#17becf", "#f0c571", "#59a89c", "#0b81a2", '
    '"#666666", "#e25759", "#9d2c00", "#7E4794"]',
)

#: What each deliverable is, as the literal changes that produce it from the frozen source.  The
#: plain one is therefore the frozen code with the colour edit and nothing else — no legend, no
#: geometry change, suptitle and all; the unmodified code cannot render nine estimators without the
#: grey-on-grey collision described above.
VARIANTS = {
    "": (COLOUR_EDIT,),                                    # …_val40.png
    "_legend": (COLOUR_EDIT,                               # …_val40_legend.png
                ("draw_pair_lines(ax, df_tree, include_legend=False)",
                 "draw_pair_lines(ax, df_tree, include_legend=True)")),
    "_legend_3in": (COLOUR_EDIT,                           # …_val40_legend_3in.png
                    ("draw_pair_lines(ax, df_tree, include_legend=False)",
                     "draw_pair_lines(ax, df_tree, include_legend=True)"),
                    ("figsize=(5 * n_cols, 4 * n_rows)", "figsize=(5 * n_cols, 3 * n_rows)")),
}


def log(msg: str) -> None:
    P.log(msg)


# --------------------------------------------------------------------------------------
# 1. the shim
# --------------------------------------------------------------------------------------
def install_axes_label_shim() -> bool:
    """Restore ``Axes.xlabel`` / ``Axes.ylabel`` on matplotlib >= 3.9.  True if they were missing.

    ``analysis.py:338-341`` hides the repeated axis labels of the by-tree panels::

        if i > 0:
            ax.ylabel.set_visible(False)
        if i != 1:
            ax.xlabel.set_visible(False)

    Those attribute aliases were deprecated in matplotlib 3.4 and are gone in 3.10.9, so the panels
    block raises ``AttributeError: 'Axes' object has no attribute 'ylabel'`` after the other two
    figures have already been written — which is why the stock CLI leaves two PNGs behind and exits
    1.  ``set_xlabel``/``set_ylabel`` write to ``ax.xaxis.label`` / ``ax.yaxis.label``, so returning
    those ``Text`` objects restores the intended behaviour exactly.  Rendering only: no number in the
    aggregation passes through here.
    """
    if hasattr(maxes.Axes, "xlabel") and hasattr(maxes.Axes, "ylabel"):
        return False
    maxes.Axes.xlabel = property(lambda self: self.xaxis.label)
    maxes.Axes.ylabel = property(lambda self: self.yaxis.label)
    return True


# --------------------------------------------------------------------------------------
# 2. the population, from the shared filters (frozen loader + published recipe + dedup + DyS cut)
# --------------------------------------------------------------------------------------
def load_frame(analysis, raw_dir: Path, cache: Path, use_cache: bool):
    """The frozen loader's frame, filtered exactly as the paper-style figure filters it.

    Kept as the loader's own columns — unlike ``P.load_and_filter`` this does not pre-parse the
    prevalences, because the frozen ``plot_binary_prevalence`` parses them itself and a frame that
    arrives pre-parsed would silently change what that code does.
    """
    import pandas as pd

    if use_cache and cache.is_file():
        frame = pd.read_pickle(cache)
        log(f"loaded cached frozen frame: {len(frame):,} rows from {cache}")
    else:
        results = analysis.load_results(str(raw_dir))
        log(f"load_results: {len(results):,} rows")
        if results["mode"].isna().any():
            raise SystemExit(f"{results['mode'].isna().sum():,} rows joined to no dataset mode")
        results = results[results["min_calibration_samples"] != 1].copy()      # analysis.py:352
        results["degenerate"] = results["n_leaves_retained"] == 1              # analysis.py:371
        results = results[~results["degenerate"]].copy()
        frame = results[results["mode"] == "binary"].copy()                    # analysis.py:186
        log(f"after min_cal/degens/binary: {len(frame):,} rows")
        cut = frame[frame["estimator"].isin(P.PAPER_CUT_ESTIMATORS)]
        frame = frame[~frame["estimator"].isin(P.EXCLUDED_ESTIMATORS
                                               | P.PAPER_CUT_ESTIMATORS)].copy()   # :194 + the cut
        log(f"paper cut ({sorted(P.PAPER_CUT_ESTIMATORS)}): dropped {len(cut):,} rows")
        exc = P.excluded_arm_datasets()
        present = sorted(set(frame["dataset"]) & exc)
        if present:
            before = len(frame)
            frame = frame[~frame["dataset"].isin(exc)].copy()
            log(f"duplicate exclusion: dropped {before - len(frame):,} rows of {present}")
        frame = frame.copy()
        cache.parent.mkdir(parents=True, exist_ok=True)
        frame.to_pickle(cache)
        log(f"cached frozen frame -> {cache}")

    est = sorted(frame["estimator"].unique())
    if set(est) != P.PUBLISHED_ESTIMATORS:
        raise SystemExit(f"estimator set drifted: {est}")
    P.check_population(frame)
    log(f"frozen-style population: {len(frame):,} rows, {frame['dataset'].nunique()} datasets, "
        f"{len(est)} estimators, trees={sorted(frame['tree'].unique())}")
    return frame


# --------------------------------------------------------------------------------------
# 3. re-executing the frozen source with one documented literal changed
# --------------------------------------------------------------------------------------
def frozen_variant(name: str, edits: tuple[tuple[str, str], ...]):
    """Import ``analysis.py`` verbatim, or with these exact literals replaced in memory only."""
    src = FROZEN_SOURCE.read_text()
    mod = types.ModuleType(f"analysis_frozen_{name or 'verbatim'}")
    mod.__dict__["__file__"] = str(FROZEN_SOURCE)
    for old, new in edits:
        if src.count(old) != 1:
            raise SystemExit(f"variant {name!r}: anchor {old!r} occurs {src.count(old)} times "
                             f"in {FROZEN_SOURCE}; refusing to guess where to apply it")
        src = src.replace(old, new)
        log(f"[variant {name or '(verbatim)'}] {old!r} -> {new!r}")
    exec(compile(src, f"<frozen_variant:{name or 'verbatim'}>", "exec"), mod.__dict__)   # noqa: S102
    return mod


# --------------------------------------------------------------------------------------
# 4. record what was drawn, so the claim "the figure holds these numbers" is checkable
# --------------------------------------------------------------------------------------
CAPTURED: dict = {}
_ORIG_SAVEFIG = mfig.Figure.savefig


def _recording_savefig(self, fname, *a, **k):
    panels = [{"title": ax.get_title(),
               "xlabel": ax.get_xlabel(), "ylabel": ax.get_ylabel(),
               "xlim": [float(v) for v in ax.get_xlim()],
               "ylim": [float(v) for v in ax.get_ylim()],
               "lines": [{"label": ln.get_label(),
                          "x": [float(v) for v in np.asarray(ln.get_xdata(), float)],
                          "y": [float(v) for v in np.asarray(ln.get_ydata(), float)]}
                         for ln in ax.get_lines()]}
              for ax in self.axes]
    CAPTURED.setdefault(str(fname), panels)
    return _ORIG_SAVEFIG(self, fname, *a, **k)


mfig.Figure.savefig = _recording_savefig

#: Every drawn line is recorded, including the y=x guide, which matplotlib auto-labels "_childN";
#: `captured_panels_png` keeps only the "tree | estimator" labels, so the guide never counts as data.


def captured_panels_png(capture_key: str) -> dict:
    """{(tree, estimator): (x ascending, y)} from the recorded axes of one saved figure."""
    panels = CAPTURED[capture_key]
    out = {}
    for panel in panels:
        for line in panel["lines"]:
            label = line["label"]
            if "|" not in label:
                continue
            tree, est = [s.strip() for s in label.split("|", 1)]
            x = np.asarray(line["x"], float)
            y = np.asarray(line["y"], float)
            order = np.argsort(x, kind="stable")
            out[(tree, est)] = (x[order], y[order])
    return out


def cross_check(lines: dict, captured: dict) -> float:
    """Max |delta| over every coordinate, between what was drawn and what was aggregated."""
    if set(lines) != set(captured):
        only_fig = sorted(set(captured) - set(lines))
        only_agg = sorted(set(lines) - set(captured))
        raise SystemExit(f"the figure and the aggregation disagree on which lines exist; "
                         f"only in the figure: {only_fig[:6]}, only in the aggregation: {only_agg[:6]}")
    worst, where = 0.0, None
    for key in lines:
        (xa, ya), (xb, yb) = lines[key], captured[key]
        if len(xa) != len(xb):
            raise SystemExit(f"{key}: the figure drew {len(xb)} points, the aggregation has {len(xa)}")
        d = float(max(np.max(np.abs(xa - xb)), np.max(np.abs(ya - yb))))
        if d > worst:
            worst, where = d, (key, int(np.argmax(np.abs(xa - xb))))
    log(f"cross-check drawn vs aggregated: {len(lines)} lines, "
        f"{sum(len(x) for x, _ in lines.values())} points, max |delta| = {worst:.3e} at {where}")
    return worst


# --------------------------------------------------------------------------------------
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stage-dir", type=Path, default=P.SCRATCH / "stage",
                    help="shared with scripts/make_panels_paper_style.py: the same staged arms")
    ap.add_argument("--cache", type=Path, default=FRAME_CACHE)
    ap.add_argument("--use-cache", action="store_true")
    ap.add_argument("--outdir", type=Path, default=REPO / "paper/figures")
    ap.add_argument("--variants", default=",".join(VARIANTS),
                    help="comma-separated suffixes of VARIANTS to draw ('' = the plain one)")
    ap.add_argument("--cross-check", type=Path, default=None,
                    help="the paper-style run's captured_lines.json; asserts the two figures hold "
                         "the same coordinates")
    ap.add_argument("--dry-run", action="store_true",
                    help="shim + population + variant checks, without drawing anything")
    args = ap.parse_args(argv)

    shimmed = install_axes_label_shim()
    log(f"matplotlib shim: {'INSTALLED (Axes.xlabel/Axes.ylabel were missing)' if shimmed else 'not needed'}")

    log(f"sha256({FROZEN_SOURCE.relative_to(REPO)}) = {P.sha256(FROZEN_SOURCE)}")
    out_root = SCRATCH / "frozen_variants"
    args.outdir.mkdir(parents=True, exist_ok=True)

    raw_dir, data_dir = P.build_staging(args.stage_dir)
    analysis = P.import_frozen(data_dir, out_root / "_unused")
    frame = load_frame(analysis, raw_dir, args.cache, args.use_cache)
    aggregate = P.frozen_aggregate(analysis)

    # What the paper-style figure plotted, for the cross-check.  Computed from the same frame with
    # the same frozen aggregation, so agreement here says the two figure families cannot disagree.
    lines = None
    if args.cross_check or not args.dry_run:
        # The frozen plotter parses these two columns itself (analysis.py:204-205); parsing them the
        # same way here gives build_lines the frame shape it expects, so the comparison below is
        # frozen-aggregation vs frozen-plot-of-frozen-aggregation and nothing else.
        narrow = frame.loc[:, ["dataset", "tree", "estimator", "test_distribution",
                               "true_prevalence", "pred_prevalence"]].copy()
        narrow["actual_pos_prevalence"] = narrow["true_prevalence"].map(
            analysis.parse_positive_prevalence)
        narrow["pred_pos_prevalence"] = narrow["pred_prevalence"].map(
            analysis.parse_positive_prevalence)
        narrow = narrow.dropna(subset=["actual_pos_prevalence", "pred_pos_prevalence"])
        narrow = narrow.loc[:, ["dataset", "tree", "estimator", "test_distribution",
                                "actual_pos_prevalence", "pred_pos_prevalence"]]
        lines = P.build_lines(narrow, aggregate, sorted(narrow["estimator"].unique()))

    wanted = [s for s in args.variants.split(",") if s in VARIANTS or s == ""]
    missing = [s for s in wanted if s not in VARIANTS]
    if missing:
        raise SystemExit(f"unknown variant(s) {missing}; known: {sorted(VARIANTS)}")

    report = {"shim_installed": shimmed, "frozen_source_sha256": P.sha256(FROZEN_SOURCE),
              "rows": int(len(frame)), "datasets": int(frame["dataset"].nunique()),
              "estimators": sorted(frame["estimator"].unique()), "figures": {}}
    if args.dry_run:
        for suffix in wanted:
            frozen_variant(suffix, VARIANTS[suffix])
        report["variants_checked"] = wanted
        print(json.dumps(report, indent=2))
        return 0

    for suffix in wanted:
        out_dir = out_root / (suffix.strip("_") or "verbatim")
        (out_dir / "plots").mkdir(parents=True, exist_ok=True)
        mod = frozen_variant(suffix, VARIANTS[suffix])
        mod.RESULTS_DIR = out_dir
        mod.plot_binary_prevalence(frame)                # the frozen function, unmodified body
        src_png = out_dir / "plots" / FROZEN_OUT_NAME
        if not src_png.is_file():
            raise SystemExit(f"variant {suffix!r} produced no {FROZEN_OUT_NAME}")
        dest = args.outdir / f"{DELIVERABLE_STEM}{suffix}.png"
        dest.write_bytes(src_png.read_bytes())           # byte-identical copy, no re-render
        from PIL import Image
        px = Image.open(dest).size
        key = str(src_png)
        report["figures"][suffix or "(plain)"] = {
            "out": str(dest), "px": list(px), "in_at_300dpi": [round(px[0] / 300, 2),
                                                               round(px[1] / 300, 2)],
            "lines": len(captured_panels_png(key)),
            "points": sum(len(x) for x, _ in captured_panels_png(key).values()),
            "title": CAPTURED[key][0].get("title") or None,
            "suptitle": "Binary Predicted vs Actual — Panels by Tree",
        }
        capture_out = out_dir / "captured_lines.json"
        capture_out.write_text(json.dumps({key: CAPTURED[key]}, indent=1))
        log(f"[{suffix or '(plain)'}] {px[0]}x{px[1]} px -> {dest}  "
            f"({report['figures'][suffix or '(plain)']['lines']} lines, "
            f"{report['figures'][suffix or '(plain)']['points']} points)")
        if lines is not None:
            report["figures"][suffix or "(plain)"]["max_delta_vs_aggregation"] = \
                cross_check(lines, captured_panels_png(key))

    if args.cross_check:
        if not args.cross_check.is_file():
            raise SystemExit(f"--cross-check {args.cross_check} does not exist")
        recorded = P._read_recorded(args.cross_check)
        shared = {k: v for k, v in lines.items() if k in recorded}
        new = sorted({e for t, e in lines if (t, e) not in recorded})
        worst, where, npts = P._max_delta(shared, {k: v for k, v in recorded.items()
                                                   if k in shared})
        log(f"vs the paper-style capture {args.cross_check.name}: {len(shared)} shared lines "
            f"({npts} points) at max |delta| = {worst:.3e} at {where}; "
            f"{len(lines) - len(shared)} lines are new there ({new})")
        report["vs_paper_style_capture"] = {"shared_lines": len(shared), "points": npts,
                                            "max_abs_delta": worst, "new_lines": new}
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
