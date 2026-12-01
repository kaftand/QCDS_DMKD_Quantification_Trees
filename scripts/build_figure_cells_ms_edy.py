"""Cell means, ranks, critical differences and Nemenyi heatmaps for the paper figures, with
Median Sweep (`ms`) and EDy (`edy`) added and DyS absent.

Why a separate driver instead of editing scripts/build_merged_paper_tables.py
---------------------------------------------------------------------------
That script is the table builder: a second agent owns paper/tables/ and a builder may be reading
its scratch while figures are drawn.  This script does for the FIGURES what that one does for the
TABLES — the same published recipe, the same row map, the same duplicate exclusion — and stops at
the artefacts a figure needs: per-dataset AE cells, mean ranks, the critical-difference manifest
and the heatmaps.  Every rule it applies is either imported from the same place the builder
imports it from, or read out of the builder's source text.

Recipe (identical to scripts/build_merged_paper_tables.py; see the tables' captions)
-----------------------------------------------------------------------------------
  * min_calibration_samples == 5;
  * own-tree degeneracy: a trial x tree is dropped when that trial's own tree kept
    <= paper_tables.DEGENERATE_MAX_LEAVES leaves (`n_leaves_retained`, transform("min") over the
    experiment x tree group — not the whole-trial reading);
  * tree_source per tree: degeneracy_s5 for gini, qe_invprev_calsupport_s5 for qcqb/qeb;
  * KDEy from the bandwidth-selected arms (paper_val40_bwapp / qp_val40_bwapp), joined 1-to-1
    onto the fixed arm or this script aborts;
  * the wdbc dedup, read from EXCLUDED_DATASETS in the builder's source text (parsed, not
    imported — that file has no __main__ guard, so importing it would run a rebuild);
  * a dataset is kept only when every one of its cells exists.

New columns and their arms (README's arm table + each arm's own OWNER file)
------------------------------------------------------------------------------------
  * `ms`, `edy` come from the four msdysedy arms.  Multiclass EDy lives in SEPARATE `_mc_`
    directories: a glob over the non-`_mc_` arm silently drops every multiclass EDy row, so all
    four directories are named here explicitly and each is checked for the rows it must carry.
  * DyS is emitted by those same arm files and is dropped on read, once: the author cut it from
    the paper (it generalises HDy).  The `dysbinsel_*` arms are not paper material and are not read.
  * Everything else — leaf_em, acc, pacc, sld, sld_ts, hdx — comes from the canonical arms, and
    KDEy only from the bwapp arms: the 0.2.3 arms may not emit hdx/kdey (their numbers move).
  * The join is asserted, not assumed: ms/edy (experiment x tree) keys must be a subset of the
    fixed arm's, and their `n_leaves_retained` per (experiment x tree) must equal the fixed arm's
    on a sample of shared keys, so the own-tree exclusion cannot bite differently for new columns.

Outputs (all under results/work/figures_msedy_2026-11-30/)
    cells_{view}_msedy.csv                     dataset x "Tree|Algorithm" mean AE + family
    cd_diagrams/{view}/mean_ranks_*.csv        ranks, per diagram
    cd_diagrams/{view}/nemenyi_heatmap_*.pdf   the heatmaps, drawn by leafem.aggregate.stats
    cd_diagrams/{view}/nemenyi_pvalues_*.csv, pairwise_diffs_*.csv
    cd_diagrams/cd_values.csv                  label,k,n,cd manifest
    figure_cells_summary.json                  k/N/CD/Friedman per diagram + row-population diff

Run
---
    cd "$(git rev-parse --show-toplevel)"      # the top of this checkout, wherever you cloned it
    env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV \
        MPLCONFIGDIR=$PWD/results/work/mpl \
        .venv/bin/python scripts/build_figure_cells_ms_edy.py
"""
import glob
import importlib.util
import json
import os
import sys
import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))
from leafem.aggregate.stats import critical_difference, run_friedman_nemenyi  # noqa: E402

_spec = importlib.util.spec_from_file_location("pt", os.path.join(REPO, "scripts", "paper_tables.py"))
pt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pt)                                    # positional row map + degeneracy floor

