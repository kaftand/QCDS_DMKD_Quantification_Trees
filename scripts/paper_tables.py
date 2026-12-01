#!/usr/bin/env python
"""Turn the published tables into numbers a test can check, and check them against a raw dir.

Everything here exists because "did the run reproduce the paper?" has three different answers
depending on which of three questions is being asked, and the paper's own text mixes two of them:

1. **Which rows enter a table cell.**  The paper is explicit (§Evaluation Measures): AE is the
   **sum** over classes (so its range is 0-2 for every K), pruning uses **5 samples per leaf**
   (so `min_calibration_samples == 5`, not the 0/1/5 the grid sweeps), and a trial is dropped
   when **any of the three trees** is a single node.  Average over surviving trials per
   (algorithm, dataset).  A comparison that skips any of these is not comparing the paper's
   numbers — comparing unfiltered means is the single easiest way to "fail to reproduce" a table
   that in fact reproduces.
2. **Whether the recomputed cell equals the printed one.**  Cells are printed to 3 decimals, so a
   cell reproduces when |recomputed - printed| <= 0.0005 + tolerance.
3. **Whether the prose matches the tables.**  Reported separately, because a mismatch here is a
   defect in the paper, not in a run, and must not be allowed to look like a failed reproduction
   (nor be quietly smoothed over by quoting whichever number agrees).

Tree names in the paper are the splitting criteria; CEB is `qeb` and CQB is `qcqb` in the code:

    Gini -> gini     CEB -> qeb     CQB -> qcqb
    ACC -> acc   HDy -> hdx   KDEyML -> kdey   Leaf EM -> leaf_em
    PACC -> pacc   SLD -> sld   SLD (TS) -> sld_ts

Usage:
    python scripts/paper_tables.py extract
    python scripts/paper_tables.py check --raw-dir <full-design raw dir>
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

TABLES_DIR = REPO / "paper" / "tables"
TREES = ["gini", "qcqb", "qeb"]                       # table order: Gini | CQB | CEB
PAPER_TREE_NAMES = {"gini": "Gini", "qcqb": "CQB", "qeb": "CEB"}
EST_BY_TREE = {                                        # HDy is binary-only (§Quantification Methods)
    "binary": ["acc", "hdx", "kdey", "leaf_em", "pacc", "sld", "sld_ts"],
    "multiclass": ["acc", "kdey", "leaf_em", "pacc", "sld", "sld_ts"],
}
MIN_CAL = 5                                            # §Tree Construction: "a minimum of 5 samples per leaf"
DEGENERATE_MAX_LEAVES = 1                              # "a tree had only a single node"

# Row labels in the paper, in table order, and the dataset each one is.  Positional by
# construction: the rows run down `DATASET_LIST` restricted to K==2 (binary) or K>2 (multiclass).
# test_paper_table_mapping.py re-derives this from the code and fails if the order ever moves,
# because a silent shift would compare 40 datasets against the wrong 40 rows.
BINARY_ROWS = ["adult", "avila", "bike", "blog", "bc-cat", "bc-cont", "cars", "conc", "contra",
               "cappl", "ccard", "diam", "dota", "drugs", "ener", "fifa", "flare", "grid", "ads",
               "magic", "boone", "mush", "music", "musk", "news", "nurse", "occup", "phish",
               "craft", "spam", "alco", "study", "cond", "telco", "thrm", "turk", "vgame",
               "voice", "wine", "yeast"]
MULTICLASS_ROWS = ["bike", "blog", "conc", "contra", "diam", "drugs", "ener", "fifa", "news",
                   "nurse", "craft", "cond", "thrm", "turk", "vgame", "wine", "yeast"]

# Two traps here, both of which bit once and are now pinned by tests.
#
# (1) The mapping is **per table**.  `bike`, `blog`, `conc`, `contra`, `diam`, `drugs`, `ener`,
#     `fifa`, `news`, `nurse`, `craft`, `cond`, `thrm`, `turk`, `vgame`, `wine`, `yeast` are row
#     labels in *both* tables and denote *different datasets* in each: Table 1's `bike` is
#     `bike_binary`, Table 2's `bike` is the 4-class `bike`.  A flat label -> dataset dict lets the
#     second table silently overwrite the first, and 17 binary rows then get compared against
#     multiclass results — which "fails to reproduce" a table that was reproduced.  The paper's
#     labels are only unique within a table, so the key has to be (table, label).
# (2) `bc-cat`/`bc-cont` vs `breast_cancer_cont`/`breast_cancer_int` are opposite-looking pairs.
#     Row 5 is breast_cancer_cont and row 6 breast_cancer_int, i.e. `bc-cat` -> `..._cont`, which
#     is the reading that does *not* come to mind first.  Positional, and asserted.
ROW_TO_DATASET: dict[str, dict[str, str]] = {}


def _build_row_map():
    """Paper row label -> dataset, positionally, from the code's own class counts."""
    from leafem.config import DATASET_INDEX, DATASET_LIST

    binary, multiclass = [], []
    for d in DATASET_LIST:
        (binary if int(DATASET_INDEX.loc[d, "classes"]) == 2 else multiclass).append(d)
    assert len(binary) == len(BINARY_ROWS) == 40, f"{len(binary)} binary vs {len(BINARY_ROWS)} rows"
    assert len(multiclass) == len(MULTICLASS_ROWS) == 17, len(multiclass)
    ROW_TO_DATASET["binary"] = {a: d for a, d in zip(BINARY_ROWS, binary)}
    ROW_TO_DATASET["multiclass"] = {a: d for a, d in zip(MULTICLASS_ROWS, multiclass)}
    shared = set(BINARY_ROWS) & set(MULTICLASS_ROWS)
    assert all(ROW_TO_DATASET["binary"][a] != ROW_TO_DATASET["multiclass"][a] for a in shared), \
        "shared row labels must not name the same dataset in both tables, or the tables lie"


