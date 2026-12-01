#!/usr/bin/env python
"""Split each absolute-error table into one file per tree type, keeping every number it already holds.

The combined tables are 66 rows x 27 columns for the binary view and 26 x 21 for multiclass, and with
Median Sweep and EDy added they no longer fit the page readably.  This writes, for each view (binary,
multiclass) and each population (paper, quapy, merged):

    paper/tables/ae_<view>_<population>_<tree>.tex        tree in gini | qcqb | qeb

Eighteen files.  Each is the corresponding nine-column slice (seven for multiclass) of the wide table:
same rows in the same order, same three-decimal cells, same `\\textit` placement, same two summary rows
(Mean Rank over every column of the combined table, and Mean Rank within this tree).  Nothing is
recomputed from the raw arms — the numbers come from results/work/ae_<view>_merged_cells.csv, which
scripts/build_merged_paper_tables.py wrote for the combined tables themselves.

The scope of `\\textbf` is the one choice a slice has to make, and the author decided it: `\\textbf` keeps
the combined table's meaning, "lowest cell of the row across all three trees".  Under that rule each file
is an exact slice — every cell, marking included, is the combined table's cell for that tree block, and
`check()`/`check_emitted()` compare them without forgiving anything, so the two files cannot disagree in
any respect.  The visible consequence is intended and stated in each caption: a row whose best algorithm
lives under another tree shows no bold at all in this table, and `\\textit` alone still marks the best
cell within the tree, so the per-tree winner is never lost.

`--bold-per-tree` is the alternative: bold marks the lowest cell of the row within this tree, which
coincides with `\\textit` and makes every row carry a winner at the cost of meaning something different
from the combined table.  Numbers and italics are identical under both rules; only `\\textbf` moves.

    env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV .venv/bin/python scripts/make_per_tree_tables.py
    env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV .venv/bin/python scripts/make_per_tree_tables.py \
        --bold-per-tree --outdir results/work/per_tree_tables    # the other bold rule, off to the side

The critical difference quoted in each caption is `critical_difference(k, N)` from the same module the
combined tables and the CD diagrams use; for the merged population it is asserted equal to what
scripts/build_merged_paper_tables.py recorded for that tree in results/work/cd_diagrams/cd_values.csv.
"""
import argparse
import os
import re
import sys

import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))
from leafem.aggregate.stats import critical_difference  # noqa: E402  (the function the tables use)

SCRATCH = os.path.join(REPO, "results", "work")
CELLS = os.path.join(SCRATCH, "ae_%s_merged_cells.csv")
WIDE = {"paper": os.path.join(REPO, "paper", "tables", "ae_%s_paper.tex"),
        "quapy": os.path.join(REPO, "paper", "tables", "ae_%s_quapy.tex"),
        # ae_binary_merged.tex is written to scratch by the merged builder and never copied into
        # paper/tables; ae_multiclass_merged.tex is in both.  Compare against whichever is there.
        "merged": os.path.join(REPO, "paper", "tables", "ae_%s_merged.tex")}
FALLBACK_WIDE = {"merged": os.path.join(SCRATCH, "ae_%s_merged.tex")}
TREES = ["gini", "qcqb", "qeb"]
TREE_LABEL = {"gini": "Gini", "qcqb": "CQB", "qeb": "CEB"}
EST_LABEL = {"acc": "ACC", "edy": "EDy", "hdx": "HDy", "kdey": "KDEy", "leaf_em": "Leaf EM",
             "ms": "MS", "pacc": "PACC", "sld": "SLD", "sld_ts": "SLD (TS)"}
POP_LABEL = {"paper": "for the original study's collections",
             "quapy": "for the quantification benchmark collections",
             "merged": "for the original study's collections followed by the quantification "
                       "benchmark collections"}
RECIPE = ("Every row uses a 60/40 split of the training pool into fit and calibration data, requires at "
          "least 5 calibration samples of each class on both sides of every split under consideration, "
          "trains the quantifier-estimation trees with inverse training-set prevalence weights, and "
          "selects the KDEy bandwidth for each experiment by resampling that experiment's own "
          "calibration data. ")
BOLD_RULE = (r"\textbf{Bold} indicates the lowest value in the row for this tree type; \textit{italic} "
             "marks the lowest value within this tree type per row, so the two coincide here.")
BOLD_RULE_WIDE = (r"\textbf{Bold} marks the lowest value in the row across all three tree types, as in "
                  "the combined table, so a row whose best algorithm sits under another tree shows no "
                  "bold here. \textit{Italic} indicates the lowest value within this tree type per row.")


