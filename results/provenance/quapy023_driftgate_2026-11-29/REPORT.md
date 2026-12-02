# Gate: can a quantifier computed under quapy 0.2.3 share a table with the printed 0.2.0 columns?

> **Where this report lives now.**  It ships in this deposit at `results/provenance/quapy023_driftgate_2026-11-29/REPORT.md`.  The four QuaPy-0.2.3 arms' `results/raw/*/VERSION_SPLIT.md` cite it by the path it had where it was written -- the working area of the repository this was built in, which is not part of this deposit -- and those sealed records keep that citation, because nothing under `results/raw/` is ever rewritten; README.md, "Getting the measurements", is what points a reader from there to here.  Everything below is the gate's own text: every count, percentage and conclusion unchanged, with only the sentences that named the working area reworded.  The artefacts it lists by name (the stored and sampled design, the recomputed rows per leg, the per-cell table, the leg logs, the shadow copies of quapy) stayed in that working area -- this deposit ships the reports, not the tables behind them.

**Date:** 2026-11-29. **Arms compared (read-only):** `results/raw/paper_val40_2026-11-12`, `results/raw/qp_prevented_val40_2026-11-11`. **Nothing under `results/raw/` was written by this check**; every recomputed row lives here, and the chunk manifests were fed to the runner through `LEAFEM_RAW_OUT` redirected into this directory.

## 1. Which arm estimators are quapy-derived

Everything is dispatched by `src/leafem/experiment/runner_matrix.py`; the quapy import is its line 40 (`from quapy.method.aggregative import ACC, EMQ, KDEyML, PACC, HDy`). `data/quapy_calls.json` is **not** estimator provenance — it records only how each `qp_*` collection was *fetched* (`fetch_UCIBinaryLabelledCollection(...)` etc.), so it says nothing about which quantifier code produced a number.

```
    estimator                                                                           code                                                                        quapy class                           verdict
      leaf_em          ours — `em_estimate_prevalence`, runner_matrix.py:186 (dispatch :924)                                                                                  — not affected by the quapy version
          acc                  quapy (`_fit_quapy_acc`, runner_matrix.py:334, dispatch :936)         ACC(solver='minimize', norm='clip') — aggregative.py 0.2.0:421 / 0.2.3:495                     quapy-derived
         pacc                                 quapy (`_fit_quapy_pacc`, :346, dispatch :941)                       PACC(solver='minimize', norm='clip') — 0.2.0:565 / 0.2.3:862                     quapy-derived
          sld                                  quapy (`_fit_quapy_emq`, :359, dispatch :946)                    EMQ(exact_train_prev=True, calib=None) — 0.2.0:673 / 0.2.3:1185         quapy-derived (SLD = EMQ)
       sld_ts      quapy (`_fit_quapy_emq`, :359, dispatch :952, val_split set → calib='ts')                   EMQ(calib='ts') — abstention TempScaling on the same frozen tree                     quapy-derived
          hdx quapy (dispatch :987, `HDy(pruned_tree, fit_classifier=False, val_split=...)`)                                                       HDy — 0.2.0:930 / 0.2.3:1437        quapy-derived, binary-only
         kdey         quapy (`_fit_quapy_kdey`, :376, dispatch :987ff, bandwidth 0.05 fixed)                                             KDEyML — _kdey.py 0.2.0:74 / 0.2.3:124                     quapy-derived
ms, dys (new)                     would ride the same dispatch (adapter or port_engine hunk) MS — _threshold_optim.py:218 in both; DyS — aggregative.py 0.2.0:1010 / 0.2.3:1517        quapy-derived, binary-only
```

So `acc`, `pacc`, `sld`, `sld_ts`, `hdx`, `kdey` — six of the seven printed columns — are quapy's arithmetic, and only `leaf_em` is ours. `sld` is quapy's `EMQ` with `exact_train_prev=True, calib=None`; `sld_ts` is the same with temperature-scaling calibration. A quapy version bump is therefore a threat to most of the table, not to one column.

## 2. What was recomputed

