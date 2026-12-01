"""Who is the best algorithm on each dataset — the count behind the bold cells of the AE tables.

"Best on a dataset" means the row minimum of the table that dataset appears in, judged with the same
1e-12 tolerance scripts/build_merged_paper_tables.py uses to decide which cells to set in \\textbf, so
this counts exactly the bold marks a reader sees: across all three trees for the wide tables, within
one tree for ae_<view>_<population>_<tree>.tex.  Rows where two algorithms tie at the minimum are
counted for both, and the tie census is printed so the double count is visible rather than hidden.

Reads results/_scratch/ae_<view>_merged_cells.csv, the same file both the wide tables and
scripts/make_per_tree_tables.py build from — nothing is recomputed from the raw arms here.

The second block answers the sharper question: which single (tree, algorithm) column wins the most
datasets.  A column wins a dataset when it holds the row minimum, which is the wide table's bold cell,
so 37 for Gini×Leaf EM in the merged binary view means 37 of the 66 rows are bolded in that column.
The last line gives the other reading — the winner inside one tree's own nine (seven) columns, which is
what scripts/make_per_tree_tables.py bolds — because the two answers differ and a table that bolds
per-tree cannot be quoted for the whole-row claim.

    env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV .venv/bin/python scripts/count_best_per_dataset.py
"""
import pandas as pd

TOL = 1e-12                     # the "best in row" tolerance of the table builder
TREES = ["gini", "qcqb", "qeb"]
TREE_LABEL = {"gini": "Gini", "qcqb": "CQB", "qeb": "CEB"}
EST_LABEL = {"acc": "ACC", "edy": "EDy", "hdx": "HDy", "kdey": "KDEy", "leaf_em": "Leaf EM",
             "ms": "MS", "pacc": "PACC", "sld": "SLD", "sld_ts": "SLD (TS)"}

for view in ("binary", "multiclass"):
    d = pd.read_csv(f"results/_scratch/ae_{view}_merged_cells.csv", index_col=0)
    fam, cols = d["family"], [c for c in d.columns if "|" in c]
    d = d[cols]
    hit = d[cols].sub(d[cols].min(axis=1), axis=0).abs().le(TOL)
    print(f"=== {view}: datasets with n algorithms tied at the row minimum -> "
          f"{dict(hit.sum(axis=1).value_counts().sort_index())}")
    for pop, mask in (("paper", fam == "paper"), ("quapy", fam == "quapy"),
                      ("merged", pd.Series(True, index=d.index))):
        h = hit[mask]
        tally = {}
        for c in cols:
            n = int(h[c].sum())
            if n:
                tally[c.split("|")[1]] = tally.get(c.split("|")[1], 0) + n
        line = "best across all trees: " + ", ".join(f"{k} {v}"
                                                     for k, v in sorted(tally.items(), key=lambda kv: -kv[1]))
        per_tree = []
        for t in TREES:
            cs = [c for c in cols if c.startswith(t + "|")]
            ht = d[cs].sub(d[cs].min(axis=1), axis=0).abs().le(TOL)[mask]
            top = ht.mean().idxmax()
            per_tree.append(f"{t}: {top} {int(ht[top].sum())}/{int(mask.sum())}")
        print(f"  {pop:<7} ({int(mask.sum()):>2} datasets)  {line}")
        print(f"         best within one tree -> " + ", ".join(per_tree))

        # --- which (tree, algorithm) column wins outright ------------------------------------------
        col = h.sum().rename_axis("column").sort_values(ascending=False)
        col.index = [f"{TREE_LABEL[c.split('|')[0]]}×{EST_LABEL[c.split('|')[1]]}" for c in col.index]
        print(f"         column wins, whole row (bold of the combined table): "
              + ", ".join(f"{k} {int(v)}" for k, v in col[col > 0].items()))
        inside = []
        for t in TREES:
            cs = [c for c in cols if c.startswith(t + "|")]
            ht = d[cs].sub(d[cs].min(axis=1), axis=0).abs().le(TOL)[mask]
            cw = ht.sum().sort_values(ascending=False)
            inside.append(f"{TREE_LABEL[t]}: " + ", ".join(f"{EST_LABEL[c.split('|')[1]]} {int(v)}"
                                                           for c, v in cw[cw > 0].head(3).items()))
        print(f"         column wins inside one tree (bold of the per-tree tables): " + " | ".join(inside))