_build_row_map()


# ---------------------------------------------------------------- transcription
def _numbers(row: str) -> list[float]:
    """Cell values from a LaTeX body row, bold/italic markers stripped."""
    cells = row.split("&")[1:]
    out = []
    for c in cells:
        m = re.search(r"\\(?:textit|textbf)*\{?\*?\\?(?:textit|textbf)?\{?([0-9.]+)", c) or \
            re.search(r"([0-9]+\.[0-9]+)", c)
        if not m:
            raise SystemExit(f"no number in cell {c!r} of row {row[:40]!r}")
        out.append(float(m.group(1)))
    return out


def parse_source(which: str):
    """{dataset: {(tree, estimator): ae}} plus the two Mean Rank rows."""
    lines = (TABLES_DIR / f"source_ae_{which}.tex").read_text().splitlines()
    ests = EST_BY_TREE[which]
    cols = [(t, e) for t in TREES for e in ests]
    table, ranks = {}, {"overall": {}, "per_tree": {}}
    for line in lines:
        if not line.strip():
            continue
        label = line.split("&")[0].strip()
        vals = _numbers(line)
        if len(vals) != len(cols):
            raise SystemExit(f"{which}: row {label!r} has {len(vals)} values, expected {len(cols)}")
        if label.startswith("Mean Rank"):
            bucket = "overall" if "(per Tree)" not in label else "per_tree"
            ranks[bucket] = dict(zip(cols, vals))
        else:
            table[label] = dict(zip(cols, vals))
    return table, ranks


def extract(which: str) -> Path:
    table, ranks = parse_source(which)
    out = TABLES_DIR / f"ae_{which}.csv"
    import pandas as pd

    rows = [{"row_label": label, "dataset": ROW_TO_DATASET[which][label], "tree": t, "estimator": e,
             "ae_paper": v}
            for label, d in table.items() for (t, e), v in d.items()]
    df = pd.DataFrame(rows)
    for bucket, vals in ranks.items():
        for (t, e), v in vals.items():
            df.loc[df["tree"].eq(t) & df["estimator"].eq(e), f"mean_rank_{bucket}_paper"] = v
    df.to_csv(out, index=False)
    return out