U = ["dataset", "seed", "dt_ratio", "train_distribution", "test_distribution"]
TREES = ["gini", "qcqb", "qeb"]
TREE_LABEL = {"gini": "Gini", "qcqb": "CQB", "qeb": "CEB"}
# The published algorithm sets plus the two new ones.  No `dys`: DyS is cut from the paper.
# `ms` is a two-class method — the multiclass arrays ran edy only (each arm's OWNER, job arrays).
EST = {"binary": ["acc", "edy", "hdx", "kdey", "leaf_em", "ms", "pacc", "sld", "sld_ts"],
       "multiclass": ["acc", "edy", "kdey", "leaf_em", "pacc", "sld", "sld_ts"]}
LABEL = {"acc": "ACC", "edy": "EDy", "hdx": "HDy", "kdey": "KDEy", "leaf_em": "Leaf EM",
         "ms": "Median Sweep", "pacc": "PACC", "sld": "SLD", "sld_ts": "SLD (TS)"}
SRC = {"gini": "degeneracy_s5", "qcqb": "qe_invprev_calsupport_s5", "qeb": "qe_invprev_calsupport_s5"}
ARMS = {("paper", "fixed"): "paper_val40_2026-11-12", ("paper", "tuned"): "paper_val40_bwapp_2026-11-13",
        ("quapy", "fixed"): "qp_prevented_val40_2026-11-11", ("quapy", "tuned"): "qp_val40_bwapp_2026-11-13"}
#: All four QuaPy-0.2.3 arms.  The `_mc_` pair is where multiclass EDy lives; a glob that misses it
#: loses those rows silently, which is why all four are named and each is asserted non-empty.
MSDY_ARMS = {("paper", "binary"): "msdysedy_paper_val40_full_2026-11-29",
             ("paper", "multiclass"): "msdysedy_paper_mc_val40_full_2026-11-29",
             ("quapy", "binary"): "msdysedy_qp_val40_full_2026-11-29",
             ("quapy", "multiclass"): "msdysedy_qp_mc_val40_full_2026-11-29"}
MSDY_KEEP = {"binary": {"ms", "edy"}, "multiclass": {"edy"}}   # dys never read; ms is binary-only
USE = set(U) | {"n_classes", "tree", "estimator", "tree_source", "min_calibration_samples",
                "AE", "n_leaves_retained"}
OUT = os.path.join(REPO, "results", "work", "figures_msedy_2026-11-30")
LEGACY_CELLS = {"binary": os.path.join(REPO, "results", "work", "ae_binary_merged_cells.csv"),
                "multiclass": os.path.join(REPO, "results", "work", "ae_multiclass_merged_cells.csv")}
MERGED_BUILDER = os.path.join(REPO, "scripts", "build_merged_paper_tables.py")
#: Canonical-arm task files sampled to prove n_leaves_retained agrees between arms.  The cached
#: read_arm pickles drop that column, so the check re-reads a sample of the raw CSVs.
LEAF_CHECK_TASKS = 400


def excluded_datasets():
    """EXCLUDED_DATASETS from the table builder's SOURCE TEXT, so figure and tables cannot disagree."""
    import ast
    src = open(MERGED_BUILDER).read()
    node = next((n for n in ast.parse(src).body if isinstance(n, ast.Assign)
                 and getattr(n.targets[0], "id", "") == "EXCLUDED_DATASETS"), None)
    assert node is not None, f"no EXCLUDED_DATASETS in {MERGED_BUILDER}"
    exc = ast.literal_eval(node.value)
    assert set(exc) == {"binary", "multiclass"}, "EXCLUDED_DATASETS must state both views"
    return exc


def leaf_floors(d):
    """min n_leaves_retained per (experiment x tree) — the quantity the own-tree rule thresholds."""
    return d.groupby(U + ["tree"], observed=True).n_leaves_retained.min()


def apply_own_tree_exclusion(d):
    """Drop the rows of every (experiment x tree) whose own tree kept <= DEGENERATE_MAX_LEAVES leaves.

    Returns the kept rows and the per-group n_leaves_retained over ALL of that arm's filtered rows —
    that map is what gets compared across arms, and it is only meaningful if the value is constant
    inside a group, which is asserted here rather than assumed.
    """
    grp = d.groupby(U + ["tree"], observed=True).n_leaves_retained
    lo, hi = grp.min(), grp.max()
    assert (lo == hi).all(), "n_leaves_retained is not constant within (experiment x tree)"
    kept = d[~grp.transform("min").le(pt.DEGENERATE_MAX_LEAVES)]
    return kept, lo


