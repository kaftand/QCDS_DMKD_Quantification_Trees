# -- frozen port -------------------------------------------------------------------
# Ported from upstream `schumacher_stats.py` of `quantification_paper` (read-only source tree) for
# the Phase-1 `paper-frozen` baseline of REPRODUCTION_PLAN.md.  This file is generated
# by scripts/port_engine.py: upstream text + ONLY the declared rewrites of that script.
# Source: worktree (untracked, mtime 2026-06-13T00:25:23+00:00)
# Upstream sha256: 9d335d97cb2f44bc8f3865d3a0b1d4652f4b13702b2e6a0cfdc9aa118c4f78e4
# Ported   sha256: 9d335d97cb2f44bc8f3865d3a0b1d4652f4b13702b2e6a0cfdc9aa118c4f78e4
# Do not hand-edit; extend REWRITES in scripts/port_engine.py instead.
# -----------------------------------------------------------------------------------
"""
Schumacher-style statistical analysis of quantification methods.

Performs:
  1. Friedman omnibus test on per-dataset ranks.
  2. Nemenyi post-hoc pairwise comparisons.
  3. Critical Difference (CD) computation at alpha=0.05.
  4. CD diagrams (if Orange is available).

Two configurations:
  A) Across ALL methods (tree x algorithm combinations).
  B) Per tree type, comparing algorithms only.
"""

import argparse
import os
import numpy as np
import pandas as pd
from scipy.stats import friedmanchisquare, rankdata
import scikit_posthocs as sp
import matplotlib.pyplot as plt

# Optional: Orange is the cleanest way to draw Schumacher-style CD diagrams
try:
    import Orange
    HAS_ORANGE = True
except ImportError:
    HAS_ORANGE = False

ALPHA = 0.05
TREE_TYPES = ['gini', 'qcqb', 'qeb']


# ---------------------------------------------------------------------------
# Critical Difference for the Nemenyi test
# ---------------------------------------------------------------------------
# Studentized range statistic q_alpha at alpha=0.05 (infinite df), divided by sqrt(2),
# as used in Demsar (2006) / Schumacher et al. for the Nemenyi CD.
# Indexed by number of methods k (k>=2).
NEMENYI_Q_05 = {
    2: 1.960, 3: 2.343, 4: 2.569, 5: 2.728, 6: 2.850, 7: 2.949, 8: 3.031,
    9: 3.102, 10: 3.164, 11: 3.219, 12: 3.268, 13: 3.313, 14: 3.354, 15: 3.391,
    16: 3.426, 17: 3.458, 18: 3.489, 19: 3.517, 20: 3.544, 21: 3.569, 22: 3.593,
    23: 3.616, 24: 3.637, 25: 3.658, 26: 3.678, 27: 3.696, 28: 3.714, 29: 3.732,
    30: 3.749,
}


def critical_difference(k, n, alpha=0.05):
    """Compute Nemenyi critical difference. Lower-rank-better convention."""
    if alpha != 0.05:
        raise ValueError("Only alpha=0.05 q-values are tabulated here.")
    if k not in NEMENYI_Q_05:
        raise ValueError(f"No tabulated q value for k={k}.")
    q = NEMENYI_Q_05[k]
    return q * np.sqrt(k * (k + 1) / (6.0 * n))