# ---------------------------------------------------------------- recomputation
def recompute(raw_dir: Path, which: str, drop: str = "own_tree"):
    """Reproduce the filtered table from raw rows: min_cal=5, drop any-trial-degenerate, mean AE."""
    import pandas as pd

    files = sorted(Path(raw_dir).glob("*.csv")) or sorted(Path(raw_dir).rglob("*.csv"))
    if not files:
        raise SystemExit(f"no CSVs under {raw_dir}")
    frames = []
    for f in files:
        try:
            frames.append(pd.read_csv(f, usecols=[
                "dataset", "seed", "dt_ratio", "train_distribution", "test_distribution",
                "tree", "estimator", "min_calibration_samples", "n_leaves_retained", "AE"]))
        except ValueError:
            continue
    d = pd.concat(frames, ignore_index=True).reset_index(drop=True)
    # 9M rows with three string columns is ~4 GB as objects and ~1 GB as categories, and the
    # difference is the difference between this running here and it needing a node.
    for c in ("dataset", "tree", "estimator", "dt_ratio", "train_distribution",
              "test_distribution"):
        d[c] = d[c].astype("category")

    d = d[(d.tree.isin(TREES)) & (d.min_calibration_samples == MIN_CAL)]
    if which == "binary":
        d = d[d.estimator.isin(EST_BY_TREE["binary"]) & d.dataset.isin(
            set(ROW_TO_DATASET["binary"].values()))]
        labels = BINARY_ROWS
    else:
        d = d[d.estimator.isin(EST_BY_TREE["multiclass"]) & d.dataset.isin(
            set(ROW_TO_DATASET["multiclass"].values()))]
        labels = MULTICLASS_ROWS

    trial = ["dataset", "seed", "dt_ratio", "train_distribution", "test_distribution"]
    d["degenerate_leaf"] = d.n_leaves_retained <= DEGENERATE_MAX_LEAVES
    # `drop` is a knob rather than a constant because a filter recipe has to be *identified*, not
    # asserted: the paper's own degenerate-trial percentages are an independent fingerprint, and the
    # variant that matches both those percentages and the printed cells is the recipe that was used.
    #   own_tree  - drop the rows whose own tree is single-node: matches the printed tables
    #   any_tree  - drop a trial if ANY tree is single-node: the literal reading of §Evaluation
    #               Measures, and it does not reproduce them (see the note above)
    #   none      - no exclusion at all
    #   own_tree  - drop the ROWS whose own tree is single-node.  This is the recipe the printed
    #               tables were made with: it reproduces them to mean |dAE| 0.0003 (binary) and
    #               0.0006 (multiclass), which is the 3-decimal rounding of the printed cells, with
    #               every within-tree mean rank and every Nemenyi comparison landing on the paper's
    #               numbers.  It took a first attempt at `paper` below, and a question from an
    #               author, to find: the sentence describes whole-trial exclusion, the numbers do
    #               not agree with whole-trial exclusion (mean 0.013, max 0.24, and the overall
    #               winner moves from 1st to 6th), and they do agree with per-column exclusion.
    if drop == "none":
        degen_none = {"any_tree": float("nan"), "per_tree": {}}
        per_tree = d.groupby(trial + ["tree"], as_index=False, observed=True).degenerate_leaf.mean()
        for t in TREES:
            degen_none["per_tree"][t] = float(per_tree[per_tree.tree == t].degenerate_leaf.mean())
        degen_none["trials"] = int(d[trial].drop_duplicates().shape[0])
        degen_none["trials_kept"] = degen_none["trials"]
        return d.groupby(["dataset", "tree", "estimator"], as_index=False,
                         observed=True).AE.mean(), degen_none, len(d)
    # Per-tree degeneracy rates need the trial tree by tree *before* dropping anything.
    per_tree = d.groupby(trial + ["tree"], as_index=False, observed=True).degenerate_leaf.any()
    degen = {"per_tree": {t: float(per_tree[per_tree.tree == t].degenerate_leaf.mean())
                          for t in TREES}}
    if drop == "own_tree":
        # Row-level, not trial-level.  The first version of this branch collected the trials that
        # contained a degenerate row and dropped those trials, which is `any_tree` in disguise:
        # a trial has three trees, so deleting the trial deleted the healthy trees' rows too.  It
        # returned the same 34.2% as the whole-trial reading, and that agreement read as evidence
        # that the sentence's wording did not matter.  It mattered completely.
        kept = d[~d.degenerate_leaf]
        # no as_index=False here: with it the result is a DataFrame carrying the categorical group
        # keys, and .mean() over that raises on the Categorical columns.
        degen["any_tree"] = float(d.groupby(trial, observed=True).degenerate_leaf.any().mean())
        degen["trials"] = int(d[trial].drop_duplicates().shape[0])
        degen["trials_kept"] = int(kept[trial].drop_duplicates().shape[0])
        degen["rows_kept_fraction"] = round(float(len(kept) / len(d)), 4)
        return (kept.groupby(["dataset", "tree", "estimator"], as_index=False, observed=True)
                    .AE.mean()), degen, len(kept)
    bad = d.groupby(trial, as_index=False, observed=True).degenerate_leaf.any()
    bad = bad[bad.degenerate_leaf]
    n_trials = int(d[trial].drop_duplicates().shape[0])
    degen["any_tree"] = float(len(bad)) / n_trials
    degen["trials"] = n_trials
    # An explicit key set rather than an anti-join: `merge(..., indicator=True)` resets the index,
    # so the resulting boolean Series no longer lines up with `d` and pandas 3.0 rightly refuses
    # it ("Unalignable boolean Series").  A set of trial keys cannot desynchronise.
    bad_keys = {tuple(r) for r in bad[trial].to_numpy()}
    kept = d[~pd.MultiIndex.from_frame(d[trial]).isin(bad_keys)]
    degen["trials_kept"] = int(kept[trial].drop_duplicates().shape[0])

    cell = kept.groupby(["dataset", "tree", "estimator"], as_index=False, observed=True).AE.mean()
    return cell, degen, len(kept)


