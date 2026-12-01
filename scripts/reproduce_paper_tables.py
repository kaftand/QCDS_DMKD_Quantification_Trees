#!/usr/bin/env python
"""Recreate the paper's two main ranking tables from the raw frozen-arm results.

Two tables, in the shapes the paper prints them (paper/tables/source_ae_*.tex):

  1. PER TREE TYPE — within each of gini / qcqb (CQB) / qeb (CEB), the quantifiers
     ranked against each other (the "Mean Rank (per Tree)" row of each table).
  2. POOLED — every (tree, estimator) combination ranked together in one list
     (the "Mean Rank" row: 7x3=21 combos binary, 6x3=18 multiclass).

Both are produced for the binary table and the multiclass table separately.
The two can never be pooled: the same printed row label denotes different
datasets in each table (paper/README.md:37-48, "the label trap"), and the
estimator sets differ (HDy is binary-only, paper/README.md:35).  The task's
"7 x 3 = 21" pooled table is therefore the BINARY one.

Alongside each printed ranking the report gives two alternative statistics
computed on exactly the same table cells (one cell = one dataset row of the
printed table):

  * mean within-cell rank — rank the combos within each dataset row, average
    across datasets (this is the paper's own statistic; see DEFINITIONS);
  * plurality of per-cell wins — a win is the UNIQUE lowest mean AE in a
    dataset row; a row whose minimum is shared exactly by two or more combos
    awards no win, and such rows are counted in the footer; ties are never
    broken by column order (rule of commit 8325db4).

Mean-error and win-count orderings genuinely disagree in this data, so every
block shows all three orderings (rank-by-mean-AE, rank-by-mean-rank,
rank-by-wins) next to each other and names which one is the paper's.

DEFINITIONS — every choice, with the file:line it comes from
-------------------------------------------------------------
* Metric: AE, the RAW column of the runners = the SUM over classes of
  |p_true - p_hat| (range 0-2 for every K; not a mean, not scale-normalised).
  src/leafem/experiment/runner_matrix.py:423-424 (`_ae`); paper/README.md:21-22.
  RAE and NKLD exist in the CSVs but no printed ranking uses them
  (scripts/paper_tables.py:225-226 averages `.AE`).
* min_calibration_samples: the published filter is `== 5`
  (scripts/paper_tables.py:49 MIN_CAL; paper/README.md:23-25).  The raw grid
  sweeps 0/1/5.  Upstream analysis.py — the code that actually produced the
  printed pivot — instead drops only `== 1` and keeps BOTH 0 and 5
  (quantification_paper/analysis.py:340-342).  That is a README-vs-code
  disagreement, so both populations are computed and both full table variants
  are emitted; a printed-cell reproduction check (mean |Δ| against
  paper/tables/ae_*.csv) says which population the tables were made from.
* Degenerate exclusion: drop the ROWS whose own tree is single-node
  (`n_leaves_retained <= 1`), not the whole trial.
  scripts/paper_tables.py:50, 183, 212-226 (`drop="own_tree"`); upstream agrees:
  quantification_paper/analysis.py:357, 407
  (`results = results[~results['degenerate']]` — a row is one trial x tree x
  estimator).  The paper's §Evaluation Measures prose reads as whole-trial
  exclusion and does NOT reproduce the printed tables (paper/README.md:88-132,
  "the filter erratum"); both readings are computed here.
* Aggregation order: a cell is the mean AE over surviving trials per
  (dataset, tree, estimator) — seeds, dt_ratio, train/test distributions are
  averaged *inside* the cell (micro there); the dataset is the unit of ranking,
  so across datasets everything is MACRO (one cell per column per dataset,
  equal weight).  scripts/paper_tables.py:182, 225-226; paper/README.md:30-31.
* Ranking statistic of the printed table: mean within-cell rank ("as Demšar
  counts it": rank within each dataset row with `method='average'` for ties,
  then average across datasets).  scripts/paper_tables.py:243-271 (`mean_ranks`);
  upstream create_latex_rank.py:56-57
  (`df_filtered.rank(axis=1, method='average').mean()`).
* Datasets/estimators per table: 40 binary x {acc, hdx, kdey, leaf_em, pacc,
  sld, sld_ts}; 17 multiclass x the same minus hdx.  scripts/paper_tables.py:45-62.
  leaf_em_dynamic_pruning IS present in the raw CSVs but is NOT one of the
  paper's seven quantifiers (paper/README.md:33-34) and is excluded from the
  tables — appendix B reports it separately.
* `rank_cells.py` does not exist in either repo (both trees searched); the code
  computing the printed ranks is `mean_ranks` above, used here.

Run (from the repo root):

    export MPLCONFIGDIR=$PWD/results/_scratch/mpl
    .venv/bin/python scripts/reproduce_paper_tables.py \
        [--raw-dir results/raw/L4_full_2026-10-16]

Writes:
    results/paper_tables_replicated.md
    results/replicated_rank_per_tree.csv      (table 1, both min-cal variants)
    results/replicated_rank_pooled.csv        (table 2, both min-cal variants)
    results/replicated_cells.csv              (the per-dataset cells underneath)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))

import paper_tables as pt  # noqa: E402  (TREES, EST_BY_TREE, ROW_TO_DATASET, nemensyi_cd)
from md_table_check import assert_markdown_tables  # noqa: E402  (see its docstring for why)

TREES = pt.TREES                                  # gini, qcqb, qeb — table order
TREE_LABEL = {"gini": "Gini", "qcqb": "CQB", "qeb": "CEB"}
TRIAL = ["dataset", "seed", "dt_ratio", "train_distribution", "test_distribution"]
USECOLS = ["dataset", "seed", "n_classes", "dt_ratio", "train_distribution",
           "test_distribution", "tree", "estimator", "min_calibration_samples",
           "n_leaves_retained", "AE"]
RECIPES = {  # name -> (min_cal population, degenerate-drop mode)
    "pub_own": ((5,), "own_tree"),        # paper/README + paper_tables.py (published)
    "upstream_own": ((0, 5), "own_tree"), # upstream analysis.py:340-342 keeps {0,5}
    "all_own": ((0, 1, 5), "own_tree"),   # diagnostic: no min-cal filter
    "pub_any": ((5,), "any_tree"),        # diagnostic: literal §Eval-Measures reading
    "pub_none": ((5,), "none"),           # diagnostic: no degenerate exclusion
}
MC_OF = {"pub_own": (5,), "upstream_own": (0, 5)}


def load_raw(raw_dir: Path) -> pd.DataFrame:
    import os
    cache = os.environ.get("RPT_PICKLE")          # dev-only row cache (gitignored scratch)
    if cache and Path(cache).is_file():
        return pd.read_pickle(cache)
    files = sorted(raw_dir.glob("*.csv"))
    if not files:
        raise SystemExit(f"no CSVs under {raw_dir}")
    frames = []
    for f in files:
        try:
            frames.append(pd.read_csv(f, usecols=list(USECOLS)))
        except ValueError:
            continue
    d = pd.concat(frames, ignore_index=True)
    for c in ("dataset", "tree", "estimator", "dt_ratio", "train_distribution",
              "test_distribution"):
        d[c] = d[c].astype("category")
    if cache:
        Path(cache).parent.mkdir(parents=True, exist_ok=True)
        d.to_pickle(cache)
    return d


_FILT: dict = {}


def filtered(d: pd.DataFrame, min_cals, drop: str) -> pd.DataFrame:
    """Rows of the recipe (min_cals, drop); cached — this runs over ~9M rows."""
    key = (tuple(min_cals), drop)
    if key in _FILT:
        return _FILT[key]
    x = d[d.tree.isin(TREES) & d.min_calibration_samples.isin(list(min_cals))]
    x = x.assign(degen=x.n_leaves_retained <= pt.DEGENERATE_MAX_LEAVES)
    if drop == "own_tree":                       # published recipe; analysis.py:407
        out = x[~x.degen]
    elif drop == "any_tree":                     # literal §Evaluation Measures reading
        bad = x.groupby(TRIAL, observed=True).degen.any()
        keys = {tuple(r) for r in bad[bad].reset_index()[TRIAL].to_numpy()}
        out = x[~pd.MultiIndex.from_frame(x[TRIAL]).isin(keys)]
    elif drop == "none":
        out = x
    else:
        raise ValueError(drop)
    _FILT[key] = out
    return out


def cells_for(d: pd.DataFrame, min_cals, drop: str) -> pd.DataFrame:
    return (filtered(d, min_cals, drop)
            .groupby(["dataset", "tree", "estimator"], observed=True, as_index=False)
            .AE.mean())


def printed(which: str):
    """paper/tables/ae_{which}.csv -> printed per-cell AE, and printed mean ranks."""
    raw = pd.read_csv(REPO / "paper" / "tables" / f"ae_{which}.csv")
    raw["dataset"] = raw.row_label.map(pt.ROW_TO_DATASET[which])
    cell = raw[["dataset", "tree", "estimator", "ae_paper"]]
    ranks = raw.groupby(["tree", "estimator"])[
        ["mean_rank_overall_paper", "mean_rank_per_tree_paper"]].first()
    return cell, ranks


def table_stats(piv: pd.DataFrame, cols: list) -> pd.DataFrame:
    """One row per column of the printed table: mean AE, mean rank, unique-min wins."""
    sub = piv[cols]
    out = pd.DataFrame(index=pd.MultiIndex.from_tuples(cols, names=["tree", "estimator"]))
    out["mean_ae"] = sub.mean()
    # Mean within-cell rank: rank inside each dataset row (NaNs left unrated),
    # average across rows — equals paper_tables.mean_ranks' loop when the cell
    # matrix is complete (checked by the caller for the published population).
    out["mean_rank"] = sub.rank(axis=1, method="average").mean()
    # Plurality of wins: the UNIQUE lowest mean AE in a dataset row wins that
    # row; rows whose minimum is an exact tie award nothing and are counted.
    vals = sub.to_numpy(dtype=float)
    with np.errstate(invalid="ignore"):
        mins = np.nanmin(vals, axis=1, keepdims=True)
        hit = vals == mins                       # NaN never equals a min
    n_at_min = hit.sum(axis=1)
    out["wins"] = np.where(n_at_min[:, None] == 1, hit, False).sum(axis=0)
    out["tied_min_rows"] = int((n_at_min > 1).sum())     # scalar on every row
    out["missing_cells"] = np.isnan(vals).sum(axis=0)   # per column
    return out


def trial_wins(d: pd.DataFrame, min_cals, cols: list, tree: str | None) -> pd.Series:
    """Diagnostic only: unique-minimum wins counted per TRIAL (not per dataset cell).

    This is the granularity used by the variant-vs-frozen reports (commit
    8325db4); the ranking tables themselves use dataset cells — table_stats.
    Only trials complete across `cols` are counted, so the base is explicit.
    """
    x = filtered(d, min_cals, "own_tree")
    x = x[x.tree.isin([tree] if tree else TREES)]
    x = x[x.estimator.isin({e for _, e in cols})]
    pv = x.pivot_table(index=TRIAL, columns=["tree", "estimator"], values="AE",
                       observed=True).dropna(axis=1, how="all")
    cols = [c for c in cols if c in pv.columns]
    pv = pv[cols].dropna()
    vals = pv.to_numpy(dtype=float)
    mins = vals.min(axis=1, keepdims=True)
    hit = vals == mins
    w = np.where(hit.sum(axis=1)[:, None] == 1, hit, 0).sum(axis=0)
    return pd.Series(w, index=pd.MultiIndex.from_tuples(cols, names=["tree", "estimator"]))


def fmt_rank_table(stats: pd.DataFrame) -> pd.DataFrame:
    """Attach the three ordering columns; rows stay in their given order."""
    s = stats.copy()
    s["rank_by_mean_ae"] = s.mean_ae.rank(method="average", ascending=True)
    s["rank_by_mean_rank"] = s.mean_rank.rank(method="average", ascending=True)
    s["rank_by_wins"] = s.wins.rank(method="average", ascending=False)
    return s.sort_values("mean_rank")            # paper's statistic first


def md_table(s: pd.DataFrame, short_index: bool) -> list[str]:
    """One GFM pipe table.

    The delimiter row is built FROM the header cells, never by hand: the version
    committed in 982dc13 wrote `"|---" + "---|" * (6 + has_p)`, and because the
    leading `"|---"` fuses with the first repetition that emits one dash group
    FEWER than the header has columns.  GFM rejects a table whose delimiter row
    is not exactly as wide as its header, so all eighteen ranking tables here
    rendered as paragraphs (scripts/md_table_check.py now refuses the output).
    """
    has_p = "print_rank" in s.columns
    head = ["estimator" if short_index else "tree/estimator",
            "mean AE", "by AE", "mean rank", "by rank", "wins", "by wins"]
    if has_p:
        head.append("printed mean rank")
    lines = ["", "| " + " | ".join(head) + " |",
             "|" + "|".join(["---"] * len(head)) + "|"]
    for k, r in s.iterrows():
        key = k[1] if short_index else f"{k[0]}/{k[1]}"
        row = (f"| {key} | {r.mean_ae:.4f} | {r.rank_by_mean_ae:g} | {r.mean_rank:.2f} "
               f"| {r.rank_by_mean_rank:g} | {int(r.wins)} | {r.rank_by_wins:g} |")
        if has_p:
            row += f" {r.print_rank:.2f} |" if r.print_rank == r.print_rank else " — |"
        lines.append(row)
    return lines


def md_row(cells) -> str:
    """One GFM row.  Any '|' in a cell is escaped on the way out: a bare pipe inside a
    cell is read as a column break, which silently widens that row relative to its
    header and (see scripts/md_table_check.py) takes the whole table down with it.
    `mean |delta| vs printed` looked perfectly innocent coming from a header list."""
    return "| " + " | ".join(str(c).replace("|", "\\|") for c in cells) + " |"


def md_block(header: list[str], rows: list[list]) -> list[str]:
    """A GFM table built FROM its header, so the delimiter row can never fall out of
    step with the header width (the defect that shipped in 982dc13)."""
    return ["", md_row(header), "|" + "|".join(["---"] * len(header)) + "|",
            *[md_row(r) for r in rows]]


def stratum_frame(d: pd.DataFrame, which: str, key: str, value) -> pd.DataFrame:
    """The published recipe inside ONE stratum: per (dataset, tree, estimator) the mean
    AE, the sample SD (ddof=1) and the number of rows both were computed over.

    Construction is identical to every table in this report — raw AE, min_cal per the
    stratum, rows whose OWN tree is single-node dropped (scripts/paper_tables.py:212-226;
    upstream analysis.py:407) — except that it does not collapse the stratum: the SD is
    over seed x dt_ratio x train/test distribution within one dataset x tree x estimator,
    which is the only spread these cells have.  It is not an SD across datasets and is
    not a standard error.
    """
    ests = pt.EST_BY_TREE[which]
    if key == "min_calibration_samples":
        x = filtered(d, (int(value),), "own_tree")
    else:
        x = filtered(d, MC_OF["pub_own"], "own_tree")
        x = x[x.dt_ratio.astype(str) == str(value)]
    x = x[(x.n_classes == 2) if which == "binary" else (x.n_classes > 2)]
    x = x[x.dataset.isin(set(pt.ROW_TO_DATASET[which].values())) & x.estimator.isin(ests)]
    return (x.groupby(["dataset", "tree", "estimator"], observed=True).AE
             .agg(rows="size", mean_ae="mean", sd_ae=lambda s: s.std(ddof=1)).reset_index())


def stratum_ranking(g: pd.DataFrame, which: str) -> pd.DataFrame:
    """Rank the combos of one stratum by the paper's own statistic (mean within-cell
    rank over dataset rows), same code path as the main tables."""
    piv = g.pivot_table(index="dataset", columns=["tree", "estimator"],
                        values="mean_ae", observed=True)
    cols = [(t, e) for t in TREES for e in pt.EST_BY_TREE[which] if (t, e) in piv.columns]
    return fmt_rank_table(table_stats(piv, cols))


def vs_printed(g: pd.DataFrame, printed_cell: pd.DataFrame) -> dict:
    """How far this stratum sits from the paper's PRINTED cells, on the printed cells."""
    m = printed_cell.merge(g[["dataset", "tree", "estimator", "mean_ae"]],
                           on=["dataset", "tree", "estimator"], how="inner")
    delta = (m.ae_paper - m.mean_ae).abs()
    return {"n": int(len(m)), "mean": float(delta.mean()),
            "median": float(delta.median()), "max": float(delta.max()),
            "w15": float((delta <= 0.0015).mean())}