2896 design units drawn from the two published arms (57 paper datasets, 36 quapy datasets, both class views), each re-run under every leg with the arms' own construction conditions (`--trees gini qcqb qeb --min-calibration-samples 5 --qe-weighting inverse_train_prevalence --qe-min-calibration-support 5 --val-fraction 0.40`, `LEAFEM_TREE_CRITERION=degeneracy LEAFEM_TREE_SUPPORT=5`, no `LEAFEM_FIXES`, `--em-alpha 1`, KDE bandwidth 0.05/fixed). Selection is reproducible: `scripts/driftgate_select_units.py`, per-dataset unit counts by dataset-size band, evenly spaced over the design order with a dataset-specific offset.

```
estimator       view  paper   qp
      acc     binary   2976 3060
      acc multiclass   1488 1164
      hdx     binary   2976 3060
      hdx multiclass      0    0
     kdey     binary   2976 3060
     kdey multiclass   1488 1164
  leaf_em     binary   2976 3060
  leaf_em multiclass   1488 1164
     pacc     binary   2976 3060
     pacc multiclass   1488 1164
      sld     binary   2976 3060
      sld multiclass   1488 1164
   sld_ts     binary   2965 3027
   sld_ts multiclass   1488 1162
```

```
 leg  stored_cells  recomputed_cells  joined_cells  stored_not_recomputed  recomputed_not_stored
 020       4293927             58118         58118                4235809                      0
 023       4293927             58118         58118                4235809                      0
020x       4293927             20342         20342                4273585                      0
023x       4293927             20090         20090                4273837                      0
```

## 3. Drift against the STORED values

Target of the comparison = the strings and floats already sitting in the arm CSVs, because those are what the tables render. `pred_str_equal` is exact equality of the 6-decimal `pred_prevalence` string; the AE/RAE/NKLD differences are on the stored full-precision values.

### leg 020 — quapy 0.2.0 on `.venv` (the arms' own interpreter), runner at HEAD: the parity control

```
registry estimator  cells  datasets  pred_str_equal_n  pred_str_equal_pct  max_d_pred  mean_d_pred  max_d_AE  mean_d_AE  max_d_RAE  max_d_NKLD  ae_bitexact_n  same_n_leaves  same_true_prev  same_tree_source
   paper       acc   4464        57              4464               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4464           4464            4464              4464
   paper       hdx   2976        40              2976               100.0         0.0          0.0       0.0        0.0        0.0         0.0           2976           2976            2976              2976
   paper      kdey   4464        57              4464               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4464           4464            4464              4464
   paper   leaf_em   4464        57              4464               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4464           4464            4464              4464
   paper      pacc   4464        57              4464               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4464           4464            4464              4464
   paper       sld   4464        57              4464               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4464           4464            4464              4464
   paper    sld_ts   4453        57              4453               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4453           4453            4453              4453
      qp       acc   4224        36              4224               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4224           4224            4224              4224
      qp       hdx   3060        27              3060               100.0         0.0          0.0       0.0        0.0        0.0         0.0           3060           3060            3060              3060
      qp      kdey   4224        36              4224               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4224           4224            4224              4224
      qp   leaf_em   4224        36              4224               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4224           4224            4224              4224
      qp      pacc   4224        36              4224               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4224           4224            4224              4224
      qp       sld   4224        36              4224               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4224           4224            4224              4224
      qp    sld_ts   4189        36              4189               100.0         0.0          0.0       0.0        0.0        0.0         0.0           4189           4189            4189              4189
```

### leg 023 — quapy 0.2.3 on `.venv-quapy023`: the leg the new columns would run under

**registry: paper**

