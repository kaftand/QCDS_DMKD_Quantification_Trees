# -- frozen port -------------------------------------------------------------------
# Ported from upstream `create_latex_rank.py` of `quantification_paper` (read-only source tree) for
# the Phase-1 `paper-frozen` baseline of REPRODUCTION_PLAN.md.  This file is generated
# by scripts/port_engine.py: upstream text + ONLY the declared rewrites of that script.
# Source: worktree (untracked, mtime 2026-07-14T20:07:01+00:00)
# Upstream sha256: 2782957c131b19b4b39a9bb24d3d64364e79b37b14f4398c5c2a40f8b2832190
# Ported   sha256: e69db3e255fc25c9414c17e29e5bf1a2aef6fa4ff29d4cc6976dec7082203e72
# Do not hand-edit; extend REWRITES in scripts/port_engine.py instead.
# -----------------------------------------------------------------------------------
import argparse
import os

import pandas as pd
import numpy as np

from leafem.config import DATA_PATH, RESULTS_PATH

DEFAULT_ALGORITHMS = ['acc', 'hdx', 'kdey', 'leaf_em', 'pacc', 'sld', 'sld_ts']
TREE_TYPES = ['gini', 'qcqb', 'qeb']


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        '--algorithms',
        nargs='+',
        default=DEFAULT_ALGORITHMS,
        help='Algorithms to include in the LaTeX table.',
    )
    return parser.parse_args()


# --- 1. Load the CSV ---
df = pd.read_csv(
    os.environ.get('LEAFEM_PIVOT_AE_BINARY', str(RESULTS_PATH / 'pivot_AE_binary.csv')),
    index_col=0,
)
datasets = pd.read_csv(DATA_PATH / 'datasets.csv', sep=';')
dataset_map = dict(zip(datasets['Folder'], datasets['Abbr.']))


def normalize_dataset_label(label):
    label = str(label)
    if label.endswith('_binary'):
        label = label[:-7]
    return dataset_map.get(label, label)


df.index = df.index.map(normalize_dataset_label)
# Convert to MultiIndex columns
df.columns = pd.MultiIndex.from_tuples(
    [tuple(col.split('|')) for col in df.columns],
    names=['tree_type', 'algorithm']
)

# --- 2. Filter to desired algorithms ---
args = parse_args()
desired_algorithms = args.algorithms
tree_types = TREE_TYPES
available_algorithms = [
    a for a in desired_algorithms
    if any((t, a) in df.columns for t in tree_types)
]
missing_algorithms = [a for a in desired_algorithms if a not in available_algorithms]
if missing_algorithms:
    print(f"Skipping unavailable algorithms: {missing_algorithms}")
cols_to_keep = [(t, a) for t in tree_types for a in available_algorithms if (t, a) in df.columns]
df_filtered = df[cols_to_keep]

# --- 2b. Compute ranks ---
# Overall rank: rank across ALL columns (tree x algorithm) per dataset
overall_rank = df_filtered.rank(axis=1, method='average').mean()

# Per-tree rank: within each tree type, rank algorithms per dataset, then mean across datasets
per_tree_rank = pd.Series(index=df_filtered.columns, dtype=float)
for t in tree_types:
    tree_cols = [(t, a) for a in available_algorithms if (t, a) in df_filtered.columns]
    sub = df_filtered[tree_cols]
    ranks = sub.rank(axis=1, method='average').mean()
    for col in tree_cols:
        per_tree_rank[col] = ranks[col]


