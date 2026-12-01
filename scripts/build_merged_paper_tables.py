"""Rebuild the paper's two AE tables (binary and multiclass) with the quantification collections appended.

Recipe, identical for both families and both views, and taken from the identified published recipe in
scripts/paper_tables.py rather than reinvented:
  * min_calibration_samples == 5                                        (the support the grid sweeps over)
  * drop == "own_tree": a row is dropped when ITS OWN tree kept <= 1 leaf. That variant reproduces the
    printed tables to mean |dAE| 0.0003 (binary) / 0.0006 (multiclass) on the arm they were made from;
    the whole-trial reading does not (mean 0.013, max 0.24, winner moves 1st -> 6th).
  * tree_source per tree: degeneracy_s5 for gini, qe_invprev_calsupport_s5 for qcqb/qeb -- i.e. the
    support floor of 5 enforced when a split is considered, with inverse-training-prevalence weighting.
  * 60/40: every arm here runs --val-fraction 0.40, for both families.
  * KDEy comes from the arm that selects the bandwidth per experiment by resampling that experiment's
    calibration data; the join to the fixed arm is asserted 1-to-1 or the script aborts.
  * MS (Median Sweep) and EDy come from the QuaPy-0.2.3 msdysedy arms, run on the same 60/40 geometry.
    VERSION_SPLIT.md is the law there: a 0.2.3 arm may emit ms/dys/edy only, and 0.2.3's hdx/kdey are
    NOT the published numbers, so only ms/dys/edy rows are read from those arms (asserted). DyS is
    dropped at the arm read, not merely hidden downstream: the author removed it from the paper as a
    generalisation of HDy, and its rows on disk stay out of every table, rank, test and CD.
    Multiclass EDy lives in SEPARATE `_mc_` directories (the published arms keep both class views in
    one directory, the 0.2.3 arms do not), so read_arm folds BOTH directories into one cache — a glob
    over the non-`_mc_` directory alone silently builds a multiclass table with no EDy column.
    Median Sweep is binary-only in quapy and the mc arms emitted no ms rows; read_arm asserts that.
  * HDy is a two-class method: it is absent from the multiclass view entirely, which is why that table
    has 7 algorithm columns and this one has 9.
  * A cell averages the trials that exist for it -- no imputation. The uniform-prior imputation is a
    separate analysis, run over these same cells in the working repository, and is deliberately NOT
    used in a table whose purpose is to be compared with the published one.
  * A dataset is shown only if all of its cells exist; anything dropped is reported.

Row labels come from scripts/paper_tables.py's positional map: labels such as `bike` and `conc` appear in
BOTH published tables and denote different datasets there, so the map is keyed by table and binary rows
must never be matched against multiclass results.
"""
import importlib.util
import glob
import os
import sys
import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))
from leafem.aggregate.stats import critical_difference, run_friedman_nemenyi  # noqa: E402

_spec = importlib.util.spec_from_file_location("pt", os.path.join(REPO, "scripts", "paper_tables.py"))
pt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pt)                                             # for the positional row map

U = ["dataset", "seed", "dt_ratio", "train_distribution", "test_distribution"]
TREES = ["gini", "qcqb", "qeb"]                                          # table order: Gini | CQB | CEB
TREE_LABEL = {"gini": "Gini", "qcqb": "CQB", "qeb": "CEB"}
EST = {"binary": ["acc", "edy", "hdx", "kdey", "leaf_em", "ms", "pacc", "sld", "sld_ts"],
       "multiclass": ["acc", "edy", "kdey", "leaf_em", "pacc", "sld", "sld_ts"]}   # MS is binary-only
LABEL = {"acc": "ACC", "edy": "EDy", "hdx": "HDy", "kdey": "KDEy", "leaf_em": "Leaf EM",
         "ms": "MS", "pacc": "PACC", "sld": "SLD", "sld_ts": "SLD (TS)"}