```
estimator  cells  datasets  pred_str_equal_n  pred_str_equal_pct  max_d_pred  mean_d_pred  max_d_AE    mean_d_AE  max_d_RAE  max_d_NKLD  ae_bitexact_n  same_n_leaves  same_true_prev  same_tree_source
      acc   4464        57              4457           99.843190    0.000009 3.808244e-09  0.000007 4.446385e-09   0.000011    0.000004           1127           4464            4464              4464
      hdx   2976        40               198            6.653226    0.010000 2.998082e-03  0.020000 5.986344e-03   0.022795    0.010783            198           2976            2976              2976
     kdey   4464        57              3884           87.007168    0.061299 5.302800e-05  0.081587 7.528296e-05   0.085000    0.002609            208           4464            4464              4464
  leaf_em   4464        57              4464          100.000000    0.000000 0.000000e+00  0.000000 0.000000e+00   0.000000    0.000000           4464           4464            4464              4464
     pacc   4464        57              4453           99.753584    0.000058 1.814516e-08  0.000047 1.587816e-08   0.000033    0.000008            351           4464            4464              4464
      sld   4464        57              4464          100.000000    0.000000 0.000000e+00  0.000000 0.000000e+00   0.000000    0.000000           4464           4464            4464              4464
   sld_ts   4453        57              4453          100.000000    0.000000 0.000000e+00  0.000000 0.000000e+00   0.000000    0.000000           4453           4453            4453              4453
```

**registry: qp**

```
estimator  cells  datasets  pred_str_equal_n  pred_str_equal_pct  max_d_pred  mean_d_pred     max_d_AE    mean_d_AE    max_d_RAE   max_d_NKLD  ae_bitexact_n  same_n_leaves  same_true_prev  same_tree_source
      acc   4224        36              4215           99.786932    0.000001 2.130682e-09 7.263419e-07 1.357376e-09 7.062431e-07 2.873979e-07           1525           4224            4224              4224
      hdx   3060        27               671           21.928105    0.009798 2.698962e-03 1.959596e-02 5.380882e-03 2.327273e-02 1.060692e-02            671           3060            3060              3060
     kdey   4224        36              3792           89.772727    0.000217 9.346591e-07 4.061978e-04 1.428321e-06 3.816451e-04 2.578445e-04            496           4224            4224              4224
  leaf_em   4224        36              4224          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           4224           4224            4224              4224
     pacc   4224        36              4216           99.810606    0.000001 1.893939e-09 9.013757e-07 2.369769e-09 6.200495e-07 2.769023e-07            654           4224            4224              4224
      sld   4224        36              4224          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           4224           4224            4224              4224
   sld_ts   4189        36              4189          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           4189           4189            4189              4189
```

### leg 020x / 023x — the same quapy version moved across interpreters

**leg 020x, both registries**

```
registry estimator  cells  datasets  pred_str_equal_n  pred_str_equal_pct  max_d_pred  mean_d_pred     max_d_AE    mean_d_AE    max_d_RAE   max_d_NKLD  ae_bitexact_n  same_n_leaves  same_true_prev  same_tree_source
   paper       acc   1548        49              1545           99.806202    0.000009 7.105943e-09 6.632021e-06 5.371133e-09 1.144166e-05 3.920399e-06            393           1548            1548              1548
   paper       hdx   1002        34                72            7.185629    0.009596 3.143546e-03 1.919192e-02 6.275386e-03 2.109091e-02 9.162338e-03             72           1002            1002              1002
   paper      kdey   1548        49              1352           87.338501    0.058104 9.505297e-05 8.158734e-02 1.331777e-04 8.500012e-02 2.609246e-03             64           1548            1548              1548
   paper   leaf_em   1548        49              1548          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1548           1548            1548              1548
   paper      pacc   1548        49              1546           99.870801    0.000014 9.689922e-09 1.607346e-05 1.116096e-08 1.245915e-05 8.198156e-06            107           1548            1548              1548
   paper       sld   1548        49              1548          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1548           1548            1548              1548
   paper    sld_ts   1547        49              1547          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1547           1547            1547              1547
      qp       acc   1488        35              1487           99.932796    0.000001 6.720430e-10 2.507102e-07 9.066420e-10 1.644751e-07 7.368564e-08            581           1488            1488              1488
      qp       hdx   1140        27               274           24.035088    0.009798 2.812991e-03 1.959596e-02 5.606135e-03 2.327273e-02 1.060692e-02            274           1140            1140              1140
      qp      kdey   1488        35              1354           90.994624    0.000067 6.559140e-07 1.328900e-04 1.112571e-06 1.384197e-04 7.385046e-05            220           1488            1488              1488
      qp   leaf_em   1488        35              1488          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1488           1488            1488              1488
      qp      pacc   1488        35              1486           99.865591    0.000001 1.344086e-09 6.454170e-07 1.662891e-09 4.998281e-07 2.769023e-07            262           1488            1488              1488
      qp       sld   1488        35              1488          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1488           1488            1488              1488
      qp    sld_ts   1473        35              1473          100.000000    0.000000 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00           1473           1473            1473              1473
```

