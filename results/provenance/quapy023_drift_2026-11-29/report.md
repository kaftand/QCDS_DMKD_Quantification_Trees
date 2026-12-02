# QuaPy 0.2.3 beside QuaPy 0.2.0 — environment, drift, and EDy readiness (2026-11-29)

> **Where this report lives now.**  It ships in this deposit at `results/provenance/quapy023_drift_2026-11-29/report.md`, one of the three QuaPy version-drift reports the four QuaPy-0.2.3 arms cite by their working path (README.md, "Getting the measurements", maps those citations).  Sentences that named the working area this was written in now name this file, the public repository they refer to, or nothing at all; every measured number, dataset count and conclusion is verbatim.  The artefacts the inventory at the end lists -- the per-cell join, the cost model, the recomputed rows, the unit slices and the per-run logs -- stayed in that working area.

Three questions, three parts: (1) can 0.2.3 be installed at all, and what does EDy's API look
like; (2) do the estimators the paper already published **compute the same numbers** under
0.2.3; (3) does a new column produced end-to-end under 0.2.3 satisfy the arm schema, and what
does it cost.

Provenance hygiene: nothing under `results/raw/` was written or modified (one early smoke CSV
that the runner put there by default, before `LEAFEM_RAW_OUT` was set, was **moved out** to
`raw/smoke_accident_023.csv`; `results/raw/` is back to directories-only). Nothing was
committed. The source study's repository, https://github.com/tobiasschumacher/quantification_paper, cited in README.md, was read, never written. No SLURM job was submitted.
`paper/tables/`, `paper/figures/`, `scripts/build_merged_paper_tables.py` and both dedup
workspaces were not touched.

---

## Part 1 — the environment, and the cost of calling it the same toolchain

**Where**: `.venv-quapy023/` at the repo root. **Size**: 545 MiB (364,919,018 bytes, 61
`site-packages` entries). Created with uv 0.11.21
(`uv venv --python <base 3.13.13> --seed .venv-quapy023`), uv's own `.gitignore` (`*`) keeps it
out of `git status`.

**Python version match**: the base interpreter is
`.env/bin/python3.13` of that checkout of the source study's repository, **CPython 3.13.13**
(`3.13.13 | packaged by Anaconda, Inc. | (main, Apr 14 2026 06:19:41) [GCC 14.3.0]`) — which is
*the same interpreter the pinned `.venv` was built from*: `.venv/pyvenv.cfg` says
`home` names that same `.env/bin`, `version_info = 3.13.13`. So the interpreter
is not a confound. 0.2.3 declares `requires_python = <4,>=3.8`, so 3.13 is legal and no
downgrade was needed. Isolation is real: `include-system-site-packages = false`, and a fresh
interpreter in the new venv imports neither `quapy` nor `numpy`/`sklearn`/`pandas` from the base.