SRC = {"gini": "degeneracy_s5", "qcqb": "qe_invprev_calsupport_s5", "qeb": "qe_invprev_calsupport_s5"}
ARMS = {("paper", "fixed"): "paper_val40_2026-11-12", ("paper", "tuned"): "paper_val40_bwapp_2026-11-13",
        ("quapy", "fixed"): "qp_prevented_val40_2026-11-11", ("quapy", "tuned"): "qp_val40_bwapp_2026-11-13",
        # QuaPy-0.2.3 arms for MS and EDy. A TUPLE of directories, because unlike the canonical arms
        # these keep the two class views apart: binary ms/dys/edy in the plain directory, multiclass
        # edy in the `_mc_` one (see OWNER's FOLD-IN WARNING). dys rows are dropped in read_arm.
        ("paper", "msedy"): ("msdysedy_paper_val40_full_2026-11-29",
                             "msdysedy_paper_mc_val40_full_2026-11-29"),
        ("quapy", "msedy"): ("msdysedy_qp_val40_full_2026-11-29",
                             "msdysedy_qp_mc_val40_full_2026-11-29")}

# ---- duplicate-collection exclusion, applied once, at cell assembly --------------------------------
# One entry per collection that the two dataset registries hold TWICE and that therefore occupies two
# rows of one table while being one dataset.  The only such pair today is UCI collection id 17 (Wisconsin
# Diagnostic Breast Cancer), which the source study loaded as `breast_cancer_cont` (printed as `bc-cat`)
# and the quantification benchmark re-fetched as `qp_wdbc` (printed as `wdbc`).
# Why it is a duplicate and not "two preparations": data/breast_cancer_cont/prep.py reads
# machine-learning-databases/breast-cancer-wisconsin/wdbc.data with index_col="ID", and data/qp_wdbc/prep.py
# is quapy's fetch_UCIBinaryLabelledCollection('wdbc') of ucimlrepo id 17 -- the same upstream file.  The
# two loaded matrices are identical in the same row order (max per-entry difference 2.44e-05, i.e. the
# float64-vs-float32 storage cast), with the same target and the same positive class `M` (212 rows); the
# D=31-vs-D=30 in the registry is a column-counting convention (paper counts the target, arrivals do not),
# not a retained identifier column.  Evidence: the two collections' own matrices, compared
# column by column in the working repository -- the feature sets are the same set under the two
# counting conventions.
# Decision (user, 2026-11-29): keep the source-study copy `bc-cat`, drop the re-fetch.  `contra`/`cmc` and
# the wine-quality trio are deliberately NOT listed here: the same comparison says they are
# different collections.  Nothing else in this repo removes a row, and no other script should.
# The multiclass view has no duplicate to drop and build_cells asserts that it stays untouched.
EXCLUDED_DATASETS = {
    "binary": {("quapy", "qp_wdbc"): "wdbc"},
    "multiclass": {},
}
USE = set(U) | {"n_classes", "tree", "estimator", "tree_source", "min_calibration_samples",
                "AE", "n_leaves_retained"}
OUT = os.path.join(REPO, "results", "_scratch")