**leg 023x, both registries**

```
registry estimator  cells  datasets  pred_str_equal_n  pred_str_equal_pct  max_d_pred  mean_d_pred  max_d_AE  mean_d_AE  max_d_RAE  max_d_NKLD  ae_bitexact_n  same_n_leaves  same_true_prev  same_tree_source
   paper       acc   1512        47              1512               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1512           1512            1512              1512
   paper       hdx    966        32               966               100.0         0.0          0.0       0.0        0.0        0.0         0.0            966            966             966               966
   paper      kdey   1512        47              1512               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1512           1512            1512              1512
   paper   leaf_em   1512        47              1512               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1512           1512            1512              1512
   paper      pacc   1512        47              1512               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1512           1512            1512              1512
   paper       sld   1512        47              1512               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1512           1512            1512              1512
   paper    sld_ts   1511        47              1511               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1511           1511            1511              1511
      qp       acc   1488        35              1488               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1488           1488            1488              1488
      qp       hdx   1140        27              1140               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1140           1140            1140              1140
      qp      kdey   1488        35              1488               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1488           1488            1488              1488
      qp   leaf_em   1488        35              1488               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1488           1488            1488              1488
      qp      pacc   1488        35              1488               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1488           1488            1488              1488
      qp       sld   1488        35              1488               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1488           1488            1488              1488
      qp    sld_ts   1473        35              1473               100.0         0.0          0.0       0.0        0.0        0.0         0.0           1473           1473            1473              1473
```

## 4. Mechanism, read out of the two installed packages

| column | 0.2.0 | 0.2.3 | consequence |
|---|---|---|---|
| `hdx` | `HDy.aggregate` loops `F.prevalence_linspace(grid_points=101, smooth_limits_epsilon=0.0)` → argmin over {0, 1/100, …, 1} (aggregative.py:999) | `HDy.aggregate` calls `F.linear_search(loss, n_classes=2)[1]` (aggregative.py:1511), whose loop is `prevalence_linspace(grid_points=100)` (functional.py:519) → grid {0, 1/99, …, 1} | the grids meet only at 0 and 1, so any interior HDy estimate lies on exactly one of them; `linear_search`'s own docstring still says "stepping by 0.01", which is wrong for 100 points — this reads as an unintended 101→100 edit |
| `kdey` | `KDEyML.aggregate`: `epsilon = 1e-10` (_kdey.py:132), mixture `sum(prev_i*dens_i …)` | `epsilon = 1e-12` (_kdey.py:196) and `prev @ test_densities` | the SLSQP objective changes below the 6th decimal; shifts stay in the 1e-6…1e-4 range |
| `acc`, `pacc` | `F.solve_adjustment(...)` → `optim_minimize(loss, n_classes)` | new classmethod `ACC.solve_adjustment` → `optim_minimize(..., x0='uniform', bounds='simplex', constraints='simplex')`, same defaults, same loss | same printed prevalence; ≤1e-6 movement in the optimiser's last digits |
| `sld`, `sld_ts` | `EMQ` EM loop untouched; prints→warnings, `n_jobs` via `qp._get_njobs`, calibrators via `_get_abstention_calibrators()` | same | no numerical change observed |
| `ms` (new) | `_threshold_optim.py`: `_compute_tpr(self, TP, FP)` computes `TP/(TP+FP)` while the call site passes `(TP, FN)` | signature renamed to `(TP, FN)` and the guard fixed | **identical in effect**: the 0.2.0 call already evaluated `TP/(TP+FN)`; a rename, not a maths change |
| `dys` (new) | HDy generalised: `np.histogram(..., bins=8)` of P(+1), Hellinger divergence, minimised by `_ternary_search(left=0, right=1, tol=1e-5)` — a continuous search, **not** the Bacani model-selection DyS | `aggregate` identical; only `self.n_jobs = qp._get_njobs(n_jobs)` differs | no numerical change. Caption must say quapy's DyS = HDy + ternary search |