**Freeze dumps** (durable, written beside this report rather than into `$TMPDIR`):
`freeze_venv_quapy023.txt`, of which this deposit ships the copy kept at the repository
root as `requirements-quapy023.txt`, plus `freeze_venv_quapy020_pinned.txt` and
`freeze_diff_020_vs_023.txt` — the dumps themselves stayed in the working area. Restricted to what the estimator path imports, the **only**
differences are quapy 0.2.0→0.2.3 and quadprog (absent→0.1.14, EDy's optional dependency);
numpy 2.4.6, scipy 1.17.1, scikit-learn 1.8.0, pandas 3.0.3, matplotlib 3.10.9, joblib 1.5.3
and abstention 0.1.3.1 (needed by the `sld_ts` column) are pinned to identical versions.
`leafem` itself is not installed into the new env — both environments execute the identical
frozen tree code on `src/`.

**PyPI was reachable** (`pypi.org/pypi/quapy/json` lists 0.1.4…0.2.3, 0.2.3 wheel 2026-10-05);
nothing was hand-vendored from the reference checkout. Two host gotchas, both recorded in the environment note kept beside
those dumps (`ENV_NOTES.md`, working area, not part of this deposit): `$HOME` is read-only (`UV_CACHE_DIR=$TMPDIR/uv-cache` required), and the node's
ambient `PYTHONPATH` points at anaconda **3.6** site-packages, which breaks the sdist build of
`abstention` unless uv is run under `env -u PYTHONPATH -u PYTHONHOME`.

**API, introspected in both environments** (`surface_020.txt`, `surface_023.txt`):

| column | class path (0.2.3) | constructor | same name in 0.2.3? |
|---|---|---|---|
| — (new) **EDy** | `quapy.method.aggregative.EDy` (alias `EnergyDistanceY`; core `quapy.method._energy`) | `(classifier=None, fit_classifier: bool = True, val_split=5, distance: Union[str,Callable]='manhattan', n_jobs=None)` | absent from 0.2.0 entirely; needs `quadprog` (lazy-imported) |
| — (new) **Median Sweep** | `quapy.method._threshold_optim.MS`, re-exported as `aggregative.MS` and `…MedianSweep` | `(classifier=None, fit_classifier=True, val_split=5)` | new name in this repo's arms; class existed in 0.2.0 |
| — (new) **DyS** | `quapy.method.aggregative.DyS` | `(classifier=None, fit_classifier=True, val_split=5, n_bins=8, divergence='HD', tol=1e-5, n_jobs=None)` | existed in 0.2.0 |
| `acc`, `pacc` | `aggregative.ACC`, `aggregative.PACC` | `(classifier, fit_classifier=True, val_split=5, solver='minimize', method='inversion', norm='clip', n_jobs=None)` | **yes** — `'exact'` dropped from the `solver` Literal; the arms pass `'minimize'` |
| `sld`, `sld_ts` | `aggregative.EMQ` (alias `SLD`) | `(classifier, fit_classifier=True, val_split=None, exact_train_prev=True, calib=None, on_calib_error='raise', n_jobs=None)` | **yes**, unchanged |
| `hdx` | `aggregative.HDy` | `(classifier, fit_classifier=True, val_split=5)` | **yes** (and `DMy.HDy()` is a *new separate* preset for the same recipe) |
| `kdey` | `quapy.method._kdey.KDEyML` (re-exported) | `(classifier, fit_classifier=True, val_split=5, bandwidth=0.1, kernel='gaussian', shrinkage=0.0, random_state=None)` | **yes** — two new kwargs; the arms pass `bandwidth=0.05` explicitly so 0.2.3's new 0.1 default is never used |

**No rename of any arm-recorded method.** The only symbol that changed identity is the
module-level helper `F.solve_adjustment` → classmethod `ACC.solve_adjustment`. New in 0.2.3 and
not used here: `EDy`, `DMy`, `KDEyCS`/`KDEyHD`, `HistoricalHDy`, `RLLS`, `BBSEhard/soft`, `PCC`,
`MS2`. `EDy` is *not* in `quapy.method.BINARY_METHODS` (unlike `MS`, `DyS`, `HDy`), i.e. it is
multiclass-capable by construction.

---

## Part 2 — do the existing estimators still compute the same numbers?

### 2.1 Which arms are computed by quapy

Read from the harness, not guessed: `src/leafem/experiment/runner_matrix.py:857-905`.

| arm column | implementation |
|---|---|
| `leaf_em` | **own frozen code** (`_FittedEMEstimator`, no quapy import on that path) |
| `acc` → `ACC`, `pacc` → `PACC`, `sld`/`sld_ts` → `EMQ` (`calib=None` / `'ts'`), `kdey` → `KDEyML`, `hdx` → `HDy` | **quapy** (6 of the 7 published columns) |

(`data/quapy_calls.json` is *dataset* provenance — 50 `qp_*` UCI fetches — not estimator
provenance.)

### 2.2 The control that makes the comparison mean something

Rows written by **this** session's `.venv` reproduce the **published** arm rows exactly:
`scripts/quapy023_parity_control.py`, **4,414 matched cells**, `pred_prevalence` strings,
`n_leaves_retained` and `tree_source` identical in **4,414/4,414** cases, and the largest
full-precision `|ΔAE|` = **2.22e-16** — the same last-bit floor shown by `leaf_em`, which
imports no quapy at all. So the 0.2.0 side of the numbers below *is* the toolchain that
produced the tables.

### 2.3 The drift table

Same data (`--load-from-disk`, `data/` pickles), same frozen tree code (`src/` on `PYTHONPATH`
for both), same 8 design units per dataset (dt ∈ {0.1/0.9, 0.5/0.5} × (train,test) distr pairs
identical to the 2026-11-29 probe slices), same seed 4711, `--val-fraction 0.40`,
`--min-calibration-samples 5`, threads pinned to 1. `raw/020/` = `.venv`, `raw/023/` =
`.venv-quapy023`. 29 datasets attempted, **27 usable** (`qp_abalone`, `qp_image_seg` are
28-/10-class and the runner has no training distribution for >7 classes — they fail identically
in both environments).

| column | cells | % identical at the published 6 dp | max \|Δpred\| | mean \|Δpred\| | max \|ΔAE\| | mean \|ΔAE\| | cells AE bit-exact |
|---|---|---|---|---|---|---|---|
| `leaf_em` (own code) | 648 | **100.00** | 0.0 | 0.0 | 0.0 | 0.0 | 648/648 |
| `sld` (EMQ) | 648 | **100.00** | 0.0 | 0.0 | 0.0 | 0.0 | 648/648 |
| `sld_ts` (EMQ+ts) | 646 | **100.00** | 0.0 | 0.0 | 0.0 | 0.0 | 646/646 |
| `acc` (ACC) | 648 | 99.85 | 1e-6 | 1.5e-9 | 3.1e-8 | 3.4e-10 | 205/648 |
| `pacc` (PACC) | 648 | 99.69 | 1e-6 | 3.1e-9 | 6.5e-7 | 2.0e-9 | 64/648 |
| `kdey` (KDEyML) | 648 | 88.27 | **6.98e-2** | 2.1e-4 | **3.58e-2** | 6.6e-5 | 43/648 |
| **`hdx` (HDy)** | 528 | **11.93** | **9.09e-3** | **3.43e-3** | **1.82e-2** | **6.86e-3** | 63/528 |
| **`ms` (MS)** — new | 528 | **100.00** | **0.0** | **0.0** | **0.0** | **0.0** | 528/528 |
| **`dys` (DyS)** — new | 528 | **100.00** | **0.0** | **0.0** | **0.0** | **0.0** | 528/528 |

**Emitted-cell coverage** is identical in the two environments for every column
(`only_020 = only_023 = 0`): the only cells that fail, fail in both (the `sld_ts`
abstention `TempScaling` `ABNORMAL` on mushroom/qp_wdbc, 2 cells of 648). So the drift is in
values, never in which cells exist.

**Mechanism, not just magnitude** (`scripts/quapy023_hdx_grid_check.py`): quapy 0.2.0's `HDy`
searches `F.prevalence_linspace(grid_points=101, smooth_limits_epsilon=0.0)` = multiples of
0.01; 0.2.3's calls `F.linear_search`, which uses `grid_points=100` = multiples of 1/99. Of the
465 non-saturated `hdx` estimates, **465/465 lie on the 1/100 grid in 0.2.0 and 0/465 in 0.2.3;
in 0.2.3, 465/465 lie on the 1/99 grid and 0/465 on 1/100**. The grids intersect only at 0 and
1, so agreement is structurally impossible off saturated cells — which is exactly the 11.9%
that still match. `KDEyML`'s drift is a different mechanism (an epsilon in the negative
log-likelihood, `sum(prev_i*dens_i)` → `prev @ test_densities`, and a new `ValueError` for an
empty class), hence a small mean with a tail: 11.7% of cells move, worst 0.070.