def read_arm(fam, kind):
    """One arm -> rows carrying only the identified recipe's cells (cached; reading is the slow part)."""
    cache = os.path.join(OUT, f"merged_cells_{fam}_{kind}.pkl")
    if os.path.exists(cache):
        return pd.read_pickle(cache)
    arms = ARMS[(fam, kind)]
    arms = (arms,) if isinstance(arms, str) else tuple(arms)          # msedy names BOTH class-view dirs
    files = sorted(f for a in arms for f in
                   glob.glob(os.path.join(REPO, "results", "raw", a, "tree_matrix_task_*.csv")))
    assert files, f"no CSVs under results/raw/{' or '.join(arms)}"
    assert len(arms) == 2 or all(arms[0] in f for f in files), \
        f"a single-directory arm somehow read files from elsewhere: {files[:3]}"
    d = pd.concat([pd.read_csv(f, usecols=lambda c: c in USE) for f in files], ignore_index=True)
    d = d.loc[:, ~d.columns.duplicated()]
    if kind == "msedy":
        # The version-split rule (VERSION_SPLIT.md): a 0.2.3 arm may emit ms/dys/edy ONLY; an arm
        # that ever recorded hdx or kdey holds numbers that are NOT the published ones. Checked
        # against what LANDED, before any filter, so a stray row aborts instead of being filtered away.
        emitted = sorted(set(d.estimator.unique()))
        assert set(emitted) <= {"ms", "dys", "edy"}, \
            f"the 0.2.3 msedy arm(s) for {fam} emitted {emitted}; only ms/dys/edy may come from 0.2.3"
        # DyS is out of the paper by author decision (it generalises HDy and confuses the reader);
        # dropping it HERE means no table, rank, test or CD downstream can ever see a dyS row.
        d = d[d.estimator != "dys"]
        assert not ((d.n_classes > 2) & (d.estimator == "ms")).any(), \
            ("Median Sweep emitted multiclass rows; MS is binary-only in quapy and the multiclass "
             "set must gain EDy and nothing else — check the arms before trusting any MS column")
    d = d[d.min_calibration_samples == 5].copy()
    d["seed"] = d.seed.astype(str)
    d = d[d.tree.map(SRC) == d.tree_source]
    assert set(d.tree_source) <= set(SRC.values()), sorted(set(d.tree_source))
    keep = ~d.groupby(U + ["tree"]).n_leaves_retained.transform("min").le(pt.DEGENERATE_MAX_LEAVES)
    d = d[keep]
    print(f"  [{fam}/{kind}] {'+'.join(arms)}: files={len(files):,} rows kept={len(d):,} "
          f"trials={d[U].drop_duplicates().shape[0]:,}")
    out = d[U + ["n_classes", "tree", "estimator", "AE"]]
    out.to_pickle(cache)
    return out