## 5. The interpreter question, answered by a 2x2 instead of asserted

`.venv-quapy023` is python 3.13.13 and so is `.venv` — the same base interpreter: the `.env` of a checkout of the source study's repository, https://github.com/tobiasschumacher/quantification_paper, cited in README.md. `importlib.metadata` diff of the two environments (`freeze_.venv.txt`, `freeze_.venv-quapy023.txt`): **numpy 2.4.6, scipy 1.17.1, scikit-learn 1.8.0, pandas 3.0.3, matplotlib 3.10.9, joblib 1.5.3, abstention 0.1.3.1, ucimlrepo 0.0.7 are identical in both**; the differences are `QuaPy` 0.2.0→0.2.3, `quadprog` (present only for 0.2.3, imported lazily by `_energy.py`), `threadpoolctl` 3.7.0→3.8.0, `python-dateutil`, and paper-only analysis extras in `.venv` (Jinja2, SciencePlots, autorank, baycomp, seaborn, statsmodels, scikit-posthocs, editable leafem). None of those enters the estimator path.

The leg matrix, with quapy shadow-copied beside this report instead of installed into either environment (neither venv touched — `shadow/020/quapy`, `shadow/023/quapy`, byte-identical copies):

| leg | interpreter | quapy | purpose |
|---|---|---|---|
| 020 | `.venv/bin/python` | 0.2.0 (its own) | the arms' toolchain, runner at HEAD |
| 023 | `.venv-quapy023/bin/python` | 0.2.3 (its own) | the candidate toolchain |
| 020x | `.venv/bin/python` | 0.2.3 (shadow on PYTHONPATH) | version change, interpreter fixed |
| 023x | `.venv-quapy023/bin/python` | 0.2.0 (shadow on PYTHONPATH) | interpreter change, version fixed |

Each leg prints its own `quapy.__version__`, python, numpy, scipy and sklearn into the job log, so the leg is provable from the artefact rather than from the directory name. The four cells of the 2x2, on the cells each pair shares:

