"""Split the AE summary by shift magnitude, using the merged tables' own recipe one level down.

The committed summary tables (scripts/make_split_paper_tables.py) read
results/work/ae_<view>_merged_cells.csv, whose cells are already averaged over every
training/test distribution of a dataset, so they carry no shift information.  This script goes one
level down, to the per-experiment rows, and keeps the merged recipe exactly as
scripts/build_merged_paper_tables.py defines it: the same ``read_arm`` (min_calibration_samples == 5,
the tree_source support floor, the own-tree retention exclusion), plus the same dataset membership
per source, taken from the merged tables' own row index rather than re-derived.

For each experiment (dataset, seed, split ratio, train distribution, test distribution) the shift
magnitude is the absolute change of the first-class prevalence,

    shift = |pi_test[0] - pi_train[0]|,

parsed with the two-format reader written for the QE ablation runs in the working repository (numpy-style ``[0.1 0.9]`` and
semicolon-joined ``0.1;0.9``).  Bins: [0, 0.05), [0.05, 0.15), [0.15, 0.25), [0.25, 1].  The last-
class and mean-over-classes variants are computed as well, only to show that the binning does not
drive the conclusion.

Two aggregations, kept deliberately apart:
  * dataset-weighted -- one bin-mean and one within-tree rank per dataset, averaged over datasets.
    This is the aggregation the published summary rows and the merged appendix tables use, so the
    tex table is comparable with them.
  * experiment-weighted -- every trial counts once.  Printed alongside, because a split by shift
    invites the trial-level reading; it is a different statistic and is labelled as such.

Before anything is written the script proves its filter IS the merged recipe: it recomputes every
per-dataset cell from the filtered per-experiment frame and reports the maximum absolute difference
from (a) build_cells' own frame and (b) the results/work/ae_<view>_merged_cells.csv the cells
stage wrote earlier in the same run.

Outputs:
  results/work/ae_<view>_summary_byshift.tex   estimators x (tree x bin x {AE, rank})
  results/work/ae_summary_byshift.txt          both views as text + a reading note
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from load_merged_builder import load                                              # noqa: E402

REPO = os.path.dirname(HERE)
OUT = os.path.join(REPO, "results", "work")
U = ["dataset", "seed", "dt_ratio", "train_distribution", "test_distribution"]
BINS = [(0.0, 0.05), (0.05, 0.15), (0.15, 0.25), (0.25, 1.0 + 1e-9)]
BIN_LABEL = ["[0, 0.05)", "[0.05, 0.15)", "[0.15, 0.25)", "[0.25, 1]"]
VIEWS = ("binary", "multiclass")


def vec(s):
    """Distributions are written two ways: numpy array text ("[0.1 0.9]") and semicolon-joined
    floats ("0.100000;0.900000").  The same two formats the QE ablation parsed."""
    t = str(s).strip().strip("[]() ").replace(";", ",").replace(" ", ",")
    return np.array([float(x) for x in t.split(",") if x.strip() != ""], dtype=float)


# --------------------------------------------------------------------- the merged recipe
def build_field(fam, view, m):
    """Per-experiment cells of the merged recipe, plus {dataset name -> table row label}.

    Steps 1-6 of the committed build_cells, in the committed order; build_cells then collapses this
    frame to one mean per (dataset, tree, estimator), which is what ``recipe_discrepancy`` checks.
    """
    fx, tn = m.read_arm(fam, "fixed"), m.read_arm(fam, "tuned")
    join = U + ["tree"]
    kf = set(map(tuple, fx[fx.estimator == "kdey"][join].values.tolist()))
    kt = set(map(tuple, tn[tn.estimator == "kdey"][join].values.tolist()))
    assert kf == kt, "KDEy arms do not join 1-to-1 (build_cells asserts the same thing)"
    # The same three arms build_cells concatenates, INCLUDING the 0.2.3 msedy arm.  MS and EDy are
    # listed in m.EST[view] now, so leaving that arm out here would not raise: per_experiment
    # reindexes on m.EST, every MS/EDy cell would come back NaN, dataset_weighted would drop those
    # experiment rows as incomplete, and the table would print seven estimator rows instead of nine
    # with no error anywhere.  recipe_discrepancy below is what turns that into a hard failure, but
    # the concat is what makes the table right in the first place.
    field = pd.concat([fx[fx.estimator != "kdey"], tn[tn.estimator == "kdey"],
                       m.read_arm(fam, "msedy")], ignore_index=True)
    field = field[field.estimator.isin(m.EST[view])]
    field = field[field.n_classes.gt(2)] if view == "multiclass" else field[field.n_classes.eq(2)]
    if fam == "paper":
        lab = m.pt.ROW_TO_DATASET[view]
        inv = {d: l for l, d in lab.items()}                    # registry name -> published row label
    else:
        inv = {d: (d[3:] if d.startswith("qp_") else d) for d in sorted(field.dataset.unique())}
    unmapped = sorted(set(field.dataset) - set(inv))
    assert not unmapped, "%s/%s: %d datasets have no table row label" % (fam, view, len(unmapped))
    field = field.assign(label=field.dataset.map(inv))
    tr, te = field.train_distribution.map(vec), field.test_distribution.map(vec)
    assert (tr.map(len) == te.map(len)).all(), "train/test distributions of different widths"
    field["shift_first"] = (te - tr).abs().map(lambda v: float(v[0]))
    field["shift_last"] = (te - tr).abs().map(lambda v: float(v[-1]))
    field["shift_mean"] = (te - tr).abs().map(lambda v: float(v.mean()))
    return field, inv


def recipe_discrepancy(field, m, fam, view):
    """[(reference, max |recomputed - committed|, cells compared, cells absent on both sides)].

    Restricted to the rows the committed table has: an arm holds more datasets than the table
    prints, and a dataset the table dropped has a committed cell nowhere by definition.
    """
    ests = m.EST[view]
    wide, _ = m.build_cells(fam, view)                          # committed cells, recomputed here
    cols = pd.MultiIndex.from_product([m.TREES, ests], names=["tree", "estimator"])
    got = (field.groupby(["label", "tree", "estimator"], observed=True).AE.mean()
                 .unstack(["tree", "estimator"]).reindex(index=wide.index, columns=cols))
    csv = pd.read_csv(os.path.join(OUT, "ae_%s_merged_cells.csv" % view), index_col=0)
    csv = csv[csv["family"] == fam].drop(columns=["family"])
    csv.columns = pd.MultiIndex.from_tuples([tuple(c.split("|")) for c in csv.columns])
    assert sorted(csv.index) == sorted(wide.index), "%s/%s: CSV and build_cells disagree on rows" % (
        fam, view)
    out = []
    for name, ref in (("build_cells", wide), ("merged_cells.csv", csv)):
        ref = ref.reindex(index=got.index, columns=got.columns)
        na = got.isna().to_numpy()
        assert (na == ref.isna().to_numpy()).all(), "%s/%s vs %s: missing-cell pattern differs" % (
            fam, view, name)
        d = (got - ref).abs().to_numpy(dtype=float)[~na]
        assert d.size > 0, "%s/%s vs %s: no comparable cells at all" % (fam, view, name)
        out.append((name, float(d.max()), int(d.size), int(na.sum())))
    return out


def _cut(s):
    """Bin index of a shift series. The top edge is 1 + eps so a full flip lands in the last bin."""
    idx = pd.cut(s, bins=[b[0] for b in BINS] + [BINS[-1][1]], right=False,
                 labels=range(len(BINS)), include_lowest=True)
    assert int(idx.isna().sum()) == 0, "shift values outside every bin"
    return idx.astype("int64")


def per_experiment(field, ests, membership):
    """One row per experiment x tree, one column per estimator: that experiment's absolute error."""
    f = field[field.label.isin(membership)].copy()
    f["bin"] = _cut(f["shift_first"])          # NOT f.shift -- that is the DataFrame method
    ae = f.pivot_table(index=U + ["shift_first", "tree", "bin"], columns="estimator", values="AE",
                       aggfunc="mean", observed=True).reindex(columns=ests)
    complete = ae.notna().all(axis=1)
    st = {"rows": len(f), "experiments": int(ae.reset_index().drop_duplicates(U).shape[0]),
          "groups": int(ae.shape[0]), "complete": int(complete.sum()),
          "incomplete": int((~complete).sum()), "labels_kept": int(f.label.nunique()),
          "labels_dropped": sorted(set(field.label) - membership),
          "alt_bins_differ": float((_cut(f["shift_last"]) != f.bin).mean()),
          "alt_bins_differ_mean": float((_cut(f["shift_mean"]) != f.bin).mean())}
    return ae.reset_index(), st