def build_cells(fam, view):
    """(dataset x (tree, estimator)) mean absolute error for one family and one view."""
    fx, tn = read_arm(fam, "fixed"), read_arm(fam, "tuned")
    JOIN = U + ["tree"]
    kf = set(map(tuple, fx[fx.estimator == "kdey"][JOIN].values.tolist()))
    kt = set(map(tuple, tn[tn.estimator == "kdey"][JOIN].values.tolist()))
    assert kf == kt, (f"[{fam}] KDEy bandwidth-selected arm does not join 1-to-1 on the same "
                      f"experiment x tree: only-in-fixed {len(kf - kt):,}, only-in-tuned {len(kt - kf):,}")
    # MS and EDy ride the same (U, tree) grid from the 0.2.3 arms (read_arm kept only ms/edy rows
    # there; dys is gone). Their trial sets may differ per cell from the published arms' by the
    # arms' own infeasible-cell shortfall -- the recipe averages the trials that exist, no
    # imputation -- but no (dataset, tree, estimator) cell is empty (checked in main() by the
    # population asserts, and here by the same all-cells-present drop that gates every column).
    field = pd.concat([fx[fx.estimator != "kdey"], tn[tn.estimator == "kdey"],
                       read_arm(fam, "msedy")], ignore_index=True)
    ests = EST[view]
    field = field[field.estimator.isin(ests)]
    field = field[field.n_classes.gt(2)] if view == "multiclass" else field[field.n_classes.eq(2)]
    trials = field[U].drop_duplicates().shape[0]
    g = field.groupby(["dataset", "tree", "estimator"], observed=True).AE.mean()
    cnt = field.groupby(["dataset", "tree", "estimator"], observed=True).AE.size()

    cols = pd.Index([(t, e) for t in TREES for e in ests], dtype=object)
    if fam == "paper":
        lab = pt.ROW_TO_DATASET[view]
        # Keys of ROW_TO_DATASET are PAPER ROW LABELS, values are registry dataset names. The lookup
        # below needs dataset names, and only 6 labels coincide with them (adult, avila, cars, flare,
        # magic, music) -- exactly the trap the map's own comment warns about.
        rows = list(lab.values())                                       # published row order
        inv = {d: l for l, d in lab.items()}                            # dataset name -> row label
    else:
        rows = sorted(field.dataset.unique())
        inv = {d: d[3:] if d.startswith("qp_") else d for d in rows}
    wide = pd.DataFrame([{c: g.get((d, c[0], c[1]), np.nan) for c in cols} for d in rows], index=rows)
    wide.columns = cols
    if fam == "paper":                                                  # cross-check map vs data
        got = set(wide.dropna(how="all").index)
        absent = sorted(set(rows) - got)
        extra = sorted(got - set(rows))
        print(f"  [{fam}/{view}] row map lists {len(rows)} datasets; arm has cells for {len(got)}; "
              f"absent {absent}; unmapped in arm {extra}")
        assert not absent and not extra, "row map and arm disagree"
    # --- the duplicate-collection exclusion (documented at EXCLUDED_DATASETS) ----------------------
    # Keyed by (family, arm dataset name): the arms carry registry names (qp_wdbc / breast_cancer_cont),
    # the tables carry display labels (wdbc / bc-cat), so the list names both and the label is checked
    # rather than assumed.  Applied here, at cell assembly, and nowhere else: no arm CSV, cache or raw
    # row is touched, so every other script that reads the arms still sees the full population.
    dropped = []
    for (fam_, name), label in EXCLUDED_DATASETS[view].items():
        if fam_ != fam:
            continue
        assert name in wide.index, (
            f"[{fam}/{view}] EXCLUDED_DATASETS names the arm dataset {name!r}, which is not in this "
            f"arm's cells -- the exclusion is stale or the dataset was renamed; fix the list instead of "
            f"letting it silently stop removing anything")
        assert inv.get(name) == label, (
            f"[{fam}/{view}] {name!r} prints as {inv.get(name)!r}, but EXCLUDED_DATASETS records it as "
            f"{label!r}; the duplicate has changed its table row label")
        dropped.append(name)
    if dropped:
        wide = wide.drop(index=dropped)
        print(f"  [{fam}/{view}] duplicate exclusion: dropped {len(dropped)} row(s) "
              f"{[(d, inv[d]) for d in dropped]} "
              f"(see EXCLUDED_DATASETS and the duplicate-collection note in this file's header)")
    elif view == "binary" and not EXCLUDED_DATASETS["binary"]:
        # Only the duplicate-collection audit empties the list, for one call, to recompute the
        # before-state of its impact table.  main() still asserts wdbc out of the merged frame, so an
        # emptied list can never reach a paper table by accident.
        print(f"  [{fam}/{view}] NOTE: EXCLUDED_DATASETS['binary'] is empty — recomputing the pre-dedup "
              f"population; this output must not be written to a table")
    banned = {label for (_f, _n), label in EXCLUDED_DATASETS[view].items()}
    leaked = sorted(banned & {inv.get(d, d) for d in wide.index})
    assert not leaked, f"[{fam}/{view}] the excluded duplicate(s) {leaked} are still in the table"
    missing = wide[wide.isna().any(axis=1)]
    wide = wide.dropna(how="all").dropna(axis=0)
    out = wide.rename(index=inv)
    out.index.name = view
    print(f"  [{fam}/{view}] trials={trials:,} datasets={len(out)} "
          f"(dropped for an absent cell: {[inv[d] for d in missing.index]}) "
          f"trials per cell min={cnt.min()} median={int(cnt.median())} max={cnt.max()}")
    return out, {}                                                      # index is already the display label