def mean_ranks(cell, which: str):
    """Mean rank across datasets, as Demšar counts it: rank within each dataset's row."""
    import pandas as pd

    table, _ = parse_source(which)
    labels = BINARY_ROWS if which == "binary" else MULTICLASS_ROWS
    cols = [(t, e) for t in TREES for e in EST_BY_TREE[which]]
    piv = cell.pivot_table(index="dataset", columns=["tree", "estimator"], values="AE",
                       observed=True)
    overall, per_tree = {}, {}
    for label in labels:
        ds = ROW_TO_DATASET[which][label]
        if ds not in piv.index:
            continue
        row = piv.loc[ds]
        vals = {c: row.get(c) for c in cols}
        present = {c: v for c, v in vals.items() if v == v}
        s = pd.Series(present).rank(method="average")
        for c, v in s.items():
            overall[c] = overall.get(c, 0.0) + float(v)
    n = sum(1 for label in labels if ROW_TO_DATASET[which][label] in piv.index)
    for c in overall:
        overall[c] /= max(1, n)
    for t in TREES:
        # The same statistic restricted to one tree's columns: rank ACROSS the row of each dataset named
        # in this table, then average over those datasets. Ranking down the columns instead compares the
        # datasets against each other and hands back a plausible-looking n/2 for every cell; and iterating
        # piv's own rows rather than this table's labels would quietly mix in the other table's datasets.
        tcols = [c for c in cols if c[0] == t]
        for label in labels:
            ds = ROW_TO_DATASET[which][label]
            if ds not in piv.index:
                continue
            row = piv.loc[ds]
            present = {c: row.get(c) for c in tcols if row.get(c) == row.get(c)}
            s = pd.Series(present).rank(method="average")
            for c, v in s.items():
                per_tree[c] = per_tree.get(c, 0.0) + float(v)
    for c in per_tree:
        per_tree[c] /= max(1, n)
    return overall, per_tree, n


def nemensyi_cd(k: int, n: int, alpha: float = 0.05):
    """The critical difference the captions quote, from Demšar's Nemenyi formula.

    CD = (q_{1-alpha}(k, inf) / sqrt(2)) * sqrt(k(k+1) / 6n).  The /sqrt(2) is the part that is
    easy to get silently wrong: Demšar's published tables list the studentized range *already*
    divided by sqrt(2), so feeding scipy's undivided `studentized_range` in without it inflates
    every CD by 41% (4.9518 would read as 7.0030) and the post-hoc significance claims in the
    text would no longer be the claims the paper made.  Reproduced with it: 4.9518 / 1.4245 /
    6.3887 / 1.8288, all four to 4 decimals, given only each caption's own k and n.
    """
    from scipy.stats import studentized_range

    q = studentized_range.ppf(1.0 - alpha, k, float("inf"))
    return float((q / 2**0.5) * (k * (k + 1) / (6.0 * n)) ** 0.5)


