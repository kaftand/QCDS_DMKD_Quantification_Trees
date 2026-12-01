# Figures

Every file here is produced by repository code from the raw run directories; nothing is drawn by
hand and nothing is retouched afterwards.  All of it was regenerated on **2026-11-30** for the
population that includes Median Sweep and EDy and excludes DyS (the author's decision: DyS
generalises HDy and reads as noise to a reader who does not need it).

## The population behind every figure

Same recipe as the appendix tables, applied independently in each script and cross-checked against
the table builder's own output:

| rule | where it comes from |
|---|---|
| `min_calibration_samples == 5` | §Tree Construction; the grid sweeps 0/1/5 and two thirds is not in the paper |
| a cell is dropped when *its own* tree was single-node (`n_leaves_retained <= 1`) | the per-column reading, [../paper/README.md](../paper/README.md) |
| `wdbc`/`qp_wdbc` counted once | `EXCLUDED_DATASETS` in [../scripts/build_merged_paper_tables.py](../scripts/build_merged_paper_tables.py) |
| binary = 40 study + 26 QuaPy arrivals = **66 collections**; multiclass = 17 + 9 = **26** | `results/_scratch/figures_msedy_2026-11-30/cells_{binary,multiclass}_msedy.csv` |
| DyS never appears | dropped at read time by every script named below |
| Median Sweep is binary-only | the multiclass arms ran EDy alone |

Data sources: `results/raw/paper_val40_2026-11-12` + `qp_prevented_val40_2026-11-11` for the seven
published estimators, `paper_val40_bwapp_2026-11-13` for KDEy, and
`msdysedy_{paper,qp}_val40_full_2026-11-29` plus the separate `_mc_` directories for Median Sweep
and EDy.  A glob that misses the `_mc_` directories silently drops every multiclass EDy row.

## Critical-difference diagrams (24 files) + `cd_values.csv`

`cd_diagram_<family>.{pdf,png}` and `nemenyi_heatmap_<family>.pdf`, twelve families each:
both registries (merged, study-only, QuaPy-only) × both class views (binary, multiclass) × overall
and per-tree.

```bash
# 1. cells + Friedman/Nemenyi (frozen leafem.aggregate.stats.run_friedman_nemenyi writes the
#    mean-ranks, p-value and pairwise-difference CSVs and the heatmaps)
.venv/bin/python scripts/build_figure_cells_ms_edy.py
# 2. the diagrams themselves (autorank geometry, two-tone Tree|Algorithm labels, no title)
.venv/bin/python scripts/cd_diagrams_repo_style.py \
    --ranks-dir results/_scratch/figures_msedy_2026-11-30/cd_diagrams --outdir paper/figures
cp results/_scratch/figures_msedy_2026-11-30/cd_diagrams/cd_values.csv paper/figures/
```

| diagram | k (was) | N | CD (was) |
|---|---|---|---|
| merged_binary_all_trees | 27 (21) | 66 | 5.1068 (3.8550) |
| merged_binary_tree_{gini,qcqb,qeb} | 9 (7) | 66 | 1.4788 (1.1090) |
| binary_paper_only | 27 (21) | 40 | 6.5597 (4.9518) |
| binary_quapy_only | 27 (21) | 26 | 8.1364 (6.1419) |
| merged_multiclass_all_trees | 21 (18) | 26 | 6.1419 (5.1660) |
| merged_multiclass_tree_{gini,qcqb,qeb} | 7 (6) | 26 | 1.7669 (1.4788) |
| multiclass_paper_only | 21 (18) | 17 | 7.5957 (6.3887) |
| multiclass_quapy_only | 21 (18) | 9 | 10.4393 (8.7805) |

`k` is counted from the rank file the run produced, never assumed.  Colours come from
[../scripts/cd_diagram_colors.json](../scripts/cd_diagram_colors.json); the type size and face in it
were fitted by re-drawing the twelve 2026-11-29 figures and measuring the result, not copied from a
claim.  300 dpi PNG, no title inside the image; the three k=27 binary diagrams are taller than the
rest because 27 label rows no longer fit in 3.8 in without touching (see `figure_size` in
[../scripts/cd_diagrams_repo_style.py](../scripts/cd_diagrams_repo_style.py)).

## Panels by tree (5 files)

One figure, five renderings, **the same 324 plotted points in every one of them** (3 trees × 9
estimators × 12 shift levels), proved by `max |delta| = 0` cross-checks in both directions.

| file | what it is | command |
|---|---|---|
| `…_val40_paperstyle.png/.pdf` | house style: larger type, y ticks on the leftmost panel only, no title, display labels (`SLD (TS)`, `Median Sweep`) | `.venv/bin/python scripts/make_panels_paper_style.py --capture results/_scratch/panels_val40_msedy_2026-11-30/captured_lines.json --longhand-dataset dota2` |
| `…_val40.png` | the frozen port's own rendering (suptitle and all), with only the colour cycle corrected | `.venv/bin/python scripts/make_panels_frozen_style.py` |
| `…_val40_legend.png` | the same, `include_legend=True` | idem |
| `…_val40_legend_3in.png` | the same at a 3 in panel row | idem |

The paper-style figure is gated on `captured_lines.json` (648 coordinates) and re-proven by
`--longhand-dataset`, which recomputes one dataset's 324 points straight from the raw CSV text
without pandas: max |delta| 6.7e-16.  The frozen-style script re-executes `analysis.py` in memory
with a small number of one-line literal edits, each listed in its `VARIANTS` table, and never
modifies the file on disk (its sha256 is printed on every run).

Two things the frozen code cannot do as shipped, both handled without editing it:

* **matplotlib ≥ 3.9.** `analysis.py:339-341` uses the removed `ax.xlabel`/`ax.ylabel` aliases, so
  `python -m leafem.cli aggregate -- --raw-path … --drop-degen` still dies at line 341 with
  `AttributeError: 'Axes' object has no attribute 'xlabel'` after writing the other two figures —
  verified 2026-11-30 on matplotlib 3.10.9.  `install_axes_label_shim()` restores the two aliases
  (`ax.xaxis.label`, `ax.yaxis.label`), which is exactly what the code meant to hide.  The permanent
  fix belongs in `scripts/port_engine.py`'s REWRITES list.
* **Nine colours, eight slots.** the port's colour cycle is positional, so a ninth estimator takes
  index 0 and SLD (TS) is drawn in ACC's grey.  `COLOUR_EDIT` lists nine colours in alphabetical
  estimator order: the seven published ones keep the colour they had in the 2026-11-23 figure, and
  Median Sweep (`#666666`) and EDy (`#17becf`) take the ones the CD diagrams give them.