def appendix_strata(d: pd.DataFrame, key: str, values: list, title: str, blurb: list[str],
                    printed_cells: dict, ref_rank: dict, csv_name: str) -> tuple[list[str], pd.DataFrame]:
    """One appendix section: a stratum-by-stratum summary, then per stratum the
    per-dataset mean ± SD grid for every tree, then the ordering-shift verdict."""
    frames, detail = [], {}
    for value in values:
        for which in ("binary", "multiclass"):
            g = stratum_frame(d, which, key, value)
            frames.append(g.assign(**{"stratum": value, "table": which}))
            detail[(value, which)] = (g, stratum_ranking(g, which))
    allf = pd.concat(frames, ignore_index=True)

    rows = []
    for value in values:
        for which in ("binary", "multiclass"):
            g, rk = detail[(value, which)]
            ref = ref_rank[which]
            shared = rk.index.intersection(ref.index)
            # ref_rank[which] is a Series indexed by (tree, estimator), rk is its per-stratum twin
            rho = float(rk.loc[shared, "mean_rank"].corr(ref.loc[shared], method="spearman"))
            top = rk.index[0]
            cell = (vs_printed(g, printed_cells[which]) if printed_cells else None)
            rows.append([
                value, which, f"{int(g.rows.sum()):,}", f"{int(g.rows.median()):,}",
                f"{len(g):,}", f"{g.mean_ae.mean():.4f}",
                f"{g.sd_ae.mean():.4f}",
                "—" if cell is None else f"{cell['n']:,}",
                "—" if cell is None else f"{cell['mean']:.5f}",
                "—" if cell is None else f"{cell['w15']:.1%}",
                f"{top[0]}/{top[1]}", f"{rho:.4f}"])
    # The prose quotes these figures, so they are interpolated from the table instead of
    # typed into it: a recomputation that moves a number moves the sentence with it, and a
    # placeholder that cannot be filled raises instead of shipping a stale claim.
    quoted = {}
    for r, (value, which) in zip(rows, [(v, w) for v in values for w in ("binary", "multiclass")]):
        tag = "".join(c if c.isalnum() else "_" for c in str(value)) + "_" + which[0]
        quoted[f"mean_{tag}"], quoted[f"w15_{tag}"] = r[8], r[9]
        quoted[f"medrows_{tag}"], quoted[f"rows_{tag}"] = r[3], r[2]
    if key == "min_calibration_samples":          # what the filter removes from each stratum
        deg = (d[d.tree.isin(TREES)]
                .assign(degen=lambda x: x.n_leaves_retained <= pt.DEGENERATE_MAX_LEAVES)
                .groupby("min_calibration_samples", observed=True).degen.mean())
        for v in values:
            quoted[f"degen_{int(v)}"] = f"{deg.loc[int(v)]:.1%}"
    L = [f"\n## {title}\n"] + [b.format(**quoted) for b in blurb]

    L += ["", f"Ordered below by stratum, then by table.  `rows` is the number of raw trial "
              f"rows the stratum averages over; `median rows/cell` is what one dataset x tree "
              f"x estimator cell is built from, and it is the honest answer to \"is the SD "
              f"over 60 rows or 20\" — it is neither, see the note above.  `mean SD` is the "
              f"average of the ± values, so a stratum whose cells are internally noisy shows "
              f"here even when its means agree.  `vs printed` columns are against "
              f"`paper/tables/ae_*.csv`.  In Appendix C every stratum has a value there, because "
              f"a printed cell is keyed by dataset x tree x estimator and not by stratum: the "
              f"min_cal 0 and 1 rows say how far the paper's printed table sits from a different "
              f"min_cal, which is a measurement and not a reproduction check.  In Appendix D they "
              f"are em-dashed — the paper printed no per-split-ratio figure anywhere, and "
              f"borrowing the pooled Table 1 values would flatter all four strata at once, since "
              f"those pooled values average exactly them.  Neither appendix has a paper SD to "
              f"compare against (`grep -n '\\.std(' analysis.py create_latex.py "
              f"create_latex_rank.py` in the paper repo is empty), so every ± here is ours.  "
              f"`top by mean rank` is the stratum's winner under the paper's "
              f"statistic, and `Spearman vs printed ordering` is the rank correlation against "
              f"the ordering of Table 1 / Table 2 (min_cal 5), i.e. whether the stratum "
              f"reorders the paper's result at all.\n"]
    hdr = [key, "table", "rows", "median rows/cell", "cells", "mean AE", "mean SD",
           "printed cells", "mean |Δ| vs printed", "within 0.0015", "top by mean rank",
           "Spearman vs printed ordering"]
    L += md_block(hdr, rows)

    for value in values:
        label = (f"min_calibration_samples = {value}" if key == "min_calibration_samples"
                 else f"dt_ratio = {value}")
        L += [f"\n### {label}\n"]
        for which in ("binary", "multiclass"):
            g, rk = detail[(value, which)]
            n = 40 if which == "binary" else 17
            top = rk.index[0]
            L += [f"\n**{which.capitalize()} (n = {n} datasets).  Winner under the paper's "
                  f"statistic: {top[0]}/{top[1]} at mean rank {rk.mean_rank.iloc[0]:.2f}; "
                  f"mean AE winner {rk.sort_values('mean_ae').index[0][0]}/"
                  f"{rk.sort_values('mean_ae').index[0][1]}.  Cell = mean AE ± SD over the "
                  f"rows listed for that cell; `—` = the cell does not exist (HDy is "
                  f"binary-only; a stratum can also lose a cell to the degeneracy filter).**\n"]
            lookup = {(r.dataset, r.tree, r.estimator): r for r in g.itertuples()}
            for t in TREES:
                ests = pt.EST_BY_TREE[which]
                grid = []
                for ds in dict.fromkeys(pt.ROW_TO_DATASET[which].values()):
                    got = [lookup.get((ds, t, e)) for e in ests]
                    if all(x is None for x in got):
                        continue
                    grid.append([ds] + [("—" if x is None or x.mean_ae != x.mean_ae
                                         else f"{x.mean_ae:.3f} ± {x.sd_ae:.3f}") for x in got])
                L += [f"\n**{TREE_LABEL[t]} ({t})**"] + md_block(["dataset"] + list(ests), grid)
    L += ["", f"The same numbers as data, one row per stratum x table x dataset x tree x "
              f"estimator with `rows`, `mean_ae`, `sd_ae`: `{csv_name}`.\n"]
    return L, allf