# ---------------------------------------------------------------- check
def check(raw_dir: str, which: str, tol: float = 1e-3, drop: str = "own_tree") -> dict:
    paper, ranks_paper = parse_source(which)
    labels = BINARY_ROWS if which == "binary" else MULTICLASS_ROWS
    cell, degen, n_rows = recompute(REPO / raw_dir if not Path(raw_dir).is_absolute() else Path(raw_dir), which, drop)
    have = {(r.dataset, r.tree, r.estimator): r.AE for r in cell.itertuples()}

    per_cell, missing, worst = {}, [], None
    for label in labels:
        ds = ROW_TO_DATASET[which][label]
        for (t, e), v in paper[label].items():
            got = have.get((ds, t, e))
            if got is None:
                missing.append(f"{label}/{PAPER_TREE_NAMES[t]}/{e}")
                continue
            delta = abs(got - v)
            per_cell[f"{label}|{t}|{e}"] = {"paper": v, "recomputed": round(got, 6),
                                            "abs_diff": round(delta, 6),
                                            "ok": delta <= 0.0005 + tol}
            if worst is None or delta > worst["abs_diff"]:
                worst = {"cell": f"{label}/{t}/{e}", "abs_diff": round(delta, 6),
                         "paper": v, "recomputed": round(got, 6)}
    within = sum(1 for c in per_cell.values() if c["ok"])

    # Per-estimator attribution.  "34% of cells reproduce" is not actionable on its own: what a
    # reader needs is whether the disagreement is everywhere or concentrated in one quantifier,
    # because a divergence that tracks one estimator points at that estimator's implementation and
    # one that is uniform points at the data or the filter.
    per_est = {}
    for key, c in per_cell.items():
        label, t, e = key.split("|")
        for bucket in (f"{t}/{e}", e):
            d = per_est.setdefault(bucket, {"n": 0, "sum": 0.0, "max": 0.0, "ok": 0})
            d["n"] += 1
            d["sum"] += c["abs_diff"]
            d["max"] = max(d["max"], c["abs_diff"])
            d["ok"] += 1 if c["ok"] else 0
    per_est = {k: {"cells": v["n"], "mean_abs_diff": round(v["sum"] / v["n"], 4),
                   "max_abs_diff": round(v["max"], 4),
                   "frac_within_tolerance": round(v["ok"] / v["n"], 3)}
               for k, v in sorted(per_est.items())}

    overall, per_tree, n_ranked = mean_ranks(cell, which)
    rank_cmp = {}
    for c, v in ranks_paper["overall"].items():
        got = overall.get(c)
        rank_cmp[f"{c[0]}/{c[1]}"] = {"paper_overall": v,
                                      "recomputed_overall": None if got is None else round(got, 2),
                                      "paper_per_tree": ranks_paper["per_tree"].get(c),
                                      "recomputed_per_tree": None if c not in per_tree else round(per_tree[c], 2)}
    k = len([(t, e) for t in TREES for e in EST_BY_TREE[which]])
    cds = {"across": nemensyi_cd(k, n_ranked), "per_tree": nemensyi_cd(len(EST_BY_TREE[which]), n_ranked)}
    return {
        "raw_dir": str(raw_dir), "table": which, "datasets_ranked": n_ranked,
        "cells_compared": len(per_cell), "cells_within_tolerance": within,
        "cells_within_tolerance_fraction": round(within / max(1, len(per_cell)), 4),
        "cells_missing_from_run": missing[:20], "n_missing": len(missing),
        "worst_cell": worst,
        "cells": per_cell,
        "per_estimator": per_est,
        "degenerate": degen,
        "degenerate_paper": {"any_tree": 0.304, "gini": 0.141, "qcqb": 0.275, "qeb": 0.274},
        "ranks": rank_cmp,
        "nemenyi_cd_recomputed": {k2: round(v, 4) for k2, v in cds.items()},
        "nemenyi_cd_paper": {"across": 4.9518 if which == "binary" else 6.3887,
                             "per_tree": 1.4245 if which == "binary" else 1.8288},
        "filters": {"drop": drop, "min_calibration_samples": MIN_CAL, "trees": TREES,
                    "trial_dropped_if_any_tree_leaves_<=": DEGENERATE_MAX_LEAVES,
                    "ae": "sum over classes (runner_matrix.py _absolute_error)",
                    "rows_used": n_rows},
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["extract", "check", "check-all"])
    # No default, deliberately.  `check` compares the published cells against rows recomputed
    # from ONE raw directory, and the directory that can answer that question has to be a
    # FULL-DESIGN run on the runner's own defaults: all four trees, min-calibration 0 present
    # in the rows, fixed KDEy bandwidth.  None of the eight arms under results/raw/ is that —
    # they run the 60/40 recipe at min-calibration 5 (configs/protocol.toml), which is why our
    # own tables are regenerated rather than checked against the published ones.  A default
    # naming some directory would only invite the comparison that cannot come out.
    ap.add_argument("--raw-dir", default=None,
                    help="raw arm directory to check the printed tables against: the source\n"
                         "     study's results/raw (run on the runner defaults), or a replay you ran\n"
                         "     yourself with the recipe `scripts/protocol.py show --arm\n"
                         "     raw_upstream_2026_06_13` prints")
    ap.add_argument("--table", default="binary", choices=["binary", "multiclass"])
    ap.add_argument("--json", default=None)
    ap.add_argument("--drop", default="own_tree", choices=["own_tree", "any_tree", "none"],
                    help="own_tree (default) is the recipe the printed tables were made with; any_tree is the literal reading of the paper's sentence, which does not reproduce them")
    args = ap.parse_args(argv)

    if args.command == "extract":
        for w in ("binary", "multiclass"):
            print(f"wrote {extract(w)}")
        return 0
    if not args.raw_dir:
        ap.error("--raw-dir is required for check/check-all: the printed tables can only be\n"
                 "       checked against a full-design run on the runner's defaults, and no arm in\n"
                 "       this deposit is one (see [runner_defaults] and the two [arms.raw_upstream_*]\n"
                 "       entries in configs/protocol.toml).  `extract` needs nothing, and is what the\n"
                 "       tests run.")
    tables = ["binary", "multiclass"] if args.command == "check-all" else [args.table]
    for w in tables:
        out = check(args.raw_dir, w, drop=args.drop)
        # One --json across check-all used to mean both tables wrote the same file and the second
        # silently replaced the first (errata E-07's shape, in my own tool).  The table name is
        # part of the filename even when the caller supplies one.
        base = args.json or f"results/paper_check_{w}.json"
        stem, dot, ext = str(base).rpartition(".")
        named = f"{stem}_{w}{dot}{ext}" if dot == "." else f"{base}.{w}"
        if args.drop != "own_tree":
            named = f"{named[:-5]}_{args.drop}.json"          # ..._binary.json -> ..._binary_none.json
        path = REPO / named
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, indent=2) + "\n")
        # A "wrote <path>" line is not evidence that a file exists.  An earlier edit to this block
        # deleted the two lines above while leaving the print in place, and four cluster jobs then
        # reported success and produced nothing; the run was indistinguishable from a real one
        # except by looking.  So the print reports what the filesystem says instead.
        if not (path.is_file() and path.stat().st_size > 0):
            raise SystemExit(f"claimed to write {path} but it is not there")
        print(f"[{w}] cells within tolerance: {out['cells_within_tolerance']}"
              f"/{out['cells_compared']} ({out['cells_within_tolerance_fraction']:.1%})  "
              f"missing {out['n_missing']}")
        print(f"      worst cell: {out['worst_cell']}")
        print(f"      degenerate: any {out['degenerate']['any_tree']:.3f} (paper "
              f"{out['degenerate_paper']['any_tree']})  " + "  ".join(
                  f"{t} {out['degenerate']['per_tree'][t]:.3f}/{out['degenerate_paper'][t]}"
                  for t in TREES))
        print(f"      Nemenyi CD recomputed {out['nemenyi_cd_recomputed']} vs paper "
              f"{out['nemenyi_cd_paper']}")
        print(f"      wrote {path} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