Full per-cell join: `drift_per_cell.csv` (5,470 rows), summary `drift_summary.csv`, console
form `drift_report.txt`.

---

## Part 3 — end-to-end readiness of ms / dys / EDy under 0.2.3

**What was reused rather than written**: `scripts/run_quapy_ms_dys.py` is used as-is for the
0.2.0 side of `ms`/`dys`; the frozen runner `src/leafem/experiment/runner_matrix.py` is used
unmodified for every cell and every method, invoked through the launcher's existing
`RUNNER=` seam (`cluster/run_units.slurm` runs `python -m "$RUNNER"`; the seam is
`cluster/run_units.slurm:64`). Only one new file is needed to add the three methods:
`scripts/run_quapy023_arms.py`. It refuses to start unless quapy resolves to 0.2.3, and refuses
to mix new methods with frozen ones. `ms`/`dys` ride the runner's `hdx` branch (a `BaseEstimator`
view of the pruned tree is what that branch builds); **`edy` rides the `kdey` branch**, because
that is the only branch that does not discard `n_classes != 2` cells — the `hdx` branch's
`if n_classes != 2: continue` would silently drop multiclass cells from a method that supports
them.

**Schema conformance** (`scripts/quapy023_schema_check.py`, which scans all 11,166 published
arm CSVs read-only and joins on the full cell key): **PASS** on 5,955 new rows, 5,138 of which
correspond to a cell the arms really ran.