- leg 020 vs leg 023x (quapy 0.2.0 on both interpreters): **20,090/20,090 bit-identical (100.00%)**
- leg 023 vs leg 020x (quapy 0.2.3 on both interpreters): **20,342/20,342 bit-identical (100.00%)**
- leg 020 vs leg 020x (arms' interpreter, 0.2.0 vs 0.2.3): **18,208/20,342 bit-identical (89.51%)**
- leg 020 vs leg 023 (arms' toolchain vs the candidate toolchain): **51,904/58,118 bit-identical (89.31%)**

The two same-version comparisons are 100%: the interpreter is irrelevant. The two same-interpreter comparisons move: the quapy version is the whole cause. `driftgate_impact.md` §1 adds the grid-membership proof (stored HDy estimates are multiples of 1/100, 0.2.3 ones of 1/99, 100% each way).

## 6. Schema conformance of the recomputed rows

The 16 arm-shared columns must be byte-identical in format, `min_calibration_samples` must be 5, and `n_leaves_retained` must carry the enclosing cell's leaf count (a placeholder would silently exempt the column from the published own-tree filter).

```
 leg  rows missing_shared_cols                  extra_cols  dt_ratio_bad  dt_ratio_examples  dist_bad  prev_bad  min_cal_not_5  tree_source_bad  n_leaves_distinct_values  cells_joinable_to_stored  n_leaves_matches_stored  n_leaves_mismatch
 020 58837                none kde_bandwidth,kde_bw_status             0                NaN         0         0              0                0                       414                     58837                    58837                  0
 023 58585                none kde_bandwidth,kde_bw_status             0                NaN         0         0              0                0                       414                     58585                    58585                  0
020x 20342                none kde_bandwidth,kde_bw_status             0                NaN         0         0              0                0                       256                     20342                    20342                  0
023x 20090                none kde_bandwidth,kde_bw_status             0                NaN         0         0              0                0                       251                     20090                    20090                  0
```

## 7. What each option would cost

Measured, not guessed. `scripts/driftgate_cost.py` reads the `/usr/bin/time -v` block each leg invocation wrote into its own log (`logs/<leg>_<registry>_chunk_*.txt.log`), splits it over the datasets in that chunk, and fits cpu-per-unit = c0 + c1·rows **across datasets** (the well-conditioned fit: every chunk holds a whole number of units of one or two datasets, so a per-unit/per-rows regression on chunks alone is collinear). Extrapolated over the two manifests the published arms consumed:

```
leg  datasets_fitted  datasets_missing_rate  c0_s_per_unit  c1_s_per_row                    manifest  units  core_hours_linear_model  core_hours_direct_per_dataset
023               93                      0      -0.566114       0.00073   manifests/full_design.txt 125400               418.943363                     459.096215
023               93                      0      -0.566114       0.00073 manifests/qp_new_paired.txt  83160                16.579136                       7.462921
```

Two extrapolations are shown: a linear model in dataset size, and a direct one that multiplies each dataset's own measured rate by its unit count in the manifest — the sample covers **all 57 paper and all 36 quapy datasets**, so no dataset needs to be guessed (`datasets_missing_rate` = 0). The direct figure is the one to quote, and it is an upper bound, because the load cost here is amortised over 6–60 units per chunk instead of the arms' 20.

A full re-run of both published arms under 0.2.3, all seven columns, is therefore about **467 core-hours** (paper 459 + quapy registry 7); the gate itself spent 6.16 CPU-hours to recompute its 116k cells.

And a one-column re-run is **not** one seventh of that. `cluster/driftgate_cost.slurm` runs the same 6-unit slice with one estimator at a time on qp_german (1.4k rows) and adult (45k rows); CPU-seconds per slice:

```
size_band   all   hdx  kdey   own
      mid 38.61 24.70 37.56 24.49
    small  1.74  1.51  1.37  1.48
```

On adult: dataset load + 3 tree fits + one column = 24 s, all seven columns = 39 s, `hdx` alone = 25 s. The tree fits dominate: re-running only `hdx` costs 64% of re-running everything, and `kdey` alone costs 97% because the KDE is the one expensive column. The cluster copies of the same probe (`logs/q023runcost_*_*.out`) are still queued behind another session's array on `QOSMaxMemoryPerUser`; the numbers above came from the local fallback `local_cost_probe.sh` on the session node, same conditions.

So the options price out roughly as: (i) new columns only — MS/DyS under 0.2.0, EDy under 0.2.3 — the cost of one extra column over the full design, no published column touched; (ii) the same sweep under 0.2.3 with a caption — same cost, one more caveat; (iii) re-derive the published `hdx` under 0.2.3, about 64% of the 467-core-hour full figure (97% for `kdey`), after which every downstream table, test and figure has to be rebuilt.

## 8. Verdict

**The gate does not pass.** `pacc` survives in the only sense that matters for the printed table (0.22% of cells move at the 6th decimal, no dataset mean moves at 3 decimals), but the other two checked columns do not:
- **`hdx` is not reproducible**: 85.6% of its 6,036 cells change their printed prevalence string (max |Δpred| 0.0100), and 151 of the 201 dataset×tree **mean-AE** values move at the three decimals the tables render (max shift 1.01e-02, i.e. a whole grid step of 1/99 leaking into the aggregate; RAE the same way, 150/201). The cause is a different search grid, not noise: stored estimates are 100% multiples of 1/100, 0.2.3 estimates 100% multiples of 1/99. (The means here are over the *sampled* cells, 6–60 units per dataset, so they are a representative estimate of how the published means move, not a recomputation of them; the per-cell statement is exact.)
- **`kdey` reproduces the 6th decimal in 88.3% of cells** and moves 3 of 279 dataset means at 3 decimals; but in 5 of 8,688 cells the ML fit chooses a different near-saturated optimum (|Δpred| up to 6.1e-02, |ΔAE| up to 8.2e-02), all of them on extreme-shift draws (`[0.95 0.05]`, `[0. 0.05 0.95]`). So it is *reproducible in aggregate, not cell by cell* — a version caveat would be honest for it, a silent merge would not.
- `acc` moves 0.18% of cells by ≤1e-5 and shifts no printed mean: fine to merge.
- `sld`, `sld_ts`, `leaf_em`: bit-exact everywhere, including AE.

Of the three forms offered, the evidence selects **(c) for `hdx`** — the published HDy column cannot sit in the same table as a 0.2.3-computed HDy — and **(b) is sufficient for `kdey`** and for `acc`/`pacc`. Nothing was submitted; the choice is yours.

### 8.1 The asymmetry that makes this cheaper than a rerun

`MS` and `DyS` **do not need 0.2.3 at all and do not change under it**: the `MS` class body is byte-identical in the two packages, and `DyS`'s class body differs only in `self.n_jobs = qp._get_njobs(n_jobs)`; its `aggregate` (8-bin histograms of P(+1), Hellinger divergence, `_ternary_search(tol=1e-5)`) is untouched. So an MS/DyS sweep run under `.venv` (quapy 0.2.0, the arms' own environment) is bit-comparable with the published columns by construction. `EDy` is the one genuinely 0.2.3-bound method — `class EDy(_EnergyDistanceCore, AggregativeSoftQuantifier)` exists only in 0.2.3 (`aggregative.py:2103`), is an energy-distance mixture-matching QP adapted from quantificationlib, works for binary **and** multiclass, and needs the optional `quadprog` package that only `.venv-quapy023` carries. It has no 0.2.0 counterpart to disagree with, so the version caveat attaches to exactly one new column.
That leaves three live options: (i) MS+DyS under `.venv`, EDy under `.venv-quapy023`, published columns untouched; (ii) everything new under 0.2.3 plus a documented version split; (iii) rerun the published arms' `hdx` column (and optionally `kdey`) under 0.2.3 — which per §7 costs about 64% (and 97%) of a full rerun, since the tree fits dominate.

## 9. Files, jobs, and what was deliberately not done

Scripts (all new, nothing pre-existing modified): `scripts/driftgate_index_stored.py`, `driftgate_select_units.py`, `driftgate_compare.py`, `driftgate_impact.py`, `driftgate_schema_check.py`, `driftgate_cost.py`, `driftgate_report.py`; job templates `cluster/driftgate_legs.slurm`, `cluster/driftgate_cost.slurm`. Artefacts: `stored_*.csv` (the read-only truth index), `sampled_*.csv` + `slices/` (the sampled design), `raw/<leg>/<registry>/` (recomputed rows), `driftgate_per_cell.csv` (156,668 rows), `driftgate_summary.csv`, `driftgate_coverage.csv`, `driftgate_impact.csv`, `driftgate_schema.csv`, `cost_price.csv`, `freeze_.venv.txt` / `freeze_.venv-quapy023.txt` (importlib.metadata dump — `pip freeze` does not work in `.venv`, it has no pip).

Arrays: 30303978 (paper, legs 020+023, 124 tasks), 30303979 (qp, 118), 30304280 (paper cross 2×2, 44), 30304281 (qp cross, 42); partition cpu_short, 1 cpu, 16G, 3h limit; logs `logs/q023driftgate_<jobid>_<task>.out` and per-leg `logs/<leg>_<registry>_<chunk>.txt.log`. The earlier pair 30303715/30303716 was cancelled by me after submission: they pointed at a tasklist path that did not exist, so every task exited 2 on the template's own existence check without writing anything.

Not done, on purpose: no arm directory was created under `results/raw/`, no `OWNER` file, no MS/DyS/EDy submission, nothing committed, neither venv touched (the 0.2.3 package was shadow-copied into `shadow/023/quapy` and put on `PYTHONPATH` to test the interpreter hypothesis), `paper/tables/` and `paper/figures/` untouched, `analysis.py` untouched, and the CSVs of the voided `voided_msdys_quapy020_2026-11-29/` MS/DyS output -- which stayed in the working area, not part of this deposit -- were never read as data.