def rank_rows(wide, ests):
    """Overall ranks across every column, and ranks within each tree block. Lower is better."""
    cols = list(wide.columns)
    overall = wide.rank(axis=1, method="average").mean()
    per_tree = {}
    for t in TREES:
        sub = wide[[c for c in cols if c[0] == t]]
        per_tree[t] = sub.rank(axis=1, method="average").mean()
    return overall, per_tree



def cd(k, n):
    """Nemenyi critical difference from the same tabulated q-values the published captions use."""
    try:
        return float(critical_difference(k, n))
    except ValueError:
        from scipy.stats import studentized_range
        q = studentized_range.ppf(0.95, k, np.inf) / np.sqrt(2.0)
        return float(q * np.sqrt(k * (k + 1) / (6.0 * n)))


def friedman_p(wide):
    from scipy.stats import friedmanchisquare
    st, p = friedmanchisquare(*[wide[c].to_numpy() for c in wide.columns])
    return float(st), float(p)


def _wrap(v, row_best, block_best, nd=3):
    s = ("%." + str(nd) + "f") % v
    if row_best and block_best:
        return r"\textit{\textbf{" + s + r"}}"
    if row_best:
        return r"\textbf{" + s + "}"
    if block_best:
        return r"\textit{" + s + "}"
    return s


def tex_table(view, wide, cd_all, cd_tree, p_overall, n_paper, path):
    """LaTeX in the published layout: bold = best in row overall, italic = best inside a tree block."""
    ests, nc = EST[view], len(EST[view])
    cols = list(wide.columns)
    kind = "Multiclass" if view == "multiclass" else "Binary"
    spec = "l|" + "|".join(["c" * nc] * len(TREES))
    span = " & ".join([r"\multicolumn{%d}{c|}{%s}" % (nc, TREE_LABEL[t]) for t in TREES[:-1]]
                      + [r"\multicolumn{%d}{c}{%s}" % (nc, TREE_LABEL[TREES[-1]])])
    cm = " ".join(r"\cmidrule(lr){%d-%d}" % (2 + i * nc, 1 + (i + 1) * nc) for i in range(len(TREES)))
    hdr = " & ".join(["Dataset"] + [LABEL[e] for e in ests] * len(TREES))
    caption = (
        "Absolute Error by %s Dataset, Tree Type, and Algorithm, for the original study's collections "
        "followed by the quantification benchmark collections. Every row uses a 60/40 split of the "
        "training pool into fit and calibration data, requires at least 5 calibration samples of each "
        "class on both sides of every split under consideration, trains the quantifier-estimation trees "
        "with inverse training-set prevalence weights, and selects the KDEy bandwidth for each experiment "
        "by resampling that experiment's own calibration data. "
        r"\textbf{Bold} indicates the lowest value in each row overall. \textit{Italic} indicates the "
        "lowest value within each tree type per row. A Friedman test indicated statistical significance "
        "(p \\num{%.2g}) of performance differences. Summary rows report mean rank across datasets "
        "(Nemenyi critical difference: %.4f) and mean rank within each tree type (Nemenyi critical "
        "difference: %.4f).") % (kind, p_overall, cd_all, cd_tree)
    out = [r"\begin{sidewaystable}[htbp]", r"\centering", r"\caption{%s}" % caption,
           r"\label{tab:ae_%s_merged}" % view, r"\resizebox{\textwidth}{!}{%",
           r"\begin{tabular}{%s}" % spec, r"\toprule", span + r" \\", cm, hdr + r" \\", r"\midrule"]

    overall, per_tree = rank_rows(wide, ests)
    for i, d in enumerate(wide.index):
        if i == n_paper:
            out.append(r"\midrule")                       # original study above, quantification below
        row, rb = wide.loc[d], min(wide.loc[d][c] for c in cols)
        cells = [str(d).replace("_", r"\_")]
        for t in TREES:
            bb = min(row[(t, e)] for e in ests)
            cells += [_wrap(row[(t, e)], abs(row[(t, e)] - rb) < 1e-12, abs(row[(t, e)] - bb) < 1e-12)
                      for e in ests]
        out.append(" & ".join(cells) + r" \\")
    out.append(r"\midrule")

    cells = ["Mean Rank"]
    gb = min(overall[c] for c in cols)
    for t in TREES:
        bb = min(overall[(t, e)] for e in ests)
        cells += [_wrap(overall[(t, e)], abs(overall[(t, e)] - gb) < 1e-12, abs(overall[(t, e)] - bb) < 1e-12, 2)
                  for e in ests]
    out.append(" & ".join(cells) + r" \\")
    cells = ["Mean Rank (per Tree)"]
    for t in TREES:
        vals = {e: per_tree[t][(t, e)] for e in ests}        # indexed by the full (tree, estimator) key
        bb = min(vals.values())
        cells += [(r"\textbf{%.2f}" % vals[e] if abs(vals[e] - bb) < 1e-12 else "%.2f" % vals[e])
                  for e in ests]
    out.append(" & ".join(cells) + r" \\")
    out += [r"\bottomrule", r"\end{tabular}}", r"\end{sidewaystable}", ""]
    open(path, "w").write("\n".join(out))
    print("  wrote %s" % path)
    return overall, per_tree