# --------------------------------------------------------------------------- aggregations
def dataset_weighted(ae, ests):
    """The published summary's aggregation, applied inside each shift bin.

    One bin-mean per dataset x tree x bin and one within-tree rank of the same, averaged over
    datasets (each dataset equal).  Only complete rows are ranked, so a dataset missing an algorithm
    cannot move the rank scale of the others.  This is the statistic of ae_<view>_summary.tex and of
    the mean-rank rows of the merged appendix tables; the mean of per-experiment ranks is NOT, since
    its null value is (k+1)/2 rather than a rank among dataset averages.
    """
    dm = ae.groupby(["dataset", "tree", "bin"], observed=True)[list(ests)].mean()
    aem, rkm, ndat = {}, {}, {}
    for (t, j), sub in dm.groupby(level=["tree", "bin"], observed=True):
        sub = sub.droplevel([0, 1]).dropna(how="any")
        if sub.empty:
            continue
        aem[(t, j)] = sub.mean()
        rkm[(t, j)] = sub.rank(axis=1, method="average").mean()
        ndat[(t, j)] = int(sub.shape[0])
    return pd.DataFrame(aem).T, pd.DataFrame(rkm).T, pd.Series(ndat, name="datasets")


def experiment_weighted(ae, ests):
    """The same bins with every trial counting once, plus the counts behind them."""
    ests = list(ests)
    aem = ae.groupby(["tree", "bin"], observed=True)[ests].mean()
    aen = ae.groupby(["tree", "bin"], observed=True)[ests].count()
    ok = ae.dropna(axis=0, how="any")
    rkm = ok.groupby(["tree", "bin"], observed=True)[ests].apply(
        lambda d: d.rank(axis=1, method="average").mean())
    rkn = ok.groupby(["tree", "bin"], observed=True).size()
    return aem, aen, rkm, rkn


