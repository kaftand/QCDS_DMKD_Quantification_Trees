# -- frozen port -------------------------------------------------------------------
# Ported from upstream `analysis.py` of `quantification_paper` (read-only source tree) for
# the Phase-1 `paper-frozen` baseline of REPRODUCTION_PLAN.md.  This file is generated
# by scripts/port_engine.py: upstream text + ONLY the declared rewrites of that script.
# Source: worktree (untracked, mtime 2026-07-14T17:12:19+00:00)
# Upstream sha256: 2f4454653516f9f83a0ece259b17c92120db2bc13ec04f648594fab68f8f1381
# Ported   sha256: 5fbd63ea413bdc9b8dff5740f2fc39fc3f2fe0bce1fd63f37e23960fd8dc27b9
# Do not hand-edit; extend REWRITES in scripts/port_engine.py instead.
# -----------------------------------------------------------------------------------
import argparse
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import scienceplots

from leafem.config import DATA_PATH, RAW_RESULT_FILES_PATH, RESULTS_PATH

try:  # port rewrite: an unavailable style must not break aggregation (headless CI)
    plt.style.use('science')
    # port rewrite: scienceplots turns on text.usetex, so every savefig()
    # shells out to `latex` — absent on compute nodes, where the L3 replay
    # runs.  Figures are a rendering concern, never a number.
    plt.rcParams['text.usetex'] = False
except (OSError, ValueError) as _exc:  # pragma: no cover
    warnings.warn(f"science style unavailable ({_exc}); using matplotlib defaults")

DEFAULT_RAW_PATH = str(RAW_RESULT_FILES_PATH)
# Module global on purpose: the provenance audit and the L3 ladder point the whole
# aggregation at another directory by rebinding this, never by editing the code.
RESULTS_DIR = RESULTS_PATH
DATA_INDEX_PATH = DATA_PATH / 'data_index.csv'


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--raw-path",
        type=str,
        default=DEFAULT_RAW_PATH,
        help="Path to one directory with raw result CSV files.",
    )
    parser.add_argument(
        "--drop-lr",
        action="store_true",
        help="Exclude lr models from summaries and plots (default: off)",
    )

    parser.add_argument(
        "--drop-degen",
        action="store_true",
        help="Exclude degen models from summaries and plots (default: off)",
    )
    parser.add_argument(
        "--impute-degen",
        action="store_true",
        help="Impute degenerate models with their non-degenerate counterparts (default: off)",
    )
    return parser.parse_args()


def parse_positive_prevalence(value):
    if pd.isna(value):
        return np.nan

    text = str(value).strip().strip("[]")
    if not text:
        return np.nan

    if ";" in text:
        parts = [p.strip() for p in text.split(";") if p.strip()]
    else:
        parts = [p.strip() for p in text.replace(",", " ").split() if p.strip()]

    if not parts:
        return np.nan

    try:
        return float(parts[-1])
    except ValueError:
        return np.nan


def cat_results(raw_path):
    files = sorted(Path(raw_path).glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"No CSV files found in raw path: {raw_path}")

    results_df = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)
    results_df = results_df[results_df['tree'] != "qeb"]
    results_df = results_df[results_df['tree'] != "qcqb"]
    results_df.to_csv(RESULTS_DIR / "cat_results.csv", index=False)

def load_results(raw_path):
    files = sorted(Path(raw_path).glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"No CSV files found in raw path: {raw_path}")

    results_df = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)

    data_index = pd.read_csv(DATA_INDEX_PATH, sep=";")
    data_index = data_index.loc[:, ["dataset", "classes"]].drop_duplicates()
    data_index["mode"] = np.where(data_index["classes"] == 2, "binary", "multiclass")

    return results_df.merge(data_index[["dataset", "mode"]], on="dataset", how="left")