def read_canonical(fam, kind):
    """One canonical arm — reusing the cached output of build_merged_paper_tables.read_arm if present."""
    cache = os.path.join(REPO, "results", "work", f"merged_cells_{fam}_{kind}.pkl")
    if os.path.exists(cache):
        d = pd.read_pickle(cache)
        assert set(d.columns) >= set(U) | {"n_classes", "tree", "estimator", "AE"}, cache
        print(f"  [{fam}/{kind}] cache {os.path.basename(cache)}: rows={len(d):,}", flush=True)
        return d, None
    arm = ARMS[(fam, kind)]
    files = sorted(glob.glob(os.path.join(REPO, "results", "raw", arm, "tree_matrix_task_*.csv")))
    assert files, f"no CSVs under results/raw/{arm}"
    d = pd.concat([pd.read_csv(f, usecols=lambda c: c in USE) for f in files], ignore_index=True)
    d = d.loc[:, ~d.columns.duplicated()]
    d = d[d.min_calibration_samples == 5].copy()
    d = d[d.tree.map(SRC) == d.tree_source]
    d, floors = apply_own_tree_exclusion(d)
    print(f"  [{fam}/{kind}] {arm}: files={len(files):,} rows kept={len(d):,}", flush=True)
    return d[U + ["n_classes", "tree", "estimator", "AE"]], floors


def read_msdys(fam, view):
    """One msdysedy arm -> filtered rows of the estimators this figure family uses, + leaf floors."""
    cache = os.path.join(OUT, f"cells_{fam}_{view}_msedy.pkl")
    if os.path.exists(cache):
        d, floors = pd.read_pickle(cache)
        print(f"  [{fam}/{view}] msdys cache: rows={len(d):,} "
              f"estimators={sorted(d.estimator.unique())}", flush=True)
        return d, floors
    arm = MSDY_ARMS[(fam, view)]
    files = sorted(glob.glob(os.path.join(REPO, "results", "raw", arm, "tree_matrix_task_*.csv")))
    assert files, f"no CSVs under results/raw/{arm}"
    d = pd.concat([pd.read_csv(f, usecols=lambda c: c in USE) for f in files], ignore_index=True)
    d = d.loc[:, ~d.columns.duplicated()]
    d = d[d.min_calibration_samples == 5].copy()
    # seed is a STRING in the canonical caches (read_arm casts it) and an int here; the join keys
    # below are tuples, so the two arms would never meet without this.
    d["seed"] = d.seed.astype(str)
    assert int(d.min_calibration_samples.max()) == 5, "arm carries min_calibration_samples > 5"
    seen = sorted(d.estimator.unique())
    d = d[d.estimator.isin(MSDY_KEEP[view])].copy()      # DyS is dropped here, once, at the read
    assert set(d.estimator) == MSDY_KEEP[view], (
        f"{arm}: expected estimators {sorted(MSDY_KEEP[view])}, got {sorted(set(d.estimator))} "
        f"(arm emits {seen})")
    d = d[d.tree.map(SRC) == d.tree_source]
    assert set(d.tree_source) <= set(SRC.values()), sorted(set(d.tree_source))
    d, floors = apply_own_tree_exclusion(d)
    want = (d.n_classes == 2) if view == "binary" else (d.n_classes > 2)
    assert want.all(), f"{arm}: {int((~want).sum())} rows of the wrong class view"
    print(f"  [{fam}/{view}] {arm}: files={len(files):,} rows kept={len(d):,} "
          f"estimators={sorted(d.estimator.unique())} datasets={d.dataset.nunique()}", flush=True)
    out = d[U + ["n_classes", "tree", "estimator", "AE"]]
    os.makedirs(OUT, exist_ok=True)
    pd.to_pickle((out, floors), cache)
    return out, floors