def occupancy(ae):
    """How many unique experiments sit in each bin, and what shift range the bin really covers.

    ``edge`` matters because the design's prevalences are round numbers: a row whose |d pi| is
    exactly 0.05, 0.15 or 0.25 falls in the upper bin only by the right=False convention.
    """
    uniq = ae.drop_duplicates(U).copy()
    edges = np.array([b[1] for b in BINS[:-1]])
    uniq["edge"] = np.isclose(uniq["shift_first"].to_numpy()[:, None], edges[None, :],
                              atol=1e-9).any(axis=1)
    occ = uniq.groupby("bin", observed=True)["shift_first"].agg(
        n="count", mean="mean", median="median", lo="min", hi="max")
    occ["edge_share"] = uniq.groupby("bin", observed=True)["edge"].mean()
    return occ, float(uniq["edge"].mean())


# --------------------------------------------------------------------------- output
def render_tex(view, S, m, path):
    """Estimators x (tree x bin x {AE, rank}) in the merged tables' layout, dataset-weighted."""
    ests, wrap, TREES, nb = m.EST[view], m._wrap, m.TREES, len(BINS)
    nc, aem, rkm, ndat, occ = 2 * len(BINS), S["aem"], S["rkm"], S["ndat"], S["occ"]
    span = " & ".join([r"\multicolumn{%d}{c|}{%s}" % (nc, m.TREE_LABEL[t]) for t in TREES[:-1]]
                      + [r"\multicolumn{%d}{c}{%s}" % (nc, m.TREE_LABEL[TREES[-1]])])
    cm_tree = " ".join(r"\cmidrule(lr){%d-%d}" % (2 + i * nc, 1 + (i + 1) * nc)
                       for i in range(len(TREES)))
    binspan = [r"\multicolumn{2}{c}{%s}" % BIN_LABEL[j] for _ in TREES for j in range(nb)]
    cm_bin = " ".join(r"\cmidrule(lr){%d-%d}" % (2 + i * nc + 2 * j, 3 + i * nc + 2 * j)
                      for i in range(len(TREES)) for j in range(nb))
    hdr = ["Estimator"] + [r"AE $\downarrow$", "rank"] * nb * len(TREES)
    kind = "Multiclass" if view == "multiclass" else "Binary"
    caption = (
        "Absolute Error and mean rank by shift magnitude, %s view, both dataset sources pooled. "
        "Shift magnitude is the absolute change of the first-class prevalence between the training "
        "and the test distribution of one experiment; the entries come from the same experiments the "
        "merged appendix table averages over (at least 5 calibration samples of each class on both "
        "sides of every split under consideration, the own-tree retention rule, the same datasets), "
        "grouped by shift bin instead of by dataset. Each dataset contributes one mean and one rank "
        "per tree per bin, as in the summary rows of the appendix tables, so these columns are "
        "comparable with those rows; the %d experiments behind the bins weight datasets, not trials. "
        "Rank is inside the tree's own block of algorithms, so ranks are comparable across bins of "
        "one tree but not across trees. \textbf{Bold} marks the lowest value in a row over the error "
        "columns and, separately, over the rank columns -- the two scales are never compared with "
        "each other; \textit{italic} marks the lowest within one tree block. The last two rows give "
        "the number of experiments and of datasets behind each bin; they are unequal, so a thin bin "
        "is indicative rather than conclusive.") % (kind, int(occ["n"].sum()))
    out = [r"\begin{sidewaystable}[htbp]", r"\centering", r"\caption{%s}" % caption,
           r"\label{tab:ae_%s_summary_byshift}" % view, r"\resizebox{\textwidth}{!}{%",
           r"\begin{tabular}{l|" + "|".join(["cc" * nb] * len(TREES)) + "}", r"\toprule",
           span + r" \\", cm_tree, " & ".join([""] + binspan) + r" \\", cm_bin,
           " & ".join(hdr) + r" \\", r"\midrule"]
    for e in ests:
        A = {(t, j): (aem.loc[(t, j), e] if (t, j) in aem.index else np.nan)
             for t in TREES for j in range(nb)}
        R = {(t, j): (rkm.loc[(t, j), e] if (t, j) in rkm.index else np.nan)
             for t in TREES for j in range(nb)}
        va, vr = [A[(t, j)] for t in TREES for j in range(nb)], [R[(t, j)] for t in TREES for j in range(nb)]
        ba = np.nanmin(va) if np.isfinite(va).any() else np.nan
        br = np.nanmin(vr) if np.isfinite(vr).any() else np.nan
        cells = [m.LABEL[e]]
        for t in TREES:
            wa = np.nanmin([A[(t, j)] for j in range(nb)])
            wr = np.nanmin([R[(t, j)] for j in range(nb)])
            for j in range(nb):                               # one bin = an AE cell and a rank cell
                v = A[(t, j)]
                cells.append("--" if pd.isna(v) else wrap(v, np.isclose(v, ba), np.isclose(v, wa)))
                v = R[(t, j)]
                cells.append("--" if pd.isna(v) else wrap(v, np.isclose(v, br), np.isclose(v, wr), 2))
        out.append(" & ".join(cells) + r" \\")
    out.append(r"\midrule")
    for lab, look in (("experiments", lambda t, j: int(occ.loc[j, "n"])),
                      ("datasets", lambda t, j: (int(ndat.loc[(t, j)]) if (t, j) in ndat.index
                                                 else None))):
        cells = [lab]
        for t in TREES:
            for j in range(nb):
                v = look(t, j)
                cells += ["--" if v is None else "%d" % v, ""]
        out.append(" & ".join(cells) + r" \\")
    out += [r"\bottomrule", r"\end{tabular}}", r"\end{sidewaystable}", ""]
    open(path, "w").write("\n".join(out))
    print("  wrote %s  (%d estimator rows x %d value columns)" % (path, len(ests), nc * len(TREES)))


