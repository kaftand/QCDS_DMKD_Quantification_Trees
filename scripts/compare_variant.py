"""Compare a fit-time-degeneracy arm against the frozen make-then-prune arm, cell by cell.

The two arms share the manifest, the registry, the seeds and the estimators, so every cell pairs exactly
and the comparison is paired rather than a comparison of two means.  Keys come from the repo's own
JOIN_KEY (tests/unit/test_row_schema.py), not from a guess about which columns identify a cell.

Three readings are reported, because the first alone has been misleading at every previous point of this
project:

  1. overall paired AE, with win/loss counts and a sign test -- the number anyone asks for first, and
     the one a 3-split probe can fake;
  2. the mechanism: leaves retained and total-collapse rate (n_leaves_retained == 1), which is what the
     criterion actually operates on.  If the effect and the mechanism disagree, the honest conclusion is
     about the mechanism, not about the metric;
  3. the collapse-restricted subset: cells where the frozen arm's tree collapsed to a single leaf.  That
     is the population the criterion exists for.  An improvement that appears there but not overall is
     still a real result, and an improvement that appears overall but not there is suspect.

    python scripts/compare_variant.py --variant results/raw/variant_s1_2026-11-06 --support 1
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from md_table_check import assert_markdown_tables  # noqa: E402  (its docstring: the 982dc13 bug)

JOIN_KEY = ["dataset", "seed", "dt_ratio", "train_distribution", "test_distribution",
            "tree", "estimator", "min_calibration_samples"]


def load(d: Path, tree: str | None = "gini") -> pd.DataFrame:
    files = sorted(d.glob("*.csv"))
    if not files:
        raise SystemExit(f"no CSVs under {d}")
    frames = []
    for f in files:
        try:
            frames.append(pd.read_csv(f))
        except Exception as exc:                                  # noqa: BLE001
            print(f"  skipped unreadable {f.name}: {type(exc).__name__}")
    df = pd.concat(frames, ignore_index=True)
    before = len(df)
    df = df.drop_duplicates(subset=JOIN_KEY, keep="first")
    if len(df) != before:
        print(f"  {d.name}: dropped {before - len(df)} duplicate cells (re-run chunks)")
    if tree is not None and "tree" in df.columns:
        df = df[df.tree == tree]
    if "tree_source" in df.columns:
        src = df.tree_source.value_counts().to_dict()
        print(f"  {d.name}: tree_source = {src}")
    return df.set_index(JOIN_KEY).sort_index()


def sign_test(deltas: np.ndarray) -> tuple[int, int, float]:
    """Two-sided sign test, normal approximation with continuity correction.  Exact binomial for small n."""
    wins = int((deltas > 1e-12).sum())          # variant BETTER means smaller AE: see caller
    losses = int((deltas < -1e-12).sum())
    n = wins + losses
    if n == 0:
        return wins, losses, 1.0
    if n <= 60:
        tail = sum(math.comb(n, k) for k in range(0, min(wins, losses) + 1)) / (2.0 ** n)
        p = min(1.0, 2.0 * tail)
    else:
        z = (abs(wins - losses) - 1) / math.sqrt(n)
        p = math.erfc(z / math.sqrt(2.0))
    return wins, losses, p


def block(j: pd.DataFrame, label: str, lines: list[str]) -> None:
    if not len(j):
        lines.append(f"**{label}**: no cells")
        return
    d = j.AE_variant - j.AE_frozen
    better, worse, p = sign_test(-d)            # variant better <=> delta negative
    lines.append(
        f"| {label} | {len(j):>6d} | {j.AE_frozen.mean():.4f} | {j.AE_variant.mean():.4f} "
        f"| {(j.AE_variant.mean() - j.AE_frozen.mean()):+.4f} "
        f"| {np.median(d):+.4f} | {better}/{worse} | {p:.3g} |")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", required=True)
    ap.add_argument("--frozen", default="results/raw/L4_full_2026-10-16")
    ap.add_argument("--support", default="?")
    ap.add_argument("--trees", default="gini")
    ap.add_argument("--out-md", default=None)
    args = ap.parse_args()

    out_md = Path(args.out_md) if args.out_md else Path(args.variant).name + ".md"
    print(f"variant arm: {args.variant}\nfrozen arm: {args.frozen}")
    V = load(Path(args.variant), tree=None)
    F = load(Path(args.frozen), tree=None)
    print(f"variant rows {len(V)} across trees {sorted(V.index.get_level_values('tree').unique())}")
    print(f"frozen  rows {len(F)} across trees {sorted(F.index.get_level_values('tree').unique())}")

    lines: list[str] = [
        f"# Fit-time degeneracy (support={args.support}) vs frozen make-then-prune",
        "",
        f"- variant arm `{args.variant}`: {len(V)} rows; frozen arm `{args.frozen}`: {len(F)} rows",
        "- paired on " + ", ".join(JOIN_KEY) + " (the repo's own JOIN_KEY)",
        "- delta = variant AE − frozen AE, so **negative is the variant doing better**",
        "- win/loss counts and the sign test ignore exact ties",
        "",
        "| cells | n | mean AE frozen | mean AE variant | mean Δ | median Δ | win/loss | sign p |",
        "|---|---|---|---|---|---|---|---|",
    ]

    # Concatenated on the index rather than joined, so the column names say which arm they came from
    # before anything downstream can quietly read the wrong one.
    merged = pd.concat(
        [V[["AE", "n_leaves_retained"]].rename(columns={"AE": "AE_variant",
                                                        "n_leaves_retained": "n_leaves_variant"}),
         F[["AE", "n_leaves_retained"]].rename(columns={"AE": "AE_frozen",
                                                        "n_leaves_retained": "n_leaves_frozen"})],
        axis=1, join="inner")
    j_all = merged.dropna(subset=["AE_variant", "AE_frozen"])

    block(j_all, "all gini cells", lines)
    # Selected by index LEVEL NAME, never by position: the level order is JOIN_KEY's, and reading
    # tree out of position 3 silently returns train_distribution -- which the first run of this script
    # did, printing strata like "tree=[0.1 0.9]" and claiming no cells matched.
    for level, fmt in (("tree", "tree={}"), ("min_calibration_samples", "min_cal={}"),
                       ("estimator", "estimator={}"), ("dt_ratio", "dt_ratio={}")):
        values = sorted(j_all.index.get_level_values(level).unique(), key=str)
        for v in values:
            block(j_all[j_all.index.get_level_values(level) == v], fmt.format(v), lines)

    # ---- mechanism -----------------------------------------------------------------
    lines += ["", "## Mechanism: what the criterion operates on", "",
              "| stratum | mean leaves retained frozen | mean leaves retained variant | collapse-to-1-leaf rate frozen | variant |",
              "|---|---|---|---|---|"]
    for mc in sorted(j_all.index.get_level_values("min_calibration_samples").unique()):
        s = j_all[j_all.index.get_level_values("min_calibration_samples") == mc]
        lines.append(f"| min_cal={mc} | {s.n_leaves_frozen.mean():.2f} | {s.n_leaves_variant.mean():.2f} "
                     f"| {(s.n_leaves_frozen == 1).mean():.3f} | {(s.n_leaves_variant == 1).mean():.3f} |")

    # ---- the population the criterion exists for -------------------------------------
    lines += ["", "## Restricted to cells where the frozen tree collapsed", ""]
    for mc in sorted(j_all.index.get_level_values("min_calibration_samples").unique()):
        s = j_all[(j_all.index.get_level_values("min_calibration_samples") == mc)
                  & (j_all.n_leaves_frozen == 1)]
        if len(s):
            d = s.AE_variant - s.AE_frozen
            b, w, p = sign_test(-d)
            lines.append(f"- min_cal={mc}: {len(s)} collapsed cells, mean AE frozen "
                         f"{s.AE_frozen.mean():.4f} -> variant {s.AE_variant.mean():.4f} "
                         f"({(s.AE_variant.mean() - s.AE_frozen.mean()):+.4f}), win/loss {b}/{w}, sign p {p:.3g}; "
                         f"variant keeps {s.n_leaves_variant.mean():.2f} leaves on average")

    # ---- does tree size explain the sign? ---------------------------------------------
    # The negative overall result has a competing explanation: pruning is not only a degeneracy fix, it
    # is also variance reduction -- a leaf with one calibration row is a leaf whose posterior is noise.
    # If that is what the criterion is giving up, the cost should grow with how many leaves the frozen
    # arm chose to remove.  Binning by the frozen leaf count tests that directly instead of asserting it.
    lines += ["", "## Does the cost track how much the frozen arm pruned?", "",
              "| frozen leaves retained (bin) | n cells | mean Δ AE | median Δ AE | win/loss |",
              "|---|---|---|---|---|"]
    edges = [0, 2, 5, 10, 25, 50, 100, 250, 10 ** 9]
    for mc in sorted(j_all.index.get_level_values("min_calibration_samples").unique()):
        sub = j_all[j_all.index.get_level_values("min_calibration_samples") == mc]
        lines.append(f"| **min_cal={mc}** | | | | |")
        for lo, hi in zip(edges[:-1], edges[1:]):
            b = sub[(sub.n_leaves_frozen > lo) & (sub.n_leaves_frozen <= hi)]
            if not len(b):
                continue
            d = b.AE_variant - b.AE_frozen
            w, l, _ = sign_test(-d)
            lines.append(f"| {lo + 1}-{hi if hi < 10 ** 9 else '+'} | {len(b)} | {d.mean():+.4f} "
                         f"| {np.median(d):+.4f} | {w}/{l} |")

    # ---- is the method ordering preserved? --------------------------------------------
    # A construction change is also a robustness test for the paper's own claim: if leaf_em is the best
    # estimator inside gini, it should be the best estimator inside gini UNDER the new construction too,
    # on the same cells.  Ranked on the paired subset so the two rankings are over identical data.
    lines += ["", "## Method ordering, on the same cells in both arms", "",
              "| estimator | mean AE frozen | rank | mean AE variant | rank | rank change |", "|---|---|---|---|---|---|"]
    tab = j_all.groupby(j_all.index.get_level_values("estimator"))[["AE_frozen", "AE_variant"]].mean()
    tab["rf"] = tab.AE_frozen.rank(); tab["rv"] = tab.AE_variant.rank()
    for est, r in tab.sort_values("rf").iterrows():
        lines.append(f"| {est} | {r.AE_frozen:.4f} | {int(r.rf)} | {r.AE_variant:.4f} | {int(r.rv)} "
                     f"| {int(r.rv - r.rf):+d} |")

    # ---- plurality of per-cell wins ---------------------------------------------------
    # Mean AE says which method is best on average; it says nothing about which method is most often
    # best.  Those orderings disagree here, and the disagreement is the substance of a claim about SLD,
    # so both are printed.  A win is the UNIQUE lowest AE in one cell (same dataset, seed, dt_ratio,
    # train/test distribution, min_cal); cells with an exact tie award no win and are counted separately,
    # because ranking by idxmin with ties would silently hand them to whichever estimator sorts first.
    # NOTE: this is gini only, like the whole report -- the CQB arms are not in these CSVs, and the
    # published SLD-on-CQB result is a CQB result.
    kcols = ["dataset", "seed", "dt_ratio", "train_distribution", "test_distribution",
             "min_calibration_samples"]
    lines += ["", "## Plurality of per-cell wins (unique lowest AE)", "",
              "| estimator | wins frozen | rank | wins variant | rank | rank change |", "|---|---|---|---|---|---|"]
    w_f = j_all.reset_index().pivot_table(index=kcols, columns="estimator", values="AE_frozen",
                                          observed=True)
    w_v = j_all.reset_index().pivot_table(index=kcols, columns="estimator", values="AE_variant", observed=True)
    def wins(w):
        mn = w.min(axis=1); n_at_min = w.eq(mn, axis=0).sum(axis=1)
        return w[n_at_min == 1].idxmin(axis=1).value_counts(), int((n_at_min > 1).sum())
    (wf, n_tie_f), (wv, n_tie_v) = wins(w_f), wins(w_v)
    rf = wf.rank(ascending=False).astype(int); rv = wv.rank(ascending=False).astype(int)
    for est in sorted(wf.index):
        lines.append(f"| {est} | {int(wf.get(est,0))} | {int(rf.get(est,0))} | {int(wv.get(est,0))} "
                     f"| {int(rv.get(est,0))} | {int(rf.get(est,0)) - int(rv.get(est,0)):+d} |")
    lines += ["", "A cell's minimum can be shared exactly by several estimators (degenerate trees make "
                  "identical predictions); those cells award no win and are counted below instead of "
                  "being given to whichever estimator sorts first.", "",
                  f"Tie cells awarding no win -- frozen arm: {n_tie_f}, variant arm: {n_tie_v} "
                  f"(of {len(w_f)} cells each)."]

    # ---- per dataset -----------------------------------------------------------------
    per = j_all.reset_index().groupby("dataset").agg(
        n=("AE_frozen", "size"), ae_frozen=("AE_frozen", "mean"), ae_variant=("AE_variant", "mean"))
    per["delta"] = per.ae_variant - per.ae_frozen
    wins = j_all.reset_index().assign(win=lambda d: (d.AE_frozen - d.AE_variant) > 1e-12,
                                      loss=lambda d: (d.AE_frozen - d.AE_variant) < -1e-12)\
        .groupby("dataset")[["win", "loss"]].sum()
    per = per.join(wins)
    per = per.sort_values("delta")
    per.round(4).to_csv(out_md.with_suffix(".by_dataset.csv"))
    lines += ["", f"Per-dataset table: `{out_md.with_suffix('.by_dataset.csv').name}` "
                  f"({(per.delta < -1e-12).sum()} datasets better under the variant, "
                  f"{(per.delta > 1e-12).sum()} worse, "
                  f"{(per.delta.abs() <= 1e-12).sum()} identical)", ""]

    text = "\n".join(lines) + "\n"
    # These tables came out well-formed, but the reproduce_paper_tables separator bug
    # (982dc13: delimiter row one cell short of the header, so GFM rendered paragraphs)
    # is one edit away in this generator too — so the check runs on every emit.
    assert_markdown_tables(text, str(out_md))
    Path(out_md).write_text(text)
    print(f"\nwrote {out_md}")
    print("\n".join(lines[:40]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