def load(view):
    """The cells the combined tables were built from, family label still attached."""
    d = pd.read_csv(CELLS % view, index_col=0)
    fam = d["family"] if "family" in d.columns else None
    cols = [c for c in d.columns if "|" in c]
    out = d[cols].copy()
    out.attrs["family"] = fam
    out.columns = pd.MultiIndex.from_tuples([tuple(c.split("|")) for c in cols], names=["tree", "estimator"])
    return out.rename_axis("Dataset")


def tree_ests(frame, tree):
    return [e for t, e in frame.columns if t == tree]


def ranks(frame):
    """Overall ranks over every column and within each tree, as build_merged_paper_tables ranks them."""
    cols = list(frame.columns)
    overall = frame[cols].rank(axis=1, method="average").mean()
    per_tree = {t: frame[[c for c in cols if c[0] == t]].rank(axis=1, method="average").mean()
                for t in TREES}
    return overall, per_tree


def friedman_p(frame, tree):
    from scipy.stats import friedmanchisquare
    cols = [c for c in frame.columns if c[0] == tree]
    _st, p = friedmanchisquare(*[frame[c].to_numpy() for c in cols])
    return float(p)


def cd(k, n):
    try:
        return float(critical_difference(k, n))
    except ValueError:                                     # the same fallback the tables use
        from scipy.stats import studentized_range
        q = studentized_range.ppf(0.95, k, np.inf) / np.sqrt(2.0)
        return float(q * np.sqrt(k * (k + 1) / (6.0 * n)))


def cell(v, bold, italic, nd=3):
    s = ("%." + str(nd) + "f") % v
    if bold and italic:
        return r"\textit{\textbf{%s}}" % s
    if bold:
        return r"\textbf{%s}" % s
    if italic:
        return r"\textit{%s}" % s
    return s


def strip_bold(s):
    """Drop \\textbf from a cell but keep \\textit, so the comparison is about number + italic only."""
    m = re.fullmatch(r"\\textit\{\\textbf\{(.*)\}\}", s)
    if m:
        return r"\textit{%s}" % m.group(1)
    m = re.fullmatch(r"\\textbf\{(.*)\}", s)
    return m.group(1) if m else s


def emit(view, population, frame, tree, bold_wide, outdir):
    ests = tree_ests(frame, tree)
    nc, n = len(ests), len(frame)
    overall, per_tree = ranks(frame)
    cd_all, cd_tree, p = cd(nc * len(TREES), n), cd(nc, n), friedman_p(frame, tree)
    caption = ("Absolute Error by %s dataset and algorithm, %s, %s tree. %s%s A Friedman test over the "
               "%d algorithms of this tree indicated statistical significance (p \\num{%.2g}) of "
               "performance differences. Summary rows report mean rank across datasets and every "
               "algorithm of the combined table (Nemenyi critical difference: %.4f) and mean rank within "
               "this tree type (Nemenyi critical difference: %.4f).") % (
        "multiclass" if view == "multiclass" else "binary", POP_LABEL[population], TREE_LABEL[tree],
        RECIPE, BOLD_RULE_WIDE if bold_wide else BOLD_RULE, nc, p, cd_all, cd_tree)
    out = ["%% generated by scripts/make_per_tree_tables.py -- do not edit. The numbers are read from",
           "%% the merged-cells file that scripts/build_merged_paper_tables.py writes into the working",
           "%% area (" + CELLS.replace(REPO + os.sep, "") % view + " -- derived state: rebuilt by",
           "%% `python reproduce.py` from the mounted measurements, and shipped in neither this",
           "%% repository nor the deposit archive), and every cell below is that file's cell for this",
           "%% tree, \\textbf included, so the two cannot disagree.  See the script's docstring for the",
           "%% \\textbf scope and its alternative.",
           r"\begin{table}[htbp]", r"\centering", r"\small", r"\caption{%s}" % caption,
           r"\label{tab:ae_%s_%s_%s}" % (view, population, tree),
           r"\begin{tabular}{l|%s}" % ("c" * nc), r"\toprule",
           r"\multicolumn{%d}{c}{%s} \\" % (nc, TREE_LABEL[tree]), r"\cmidrule(lr){2-%d}" % (1 + nc),
           " & ".join(["Dataset"] + [EST_LABEL[e] for e in ests]) + r" \\", r"\midrule"]

    row_best_wide = frame.min(axis=1)                      # across all trees: the combined table's rule
    for name, row in frame.iterrows():
        vals = [row[(tree, e)] for e in ests]
        tb = min(vals)
        cells = [str(name).replace("_", r"\_")]
        for v in vals:
            it = abs(v - tb) < 1e-12
            cells.append(cell(v, it if not bold_wide else abs(v - row_best_wide[name]) < 1e-12, it))
        out.append(" & ".join(cells) + r" \\")
    out.append(r"\midrule")

    # Both summary rows are the combined table's rows, kept marking for marking: they are quantities
    # defined over more than this tree, so their scope must not follow the per-dataset one.  "Mean
    # Rank" ranks each dataset over all 27 (21) columns, hence bold on the lowest rank anywhere in the
    # combined table and italic on the lowest within this tree; "Mean Rank (per Tree)" ranks within the
    # tree and the combined table marks its minimum with bold alone.
    rank_rows = (("Mean Rank", {e: overall[(tree, e)] for e in ests},
                  min(overall[c] for c in frame.columns)),
                 ("Mean Rank (per Tree)", {e: per_tree[tree][(tree, e)] for e in ests}, None))
    for label, vals, global_min in rank_rows:
        lo = min(vals.values())
        cells = [label]
        for e in ests:
            it = global_min is not None and abs(vals[e] - lo) < 1e-12
            bo = abs(vals[e] - lo) < 1e-12 if global_min is None else abs(vals[e] - global_min) < 1e-12
            cells.append(cell(vals[e], bo, it, 2))
        out.append(" & ".join(cells) + r" \\")
    out += [r"\bottomrule", r"\end{tabular}", r"\end{table}", ""]
    path = os.path.join(outdir, "ae_%s_%s_%s.tex" % (view, population, tree))
    open(path, "w").write("\n".join(out))
    return path, n, nc, cd_all, cd_tree, p