def build_appendices(d: pd.DataFrame) -> tuple[list[str], list[pd.DataFrame]]:
    """Appendix C (min_calibration_samples) and Appendix D (dt_ratio).

    Both exist because a reviewer asked for the per-stratum breakdown with standard
    deviations, and the answer has to be honest about what the paper did and did not
    print: it prints neither.  Every row of upstream `results/summary*.csv` and
    `results/average_rank*.csv` is labelled min_calibration_samples == 5 (measured:
    840/840 binary, 306/306 multiclass, 21/21 ranks), so the paper's 'min_cal' column is
    a constant, not a breakdown; and no file in the paper repo or this one computes or
    mentions a per-dt_ratio table, or a standard deviation anywhere (`grep -n '\\.std('
    analysis.py create_latex.py create_latex_rank.py` is empty).  These appendices are
    therefore OUR measurements on the paper's cells, not a reproduction of the paper's
    appendix tables — the min_cal 5 block is the only one that can be checked against
    the printed table, and it is checked here.
    """
    printed_cells = {w: printed(w)[0] for w in ("binary", "multiclass")}
    ref_rank = {}
    for which in ("binary", "multiclass"):
        piv = cells_for(d, MC_OF["pub_own"], "own_tree").pivot_table(
            index="dataset", columns=["tree", "estimator"], values="AE", observed=True)
        cols = [(t, e) for t in TREES for e in pt.EST_BY_TREE[which] if (t, e) in piv.columns]
        ref_rank[which] = table_stats(piv, cols).mean_rank

    lc = ["The paper's published tables average ONE stratum: `min_calibration_samples == 5` "
          "(scripts/paper_tables.py:49; paper/README.md:23-29).  This appendix recomputes the "
          "same cells under each min_cal the raw grid actually swept — 0, 1 and 5 — with the "
          "identical recipe otherwise, per dataset, and adds the spread the printed tables "
          "never carried.  Read the summary table first, because it doubles as the evidence for "
          "the filter itself: all three strata are compared against the SAME printed cells of "
          "`paper/tables/ae_*.csv` — the printed cells are keyed by dataset x tree x estimator, "
          "not by stratum — and only min_cal 5 lands at the printed rounding (mean |Δ| "
          "{mean_5_b} "
          "binary / {mean_5_m} multiclass, {w15_5_b} / {w15_5_m} within 0.0015, the same two figures the "
          "recipe table at the top of this report measures independently), while min_cal 0 sits "
          "at {mean_0_b} / {mean_0_m} and min_cal 1 at {mean_1_b} / {mean_1_m}, agreeing in only "
          "{w15_0_b} / {w15_0_m} and {w15_1_b} / {w15_1_m} of cells "
          "with the printed rounding.  "
          "That gap is the quantifier of what a wrong min_cal costs, and it is the reason "
          "min_cal 0 and 1 are shown as their own strata rather than as a check on Table 1.  "
          "The strata are also not equally populated AFTER the filter, and not because the "
          "design differs: every stratum holds ~2,880 rows per dataset x tree x estimator, but "
          "the published own-tree degeneracy filter removes a different fraction of each — "
          "{degen_0} of min_cal 0 rows are single-node, against {degen_1} at "
          "min_cal 1 and {degen_5} at min_cal 5, so a median cell keeps {medrows_0_b} / {medrows_1_b} / {medrows_5_b} rows "
          "respectively in the binary table.  An SD quoted for min_cal 5 therefore averages "
          "fewer and differently-selected rows than one quoted for min_cal 0: they are not the "
          "same spread, and the `median rows/cell` column is printed in every block so no one "
          "has to assume 60.",
          "",
          "Cell format is `mean ± SD`.  SD is the SAMPLE standard deviation (ddof=1) over the "
          "surviving trial rows that build one dataset x tree x estimator cell inside the "
          "stratum — that is, over seed, dt_ratio and the train/test distribution pair — after "
          "the published own-tree degeneracy filter.  It is not an SD across datasets, not a "
          "standard error, and not the ± of any printed cell in the paper."]

    ld = ["Same construction, sliced by the train/test split ratio, holding the published "
          "min_cal == 5 population fixed.  Two corrections to the request this appendix "
          "answers, stated here rather than buried: (a) `dt_ratio` in this experiment is a "
          "SPLIT FRACTION, not a subsample size — the four strata are named in the table "
          "below and they are not 0.02/0.05/0.10/0.20; (b) the paper prints no per-dt_ratio "
          "table anywhere, in either repo, so there is no printed column to place beside "
          "ours and the `vs printed` columns are em-dashed rather than borrowed from the "
          "pooled Table 1 values, which average over exactly these strata and would flatter "
          "every one of them.  What IS reported is the comparison that can be made honestly: "
          "each stratum's winner under the paper's own statistic, and the Spearman "
          "correlation of its ordering with Table 1 / Table 2."]

    lines, frames = [], []
    for key, values, title, blurb, cells, csv in (
            ("min_calibration_samples", [int(v) for v in sorted(d.min_calibration_samples.unique())],
             "Appendix C — per min_calibration_samples, per dataset (mean AE ± SD)",
             lc, printed_cells, "results/appendix_c_by_min_cal.csv"),
            ("dt_ratio", [str(v) for v in sorted(d.dt_ratio.astype(str).unique())],
             "Appendix D — per train/test split ratio, per dataset (mean AE ± SD)",
             ld, None, "results/appendix_d_by_dt_ratio.csv")):
        sub, frame = appendix_strata(d, key, list(values), title, blurb, cells, ref_rank, csv)
        lines += sub
        frames.append(frame)
    return lines, frames


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", default="results/raw/L4_full_2026-10-16")
    ap.add_argument("--out-md", default="results/paper_tables_replicated.md")
    ap.add_argument("--check", action="store_true",
                    help="re-read --out-md, run the markdown table validator over it and exit "
                         "without regenerating (for CI); the generator also validates every "
                         "document it is about to write")
    args = ap.parse_args(argv)
    if args.check:
        existing = REPO / args.out_md
        if not existing.is_file():
            raise SystemExit(f"--check: {existing} does not exist")
        assert_markdown_tables(existing.read_text(encoding="utf-8"), str(existing))
        print(f"markdown tables ok: {existing}")
        return 0
    raw_dir = Path(args.raw_dir)
    if not raw_dir.is_absolute():
        raw_dir = REPO / raw_dir

    d = load_raw(raw_dir)
    mc_vals = [int(v) for v in sorted(d.min_calibration_samples.unique())]
    hdx_multi = int(((d.estimator == "hdx") & (d.n_classes > 2)).sum())
    bin_ds = sorted(d.loc[d.n_classes == 2, "dataset"].unique())
    mc_ds = sorted(d.loc[d.n_classes > 2, "dataset"].unique())
    assert set(bin_ds) == set(pt.ROW_TO_DATASET["binary"].values()), "binary dataset set moved"
    assert set(mc_ds) == set(pt.ROW_TO_DATASET["multiclass"].values()), "multiclass set moved"

    # ---- recipes and their printed-cell reproduction (this decides the ambiguity) ----
    rec, cells, pranks = {}, {}, {}
    for which in ("binary", "multiclass"):
        pcell, pranks[which] = printed(which)
        ests = pt.EST_BY_TREE[which]
        for rname, (mc, drop) in RECIPES.items():
            c = cells_for(d, mc, drop)
            c = c[c.dataset.isin(set(pt.ROW_TO_DATASET[which].values())) & c.estimator.isin(ests)]
            cells[(which, rname)] = c
            m = pcell.merge(c, on=["dataset", "tree", "estimator"], how="left")
            delta = (m.ae_paper - m.AE).abs()
            rec[(which, rname)] = {
                "n": len(m), "missing": int(m.AE.isna().sum()),
                "mean": float(delta.mean()), "median": float(delta.median()),
                "max": float(delta.max()),
                "w05": float((delta <= 0.0005 + 1e-3).mean()),
                "w15": float((delta <= 0.0015).mean())}

    # ---- ranking tables for the two contested populations ----
    stats = {}
    for which in ("binary", "multiclass"):
        ests = pt.EST_BY_TREE[which]
        cols = [(t, e) for t in TREES for e in ests]
        for rname in ("pub_own", "upstream_own"):
            piv = cells[(which, rname)].pivot_table(index="dataset",
                                                    columns=["tree", "estimator"],
                                                    values="AE", observed=True)
            if rname == "pub_own":
                gap = piv.reindex(pd.MultiIndex.from_tuples(cols), axis=1)
                if gap.isna().any().any():
                    raise SystemExit(f"published population has {int(gap.isna().sum().sum())} "
                                     "missing cells — the paper's table does not")
            pooled = table_stats(piv, cols)
            per_tree = {t: table_stats(piv, [(t, e) for e in ests]) for t in TREES}
            pooled["print_rank"] = [pranks[which].mean_rank_overall_paper[i] for i in pooled.index]
            pooled["print_rank_per_tree"] = [pranks[which].mean_rank_per_tree_paper[i]
                                             for i in pooled.index]
            pooled["wins_trial"] = trial_wins(d, MC_OF[rname], cols, None)
            for t in TREES:
                per_tree[t]["print_rank"] = [pranks[which].mean_rank_per_tree_paper[(t, e)]
                                             for e in ests]
                per_tree[t]["wins_trial"] = trial_wins(d, MC_OF[rname], [(t, e) for e in ests], t)
            stats[(which, rname)] = {"pooled": pooled, "per_tree": per_tree}

    # ---- dynamic-pruning diagnostic (present in raw, absent from the paper) ----
    dyn = {}
    for which in ("binary", "multiclass"):
        ests = pt.EST_BY_TREE[which] + ["leaf_em_dynamic_pruning"]
        c = cells_for(d, (5,), "own_tree")
        c = c[c.dataset.isin(set(pt.ROW_TO_DATASET[which].values())) & c.estimator.isin(ests)]
        piv = c.pivot_table(index="dataset", columns=["tree", "estimator"], values="AE",
                            observed=True)
        cols = [(t, e) for t in TREES for e in ests if (t, e) in piv.columns]
        dyn[which] = table_stats(piv, cols)

    # ---- CSVs ----
    rows_pt, rows_pl = [], []
    for which in ("binary", "multiclass"):
        for rname in ("pub_own", "upstream_own"):
            for t in TREES:
                t_df = stats[(which, rname)]["per_tree"][t].reset_index()  # has tree+estimator
                t_df.insert(0, "table", which)
                t_df.insert(0, "population", rname)
                rows_pt.append(t_df)
            p = stats[(which, rname)]["pooled"].reset_index()
            p.insert(0, "table", which)
            p.insert(0, "population", rname)
            rows_pl.append(p)
    pd.concat(rows_pt).to_csv(REPO / "results/replicated_rank_per_tree.csv", index=False)
    pd.concat(rows_pl).to_csv(REPO / "results/replicated_rank_pooled.csv", index=False)
    cell_rows = []
    for (which, rname), c in cells.items():
        pcell, _ = printed(which)
        m = pcell.merge(c, on=["dataset", "tree", "estimator"], how="outer")
        m.insert(0, "population", rname)
        m.insert(0, "table", which)
        m["abs_diff"] = (m.ae_paper - m.AE).abs()
        cell_rows.append(m)
    pd.concat(cell_rows).to_csv(REPO / "results/replicated_cells.csv", index=False)

    # ---- markdown ----
    L: list[str] = []
    A = L.extend
    A(["# Paper ranking tables, recreated from the raw results\n",
       f"Source: `{raw_dir}` (frozen arm, {len(d):,} rows / {len(sorted(raw_dir.glob('*.csv')))} "
       "CSVs).  Regenerate with `python scripts/reproduce_paper_tables.py`.  Every definition is "
       "cited file:line in the last section; the script docstring is the normative copy.\n",
       "## Inventory of the raw directory\n",
       f"* `min_calibration_samples` values present: {mc_vals}.",
       f"* Estimators present (all 8, under every tree): {sorted(d.estimator.unique())}.",
       "* **All seven paper quantifiers are present** (acc, hdx, kdey, leaf_em, pacc, sld, "
       "sld_ts), plus `leaf_em_dynamic_pruning`, which is **not one of the paper's quantifiers** "
       "(paper/README.md:33-34; scripts/paper_tables.py:45-48) and is excluded from the ranking "
       f"tables — appendix B reports it separately.  hdx appears on binary datasets only "
       f"({int((d.estimator == 'hdx').sum()):,} hdx rows, {hdx_multi} of them on multiclass "
       "datasets).",
       f"* Datasets: {len(bin_ds)} binary + {len(mc_ds)} multiclass — matching the paper's 40/17.\n",
       "## Which filter recipe the printed tables were made with\n",
       "Mean |recomputed − printed| AE against `paper/tables/ae_*.csv` (840 binary / 408 "
       "multiclass printed cells).  `pub_own` = min_cal 5 + drop rows whose own tree is "
       "degenerate (paper/README.md:23-29; scripts/paper_tables.py:49, 212-226).  "
       "`upstream_own` = what upstream analysis.py:340-342 actually does (drop only min_cal==1, "
       "keeping min_cal 0 AND 5).  This table is the README-vs-code disagreement resolved by "
       "measurement:\n",
       "| table | recipe | cells | mean \\|Δ\\| | median | max | within 0.0015 |",
       "|---|---|---|---|---|---|---|"])
    for (which, rname), r in rec.items():
        A([f"| {which} | {rname} | {r['n'] - r['missing']} | {r['mean']:.5f} | {r['median']:.5f} "
           f"| {r['max']:.4f} | {r['w15']:.1%} |"])
    A(["",
       "Only `pub_own` reproduces the printed cells at their rounding, so the tables below are "
       "`pub_own`; the full `upstream_own` variant is in appendix A (README and upstream code "
       "genuinely disagree about min_cal, so both are emitted); `pub_any` re-confirms the "
       "README's filter erratum (paper/README.md:88-132) on this machine.\n"])

    # printed-rank agreement, computed before printing the tables
    drift = {}
    for which in ("binary", "multiclass"):
        s = stats[(which, "pub_own")]["pooled"]
        drift[which] = {
            "max_pool": float((s.mean_rank - s.print_rank).abs().max()),
            "max_ptree": max(float((stats[(which, "pub_own")]["per_tree"][t]
                                     .eval("mean_rank - print_rank")).abs().max())
                             for t in TREES),
            "top_pool": s.sort_values("mean_rank").index[:4].tolist(),
            "top_print": s.sort_values("print_rank").index[:4].tolist()}

    A(["## Table 1 — estimators ranked WITHIN each tree type\n",
       "Rows sorted by the paper's own statistic (mean within-cell rank).  `by AE` and `by wins` "
       "are the alternative orderings on the same cells.  `wins` = dataset rows where the combo "
       "holds the unique lowest mean AE; rows whose minimum is an exact tie award no win and are "
       "counted under each block.  `printed mean rank` is the paper's within-tree `Mean Rank "
       "(per Tree)` row.\n"])
    for which in ("binary", "multiclass"):
        n = 40 if which == "binary" else 17
        cd = pt.nemensyi_cd(len(pt.EST_BY_TREE[which]), n)
        A([f"\n### {which.capitalize()} table (n = {n} datasets; within-tree Nemenyi CD = "
           f"{cd:.4f})\n"])
        for t in TREES:
            s = fmt_rank_table(stats[(which, "pub_own")]["per_tree"][t])
            A([f"**{TREE_LABEL[t]} ({t})**"])
            A(md_table(s, short_index=True))
            A(["", "*Tied-minimum (no-win) rows: " + str(int(s.tied_min_rows.iloc[0])) +
               "; trial-level wins (diagnostic granularity of commit 8325db4): " +
               ", ".join(f"{e} {int(s.wins_trial[(t, e)])}" for e in pt.EST_BY_TREE[which]) +
               ".*"])
    A(["", "SLD's split personality is visible in the Gini blocks: mean AE puts sld last-to-third, "
       "per-cell wins put it near first, and the paper's mean rank — the statistic that produced "
       "the printed ordering — puts it in between.  Which statistic a reader quotes changes the "
       "verdict; the tables make that visible.\n"])

    A(["## Table 2 — all (tree, estimator) combos pooled\n",
       "Same cells, ranked across every tree at once — the paper's pooled `Mean Rank` row.  "
       "Binary = 7 x 3 = 21 combos; multiclass = 6 x 3 = 18 (no HDy).\n"])
    for which in ("binary", "multiclass"):
        k = 3 * len(pt.EST_BY_TREE[which])
        cd = pt.nemensyi_cd(k, 40 if which == "binary" else 17)
        A([f"\n### {which.capitalize()} pooled ({k} combos, n = {40 if which == 'binary' else 17} "
           f"datasets; Nemenyi CD = {cd:.4f})\n"])
        s = fmt_rank_table(stats[(which, "pub_own")]["pooled"])
        A(md_table(s, short_index=False))
        w4 = s.sort_values("wins", ascending=False).head(4)
        A(["", "*Tied-minimum (no-win) rows: " + str(int(s.tied_min_rows.iloc[0])) +
           "; most wins: " + ", ".join(f"{i[0]}/{i[1]} ({int(v)})" for i, v in w4.wins.items()) +
           ".*"])
    A(["", "### SLD+CQB sanity check\n"])
    s = fmt_rank_table(stats[("binary", "pub_own")]["pooled"])
    idx = s.index
    pos_rank = int(idx.get_loc(("qcqb", "sld"))) + 1
    pos_ae = int(s.sort_values("mean_ae").index.get_loc(("qcqb", "sld"))) + 1
    pos_w = int(s.sort_values(["wins", "mean_ae"], ascending=[False, True]).index
                .get_loc(("qcqb", "sld"))) + 1
    top = idx[0]
    A([f"* paper's statistic (mean within-cell rank): (qcqb, sld) is **{pos_rank} of {len(s)}** — "
       f"recomputed {s.loc[('qcqb', 'sld'), 'mean_rank']:.2f} vs printed "
       f"{s.loc[('qcqb', 'sld'), 'print_rank']:.2f}; top combo {top[0]}/{top[1]} at "
       f"{s.mean_rank.iloc[0]:.2f}; top four recomputed "
       f"{['/'.join(i) for i in drift['binary']['top_pool']]} vs printed "
       f"{['/'.join(i) for i in drift['binary']['top_print']]}.",
       f"* by mean AE (qcqb, sld) is {pos_ae} of {len(s)}; by pooled unique-min wins "
       f"{pos_w} of {len(s)}.  The README's claim (paper/README.md:165) is made in the paper's "
       "statistic — mean rank — and it is that ordering this table reproduces.",
       f"* max recomputed-vs-printed mean-rank drift: binary {drift['binary']['max_pool']:.2f} "
       f"pooled / {drift['binary']['max_ptree']:.2f} within-tree; multiclass "
       f"{drift['multiclass']['max_pool']:.2f} / {drift['multiclass']['max_ptree']:.2f}.  The "
       "README allows 0.30 for a table printed to 3 decimals (paper/README.md:63-67).\n"])

    A(["## Appendix A — the min_cal ∈ {0,5} variant (what upstream analysis.py actually does)\n",
       "Emitted because paper/README.md:23-25 and quantification_paper/analysis.py:340-342 "
       "disagree about min_cal; the reproduction table above says this is NOT the paper's "
       "population.  Same cells otherwise; rows sorted by mean rank.\n"])
    for which in ("binary", "multiclass"):
        A([f"\n### {which.capitalize()} pooled, min_cal in {{0,5}}\n"])
        s = fmt_rank_table(stats[(which, "upstream_own")]["pooled"]
                           .drop(columns=["print_rank", "print_rank_per_tree"]))
        A(md_table(s, short_index=False))
        A(["", "*Tied-min rows: " + str(int(s.tied_min_rows.iloc[0])) + ".*"])
        for t in TREES:
            s = fmt_rank_table(stats[(which, "upstream_own")]["per_tree"][t]
                               .drop(columns=["print_rank"]))
            A([f"\n**{TREE_LABEL[t]} ({t})**"])
            A(md_table(s, short_index=True))
    A(["\n"])

    A(["## Appendix B — leaf_em_dynamic_pruning (in the raw CSVs, NOT in the paper)\n",
       "Present in the frozen arm, never printed (paper/README.md:33-34).  Ranked among all eight "
       "estimators — ranks/wins below are over that 8-estimator set (24/21 combos), which is a "
       "*different table* from the paper's, not a reproduction check.  Top 9 combos per table by "
       "mean within-cell rank of the 8-set:\n"])
    for which in ("binary", "multiclass"):
        s = fmt_rank_table(dyn[which]).head(9)
        A([f"**{which.capitalize()}**"])
        A(md_table(s, short_index=False))
        A([""])

    A(["## Definitions used, with sources\n",
       "* **Metric: raw AE** = sum of |p_true − p_hat| over classes (range 0–2, no scale "
       "normalisation): src/leafem/experiment/runner_matrix.py:423-424 (`_ae`); "
       "paper/README.md:21-22.  RAE/NKLD are in the CSVs but no printed ranking uses them "
       "(scripts/paper_tables.py:225-226 averages `.AE`).",
       "* **min_calibration_samples == 5** for the printed tables: scripts/paper_tables.py:49; "
       "paper/README.md:23-25 — confirmed empirically by the reproduction table at the top.  "
       "Upstream analysis.py:340-342 instead keeps {0,5}: a real README/code disagreement; "
       "appendix A is that variant's full tables.",
       "* **Degenerate rows dropped per column, not per trial** (`n_leaves_retained <= 1`): "
       "scripts/paper_tables.py:50, 183, 218-226; upstream "
       "quantification_paper/analysis.py:357, 407.  The paper's prose reading (whole-trial) does "
       "not reproduce the tables — paper/README.md:88-132; re-measured here as `pub_any`.",
       "* **Aggregation**: cell = mean AE over the surviving trials of (dataset, tree, "
       "estimator) — micro over seed, dt_ratio, train_distribution, test_distribution "
       "(scripts/paper_tables.py:182, 225-226); the dataset is the unit of ranking, macro and "
       "equally weighted across datasets (paper/README.md:30-31; scripts/paper_tables.py:250-271).",
       "* **Printed ranking statistic: mean within-cell rank** (rank per dataset row with "
       "average ties, then averaged over datasets): scripts/paper_tables.py:243-271 "
       "(`mean_ranks`); upstream create_latex_rank.py:56-57.  Not mean error, not win count — "
       "both disagree with it here, which is why all three orderings are printed side by side.",
       "* **Wins (task definition)**: unique lowest value in a dataset row of the printed table; "
       "exact ties at the row minimum award nothing and are counted; never broken by column "
       "order (rule of commit 8325db4).  `wins_trial` columns are the trial-level granularity of "
       "the variant reports, diagnostic only.",
       "* **`rank_cells.py` does not exist** in either repo (both trees searched); the rank code "
       "of record is `scripts/paper_tables.py::mean_ranks` / upstream `create_latex_rank.py`.",
       "* **leaf_em_dynamic_pruning is not in the printed tables**: paper/README.md:33-34; "
       "scripts/paper_tables.py:45-48 (upstream likewise excludes it from plots: "
       "analysis.py:174-175).",
       "* **Binary and multiclass are never pooled** — shared row labels denote different "
       "datasets (paper/README.md:37-48); the \"7 x 3 = 21\" pooled table is the binary one.",
       f"\nNemenyi CDs quoted per block come from scripts/paper_tables.py:274-287 (`nemensyi_cd`, "
       "with the load-bearing /sqrt(2)).  Under this checkout's scipy (1.17.1) they land at "
       "4.9518 / 1.4242 / 6.3881 / 1.8286 against the paper's printed 4.9518 / 1.4245 / 6.3887 / "
       "1.8288 — the binary pooled CD exactly, the other three differ in the 4th decimal.  The "
       "repo's own results/paper_check_*.json artifacts show the identical drift, so this is a "
       "scipy studentized_range ppf difference and not a recipe difference; "
       "paper/README.md:68-71's 'reproduces all four to 4 decimals' therefore holds to the printed "
       "precision except in that last digit, in this environment.\n"])

    # ---- appendices C and D: per-stratum breakdown + the spread the paper never printed ----
    app_lines, app_frames = build_appendices(d)
    A(app_lines)
    for frame, name in zip(app_frames, ("results/appendix_c_by_min_cal.csv",
                                        "results/appendix_d_by_dt_ratio.csv")):
        frame.to_csv(REPO / name, index=False)

    out = REPO / args.out_md
    text = "\n".join(L)
    # Numbers are not the only thing that can ship broken: a table whose delimiter row is
    # one cell short of its header parses as a paragraph (the 982dc13 defect), which no
    # numeric assertion can see.  Check the markdown itself, before writing it.
    assert_markdown_tables(text, str(out))
    out.write_text(text)
    assert out.is_file() and out.stat().st_size > 0, f"claimed to write {out} but it is not there"
    print(f"wrote {out}\n           results/replicated_rank_per_tree.csv, "
          "results/replicated_rank_pooled.csv, results/replicated_cells.csv")
    for (which, rname), r in rec.items():
        print(f"[{which}/{rname}] cells {r['n'] - r['missing']} mean|Δ| {r['mean']:.5f} "
              f"within .0015 {r['w15']:.1%}")
    s = fmt_rank_table(stats[("binary", "pub_own")]["pooled"])
    print("binary pooled top-4 by mean rank:", ['/'.join(i) for i in s.index[:4]],
          "| qcqb/sld at", int(s.index.get_loc(("qcqb", "sld"))) + 1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
