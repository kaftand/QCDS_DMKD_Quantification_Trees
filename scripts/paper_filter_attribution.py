#!/usr/bin/env python
"""Is the divergence an artefact of *which trials survive the degenerate-tree filter*?

The paper excludes a trial when any of its three trees is a single node.  That exclusion is
load-bearing in a way the sentence does not advertise: a Gini cell is then an average over trials
selected for the health of the **CQB and CEB** trees, because those are degenerate in ~27% of
trials against Gini's ~14%.  If "tree was degenerate" correlates with "this other tree's estimate
is bad", the filtered Gini average is a different population from the raw one, and a comparison
against a run whose degeneracy rates differ (31.8% here vs 12.6% in the canonical directory)
would inherit the difference — which would explain a tree-shaped divergence without any
tree-growing difference at all.

So: average every published cell over several populations in one pass, and see which conditioning
brings the recomputed value closest to the printed one.

    populations, per (dataset, tree, estimator):
      paper        - trials where none of the three trees is degenerate      (the paper's recipe)
      none         - every trial                                            (no exclusion)
      own_tree     - trials where this cell's own tree is not degenerate     (weaker reading)
      own_tree_ok  - same as own_tree, kept for the split-name symmetry
      own_tree_bad - trials where this cell's own tree *is* degenerate       (the complement)
      own_ok_others_bad - this tree fine, another tree degenerate            (the conditioning
                          the paper's sentence imposes on the healthy trees)

If |paper - printed| is much larger than |none - printed| for one tree, the filter is the
explanation.  If the gap survives every population roughly unchanged, it is not.

Usage:
    python scripts/paper_filter_attribution.py --raw-dir results/raw/L4_full_2026-10-16 \
        --json results/paper_attr_run.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))

import paper_tables as PT  # noqa: E402

TRIAL = ["dataset", "seed", "dt_ratio", "train_distribution", "test_distribution"]
POPS = ["paper", "none", "own_tree", "own_tree_bad", "own_ok_others_bad"]


def load(raw_dir: Path, which: str, min_cal: str = "5"):
    import pandas as pd

    files = sorted(Path(raw_dir).glob("*.csv")) or sorted(Path(raw_dir).rglob("*.csv"))
    if not files:
        raise SystemExit(f"no CSVs under {raw_dir}")
    frames = []
    for f in files:
        try:
            frames.append(pd.read_csv(f, usecols=TRIAL + [
                "tree", "estimator", "min_calibration_samples", "n_leaves_retained", "AE"]))
        except ValueError:
            continue
    d = pd.concat(frames, ignore_index=True).reset_index(drop=True)
    for c in TRIAL + ["tree", "estimator"]:
        d[c] = d[c].astype("category")
    if min_cal == "5":
        d = d[(d.tree.isin(PT.TREES)) & (d.min_calibration_samples == PT.MIN_CAL)]
    else:
        # analysis.py excludes min_calibration_samples == 1, NOT "keep only 5": in the state that
        # produced the tables only 5 existed, so the two agree there and diverge on our grid,
        # which carries 0, 1 and 5.  The `min_cal_pool` population is what upstream's own
        # aggregation script would average if run against our raw directory.
        d = d[(d.tree.isin(PT.TREES)) & (d.min_calibration_samples != 1)]
    ests = PT.EST_BY_TREE[which]
    d = d[d.estimator.isin(ests) & d.dataset.isin(set(PT.ROW_TO_DATASET[which].values()))]
    d["degen"] = d.n_leaves_retained <= PT.DEGENERATE_MAX_LEAVES
    return d


def attribute(raw_dir: Path, which: str, min_cal: str = "5") -> dict:
    import pandas as pd

    d = load(raw_dir, which, min_cal)
    # Trial-level degeneracy per tree: (trial, tree) -> bool.  Merged back so every row knows
    # whether *its own* tree, and *any* tree, was degenerate in its trial.
    per_tree = (d.groupby(TRIAL + ["tree"], as_index=False, observed=True)
                 .degen.max().rename(columns={"degen": "own_tree_degenerate"}))
    any_tree = (d.groupby(TRIAL, as_index=False, observed=True)
                 .degen.max().rename(columns={"degen": "any_tree_degenerate"}))
    d = d.merge(per_tree, on=TRIAL + ["tree"], how="left").merge(any_tree, on=TRIAL, how="left")
    d["own_tree_degenerate"] = d.own_tree_degenerate.astype(bool)
    d["any_tree_degenerate"] = d.any_tree_degenerate.astype(bool)

    masks = {
        "paper": ~d.any_tree_degenerate,
        "none": pd.Series(True, index=d.index),
        "own_tree": ~d.own_tree_degenerate,
        "own_tree_bad": d.own_tree_degenerate,
        "own_ok_others_bad": (~d.own_tree_degenerate) & d.any_tree_degenerate,
    }
    out = {}
    for name, m in masks.items():
        sub = d[m]
        if not len(sub):
            continue
        cell = (sub.groupby(["dataset", "tree", "estimator"], as_index=False, observed=True)
                   .agg(mean=("AE", "mean"), n=("AE", "count")))
        for r in cell.itertuples():
            out[f"{r.dataset}|{r.tree}|{r.estimator}|{name}"] = {"mean": round(float(r.mean), 6),
                                                                 "n": int(r.n)}
    # trial accounting per tree, which is the part that answers the question directly
    trials = d.groupby(TRIAL + ["tree"], as_index=False, observed=True).degen.max()
    accounting = {t: {"trials": int((trials.tree.astype(str) == t).sum()),
                      "degenerate": round(float(trials[trials.tree.astype(str) == t].degen.mean()), 4)}
                  for t in PT.TREES}
    return {"raw_dir": str(raw_dir), "table": which, "min_cal": min_cal, "pops": POPS,
            "cell_population_means": out, "trial_accounting_by_tree": accounting}


def compare(attr: dict) -> dict:
    """Distance from each population's mean to the printed cell, per tree."""
    import pandas as pd

    paper_table, _ = PT.parse_source(attr["table"])
    means = attr["cell_population_means"]
    rows = []
    for label, cells in paper_table.items():
        ds = PT.ROW_TO_DATASET[attr["table"]][label]
        for (t, e), printed in cells.items():
            got = {p: means.get(f"{ds}|{t}|{e}|{p}", {}).get("mean") for p in attr["pops"]}
            rows.append({"row_label": label, "tree": t, "estimator": e, "printed": printed,
                         **{p: (None if got[p] is None else round(got[p] - printed, 6))
                            for p in attr["pops"]},
                         "n_paper": means.get(f"{ds}|{t}|{e}|paper", {}).get("n"),
                         "n_none": means.get(f"{ds}|{t}|{e}|none", {}).get("n"),
                         "n_own_tree_bad": means.get(f"{ds}|{t}|{e}|own_tree_bad", {}).get("n")})
    df = pd.DataFrame(rows)
    per_tree = {}
    for t in PT.TREES:
        s = df[df.tree == t]
        per_tree[t] = {p: {"mean_abs_diff": None if s[p].isna().all() else
                           round(float(s[p].abs().mean()), 5),
                           "median_abs_diff": None if s[p].isna().all() else
                           round(float(s[p].abs().median()), 5),
                           "frac_within_0.0015": None if s[p].isna().all() else
                           round(float((s[p].abs() <= 0.0015).mean()), 3)}
                       for p in attr["pops"]}
    return {"per_tree_signed_and_abs": per_tree,
            "cells": df.to_dict(orient="records")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", required=True)
    ap.add_argument("--json", required=True)
    ap.add_argument("--table", default="all", choices=["all", "binary", "multiclass"])
    args = ap.parse_args(argv)
    root = Path(args.raw_dir) if Path(args.raw_dir).is_absolute() else REPO / args.raw_dir
    ap.add_argument("--min-cal", default="5", choices=["5", "all"],
                    help="5 = §Tree Construction's min_calibration_samples=5; all = upstream "
                         "analysis.py's `!= 1`, which pools 0 and 5 on our grid")
    for w in (["binary", "multiclass"] if args.table == "all" else [args.table]):
        attr = attribute(root, w, args.min_cal)
        res = compare(attr)
        res["raw_dir"] = attr["raw_dir"]
        res["trial_accounting_by_tree"] = attr["trial_accounting_by_tree"]
        res["trials_by_tree"] = {t: v["trials"] for t, v in attr["trial_accounting_by_tree"].items()}
        res["degenerate_rate_by_tree"] = {t: v["degenerate"] for t, v in
                                          attr["trial_accounting_by_tree"].items()}
        path = REPO / args.json
        path = path.with_name(f"{path.stem}_{w}{path.suffix}" + ("" if args.min_cal == "5" else "_mincalpool"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(res, indent=2) + "\n")
        if not (path.is_file() and path.stat().st_size > 0):
            raise SystemExit(f"claimed to write {path}, it is not there")
        print(f"[{w}] degenerate rate by tree: " + "  ".join(
            f"{t} {res['degenerate_rate_by_tree'][t]:.3f}" for t in PT.TREES))
        for t in PT.TREES:
            line = "  ".join(f"{p}:{res['per_tree_signed_and_abs'][t][p]['mean_abs_diff']}"
                             for p in ["paper", "none", "own_tree", "own_tree_bad", "own_ok_others_bad"])
            print(f"      {PT.PAPER_TREE_NAMES[t]:4s} mean|d| by population -> {line}")
        print(f"      wrote {path} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