# ------------------------------------------------------------------ the comparison with the wide file --
def split_cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)&", line.rstrip("\\ ").strip())]


def parse_wide(path, ests, tree):
    """{(row label or summary name): {estimator: cell}} for one tree block of a combined table."""
    nc, t0 = len(ests), TREES.index(tree)
    got = {}
    for line in open(path):
        s = line.strip()
        if not s.endswith(r"\\") or "&" not in s or s.startswith(r"\multicolumn") or "Dataset &" in s:
            continue
        cells = split_cells(s)
        if len(cells) != 1 + nc * len(TREES):
            continue                                       # header/cmidrule/summary-of-other-file rows
        got[cells[0].replace(r"\_", "_")] = {e: c for e, c in zip(ests, cells[1 + t0 * nc:1 + (t0 + 1) * nc])}
    return got


def check(view, population, tree, frame, ests, bold_wide=True):
    """Every number and every italic must be exactly what the combined table prints in that block.

    Under the shipped rule (bold_wide) dataset rows are compared marking for marking too, so the file is
    an exact slice of the combined table; under --bold-per-tree only \\textbf is allowed to differ.
    """
    path = WIDE[population] % view
    if not os.path.exists(path):
        path = FALLBACK_WIDE.get(population, "") % view if FALLBACK_WIDE.get(population) else ""
    if not path or not os.path.exists(path):
        return ["no combined table on disk to compare %s/%s against" % (view, population)]
    src = parse_wide(path, ests, tree)
    row_best_wide = frame.min(axis=1)
    bad = []
    for name, row in frame.iterrows():
        key = str(name)
        if key not in src:
            bad.append("%s: row absent from %s" % (key, os.path.basename(path)))
            continue
        vals = [row[(tree, e)] for e in ests]
        tb = min(vals)
        for e, v in zip(ests, vals):
            bo = bold_wide and abs(v - row_best_wide[name]) < 1e-12
            mine = cell(v, bo, abs(v - tb) < 1e-12)
            theirs = src[key][e] if bold_wide else strip_bold(src[key][e])
            if mine != theirs:
                bad.append("%s/%s: %s here vs %s in the combined table" % (key, e, mine, src[key][e]))
    # The summary rows are compared strictly, bold included: they must be the combined table's cells.
    overall, per_tree = ranks(frame)
    for label, vals, global_min in (("Mean Rank", {e: overall[(tree, e)] for e in ests},
                                    min(overall[c] for c in frame.columns)),
                                   ("Mean Rank (per Tree)", {e: per_tree[tree][(tree, e)] for e in ests}, None)):
        if label not in src:
            bad.append("%s: summary row absent from %s" % (label, os.path.basename(path)))
            continue
        lo = min(vals.values())
        for e in ests:
            it = global_min is not None and abs(vals[e] - lo) < 1e-12
            bo = abs(vals[e] - lo) < 1e-12 if global_min is None else abs(vals[e] - global_min) < 1e-12
            mine = cell(vals[e], bo, it, 2)
            if mine != src[label][e]:
                bad.append("%s/%s: %s here vs %s in the combined table" % (label, e, mine, src[label][e]))
    return bad