def write_outputs(results, mode_name=None):
    results['degenerate'] = results['n_leaves_retained'] == 1
    if mode_name is None:
        mode_results = results.drop(columns=['mode'])
        suffix = ""
    else:
        mode_results = results[results['mode'] == mode_name].drop(columns=['mode'])
        suffix = f"_{mode_name}"

    degenerate_count = mode_results.groupby(['dt_ratio','train_distribution']).degenerate.mean()
    print(degenerate_count)
    summary = mode_results\
        .groupby(['dataset', 'tree', 'estimator', 'min_calibration_samples'])\
        .AE.mean().reset_index(drop=False).\
        sort_values('AE')

    summary.to_csv(RESULTS_DIR / f'summary{suffix}.csv', index=False)

    # Pivoted tables: put tree|estimator combinations in columns for AE and NKLD
    try:
        ae_pivot = (
            mode_results
            .groupby(['dataset', 'tree', 'estimator'], as_index=False)['AE']
            .mean()
        )
        ae_pivot['combo'] = ae_pivot['tree'].astype(str) + '|' + ae_pivot['estimator'].astype(str)
        ae_table = ae_pivot.pivot(index='dataset', columns='combo', values='AE')
        #ae_mean = ae_table.mean()
        #print(ae_table)
        #ae_mean['dataset'] = 'Average'
        
        #ae_ranked = ae_table.rank(axis=1, method='average')
        #ae_ranked['dataset'] = 'Average Rank'
        #ae_cat = pd.concat([ae_table, ae_ranked], axis=0)
        ae_table.to_csv(RESULTS_DIR / f'pivot_AE{suffix}.csv')
    except Exception:
        pass

    try:
        nkld_pivot = (
            mode_results
            .groupby(['dataset', 'tree', 'estimator'], as_index=False)['NKLD']
            .mean()
        )
        nkld_pivot['combo'] = nkld_pivot['tree'].astype(str) + '|' + nkld_pivot['estimator'].astype(str)
        nkld_table = nkld_pivot.pivot(index='dataset', columns='combo', values='NKLD')
        nkld_table.to_csv(RESULTS_DIR / f'pivot_NKLD{suffix}.csv')
    except Exception:
        pass

    summary['rank'] = summary.groupby('dataset')['AE'].rank(method='average', ascending=True)

    summary\
        .groupby(['tree', 'estimator', 'min_calibration_samples'])['rank']\
        .mean().reset_index(drop=False).\
        sort_values('rank')\
        .to_csv(RESULTS_DIR / f'average_rank{suffix}.csv', index=False)

    best_by_combo = summary.groupby(['dataset', 'tree', 'estimator'], as_index=False)['AE'].min()
    winning_combos = best_by_combo[best_by_combo['AE'] == best_by_combo.groupby('dataset')['AE'].transform('min')]

    win_matrix = winning_combos.assign(win=1).pivot_table(
        index='tree',
        columns='estimator',
        values='win',
        aggfunc='sum',
        fill_value=0,
    )

    tree_order = sorted(mode_results['tree'].dropna().unique())
    estimator_order = sorted(mode_results['estimator'].dropna().unique())
    win_matrix = win_matrix.reindex(index=tree_order, columns=estimator_order, fill_value=0)
    win_matrix.to_csv(RESULTS_DIR / f'win_matrix{suffix}.csv')