def main():
    assert set(EXCLUDED_DATASETS) == {"binary", "multiclass"}, \
        "EXCLUDED_DATASETS must state both views, so 'no multiclass dedup' is written down and not implied"
    assert not EXCLUDED_DATASETS["multiclass"], (
        "the multiclass view has no known duplicate collection; adding one needs the matrix-level "
        "evidence of a column-by-column comparison of the two collections, not a name that looks alike")
    # Audited row populations.  Binary is 40 paper + 26 arrivals after the one documented dedup (it was
    # 40 + 27 while the WDBC collection was counted twice); multiclass is untouched at 17 + 9.  These are
    # the N's every downstream CD, caption and diagram is derived from, so a leak of the exclusion into
    # the multiclass view stops here instead of surfacing as a different critical difference.
    EXPECTED_POP = {"binary": (40, 26), "multiclass": (17, 9)}
    summary = {}
    manifest = []            # label, k, N, cd -- written for the diagram script
    for view in ("binary", "multiclass"):
        pw, _ = build_cells("paper", view)
        qw, _ = build_cells("quapy", view)
        want_p, want_q = EXPECTED_POP[view]
        assert (len(pw), len(qw)) == (want_p, want_q), (
            f"{view}: expected {want_p} paper + {want_q} quantification rows, got {len(pw)} + {len(qw)}; "
            f"paper={sorted(set(pw.index)) if len(pw) != want_p else 'ok'} "
            f"quapy={sorted(set(qw.index)) if len(qw) != want_q else 'ok'}")
        dup = sorted(set(pw.index) & set(qw.index))
        assert not dup, "row label collision between families: %s" % dup
        merged, n_paper = pd.concat([pw, qw]), len(pw)
        if view == "binary":
            # The dedup keeps the source-study copy and removes the re-fetch, both by table row label.
            assert "bc-cat" in merged.index and "wdbc" not in merged.index, (
                f"binary dedup went the wrong way: bc-cat present={'bc-cat' in merged.index}, "
                f"wdbc absent={'wdbc' not in merged.index}")
        assert len(merged) == n_paper + len(qw), (
            f"{view}: merged frame has {len(merged)} rows but the families contribute "
            f"{n_paper} + {len(qw)}; the missing rows would carry no family label and would be "
            f"counted in the caption N: {sorted(set(merged.index) - set(pw.index) - set(qw.index))}")
        ests, outdir = EST[view], os.path.join(OUT, "cd_diagrams", view)
        os.makedirs(outdir, exist_ok=True)

        flat = merged.copy()
        flat.columns = ["%s/%s" % (TREE_LABEL[t], LABEL[e]) for t, e in merged.columns]
        stat, p_all = friedman_p(flat)
        cd_all = cd(len(merged.columns), len(merged))
        print("  [%s / all blocks] Friedman chi2=%.2f p=%.3g  N=%d k=%d  CD=%.4f  CD(per-tree k=%d)=%.4f"
              % (view, stat, p_all, len(merged), len(merged.columns), cd_all, len(ests),
                 cd(len(ests), len(merged))))
        run_friedman_nemenyi(flat, "merged_%s_all_trees" % view, outdir)
        manifest.append(("merged_%s_all_trees" % view, len(flat.columns), len(flat), cd_all))
        for t in TREES:
            sub = merged[[c for c in merged.columns if c[0] == t]].copy()
            sub.columns = [LABEL[e] for _, e in sub.columns]
            st, pv = friedman_p(sub)
            print("      %-5s chi2=%.2f p=%.3g  CD=%.4f" % (t, st, pv, cd(len(ests), len(sub))))
            run_friedman_nemenyi(sub, "merged_%s_tree_%s" % (view, t), outdir)
            manifest.append(("merged_%s_tree_%s" % (view, t), len(ests), len(sub),
                             cd(len(ests), len(sub))))

        tex_table(view, merged, cd_all, cd(len(ests), len(merged)), p_all, n_paper,
                  os.path.join(OUT, "ae_%s_merged.tex" % view))
        # Cells, for review. Two flattening steps, because anything reading this file back must get exactly
        # one row per dataset: the index carries the view name (pandas writes a named index as an extra
        # line), and the columns are (tree, estimator) pairs (pandas writes a MultiIndex as two header
        # lines, and a reader takes the second for a data row). Both made the file look like it held more
        # datasets than the caption counts.
        flat = merged.copy()
        flat.columns = ["%s|%s" % c for c in flat.columns]        # only (tree, estimator) columns here
        flat["family"] = ["paper"] * n_paper + ["quapy"] * len(qw)
        flat.rename_axis(None).to_csv(os.path.join(OUT, "ae_%s_merged_cells.csv" % view))

        # Per-family rows stay visible: part of the merged test's strength is simply double the N,
        # and half of that half comes from collections we chose ourselves.
        for name, sub in (("paper_only", pw), ("quapy_only", qw)):
            if len(sub) < 5:
                continue
            f = sub.copy()
            f.columns = ["%s/%s" % (TREE_LABEL[t], LABEL[e]) for t, e in sub.columns]
            st, pv = friedman_p(f)
            _, ptt = rank_rows(sub, ests)
            best = {TREE_LABEL[t]: "%s %.2f" % (LABEL[ptt[t].idxmin()[1]], float(ptt[t].min()))
                    for t in TREES}
            print("      %-11s N=%d  friedman p=%.3g  CD(all)=%.4f  best per tree: %s"
                  % (name, len(sub), pv, cd(len(f.columns), len(f)), best))
            run_friedman_nemenyi(f, "%s_%s" % (view, name), outdir)
            manifest.append(("%s_%s" % (view, name), len(f.columns), len(f),
                             cd(len(f.columns), len(f))))
            summary[view + "/" + name] = cd(len(f.columns), len(f))
        summary[view + "/merged"] = cd_all
    mpath = os.path.join(OUT, "cd_diagrams")
    os.makedirs(mpath, exist_ok=True)
    with open(os.path.join(mpath, "cd_values.csv"), "w") as fh:
        fh.write("label,k,n,cd\n")
        for lab, k, n, v in manifest:
            fh.write("%s,%d,%d,%.6f\n" % (lab, k, n, v))
    print("  wrote %s (%d entries)" % (os.path.join(mpath, "cd_values.csv"), len(manifest)))
    print("\ncritical differences computed:")
    for k, v in summary.items():
        print("  %-28s %.4f" % (k, v))


main()