def sample_canonical_leaf_values(fam, keys):
    """n_leaves_retained per (experiment x tree), re-read from a sample of the canonical arm's raw CSVs.

    The cached read_arm pickles drop the column, but the value is a property of (experiment, tree) —
    asserted constant within each group below — so a sample of task files can be compared row-wise
    with the msdysedy arm without needing the same units in both samples.
    """
    arm = ARMS[(fam, "fixed")]
    files = sorted(glob.glob(os.path.join(REPO, "results", "raw", arm, "tree_matrix_task_*.csv")))
    cols = set(U) | {"tree", "n_leaves_retained"}
    got = [pd.read_csv(f, usecols=lambda c: c in cols) for f in files[:LEAF_CHECK_TASKS]]
    d = pd.concat(got, ignore_index=True)
    d = d.loc[:, ~d.columns.duplicated()]
    d["seed"] = d.seed.astype(str)                     # same cast as read_msdys / read_arm
    grp = d.groupby(U + ["tree"], observed=True).n_leaves_retained
    lo, hi = grp.min(), grp.max()
    assert (lo == hi).all(), (
        f"[{fam}] n_leaves_retained is not constant within (experiment x tree) in {arm}; the "
        f"per-group comparison against the msdysedy arm would be meaningless")
    hit = keys.intersection(lo.index)
    return lo.loc[hit], len(hit), len(keys), len(got)


def build_cells(fam, view, canonical, msedy, msedy_floors):
    """(dataset x (tree, estimator)) mean absolute error for one family and one view."""
    fx, tn = canonical[(fam, "fixed")], canonical[(fam, "tuned")]
    JOIN = U + ["tree"]
    kf = set(map(tuple, fx[fx.estimator == "kdey"][JOIN].values.tolist()))
    kt = set(map(tuple, tn[tn.estimator == "kdey"][JOIN].values.tolist()))
    assert kf == kt, (f"[{fam}] KDEy bandwidth-selected arm does not join 1-to-1 on the same "
                      f"experiment x tree: only-in-fixed {len(kf - kt):,}, only-in-tuned {len(kt - kf):,}")
    ms_rows = msedy[(fam, view)]
    # The new columns must sit on the SAME experiments and trees as the published ones.
    km = set(map(tuple, ms_rows[JOIN].values.tolist()))
    kfx = set(map(tuple, fx[JOIN].values.tolist()))
    assert km <= kfx, (f"[{fam}/{view}] {len(km - kfx):,} ms/edy (experiment x tree) keys are not in "
                       f"the fixed arm — the 40% geometry differs; example {sorted(km - kfx)[:2]}")
    # n_leaves_retained equality, measured on a sample of the canonical arm's raw rows (the cached
    # pickles do not carry the column).  Without it the shared own-tree exclusion is an assumption.
    theirs, nhit, nwant, nfiles = sample_canonical_leaf_values(fam, msedy_floors[(fam, view)].index)
    assert nhit > 0, f"[{fam}/{view}] the leaf sample found no shared experiment x tree"
    mine = msedy_floors[(fam, view)].loc[theirs.index]
    bad = int((mine != theirs).sum())
    print(f"  [{fam}/{view}] n_leaves_retained cross-check vs {ARMS[(fam, 'fixed')]} on {nhit:,} of "
          f"{nwant:,} experiment x tree groups, {nfiles} sampled task files: {bad} disagreements",
          flush=True)
    assert bad == 0, (f"[{fam}/{view}] n_leaves_retained disagrees with the canonical arm on {bad} "
                      f"(experiment x tree) groups — the own-tree exclusion would bite differently")

    field = pd.concat([fx[fx.estimator != "kdey"], tn[tn.estimator == "kdey"], ms_rows],
                      ignore_index=True)
    ests = EST[view]
    field = field[field.estimator.isin(ests)]
    field = field[field.n_classes.gt(2)] if view == "multiclass" else field[field.n_classes.eq(2)]
    assert not set(ests) - set(field.estimator), f"[{fam}/{view}] no rows for {sorted(set(ests) - set(field.estimator))}"
    trials = field[U].drop_duplicates().shape[0]
    g = field.groupby(["dataset", "tree", "estimator"], observed=True).AE.mean()
    cnt = field.groupby(["dataset", "tree", "estimator"], observed=True).AE.size()

    cols = pd.Index([(t, e) for t in TREES for e in ests], dtype=object)
    if fam == "paper":
        lab = pt.ROW_TO_DATASET[view]
        rows = list(lab.values())                                       # published row order
        inv = {d: l for l, d in lab.items()}
    else:
        rows = sorted(field.dataset.unique())
        inv = {d: d[3:] if d.startswith("qp_") else d for d in rows}
    wide = pd.DataFrame([{c: g.get((d, c[0], c[1]), np.nan) for c in cols} for d in rows], index=rows)
    wide.columns = cols
    no_new = [d for d in rows if wide.loc[d, [(t, e) for t in TREES for e in ("edy", "ms")
                                              if (t, e) in cols]].isna().all()]
    if no_new:
        print(f"  !! [{fam}/{view}] datasets with NO edy/ms cell at all: {[inv[d] for d in no_new]}")
    if fam == "paper":
        got = set(wide.dropna(how="all").index)
        assert not (set(rows) - got) and not (got - set(rows)), \
            f"row map and arm disagree: absent={sorted(set(rows) - got)}"
    exc = excluded_datasets()
    dropped = []
    for (fam_, name), label in exc[view].items():
        if fam_ != fam:
            continue
        assert name in wide.index, (
            f"[{fam}/{view}] EXCLUDED_DATASETS names the arm dataset {name!r}, which is not in this "
            f"arm's cells — the exclusion list is stale")
        assert inv.get(name) == label, (
            f"[{fam}/{view}] {name!r} prints as {inv.get(name)!r}, EXCLUDED_DATASETS records {label!r}")
        dropped.append(name)
    if dropped:
        wide = wide.drop(index=dropped)
        print(f"  [{fam}/{view}] duplicate exclusion: dropped {dropped} "
              f"{[inv[d] for d in dropped]} (EXCLUDED_DATASETS in the table builder)")
    banned = {label for (_f, _n), label in exc[view].items()}
    leaked = sorted(banned & {inv.get(d, d) for d in wide.index})
    assert not leaked, f"[{fam}/{view}] excluded duplicate(s) {leaked} still in the cells"
    missing = wide[wide.isna().any(axis=1)]
    wide = wide.dropna(how="all").dropna(axis=0)
    out = wide.rename(index=inv)
    out.index.name = view
    print(f"  [{fam}/{view}] trials={trials:,} datasets={len(out)} "
          f"(dropped for an absent cell: {[inv[d] for d in missing.index]}) "
          f"trials per cell min={cnt.min()} median={int(cnt.median())} max={cnt.max()}", flush=True)
    return out