def check_emitted(path, wide_path, ests, tree, bold_wide=True):
    """Re-read the file just written and compare its cells with the combined table's block.

    check() above proves the frame agrees with the combined table; this proves the file on disk does,
    which is the thing that ends up in the manuscript.  Under the shipped rule nothing is forgiven, so
    the file must be a cell-for-cell slice; under --bold-per-tree dataset rows forgive \textbf, and the
    two summary rows forgive nothing either way.
    """
    nc, t0 = len(ests), 0
    src = parse_wide(wide_path, ests, tree)
    mine = parse_one_tree(path, ests)
    bad = []
    for key, cells in mine.items():
        if key not in src:
            bad.append("%s: row not in the combined table" % key)
            continue
        for e, c in cells.items():
            if e not in src[key]:
                bad.append("%s/%s: column not in the combined table" % (key, e))
            elif key.startswith("Mean Rank") or bold_wide:
                if c != src[key][e]:
                    bad.append("%s/%s: %s vs %s (must be verbatim)" % (key, e, c, src[key][e]))
            elif strip_bold(c) != strip_bold(src[key][e]):
                bad.append("%s/%s: %s vs %s" % (key, e, strip_bold(c), strip_bold(src[key][e])))
    for key in src:
        if key not in mine:
            bad.append("%s: row the file does not have" % key)
    return bad


def parse_one_tree(path, ests):
    out = {}
    for line in open(path):
        s = line.strip()
        if not s.endswith(r"\\") or "&" not in s or s.startswith(r"\multicolumn") or "Dataset &" in s:
            continue
        cells = split_cells(s)
        if len(cells) != 1 + len(ests):
            continue
        out[cells[0].replace(r"\_", "_")] = dict(zip(ests, cells[1:]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default=os.path.join(REPO, "paper", "tables"))
    ap.add_argument("--bold-per-tree", action="store_true",
                    help="mark the row's best within this tree instead of across all three trees")
    ap.add_argument("--bold-wide", action="store_true", help=argparse.SUPPRESS)   # now the default
    args = ap.parse_args()
    bold_wide = not args.bold_per_tree
    os.makedirs(args.outdir, exist_ok=True)
    cdcsv = pd.read_csv(os.path.join(SCRATCH, "cd_diagrams", "cd_values.csv"), index_col=0)
    rows, problems = [], []
    for view in ("binary", "multiclass"):
        d = load(view)
        fam = d.attrs["family"]
        for population in ("paper", "quapy", "merged"):
            frame = d if population == "merged" else d[fam.reindex(d.index).isin([population])]
            for tree in TREES:
                path, n, nc, cd_all, cd_tree, p = emit(view, population, frame, tree,
                                                       bold_wide, args.outdir)
                key = "merged_%s_tree_%s" % (view, tree)
                if population == "merged" and key in cdcsv.index:
                    if abs(float(cdcsv.loc[key, "cd"]) - cd_tree) > 5e-5:
                        problems.append("%s: caption CD %.4f != cd_values.csv %.4f"
                                        % (key, cd_tree, float(cdcsv.loc[key, "cd"])))
                    if (int(cdcsv.loc[key, "k"]), int(cdcsv.loc[key, "n"])) != (nc, n):
                        problems.append("%s: k/N disagree with cd_values.csv" % key)
                ests = tree_ests(frame, tree)
                bad = check(view, population, tree, frame, ests, bold_wide)
                wp = WIDE[population] % view
                if not os.path.exists(wp):
                    wp = FALLBACK_WIDE.get(population, "") % view if FALLBACK_WIDE.get(population) else wp
                if os.path.exists(wp):
                    bad += ["(written file) " + b for b in check_emitted(path, wp, ests, tree, bold_wide)]
                rows.append((os.path.relpath(path, REPO), n, nc, cd_tree, p, bad))
    rule = "across all three trees (an exact slice of the combined table)" if bold_wide \
        else "within this tree (--bold-per-tree)"
    print("\n\\textbf scope in the dataset rows: %s" % rule)
    print("%-54s %5s %4s %9s %10s  %s" % ("file", "rows", "cols", "CD(tree)", "friedman p", "vs combined"))
    for f, n, nc, cd_tree, p, bad in rows:
        print("%-54s %5d %4d %9.4f %10.2g  %s" % (f, n, nc, cd_tree, p,
                                                  "identical" if not bad else "DIFFERS (%d)" % len(bad)))
    print("\nwrote %d files under %s" % (len(rows), args.outdir))
    problems += ["%s: %s" % (f, b) for f, _n, _nc, _c, _p, bad in rows for b in bad[:3]]
    if problems:
        print("\nMISMATCHES (%d):" % len(problems))
        for x in problems[:20]:
            print("  " + x)
        return 1
    print(("every cell, marking included, equals the combined table it was sliced from"
           if bold_wide else "every number and every italic equals the combined table it was sliced from, "
                             "with \textbf moved to the row best within each tree")
          + ", and the per-tree critical differences match cd_values.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
