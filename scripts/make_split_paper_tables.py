#!/usr/bin/env python
"""Split the merged absolute-error tables into per-source tables plus a summary.

The merged tables are 66 datasets x 27 columns for the binary view (3 trees x 9 estimators; the
multiclass view is 26 x 21, with no Median Sweep because quapy does not run it above two classes),
which is ~1,800 numbers and cannot be typeset.  This script emits, for each of the binary and
multiclass views:

  ae_<view>_paper.tex   full grid, original-study datasets only   (appendix)
  ae_<view>_quapy.tex   full grid, quantification datasets only   (appendix)
  ae_<view>_bytree_<tree>.tex  datasets x estimators, one file per tree (appendix)
  ae_<view>_summary.tex main-text table: mean error and mean rank per estimator
                        per tree, pooled over both dataset sources.
  ae_<view>_summary_bysource.tex  the same statistic split by dataset source.

Nothing is recomputed here: this reads results/_scratch/ae_<view>_merged_cells.csv,
written by scripts/build_merged_paper_tables.py, so numbers stay identical to the
merged tables and to the critical-difference diagrams.
"""
import os
import sys

import numpy as np
import pandas as pd

OUT = "results/_scratch"
TREES = ["gini", "qcqb", "qeb"]
TREE_LABEL = {"gini": "Gini", "qcqb": "CQB", "qeb": "CEB"}
EST_LABEL = {
    "acc": "ACC", "edy": "EDy", "hdx": "HDy", "kdey": "KDEy", "leaf_em": "Leaf EM",
    "ms": "MS", "pacc": "PACC", "sld": "SLD", "sld_ts": "SLD (TS)",
}
# EDy and MS (Median Sweep) joined on 2026-11-29, DyS never appeared here; `edy` has no HDy-style
# two-class restriction so it is in both views, while `ms` is absent from the multiclass cells and
# est_order below drops it there because it keys off the columns that are actually present.
FAM_LABEL = {"paper": "original-study datasets", "quapy": "quantification datasets"}


def load(view):
    d = pd.read_csv(os.path.join(OUT, "ae_%s_merged_cells.csv" % view), index_col=0)
    fam = d["family"] if "family" in d.columns else None
    cols = [c for c in d.columns if "|" in c]
    d = d[cols].copy()
    d.attrs["family"] = fam
    d.columns = pd.MultiIndex.from_tuples([tuple(c.split("|")) for c in cols], names=["tree", "estimator"])
    return d.rename_axis("Dataset")


def est_order(d):
    """Row order of the summary tables: Leaf EM first, then the baselines it is compared with.

    Driven by the columns the merged cells actually carry, so the multiclass view loses MS (which
    quapy does not emit for K > 2) and keeps EDy without anything here knowing about it."""
    pref = ["leaf_em", "sld", "sld_ts", "pacc", "acc", "kdey", "hdx", "ms", "edy"]
    have = {e for _, e in d.columns}
    return [e for e in pref if e in have] + sorted(have - set(pref))


def flat_frame(d, families=None):
    if families is None:
        sub = d
    else:
        sub = d[d.attrs["family"].reindex(d.index).isin(families)]
    f = sub.copy()
    f.columns = ["%s|%s" % c for c in f.columns]
    return f


def full_grid_body(d, families):
    f = flat_frame(d, families)
    cols = list(f.columns)
    lines = ["\\begin{tabular}{l%s}" % ("r" * len(cols)), "\\toprule",
             " & ".join(["Dataset"] + ["%s & %s" % (TREE_LABEL[t], EST_LABEL[e]) for t, e in
                                       [c.split("|") for c in cols]]) + " \\\\", "\\midrule"]
    best = f.min(numeric_only=True)
    for name, row in f.iterrows():
        cells = []
        for c in cols:
            v = row[c]
            if pd.isna(v):
                cells.append("--")
            else:
                s = "%.3f" % v
                cells.append("\\textbf{%s}" % s if np.isclose(v, best[c], atol=1e-12) else s)
        lines.append("%s & %s \\\\" % (name, " & ".join(cells)))
    lines += ["\\bottomrule", "\\end{tabular}"]
    return lines, len(f), len(cols)


def within_tree_ranks(d, families=None):
    """Mean rank of each estimator among the estimators of the SAME tree, per dataset."""
    f = flat_frame(d, families)
    out = {}
    allc = list(f.columns)
    ovr = f[allc].rank(axis=1, numeric_only=True).mean(numeric_only=True)
    for t in TREES:
        cols = [c for c in f.columns if c.startswith(t + "|")]
        if not cols:
            continue
        r = f[cols].rank(axis=1, numeric_only=True).mean(numeric_only=True)
        for c in cols:
            out[(t, c.split("|")[1])] = (f[c].mean(numeric_only=True), r[c], len(cols), ovr[c])
    return out


