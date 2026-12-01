"""Did Median Sweep and EDy run everywhere the figures need them?  A like-for-like coverage audit.

Both sides of the comparison are read AFTER their own published-recipe filters
(`min_calibration_samples == 5`, the own-tree degeneracy exclusion, the tree-source restriction),
per registry family and per class view, so what gets counted is the set of trials each AE cell
actually averages — not the raw CSV rows, and never one arm filtered against the other unfiltered.
A cell where ms/edy has fewer trials than the *busiest* estimator in that same cell only matters if
the canonical arm's own estimators agree with each other there, which is why the audit prints both
the canonical maximum and the canonical minimum, and the canonical spread inside the cell.

    env -u PYTHONPATH -u PYTHONHOME -u VIRTUAL_ENV .venv/bin/python scripts/check_figure_arm_coverage.py

Needs the canonical `read_arm` caches (results/_scratch/merged_cells_{paper,quapy}_fixed.pkl) and
the msdysedy caches written by scripts/build_figure_cells_ms_edy.py under
results/_scratch/figures_msedy_2026-11-30/.  Read-only; writes nothing.

Two facts this script does NOT have to find, because the arms record them next to the CSVs:
``failed_chunks.log`` reports ``failed_chunks=0`` for every task of all four msdysedy arrays
(1151 / 778 / 102 / 54 tasks), and the ``infeasible_units_task_0.csv`` sidecars list 6 design points
in the QuaPy binary arm (``qp_wine_1`` seed 1337 at train [0.95 0.05] / test [0.8 0.2];
``qp_wine_3`` seed 711 at test [1. 0.]) and 1 in the QuaPy multiclass arm (``qp_phishing`` seed
4055), all reason ``infeasible_draw`` — "Under given input distributions a class would miss in
training".  Those points are absent from the canonical QuaPy arms as well, so no estimator is being
compared on a different set of trials than another.
"""

import pandas as pd

U = ["dataset", "seed", "dt_ratio", "train_distribution", "test_distribution"]
OUT = "results/_scratch/figures_msedy_2026-11-30"


def counts(d):
    """Trials per (dataset, tree, estimator), on the seed-as-string key the caches use."""
    d = d.copy()
    d["seed"] = d.seed.astype(str)
    return d.drop_duplicates(U + ["tree", "estimator"]).groupby(["dataset", "tree", "estimator"]).size()


def table(d):
    n = counts(d).reset_index(name="n")
    return n.pivot_table(index=["dataset", "tree"], columns="estimator", values="n")


for view, is_view in (("binary", lambda n: n == 2), ("multiclass", lambda n: n > 2)):
    tot_cells = tot_short = 0
    worst = []
    for fam in ("paper", "quapy"):
        can = pd.read_pickle(f"results/_scratch/merged_cells_{fam}_fixed.pkl")
        can = can[is_view(can.n_classes)]
        msy, _floors = pd.read_pickle(f"{OUT}/cells_{fam}_{view}_msedy.pkl")
        # The population is the collections this arm ran at all; a dataset the arm never touched
        # would have shown up as an absent cell in build_figure_cells_ms_edy.py and stopped it.
        keep = set(msy.dataset.unique())
        c, m = table(can[can.dataset.isin(keep)]), table(msy[msy.dataset.isin(keep)])
        c = c.loc[c.index.intersection(m.index)]
        sp = c.max(axis=1) - c.min(axis=1)
        print(f"{fam}/{view}: {len(c)} (dataset,tree) cells over {len(keep)} collections | "
              f"canonical trials/cell min={int(c.min().min())} median={int(c.stack().median())} "
              f"max={int(c.max().max())} | cells where the canonical arm's own estimators differ: "
              f"{int((sp > 0).sum())} (largest {int(sp.max())} trials)")
        for est in sorted(m.columns):
            s_hi, s_lo = (c.max(axis=1) - m[est]).dropna(), (c.min(axis=1) - m[est]).dropna()
            tot_cells += len(s_hi)
            tot_short += int((s_hi > 0).sum())
            w = s_hi[s_hi > 0].sort_values(ascending=False).head(2)
            print(f"    {est}: covered {len(s_hi)} cells | short of the canonical maximum in "
                  f"{int((s_hi > 0).sum())} (total {int(s_hi[s_hi > 0].sum())} trials) | short of the "
                  f"canonical minimum in {int((s_lo > 0).sum())} | above it in {int((s_lo < 0).sum())}"
                  + ("" if w.empty else "  e.g. " + ", ".join(f"{d}/{t} −{int(v)}" for (d, t), v in w.items())))
            worst += [(int(v), f"{d}/{t}") for (d, t), v in w.items()]
    print(f"TOTAL {view}: {tot_short} of {tot_cells} cells below the canonical maximum; largest gaps "
          f"{sorted(worst, reverse=True)[:3]}\n")