# ---------------------------------------------------------------------------
# Core analysis
# ---------------------------------------------------------------------------
def run_friedman_nemenyi(error_df, label, outdir):
    """
    error_df: rows = datasets, columns = methods. Lower is better.
    """
    print("\n" + "=" * 78)
    print(f"  Analysis: {label}")
    print("=" * 78)

    methods = list(error_df.columns)
    k = len(methods)
    n = len(error_df)
    print(f"Methods (k) = {k}, Datasets (N) = {n}")

    # --- Friedman test ---
    stat, pval = friedmanchisquare(*[error_df[c].values for c in methods])
    print(f"\nFriedman chi^2 = {stat:.4f}, p = {pval:.4g}")
    if pval < ALPHA:
        print(f"  -> Reject H0 at alpha={ALPHA}: methods differ significantly.")
    else:
        print(f"  -> Fail to reject H0 at alpha={ALPHA}: no significant difference.")

    # --- Mean ranks (rank 1 = lowest error) ---
    ranks = error_df.apply(lambda row: rankdata(row.values, method='average'),
                           axis=1, result_type='expand')
    ranks.columns = methods
    mean_ranks = ranks.mean().sort_values()
    print("\nMean ranks (lower = better):")
    for m, r in mean_ranks.items():
        print(f"  {m:30s} {r:6.3f}")

    # --- Nemenyi post-hoc ---
    nemenyi = sp.posthoc_nemenyi_friedman(error_df.values)
    nemenyi.index = methods
    nemenyi.columns = methods

    # --- Critical Difference ---
    cd = critical_difference(k, n, alpha=ALPHA)
    print(f"\nCritical Difference (Nemenyi, alpha={ALPHA}) = {cd:.4f}")
    print("Pairs whose mean-rank difference exceeds CD are significantly different.")

    # --- Save outputs ---
    safe_label = label.replace(" ", "_").replace("/", "_")
    os.makedirs(outdir, exist_ok=True)

    mean_ranks.to_csv(os.path.join(outdir, f"mean_ranks_{safe_label}.csv"),
                      header=['mean_rank'])
    nemenyi.to_csv(os.path.join(outdir, f"nemenyi_pvalues_{safe_label}.csv"))

    # Pairwise rank-difference table with significance flag
    diff_records = []
    mr = mean_ranks.to_dict()
    for i, mi in enumerate(methods):
        for mj in methods[i + 1:]:
            d = abs(mr[mi] - mr[mj])
            diff_records.append({
                'method_1': mi,
                'method_2': mj,
                'rank_diff': d,
                'exceeds_CD': d > cd,
                'nemenyi_p': nemenyi.loc[mi, mj],
                'nemenyi_sig': nemenyi.loc[mi, mj] < ALPHA,
            })
    diffs = pd.DataFrame(diff_records).sort_values('rank_diff', ascending=False)
    diffs.to_csv(os.path.join(outdir, f"pairwise_diffs_{safe_label}.csv"), index=False)

    # --- CD diagram ---
    if HAS_ORANGE:
        try:
            names = list(mean_ranks.index)
            avranks = list(mean_ranks.values)
            Orange.evaluation.graph_ranks(avranks, names, cd=cd,
                                          width=8, textspace=2.0,
                                          reverse=False)
            plt.title(f"CD diagram: {label}\n(CD = {cd:.3f}, alpha={ALPHA})")
            fig_path = os.path.join(outdir, f"cd_diagram_{safe_label}.pdf")
            plt.savefig(fig_path, bbox_inches='tight')
            plt.close()
            print(f"\nSaved CD diagram -> {fig_path}")
        except Exception as e:
            print(f"\n[Warning] Could not draw CD diagram via Orange: {e}")
    else:
        print("\n[Note] Install `Orange3` to render CD diagrams "
              "(pip install Orange3).")

    # --- Nemenyi heatmap (always, as a fallback visualization) ---
    fig, ax = plt.subplots(figsize=(0.5 * k + 2, 0.5 * k + 1))
    sp.sign_plot(nemenyi, ax=ax)
    ax.set_title(f"Nemenyi p-values: {label}")
    fig_path = os.path.join(outdir, f"nemenyi_heatmap_{safe_label}.pdf")
    plt.savefig(fig_path, bbox_inches='tight')
    plt.close()
    print(f"Saved Nemenyi heatmap -> {fig_path}")

    return {
        'friedman_stat': stat,
        'friedman_p': pval,
        'mean_ranks': mean_ranks,
        'nemenyi': nemenyi,
        'cd': cd,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True,
                   help='CSV with rows=datasets, columns like "tree|algorithm".')
    p.add_argument('--outdir', default='schumacher_stats',
                   help='Output directory for tables/plots.')
    return p.parse_args()


def main():
    args = parse_args()
    df = pd.read_csv(args.input, index_col=0)
    print(df)

    # ---- Configuration A: across ALL methods ----
    run_friedman_nemenyi(df, label="all_methods", outdir=args.outdir)

    # ---- Configuration B: per tree type ----
    # Parse "tree|algorithm" headers
    parsed = [tuple(c.split('|')) for c in df.columns]
    col_index = pd.MultiIndex.from_tuples(parsed, names=['tree', 'algorithm'])
    df_mi = df.copy()
    df_mi.columns = col_index

    for tree in TREE_TYPES:
        if tree not in df_mi.columns.get_level_values('tree'):
            print(f"\n[Skip] Tree type '{tree}' not in data.")
            continue
        sub = df_mi.xs(tree, axis=1, level='tree')
        run_friedman_nemenyi(sub, label=f"tree_{tree}", outdir=args.outdir)

    print("\nDone.")


if __name__ == '__main__':
    main()