def summary_body(stats, ests, title):
    """Transposed layout: one row per tree-and-estimator arm, three statistic columns.

    Row-major gave each tree three columns (error, overall rank, within-tree rank), i.e. ten
    columns across, which overflowed the text block and was worse for the narrower per-source
    variants. Transposed, the 21 arms (18 multiclass) go down the rows grouped by tree and the
    table is five columns wide -- and it now has the same granularity as the critical-difference
    diagrams, so figure and table can be read against each other line by line.
    """
    lines = ["\\begin{tabular}{llrrr}", "\\toprule",
             "\\multicolumn{5}{l}{\\textit{%s}} \\\\" % title,
             "Tree & Algorithm & AE $\\downarrow$ & Overall rank & Rank in tree \\\\",
             "\\midrule"]
    shown = [t for t in TREES if any((t, e) in stats for e in ests)]
    for gi, t in enumerate(shown):
        rows = [e for e in ests if (t, e) in stats]
        best_e = min(rows, key=lambda e: stats[(t, e)][0])
        for ri, e in enumerate(rows):
            ae, within, _nk, overall = stats[(t, e)]
            a = "%.3f" % ae if not pd.isna(ae) else "--"
            lines.append("%s & %s & %s & %.2f & %.2f \\\\" % (
                TREE_LABEL[t] if ri == 0 else "", EST_LABEL[e],
                "\\textbf{%s}" % a if e == best_e else a, overall, within))
        if gi < len(shown) - 1:
            lines.append("\\midrule")
    lines += ["\\bottomrule", "\\end{tabular}"]
    return lines


def write_tex(path, caption, label, body):
    with open(path, "w") as fh:
        fh.write("%% generated by scripts/make_split_paper_tables.py -- do not edit\n")
        fh.write("\\begin{table*}\n\\centering\n\\small\n")
        fh.write("\n".join(body) + "\n")
        fh.write("\\caption{%s}\n" % caption)
        fh.write("\\label{%s}\n" % label)
        fh.write("\\end{table*}\n")


def main():
    for view in ["binary", "multiclass"]:
        d = load(view)
        ests = est_order(d)
        n = {fam: int((d.attrs["family"] == fam).sum()) for fam in ["paper", "quapy"]}

        for fam, tag in [("paper", "paper"), ("quapy", "quapy")]:
            body, nr, nc = full_grid_body(d, [fam])
            write_tex(os.path.join(OUT, "ae_%s_simple_%s.tex" % (view, tag)),
                      "Absolute error per dataset, %s (%d datasets). Rows average over all "
                      "training/test distribution and split-size combinations; columns are tree "
                      "and estimator. Lower is better; best per column in bold." % (FAM_LABEL[fam], n[fam]),
                      "tab:ae-%s-%s" % (view, tag), body)
            print("%-11s %-6s -> ae_%s_simple_%s.tex  %d rows x %d cols" % (view, tag, view, tag, nr, nc))

        for t in TREES:
            sub = d[[c for c in d.columns if c[0] == t]].copy()
            sub.columns = [EST_LABEL[e] for _, e in sub.columns]
            lines = ["\\begin{tabular}{lr%s}" % ("r" * len(sub.columns)), "\\toprule",
                     " & ".join(["Dataset"] + list(sub.columns)) + " \\\\", "\\midrule"]
            best = sub.min(numeric_only=True)
            for name, row in sub.iterrows():
                lines.append("%s & %s \\\\" % (name, " & ".join(
                    ("\\textbf{%.3f}" % v) if np.isclose(v, best[c], atol=1e-12) else "%.3f" % v
                    for c, v in row.items())))
            lines += ["\\bottomrule", "\\end{tabular}"]
            write_tex(os.path.join(OUT, "ae_%s_bytree_%s.tex" % (view, t)),
                      "%s tree, %s view: absolute error per dataset by estimator, both dataset "
                      "sources. Best per column bold." % (TREE_LABEL[t], view),
                      "tab:ae-%s-%s" % (view, t), lines)

        pooled = within_tree_ranks(d)
        write_tex(os.path.join(OUT, "ae_%s_summary.tex" % view),
                  "Summary over both dataset sources (%d original-study + %d quantification "
                  "datasets). For each tree: mean absolute error, then the rank of that quantifier-and-tree arm among all arms (the ranking the merged critical-difference diagram draws), then its rank within the tree (the statistic the per-tree diagram draws) (rank out of %d "
                  "estimators per tree, ties averaged), so the rank column agrees with the per-tree "
                  "critical-difference diagrams. Lower is better; best per tree bold."
                  % (n["paper"], n["quapy"], max(v[2] for v in pooled.values())),
                  "tab:ae-%s-summary" % view, summary_body(pooled, ests, "pooled over both sources"))

        for fam, tag in [("paper", "paper"), ("quapy", "quapy")]:
            st = within_tree_ranks(d, [fam])
            write_tex(os.path.join(OUT, "ae_%s_summary_%s.tex" % (view, tag)),
                      "Mean absolute error and mean rank per estimator and tree over the %d %s. "
                      "Ranks are computed within this dataset set only and are not comparable "
                      "across sources. Lower is better; best per tree bold."
                      % (n[fam], FAM_LABEL[fam]),
                      "tab:ae-%s-summary-%s" % (view, tag),
                      summary_body(st, ests, FAM_LABEL[fam]))
        print("%-11s %-8s -> ae_%s_summary{,_paper,_quapy}.tex  %d estimators" % (view, "summary", view, len(ests)))


if __name__ == "__main__":
    sys.exit(main())