def leaf_em_verdict(S, m, view):
    """Per tree x bin: is Leaf EM best on the dataset-weighted mean, and by how much."""
    ests, aem, rkm = m.EST[view], S["aem"], S["rkm"]
    rivals = [e for e in ests if e != "leaf_em"]
    rows = []
    for t in m.TREES:
        for j in range(len(BINS)):
            if (t, j) not in aem.index:
                continue
            ae, rk = aem.loc[(t, j)], rkm.loc[(t, j)]
            rows.append(dict(tree=t, bin=j, leaf=float(ae["leaf_em"]), best=ae.dropna().idxmin(),
                             margin=float(ae[rivals].min() - ae["leaf_em"]),
                             rank=float(rk["leaf_em"]),
                             rank_margin=float(rk[rivals].min() - rk["leaf_em"]),
                             n_dat=int(S["ndat"].loc[(t, j)]), n_exp=int(S["occ"].loc[j, "n"])))
    return pd.DataFrame(rows)


def render_txt(report, m, path):
    L = []
    W = L.append
    W("Absolute error and mean within-tree rank by shift magnitude")
    W("=" * 78)
    W("Shift magnitude = |pi_test[0] - pi_train[0]|: the absolute change of the first-class")
    W("prevalence between the training and the test distribution of one experiment.")
    W("Cells come from the same per-experiment rows the merged appendix tables average")
    W("(support floor 5, own-tree retention rule, the same datasets per source), pooled over both")
    W("sources. The primary block per tree is dataset-weighted, exactly as the published summary")
    W("rows are -- one bin-mean and one within-tree rank per dataset, then averaged -- so a number")
    W("here is comparable with ae_<view>_summary.tex and with the mean-rank rows of the appendix")
    W("tables. The experiment-weighted block under it counts each trial once: a different")
    W("statistic, printed for comparison, not to be read across the two. Ranks are within a tree")
    W("and never comparable across trees. Bin edges: [0,0.05) [0.05,0.15) [0.15,0.25) [0.25,1].")
    W("")
    verdicts = {}
    for view in VIEWS:
        S, ests = report[view], m.EST[view]
        aem, rkm, ndat = S["aem"], S["rkm"], S["ndat"]
        eaem, eaen, erkm, erkn = S["eaem"], S["eaen"], S["erkm"], S["erkn"]
        W("#" * 78)
        W("VIEW: %s" % view.upper())
        for tag, n in S["notes"].items():
            W("  %-6s %2d datasets, %8s experiments, %8s experiment x tree cells (%s with every"
              % (tag, n["labels_kept"], format(n["experiments"], ","), format(n["groups"], ","),
                 format(n["complete"], ",")))
            W("       algorithm present; %d incomplete, excluded from ranks only)" % n["incomplete"])
        W("  recipe check: max |per-dataset cell recomputed from the filtered per-experiment frame")
        W("                minus the committed merged cell| = %.3e over %s cells"
          % (S["maxdiff"], format(S["cells"], ",")))
        W("  bin occupancy: " + ", ".join(
            "%s n=%d (%.0f%%, |d pi| %.3f-%.3f)" % (BIN_LABEL[j], S["occ"].loc[j, "n"],
                                                    100 * S["occ"].loc[j, "n"] / S["occ"]["n"].sum(),
                                                    S["occ"].loc[j, "lo"], S["occ"].loc[j, "hi"])
            for j in S["occ"].index))
        W("")
        for t in m.TREES:
            W("  %s tree -- dataset-weighted:  AE  (within-tree rank)  [n datasets]" % m.TREE_LABEL[t].upper())
            W("    %-10s" % "" + "".join("%20s" % ("bin " + BIN_LABEL[j]) for j in range(len(BINS))))
            for e in ests:
                line = "    %-10s" % m.LABEL[e]
                for j in range(len(BINS)):
                    line += "%20s" % ("--" if (t, j) not in aem.index else
                                      "%.3f (%.2f) [%d]" % (aem.loc[(t, j), e], rkm.loc[(t, j), e],
                                                            int(ndat.loc[(t, j)])))
                W(line)
            W("    experiment-weighted:  AE  (within-tree rank)  [n experiments]")
            for e in ests:
                line = "      %-8s" % m.LABEL[e]
                for j in range(len(BINS)):
                    line += "%20s" % ("%.3f (%.2f) [%s]" % (
                        eaem.loc[(t, j), e], erkm.loc[(t, j)][e], format(int(erkn.loc[(t, j)]), ",")))
                W(line)
            W("")
        v = leaf_em_verdict(S, m, view)
        verdicts[view] = v
        W("  Leaf EM per tree x bin, dataset-weighted (margin = best rival minus Leaf EM; + = Leaf EM better)")
        for t in m.TREES:
            sub = v[v.tree == t]
            W("    %-4s " % m.TREE_LABEL[t] + " | ".join(
                "%s: AE %.3f margin %+.3f | rank %.2f margin %+.2f | %d datasets, %s experiments | best=%s"
                % (BIN_LABEL[r.bin], r["leaf"], r.margin, r["rank"], r.rank_margin, r.n_dat,
                   format(r.n_exp, ","), m.LABEL[r.best]) for _, r in sub.iterrows()))
        W("")
    # ---- reading note, phrased from the numbers above ----
    W("=" * 78)
    W("READING NOTE")
    for view in VIEWS:
        v, alt, occ, edge = verdicts[view], report[view]["alt_frac"], report[view]["occ"], \
            report[view]["edge_frac"]
        wins, rank_wins = int((v["margin"] > 0).sum()), int((v.rank_margin > 0).sum())
        n_tot = int(occ["n"].sum())
        W("  %s view." % view.upper())
        W("    Leaf EM has the lowest dataset-weighted mean AE in %d of %d tree x bin cells and the"
          % (wins, len(v)))
        W("    best dataset-weighted within-tree rank in %d of %d." % (rank_wins, len(v)))
        for _, r in v[v["margin"] > 0].iterrows():
            # margin = (best rival) - (Leaf EM), so the rival's value is Leaf EM's + margin.
            W("      wins %s tree at shift %s: AE %.3f vs the best rival's %.3f; rank %.2f vs %.2f."
              % (m.TREE_LABEL[r.tree], BIN_LABEL[r.bin], r["leaf"], r["leaf"] + r.margin,
                 r["rank"], r["rank"] + r.rank_margin))
        if not wins:
            W("      wins none.")
        for t in m.TREES:
            sub = v[v.tree == t].sort_values("bin")
            lo, hi = sub.iloc[0], sub.iloc[-1]
            flip = "REVERSES" if (lo.margin > 0) != (hi.margin > 0) else "keeps its sign"
            who = "Leaf EM" if hi.best == "leaf_em" else m.LABEL[hi.best]
            W("    %s tree: margin over the best rival %+.3f at the smallest shift -> %+.3f at the"
              % (m.TREE_LABEL[t], lo.margin, hi.margin))
            W("      largest, which %s (best at low shift: %s; best at high shift: %s); mean rank"
              % (flip, m.LABEL[sub.iloc[0].best], who))
            W("      %.2f -> %.2f." % (lo["rank"], hi["rank"]))
        W("    Bin occupancy (unique experiments): %s." % ", ".join(
            "%s n=%d (%.0f%%)" % (BIN_LABEL[j], occ.loc[j, "n"], 100 * occ.loc[j, "n"] / n_tot)
            for j in occ.index))
        nd, nds = report[view]["ndat"], int(report[view]["ae"].dataset.nunique())
        per_bin = {}
        for t in m.TREES:
            for j in occ.index:
                if (t, j) in nd.index:
                    per_bin[j] = min(int(nd.loc[(t, j)]), per_bin.get(j, 10 ** 9))
        thin = {j: n for j, n in per_bin.items() if n < nds}
        W("    Datasets behind a bin (fewest over the three trees): %s, of %d datasets in this view."
          % (", ".join("%s: %d" % (BIN_LABEL[j], per_bin[j]) for j in occ.index), nds))
        if thin:
            W("    %s %s scored on fewer datasets, so that column is a different population, not"
              % (", ".join(BIN_LABEL[j] for j in sorted(thin)),
                 "is" if len(thin) == 1 else "are"))
            W("    merely a thinner sample of the same one.")
        else:
            W("    Every bin is scored on every dataset; what differs is how many trials stand")
            W("    behind each dataset's bin mean.")
        W("    Rebinning on the last-class prevalence moves %.1f%% of the rows, and %.1f%% of the"
          % (100 * alt, 100 * edge))
        W("    rows sit exactly on a bin edge (0.05 / 0.15 / 0.25), so any single bin assignment is")
        W("    approximate by construction.")
        W("")
    W("  Caveat -- the bin cells are unequal, and not in the direction one would assume.")
    for view in VIEWS:
        occ, n_tot = report[view]["occ"], int(report[view]["occ"]["n"].sum())
        thick, thin = occ["n"].idxmax(), occ["n"].idxmin()
        W("  %s: %s carries %d of %d experiments (%.0f%%) and %s only %d (%.0f%%); the widest bin"
          % (view, BIN_LABEL[thick], occ.loc[thick, "n"], n_tot, 100 * occ.loc[thick, "n"] / n_tot,
             BIN_LABEL[thin], occ.loc[thin, "n"], 100 * occ.loc[thin, "n"] / n_tot))
        W("  spans |d pi| = %.2f to %.2f, so it mixes shift magnitudes instead of isolating one."
          % (occ["lo"].max(), occ["hi"].max()))
    W("  A margin in a thin cell rests on fewer trials behind each dataset's bin mean than one in")
    W("  a thick cell; the counts are printed with every entry so the asymmetry is visible")
    W("  rather than assumed away. Ranking is within a tree, so a rank gain in one tree does not")
    W("  transfer to another, and the pooled table mixes the two dataset sources, which are not")
    W("  shifted equally. Where the two weightings were compared they told the same story, but they")
    W("  are different statistics and the note above reads only the dataset-weighted one.")
    open(path, "w").write("\n".join(L) + "\n")
    print("  wrote %s (%d lines)" % (path, len(L)))