def plot_binary_prevalence(results):
    binary = results[results["mode"] == "binary"].copy()
    if binary.empty:
        return

    if "min_calibration_samples" in binary.columns:
        binary = binary[binary["min_calibration_samples"] != 1].copy()

    if "estimator" in binary.columns:
        binary = binary[~binary["estimator"].isin(["lr", "qeb", "leaf_em_dynamic_pruning"])].copy()

    if binary.empty:
        return

    required = {"true_prevalence", "pred_prevalence", "train_distribution"}
    missing = required - set(binary.columns)
    if missing:
        raise KeyError(f"Missing required columns for plotting: {sorted(missing)}")

    binary["actual_pos_prevalence"] = binary["true_prevalence"].map(parse_positive_prevalence)
    binary["pred_pos_prevalence"] = binary["pred_prevalence"].map(parse_positive_prevalence)
    binary["train_pos_prevalence"] = binary["train_distribution"].map(parse_positive_prevalence)
    binary["test_pos_prevalence"] = binary["test_distribution"].map(parse_positive_prevalence)
    binary = binary.dropna(subset=["actual_pos_prevalence", "pred_pos_prevalence", "train_pos_prevalence"])

    unique_test_distributions = sorted(binary["test_distribution"].dropna().astype(str).unique())
    print(f"Unique test_distributions ({len(unique_test_distributions)}): {unique_test_distributions}")

    if binary.empty:
        return

    plots_dir = RESULTS_DIR / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    def aggregate_pair_lines(df, logit_space=True):
        df = df.copy()
        if logit_space:
            epsilon = 1e-6
            df["actual_pos_prevalence"] = np.log(
                df["actual_pos_prevalence"].clip(epsilon, 1 - epsilon)
                / (1 - df["actual_pos_prevalence"].clip(epsilon, 1 - epsilon))
            )
            df["pred_pos_prevalence"] = np.log(
                df["pred_pos_prevalence"].clip(epsilon, 1 - epsilon)
                / (1 - df["pred_pos_prevalence"].clip(epsilon, 1 - epsilon))
            )

        result = (
            df.groupby(["tree", "estimator", "test_distribution"], as_index=False)
            .agg(
                actual_pos_prevalence=("actual_pos_prevalence", "mean"),
                pred_pos_prevalence=("pred_pos_prevalence", "mean"),
            )
            .sort_values(["tree", "estimator", "actual_pos_prevalence"])
        )

        if logit_space:
            result["actual_pos_prevalence"] = 1 / (1 + np.exp(-result["actual_pos_prevalence"]))
            result["pred_pos_prevalence"] = 1 / (1 + np.exp(-result["pred_pos_prevalence"]))

        return result

    def draw_pair_lines(ax, df, include_legend=False):
        line_data = aggregate_pair_lines(df)
        pairs = line_data[["tree", "estimator"]].drop_duplicates().sort_values(["tree", "estimator"])
        trees = list(pairs["tree"].drop_duplicates())
        estimators = list(pairs["estimator"].drop_duplicates())
        tree_styles = {tree: style for tree, style in zip(trees, ["-",  ":", "-.", "--"] * ((len(trees) + 3) // 4))}
        tree_markers = {tree: marker for tree, marker in zip(trees, ["o", "s", "D", "^"] * ((len(trees) + 3) // 3))}
        color_cycle = plt.get_cmap("tab20").colors
        color_cycle = ["#c8c8c8", "#f0c571","#59a89c","#0b81a2","#e25759","#9d2c00","#7E4794","#36b700"]
        estimator_colors = {
            estimator: color_cycle[i % len(color_cycle)]
            for i, estimator in enumerate(estimators)
        }

        for _, pair in pairs.iterrows():
            tree_name = pair["tree"]
            estimator_name = pair["estimator"]
            series = line_data[(line_data["tree"] == tree_name) & (line_data["estimator"] == estimator_name)]
            ax.plot(
                series["actual_pos_prevalence"],
                series["pred_pos_prevalence"],
                linewidth=1.0,
                alpha=0.85,
                label=f"{tree_name} | {estimator_name}",
                marker=tree_markers[tree_name],
                markerfacecolor='none',
                linestyle=tree_styles[tree_name],
                color=estimator_colors[estimator_name],
            )

        ax.plot([0, 1], [0, 1], "--", color="black", linewidth=1)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_xlabel("Actual positive prevalence")
        ax.set_ylabel("Predicted positive prevalence")

        if include_legend:
            ax.legend(loc="center left", bbox_to_anchor=(1.02, 0.5), fontsize=7, frameon=False)

    # Aggregated over all stratifiers.
    fig, ax = plt.subplots(figsize=(7, 3.5))
    draw_pair_lines(ax, binary, include_legend=True)
    ax.set_title("Binary Predicted vs Actual (Aggregated)")
    fig.tight_layout(rect=[0, 0, 0.82, 1])
    fig.savefig(plots_dir / "binary_predicted_vs_actual_aggregated.png", dpi=300)
    plt.close(fig)

    # Stratified by training positive prevalence.
    grouped = binary.copy()
    grouped["train_pos_prevalence"] = grouped["train_pos_prevalence"].round(3)
    levels = sorted(grouped["train_pos_prevalence"].unique())

    if not levels:
        return

    n_panels = len(levels)
    n_cols = min(4, n_panels)
    n_rows = int(np.ceil(n_panels / n_cols))
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(4.5 * n_cols, 4.2 * n_rows), squeeze=False)
    flat_axes = axes.ravel()

    for i, level in enumerate(levels):
        ax = flat_axes[i]
        panel = grouped[grouped["train_pos_prevalence"] == level]
        draw_pair_lines(ax, panel, include_legend=False)
        ax.set_title(f"Train prevalence={level:.3f} (n={len(panel)})")

    for j in range(n_panels, len(flat_axes)):
        flat_axes[j].axis("off")

    fig.suptitle("Binary Predicted vs Actual by Training Prevalence", y=1.01)
    fig.tight_layout()
    fig.savefig(plots_dir / "binary_predicted_vs_actual_by_train_prevalence.png", dpi=200)
    plt.close(fig)

    # Third figure: one panel per tree type (estimator-colored lines)
    trees = sorted(binary['tree'].dropna().unique())
    if trees:
        n_trees = len(trees)
        n_cols = min(3, n_trees)
        n_rows = int(np.ceil(n_trees / n_cols))
        fig, axes = plt.subplots(n_rows, n_cols, figsize=(5 * n_cols, 4 * n_rows), squeeze=False)
        flat_axes = axes.ravel()

        for i, tree in enumerate(trees):
            ax = flat_axes[i]
            df_tree = binary[binary['tree'] == tree]
            draw_pair_lines(ax, df_tree, include_legend=False)
            ax.set_title(f"{tree.replace("gini", "Gini").\
                                replace("qeb","CEB").\
                                replace("qcqb","CQB")}")
            if i > 0:
                ax.ylabel.set_visible(False)
            if i != 1:
                ax.xlabel.set_visible(False)

        for j in range(n_trees, len(flat_axes)):
            flat_axes[j].axis('off')

        fig.suptitle('Binary Predicted vs Actual — Panels by Tree', y=1.01)
        fig.tight_layout()
        fig.savefig(plots_dir / 'binary_predicted_vs_actual_by_tree_panels.png', dpi=300)
        plt.close(fig)


def main():
    args = parse_args()
    results = load_results(args.raw_path)

    # Always exclude rows with min_calibration_samples == 1 from all outputs
    if 'min_calibration_samples' in results.columns:
        results = results[results['min_calibration_samples'] != 1].copy()

    # Optionally remove logistic-regression (lr) models from downstream outputs
    if getattr(args, 'drop_lr', False):
        mask = pd.Series(False, index=results.index)
        if 'estimator' in results.columns:
            mask = mask | (results['estimator'] == 'lr')
        if 'tree' in results.columns:
            mask = mask | (results['tree'] == 'lr')
        if mask.any():
            results = results[~mask].copy()

    print(f"n rows: {len(results)}")
    if getattr(args, 'drop_degen', False):
        mask = pd.Series(False, index=results.index)
        results['degenerate'] = results['n_leaves_retained'] == 1

        degen_trial = results.groupby(["dataset", "seed", "n_classes", "dt_ratio", "train_distribution", "test_distribution"])['degenerate'].any()
        degen_weight = degen_trial.reset_index(drop=False).groupby(["dataset", "n_classes", "dt_ratio", "train_distribution", "test_distribution"]).mean()
        degen_tree = results.\
            groupby(["dataset", "seed", "n_classes", "dt_ratio", "train_distribution", "test_distribution","tree"])\
            ['degenerate'].\
            any().reset_index(drop=False).\
            groupby(["tree"])\
            ['degenerate'].\
            mean().reset_index(drop=False)
        print(degen_trial.head())
        results.join(degen_trial, 
            on=["dataset", "seed", "n_classes", "dt_ratio", "train_distribution", "test_distribution"],  
            rsuffix="_trial", how="left")
        print(results.columns)
        degen_tree.set_index("tree", inplace=True)
        degen_tree.loc['all', 'degenerate'] = results['degenerate'].mean()
        degen_tree.to_csv(RESULTS_DIR / "degenerate_by_tree.csv", index=True)

        trial_cols = [
            "dataset", "seed", "n_classes", "dt_ratio",
            "train_distribution", "test_distribution"
        ]

        # Percent of trials degenerate for each tree
        degen_tree = (
            results
            .groupby(trial_cols + ["tree"])["degenerate"]
            .any()
            .reset_index()
            .groupby("tree")["degenerate"]
            .mean()
            .reset_index()
        )

        # Percent of trials where any tree is degenerate
        degen_any = (
            results
            .groupby(trial_cols)["degenerate"]
            .any()
            .mean()
        )

        degen_tree = degen_tree.set_index("tree")
        degen_tree.loc["any", "degenerate"] = degen_any
        degen_tree = degen_tree.reset_index()

        print(degen_tree)
        degen_tree.to_csv(RESULTS_DIR / "degenerate_by_tree_v2.csv", index=False)
        results = results[~results['degenerate']].copy()
        #if 'dt_ratio' in results.columns:
            #mask = mask | (results['dt_ratio'] == '0.1/0.9')
            #mask = mask | (results['train_distribution'] == '[0.95 0.05]')
        if mask.any():
            results = results[~mask].copy()

    if getattr(args, 'impute_degen', False):
        def parse_vec(s):
            return np.array([float(x) for x in str(s).split(';')])

        # parse vectors
        results['actual_vec'] = results['true_prevalence'].apply(parse_vec)
        results['pred_vec'] = results['pred_prevalence'].apply(parse_vec)

        # replace pred with uniform when n_leaves_retained == 1
        results['pred_vec_adjusted'] = results.apply(
            lambda r: np.repeat(1 / r['n_classes'], r['n_classes'])
            if r['n_leaves_retained'] == 1 else r['pred_vec'],
            axis=1
        )

        # recompute AE
        results['AE'] = results.apply(
            lambda r: np.abs(r['pred_vec_adjusted'] - r['actual_vec']).sum(),
            axis=1
        )

    print(f"n rows: {len(results)}")

    write_outputs(results)
    for mode_name in ["binary", "multiclass"]:
        write_outputs(results, mode_name)

    plot_binary_prevalence(results)


if __name__ == "__main__":
    main()