def cd(k, n):
    """Nemenyi critical difference — the same tabulated q-values the captions quote."""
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


def main():
    os.makedirs(OUT, exist_ok=True)
    canonical, msedy, msedy_floors = {}, {}, {}
    floors_from_cache = {}
    for fam in ("paper", "quapy"):
        for kind in ("fixed", "tuned"):
            canonical[(fam, kind)], fl = read_canonical(fam, kind)
            floors_from_cache[(fam, kind)] = fl      # None when the cached pickle was used
    if any(v is None for v in floors_from_cache.values()):
        print("  note: canonical arms came from read_arm caches (no n_leaves_retained column); the "
              "own-tree exclusion they already applied is re-proven per arm against the msdysedy rows")
    for fam in ("paper", "quapy"):
        for view in ("binary", "multiclass"):
            msedy[(fam, view)], msedy_floors[(fam, view)] = read_msdys(fam, view)

    summary = {"diagrams": {}, "population": {},
               "msdysedy_arms": {f"{a}/{b}": c for (a, b), c in MSDY_ARMS.items()},
               "estimators": EST, "labels": LABEL}
    manifest = []
    for view in ("binary", "multiclass"):
        frames = {fam: build_cells(fam, view, canonical, msedy, msedy_floors)
                  for fam in ("paper", "quapy")}
        pw, qw = frames["paper"], frames["quapy"]
        old = pd.read_csv(LEGACY_CELLS[view], index_col=0) if os.path.exists(LEGACY_CELLS[view]) else None
        if old is not None:
            new = set(pw.index) | set(qw.index)
            same = new == set(old.index)
            print(f"  [{view}] population vs the published cells file: new={len(new)} old={len(old)} "
                  f"identical={same}"
                  + ("" if same else f" only_new={sorted(new - set(old.index))} "
                                     f"only_old={sorted(set(old.index) - new)}"))
            summary["population"][view] = {
                "n_new": len(new), "n_published_cells_file": len(old), "identical_row_set": bool(same),
                "only_new": sorted(new - set(old.index)), "only_old": sorted(set(old.index) - new)}
        merged, n_paper = pd.concat([pw, qw]), len(pw)
        ests, outdir = EST[view], os.path.join(OUT, "cd_diagrams", view)
        os.makedirs(outdir, exist_ok=True)

        flat = merged.copy()
        flat.columns = ["%s/%s" % (TREE_LABEL[t], LABEL[e]) for t, e in merged.columns]
        stat, p_all = friedman_p(flat)
        cd_all = cd(len(flat.columns), len(flat))
        print(f"  [{view} / all blocks] Friedman chi2={stat:.2f} p={p_all:.3g}  N={len(flat)} "
              f"k={len(flat.columns)}  CD={cd_all:.4f}  CD(per-tree k={len(ests)})="
              f"{cd(len(ests), len(flat)):.4f}", flush=True)
        run_friedman_nemenyi(flat, "merged_%s_all_trees" % view, outdir)
        manifest.append(("merged_%s_all_trees" % view, len(flat.columns), len(flat), cd_all))
        summary["diagrams"]["merged_%s_all_trees" % view] = {
            "k": len(flat.columns), "n": len(flat), "cd": cd_all,
            "friedman_chi2": stat, "friedman_p": p_all}
        for t in TREES:
            sub = merged[[c for c in merged.columns if c[0] == t]].copy()
            sub.columns = [LABEL[e] for _, e in sub.columns]
            st, pv = friedman_p(sub)
            print(f"      {TREE_LABEL[t]:5s} chi2={st:.2f} p={pv:.3g}  CD={cd(len(ests), len(sub)):.4f}",
                  flush=True)
            run_friedman_nemenyi(sub, "merged_%s_tree_%s" % (view, t), outdir)
            manifest.append(("merged_%s_tree_%s" % (view, t), len(ests), len(sub), cd(len(ests), len(sub))))
            summary["diagrams"][f"merged_{view}_tree_{t}"] = {
                "k": len(ests), "n": len(sub), "cd": cd(len(ests), len(sub)),
                "friedman_chi2": st, "friedman_p": pv}

        flat2 = merged.copy()
        flat2.columns = ["%s|%s" % c for c in flat2.columns]
        flat2["family"] = ["paper"] * n_paper + ["quapy"] * len(qw)
        flat2.rename_axis(None).to_csv(os.path.join(OUT, "cells_%s_msedy.csv" % view))
        for name, sub in (("paper_only", pw), ("quapy_only", qw)):
            f = sub.copy()
            f.columns = ["%s/%s" % (TREE_LABEL[t], LABEL[e]) for t, e in sub.columns]
            st, pv = friedman_p(f)
            run_friedman_nemenyi(f, "%s_%s" % (view, name), outdir)
            manifest.append(("%s_%s" % (view, name), len(f.columns), len(f), cd(len(f.columns), len(f))))
            summary["diagrams"][f"{view}_{name}"] = {
                "k": len(f.columns), "n": len(f), "cd": cd(len(f.columns), len(f)),
                "friedman_chi2": st, "friedman_p": pv}

    mpath = os.path.join(OUT, "cd_diagrams")
    with open(os.path.join(mpath, "cd_values.csv"), "w") as fh:
        fh.write("label,k,n,cd\n")
        for lab, k, n, v in manifest:
            fh.write("%s,%d,%d,%.6f\n" % (lab, k, n, v))
    summary["cd_values"] = [{"label": l, "k": k, "n": n, "cd": v} for l, k, n, v in manifest]
    with open(os.path.join(OUT, "figure_cells_summary.json"), "w") as fh:
        json.dump(summary, fh, indent=1)
    print("\ncritical differences:")
    for d in summary["cd_values"]:
        print("  %-34s k=%2d N=%3d CD=%.4f" % (d["label"], d["k"], d["n"], d["cd"]))


if __name__ == "__main__":
    main()