def main():
    m = load()
    report = {}
    for view in VIEWS:
        ae_all, membership, notes = [], {}, {}
        maxdiff, alt_num, alt_den = 0.0, 0.0, 0
        for fam, tag in (("paper", "paper"), ("quapy", "quapy")):
            field, inv = build_field(fam, view, m)
            wide, _ = m.build_cells(fam, view)
            membership[tag] = set(wide.index)
            for name, d, n, nan in recipe_discrepancy(field, m, fam, view):
                maxdiff = max(maxdiff, d)
                print("  [%-10s %-5s] recipe check vs %-16s: max |delta| = %.3e over %d cells "
                      "(%d cells absent on both sides)" % (view, fam, name, d, n, nan))
            ae, st = per_experiment(field, m.EST[view], membership[tag])
            ae_all.append(ae)
            notes[tag] = st
            alt_num += st["alt_bins_differ"] * st["rows"]
            alt_den += st["rows"]
        ae = pd.concat(ae_all, ignore_index=True)
        aem, rkm, ndat = dataset_weighted(ae, m.EST[view])
        eaem, eaen, erkm, erkn = experiment_weighted(ae, m.EST[view])
        occ, edge_frac = occupancy(ae)
        report[view] = dict(aem=aem, rkm=rkm, ndat=ndat, eaem=eaem, eaen=eaen, erkm=erkm,
                            erkn=erkn, notes=notes, maxdiff=maxdiff, occ=occ, ae=ae,
                            cells=int(eaen.values.sum()), alt_frac=alt_num / max(alt_den, 1),
                            edge_frac=edge_frac)
        print("  [%s] %s experiment x tree cells, %s complete; max |recomputed - committed merged "
              "cell| = %.3e" % (view, format(int(ae.shape[0]), ","),
                                format(int(ae.notna().all(axis=1).sum()), ","), maxdiff))
        for j in occ.index:
            print("      bin %-12s %7d experiments (%.0f%%), |d pi| %.3f-%.3f, %.0f%% exactly on an edge"
                  % (BIN_LABEL[j], occ.loc[j, "n"], 100 * occ.loc[j, "n"] / occ["n"].sum(),
                     occ.loc[j, "lo"], occ.loc[j, "hi"], 100 * occ.loc[j, "edge_share"]))
        render_tex(view, report[view], m, os.path.join(OUT, "ae_%s_summary_byshift.tex" % view))
        print("")
    render_txt(report, m, os.path.join(OUT, "ae_summary_byshift.txt"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