# --- 3. Generate LaTeX table ---
def generate_latex_table(df, tree_types, algorithms, overall_rank, per_tree_rank):
    n_algs = len(algorithms)
    n_trees = len(tree_types)
    lines = []
    lines.append(r"\begin{table}[htbp]")
    lines.append(r"\centering")
    lines.append(r"\caption{Absolute Error by Dataset, Tree Type, and Algorithm. "
                 r"\textbf{Bold} indicates the lowest value in each row overall. "
                 r"\textit{Italic} indicates the lowest value within each tree type per row. "
                 r"Summary rows report mean rank across datasets (overall) and mean rank within each tree type.}")
    lines.append(r"\label{tab:ae_binary}")
    lines.append(r"\resizebox{\textwidth}{!}{%")
    col_spec = "l|" + "|".join(["c" * n_algs for _ in tree_types])
    lines.append(r"\begin{tabular}{" + col_spec + "}")
    lines.append(r"\toprule")

    # First tier header
    header1_parts = []
    for i, t in enumerate(tree_types):
        sep = "|" if i < n_trees - 1 else ""
        header1_parts.append(r"\multicolumn{" + str(n_algs) + "}{c" + sep + "}{" + t + "}")
    lines.append("& " + " & ".join(header1_parts) + r" \\")

    # Cmidrules
    cmidrules = ""
    for i in range(n_trees):
        start = 2 + i * n_algs
        end = start + n_algs - 1
        cmidrules += r"\cmidrule(lr){" + str(start) + "-" + str(end) + "} "
    lines.append(cmidrules)

    # Second tier header
    header2 = "Dataset"
    for t in tree_types:
        for a in algorithms:
            header2 += " & " + a.replace("_", r"\_")
    header2 += r" \\"
    lines.append(header2)
    lines.append(r"\midrule")

    # Data rows
    for dataset in df.index:
        row_values = df.loc[dataset]
        row_min = row_values.min()
        tree_mins = {}
        for t in tree_types:
            tree_cols = [(t, a) for a in algorithms]
            tree_mins[t] = row_values[tree_cols].min()
        row_str = dataset.replace("_", r"\_")
        for t in tree_types:
            for a in algorithms:
                val = row_values[(t, a)]
                formatted = f"{val:.3f}"
                is_row_min = np.isclose(val, row_min)
                is_tree_min = np.isclose(val, tree_mins[t])
                if is_row_min and is_tree_min:
                    cell = r"\textit{\textbf{" + formatted + "}}"
                elif is_row_min:
                    cell = r"\textbf{" + formatted + "}"
                elif is_tree_min:
                    cell = r"\textit{" + formatted + "}"
                else:
                    cell = formatted
                row_str += " & " + cell
        row_str += r" \\"
        lines.append(row_str)

    # --- Summary rows ---
    lines.append(r"\midrule")

    # Mean Rank (overall): lowest rank overall is bold; lowest within each tree is italic
    overall_min = overall_rank.min()
    overall_tree_mins = {}
    for t in tree_types:
        tcols = [(t, a) for a in algorithms]
        overall_tree_mins[t] = overall_rank[tcols].min()
    row_str = r"Mean Rank"
    for t in tree_types:
        for a in algorithms:
            val = overall_rank[(t, a)]
            formatted = f"{val:.2f}"
            is_row_min = np.isclose(val, overall_min)
            is_tree_min = np.isclose(val, overall_tree_mins[t])
            if is_row_min and is_tree_min:
                cell = r"\textit{\textbf{" + formatted + "}}"
            elif is_row_min:
                cell = r"\textbf{" + formatted + "}"
            elif is_tree_min:
                cell = r"\textit{" + formatted + "}"
            else:
                cell = formatted
            row_str += " & " + cell
    row_str += r" \\"
    lines.append(row_str)

    # Mean Rank (per Tree): rank within tree only; lowest per tree is bold
    per_tree_mins = {}
    for t in tree_types:
        tcols = [(t, a) for a in algorithms]
        per_tree_mins[t] = per_tree_rank[tcols].min()
    row_str = r"Mean Rank (per Tree)"
    for t in tree_types:
        for a in algorithms:
            val = per_tree_rank[(t, a)]
            formatted = f"{val:.2f}"
            is_tree_min = np.isclose(val, per_tree_mins[t])
            if is_tree_min:
                cell = r"\textbf{" + formatted + "}"
            else:
                cell = formatted
            row_str += " & " + cell
    row_str += r" \\"
    lines.append(row_str)

    lines.append(r"\bottomrule")
    lines.append(r"\end{tabular}}")
    lines.append(r"\end{table}")
    return "\n".join(lines)


# --- 4. Generate and save ---
latex_output = generate_latex_table(df_filtered, tree_types, available_algorithms, overall_rank, per_tree_rank)
print(latex_output)
with open(RESULTS_PATH / 'tables' / 'table_output_adj.tex', 'w') as f:
    f.write(latex_output)