* column names and **order** identical to the published arms (the runner's own
  `kde_bandwidth,kde_bw_status` columns are present because the current HEAD writes them;
  additive, documented in the arm's own `_RAW_FIELDS`)
* `dt_ratio` in the arms' `'0.5/0.5'` form; distributions numpy-str `'[0.1 0.9]'`;
  prevalences `'0.200000;0.800000'` (all 6 dp, `;`-separated)
* `min_calibration_samples` = `[5]` (never blank); `tree_source` = `degeneracy_s5` /
  `qe_invprev_calsupport_s5` per tree
* **`n_leaves_retained` equals the published arms' leaf count for the same cell in 5,138/5,138
  cases**, and takes 61–65 distinct values per new estimator — it carries the enclosing cell's
  tree leaf count, not a placeholder, so these columns obey the same own-tree exclusion as
  `kdey`/`hdx` do
* `true_prevalence` and `n_classes` equal the arms' in 5,138/5,138 (i.e. the identical draw)

**Multiclass EDy works**: 552 EDy rows over 27 datasets, of which **216 are multiclass** cells

across five datasets (`wine` 4-class, `yeast` 4, `qp_hcv` 4, `nursery` 3, `qp_waveform_v1` 3) —
the `hdx` branch would have emitted zero of those, because it does `if n_classes != 2: continue`.
Multiclass costs no more than binary at these sizes: per cell-column EDy costs 0.201 s on
`qp_hcv` (4 classes) and 0.200 s on `nursery` (3), against 0.138 s on `qp_ctg_1` and 0.226 s on
`qp_wine_q_white` (both 2 classes) — the extra per-class Manhattan matrix is offset by the
smaller per-class clouds. Mean AE on those multiclass cells: nursery 0.0499, qp_waveform_v1
0.0958, wine 0.5237, yeast 0.5735, qp_hcv 0.6560. Behavioural sanity, not just liveness: on 624 cells where EDy and the
published columns share the exact same tree, mean AE is 0.3012 for EDy against 0.2926 (`hdx`),
0.2864 (`kdey`), 0.2468 (`sld`), 0.3106 (`leaf_em`), 0.3294 (`acc`), 0.3401 (`pacc`); EDy beats
`hdx` on 48.9% of cells and the mean signed difference is −0.00004. `scripts/quapy023_edy_side_by_side.py`.

**Per-cell cost.** Single-threaded, `/usr/bin/time -v`; the node's load average is ~150 so wall
clock runs 1.2-2x CPU and **CPU seconds are the honest measure**. Everything below is per
**(cell, column)** — one row of the output CSV — which is the unit that extrapolates. A run's
tree fit and test-posteriors are shared by the estimators in that same invocation, so a 7-column
invocation is much cheaper per column than a 1-column one; that difference is the largest single
effect in this table and it is why the phases are labelled.

| phase (what one invocation computes) | median over 22 probes, s CPU / (cell,column) | worst probe (dota2) | wall / (cell,column) at the worst probe | peak RSS |
|---|---|---|---|---|
| `existing` — 7 published columns off one fit | 0.019 | 4.79 | 6.05 s | 1.44 GiB |
| `msdys` — ms + dys off one fit | 0.094 | 17.94 | 19.23 s | 1.54 GiB |
| `edy` — EDy alone, own fit | 0.115 | 19.29 | 19.87 s | **5.08 GiB** |

Per-dataset detail for the two candidate phases (`cost_model_detailed.csv`), worst four:

| dataset | rows | `ms`+`dys` s/cell-column | `edy` s/cell-column | EDy peak RSS |
|---|---|---|---|---|
| dota2 | 102,944 | 17.94 | 19.29 | 5.08 GiB |
| grid_stability | 10,000 | 0.561 | 0.619 | 195 MiB |
| qp_waveform_v1 (3-class) | 5,000 | 0.553 | 0.602 | 161 MiB |
| music (88 feats) | 1,000 | 0.509 | 0.555 | 155 MiB |

dota2 is a step change, not a gradual trend, because the draw size under the 0.5/0.5 dt ratios
makes its trees huge; one 24-cell run there takes 15.5 min wall / 838 s CPU for `ms`+`dys` and
8.0 min wall / 463 s CPU for EDy. EDy's 5 GiB peak is the only memory number that would bind on a
node (it materialises the class-cloud x test-set Manhattan matrix once per class); the current SLURM template asks `mem=1000` MB
per task with `cpus_per_task=1`, which is **not** enough for the largest cells — `mem=8000` would
be, and EDy's distance matrix is the thing to watch if the design ever grows past ~100k rows.

**Extrapolation to the real sweep.** Read off the actual manifests rather than assumed
(`scripts/quapy023_design_units.py` → `design_units_by_dataset.csv`): the val-40 design is
**192,960 units over 67 datasets, uniformly 2,880 units each**, i.e. 8,640 cells per dataset at
3 trees = **578,880 cells per column** — 19x the 30,720 the 2026-11-29 probe assumed. Unprobed
datasets are imputed from the nearest probe in `log n`.

| column | core-hours over the whole design, nearest-probe imputation | pessimistic (every cell at the worst probe) |
|---|---|---|
| `ms` | 185 | 2,800 |
| `dys` | 185 | 2,800 |
| **`ms` + `dys` as one two-column sweep** | **370** | 5,600 |
| **`edy`** | **201** | 3,102 |
| **all three new columns** | **≈ 571** | |
| each existing column (shares its invocation's fit) | 27 | 384 |
| all seven existing columns (one arm regeneration) | ≈ 189 | |

Two cross-checks on that. It agrees with the ms/dys arm's own pre-flight estimate, recorded in
`results/raw/ms_dys_paper_val40_2026-11-29/arm_params.json` as "~580 core-h (paper side) / ~7
core-h (qp side)" for the same two columns — same order, mine ~1.6x lower. And it says the
expensive thing is not the new estimators but the tree fitting: the three new columns cost about
three times what re-running all seven existing columns would cost, purely because each new
invocation pays for its own fit while seven columns split one. Emitting `ms`, `dys` and `edy`
from the *same* invocation as the existing seven (one fit, ten columns) is therefore the cheap
shape, and the measurement brackets it: on dota2 a cell costs 33.5 s with seven columns and 34.9 s
with just `ms`+`dys`, so the marginal cost of the new estimators on top of an existing
invocation is small relative to the fit. That change touches the frozen runner's estimator list,
which this task was scoped not to do, so it is offered as an option, not a measured number.
`cost_model.csv`, `cost_model_detailed.csv`, `extrapolation.csv`.

### A note on concurrent activity in `results/raw/`

While this work ran, another process (not this one) wrote
`results/raw/ms_dys_{paper,qp}_val40_2026-11-29/arm_params.json` (10:56) and slice chunks under
`results/raw/slices/ms_dys_*` (10:27-10:44), and two files appeared that this task did not create:
`scripts/probe_quapy023_arms.py` (11:02) and `cluster/edytiming_quapy023.slurm` (11:12). None of
them were touched here. The point of recording it is that this report's claims about
"`results/raw/` unmodified" are about *this* task: its only write there was the accidental smoke
CSV, which was moved out, and `find results/raw -maxdepth 1 -type f` is empty. Whoever owns the
sibling ms/dys arms should note from `arm_params.json` that they are recorded
`BLOCKED-BY-EXTERNAL-CANCEL` with zero CSVs, and that they were built on
`RUNNER=scripts.run_quapy3_arms`, which by its own docstring **cannot produce EDy** under quapy
0.2.0 — the 0.2.3 counterpart written here is `scripts.run_quapy023_arms`.

---

## The one recommendation the evidence supports

**Run EDy (and Median Sweep / DyS) under a 0.2.3 environment and place the columns beside the
existing ones with a version split recorded in the arm provenance and a line in the table
caption — do not rerun the existing arms under 0.2.3.**

The reason is that the drift is entirely one-directional and cleanly bounded. `ms` and `dys` are
**bit-identical** between 0.2.0 and 0.2.3 on 528 cells each (max |ΔAE| = 0.0), so a `ms`/`dys`
column produced under 0.2.3 is the same column that 0.2.0 would have produced — no caveat
needed beyond provenance hygiene. `EDy` exists only in 0.2.3, so there is no 0.2.0 alternative
to compare against, and its multiclass and schema behaviour are clean. The genuinely moved
columns are two you already published: `hdx` changes on 88% of cells (mean |Δpred| 3.4e-3, max
9.1e-3, because the search grid became 100 points instead of 101) and `kdey` on 12% (worst cell
0.070). Those two must therefore keep being produced by the pinned 0.2.0 environment — which is
what the recommendation says, and the failure mode it prevents is a future regeneration of the
existing arm under 0.2.3 silently replacing published numbers.
## Appendix — artefact and script inventory

Scope of this artefact: everything produced by the task "install QuaPy 0.2.3 because EDy is
not in the pinned 0.2.0, and find out whether a column produced under it is comparable with
the columns beside it".

Nothing under `results/raw/` was written or modified, except that one accidental runner output
(`tree_matrix_task_0_2026-11-29_10-35-29_pid_8.csv`, produced by an early smoke run before
`LEAFEM_RAW_OUT` was set in that command) was **moved out** of `results/raw/` into
`raw/smoke_accident_023.csv` in this report's own output directory (not shipped), restoring `results/raw/` to a directories-only state.
Nothing was committed. `results/raw/` was otherwise opened read-only (schema/parity checks).
The source study's repository, https://github.com/tobiasschumacher/quantification_paper, was
only *read* — it is also the base interpreter of both venvs, as the environment note kept
beside these artefacts records.

### Files here

| file | what |
|---|---|
| `slices/drift_<dataset>.txt` | the manifest units every run in this report used (8 units/dataset of the val-40 design: dt × (train-distr, test-distr) pairs identical to the `ms_dys_probe_2026-11-29` slices) |
| `raw/020/<dataset>_<phase>/*.csv` | rows produced by `.venv` (quapy **0.2.0**, the toolchain that produced every published number) |
| `raw/023/<dataset>_<phase>/*.csv` | rows produced by `.venv-quapy023` (quapy **0.2.3**) |
| `drift_per_cell.csv`, `drift_summary.csv` | the joined cell-by-cell comparison and its per-estimator summary |
| `design_units_by_dataset.csv` | real design sizes (192,960 units × 3 trees = 578,880 cells per method) |
| `cost_model.csv`, `extrapolation.csv` | measured CPU/RSS per run and the full-sweep extrapolation |
| `logs/`, `time/` | per-run stdout and `/usr/bin/time -v` output |

### Scripts added (none of the frozen ones touched)

| script | role |
|---|---|
| `scripts/run_quapy023_arms.py` | 0.2.3 sibling of `scripts/run_quapy_ms_dys.py`: registers `ms`, `dys`, **`edy`** at runtime through the launcher's existing `RUNNER=` seam. Refuses to start unless quapy resolves to 0.2.3, and refuses to mix its methods with frozen ones. |
| `scripts/run_quapy023_drift.sh` | the two-environment driver (phases `existing`, `msdys`, `edy`, `edybig`), idempotent/resumable, always redirects `LEAFEM_RAW_OUT` into its own output directory. |
| `scripts/quapy023_drift_report.py` | the drift table: full-key join, per-estimator max/mean \|Δpred\| and \|ΔAE\|, plus an emitted-cell **coverage** comparison (a cell that raises in one toolchain and not the other is a coverage change, not a value change). |
| `scripts/quapy023_parity_control.py` | proves the 0.2.0 side of the comparison *is* the published toolchain. |
| `scripts/quapy023_schema_check.py` | arm-schema conformance of the new columns against the published arms, including the `n_leaves_retained` = enclosing-cell leaf count test. |
| `scripts/quapy023_hdx_grid_check.py` | mechanism proof for the `hdx` drift. |
| `scripts/quapy023_cost_model.py`, `scripts/quapy023_design_units.py` | cost model and extrapolation. |
