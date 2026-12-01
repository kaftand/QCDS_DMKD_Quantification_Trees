# Paper ranking tables, recreated from the raw results

Source: `/gpfs/data/bershteynlab/EMOD/kaftad01/lq2026/results/raw/L4_full_2026-10-16` (frozen arm, 8,935,064 rows / 5400 CSVs).  Regenerate with `python scripts/reproduce_paper_tables.py`.  Every definition is cited file:line in the last section; the script docstring is the normative copy.

## Inventory of the raw directory

* `min_calibration_samples` values present: [0, 1, 5].
* Estimators present (all 8, under every tree): ['acc', 'hdx', 'kdey', 'leaf_em', 'leaf_em_dynamic_pruning', 'pacc', 'sld', 'sld_ts'].
* **All seven paper quantifiers are present** (acc, hdx, kdey, leaf_em, pacc, sld, sld_ts), plus `leaf_em_dynamic_pruning`, which is **not one of the paper's quantifiers** (paper/README.md:33-34; scripts/paper_tables.py:45-48) and is excluded from the ranking tables — appendix B reports it separately.  hdx appears on binary datasets only (1,036,035 hdx rows, 0 of them on multiclass datasets).
* Datasets: 40 binary + 17 multiclass — matching the paper's 40/17.

## Which filter recipe the printed tables were made with

Mean |recomputed − printed| AE against `paper/tables/ae_*.csv` (840 binary / 408 multiclass printed cells).  `pub_own` = min_cal 5 + drop rows whose own tree is degenerate (paper/README.md:23-29; scripts/paper_tables.py:49, 212-226).  `upstream_own` = what upstream analysis.py:340-342 actually does (drop only min_cal==1, keeping min_cal 0 AND 5).  This table is the README-vs-code disagreement resolved by measurement:

| table | recipe | cells | mean \|Δ\| | median | max | within 0.0015 |
|---|---|---|---|---|---|---|
| binary | pub_own | 840 | 0.00031 | 0.00028 | 0.0020 | 99.2% |
| binary | upstream_own | 840 | 0.08209 | 0.05729 | 0.3716 | 6.7% |
| binary | all_own | 840 | 0.08562 | 0.06047 | 0.4220 | 7.4% |
| binary | pub_any | 840 | 0.01347 | 0.00457 | 0.2369 | 34.2% |
| binary | pub_none | 840 | 0.09686 | 0.07363 | 0.4602 | 15.7% |
| multiclass | pub_own | 306 | 0.00055 | 0.00038 | 0.0037 | 92.5% |
| multiclass | upstream_own | 306 | 0.07666 | 0.05636 | 0.3531 | 1.3% |
| multiclass | all_own | 306 | 0.08054 | 0.05749 | 0.3671 | 1.3% |
| multiclass | pub_any | 306 | 0.01187 | 0.00239 | 0.1078 | 46.7% |
| multiclass | pub_none | 306 | 0.02308 | 0.00639 | 0.2195 | 37.6% |

Only `pub_own` reproduces the printed cells at their rounding, so the tables below are `pub_own`; the full `upstream_own` variant is in appendix A (README and upstream code genuinely disagree about min_cal, so both are emitted); `pub_any` re-confirms the README's filter erratum (paper/README.md:88-132) on this machine.

## Table 1 — estimators ranked WITHIN each tree type

Rows sorted by the paper's own statistic (mean within-cell rank).  `by AE` and `by wins` are the alternative orderings on the same cells.  `wins` = dataset rows where the combo holds the unique lowest mean AE; rows whose minimum is an exact tie award no win and are counted under each block.  `printed mean rank` is the paper's within-tree `Mean Rank (per Tree)` row.


### Binary table (n = 40 datasets; within-tree Nemenyi CD = 1.4242)

**Gini (gini)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins | printed mean rank |
|---|---|---|---|---|---|---|---|
| leaf_em | 0.1550 | 2 | 2.35 | 1 | 13 | 2 | 2.35 |
| sld | 0.1549 | 1 | 3.12 | 2 | 19 | 1 | 3.12 |
| hdx | 0.1588 | 4 | 3.20 | 3 | 2 | 4 | 3.20 |
| kdey | 0.1595 | 5 | 3.38 | 4 | 1 | 5.5 | 3.38 |
| pacc | 0.1552 | 3 | 3.80 | 5 | 4 | 3 | 3.80 |
| sld_ts | 0.2163 | 7 | 5.85 | 6 | 1 | 5.5 | 5.85 |
| acc | 0.2044 | 6 | 6.30 | 7 | 0 | 7 | 6.30 |

*Tied-minimum (no-win) rows: 0; trial-level wins (diagnostic granularity of commit 8325db4): acc 9220, hdx 18480, kdey 8198, leaf_em 13157, pacc 9554, sld 19164, sld_ts 17511.*
**CQB (qcqb)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins | printed mean rank |
|---|---|---|---|---|---|---|---|
| sld | 0.1478 | 1 | 1.35 | 1 | 37 | 1 | 1.35 |
| pacc | 0.1894 | 2 | 3.10 | 2 | 2 | 2 | 3.08 |
| kdey | 0.1956 | 3 | 3.52 | 3 | 0 | 5.5 | 3.55 |
| hdx | 0.2000 | 4 | 4.22 | 4 | 0 | 5.5 | 4.22 |
| leaf_em | 0.2083 | 6 | 4.53 | 5 | 0 | 5.5 | 4.50 |
| acc | 0.2057 | 5 | 5.50 | 6 | 0 | 5.5 | 5.53 |
| sld_ts | 0.2264 | 7 | 5.78 | 7 | 1 | 3 | 5.78 |

*Tied-minimum (no-win) rows: 0; trial-level wins (diagnostic granularity of commit 8325db4): acc 6772, hdx 13269, kdey 5514, leaf_em 9391, pacc 6659, sld 23210, sld_ts 14403.*
**CEB (qeb)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins | printed mean rank |
|---|---|---|---|---|---|---|---|
| sld | 0.1491 | 1 | 1.35 | 1 | 37 | 1 | 1.35 |
| pacc | 0.1923 | 2 | 3.27 | 2 | 2 | 2 | 3.27 |
| kdey | 0.1979 | 3 | 3.45 | 3 | 0 | 5.5 | 3.45 |
| hdx | 0.2021 | 4 | 4.20 | 4 | 0 | 5.5 | 4.20 |
| leaf_em | 0.2106 | 6 | 4.42 | 5 | 0 | 5.5 | 4.42 |
| acc | 0.2097 | 5 | 5.55 | 6 | 0 | 5.5 | 5.55 |
| sld_ts | 0.2286 | 7 | 5.75 | 7 | 1 | 3 | 5.75 |

*Tied-minimum (no-win) rows: 0; trial-level wins (diagnostic granularity of commit 8325db4): acc 6887, hdx 13101, kdey 5577, leaf_em 9430, pacc 6809, sld 23082, sld_ts 14454.*

### Multiclass table (n = 17 datasets; within-tree Nemenyi CD = 1.8286)

**Gini (gini)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins | printed mean rank |
|---|---|---|---|---|---|---|---|
| sld | 0.3010 | 1 | 1.18 | 1 | 16 | 1 | 1.18 |
| kdey | 0.3614 | 2 | 2.71 | 2 | 0 | 4.5 | 2.71 |
| pacc | 0.3767 | 3 | 3.35 | 3 | 1 | 2 | 3.35 |
| acc | 0.3928 | 4 | 3.59 | 4 | 0 | 4.5 | 3.59 |
| leaf_em | 0.4002 | 5 | 4.41 | 5 | 0 | 4.5 | 4.41 |
| sld_ts | 0.6108 | 6 | 5.76 | 6 | 0 | 4.5 | 5.76 |

*Tied-minimum (no-win) rows: 0; trial-level wins (diagnostic granularity of commit 8325db4): acc 12832, kdey 15533, leaf_em 18044, pacc 14516, sld 24413, sld_ts 20630.*
**CQB (qcqb)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins | printed mean rank |
|---|---|---|---|---|---|---|---|
| sld | 0.3262 | 1 | 1.12 | 1 | 16 | 1 | 1.12 |
| kdey | 0.4072 | 2 | 2.47 | 2 | 0 | 4.5 | 2.53 |
| pacc | 0.4223 | 3 | 3.18 | 3 | 1 | 2 | 3.12 |
| acc | 0.4417 | 4 | 4.12 | 4 | 0 | 4.5 | 4.12 |
| leaf_em | 0.4545 | 5 | 4.41 | 5 | 0 | 4.5 | 4.41 |
| sld_ts | 0.6507 | 6 | 5.71 | 6 | 0 | 4.5 | 5.71 |

*Tied-minimum (no-win) rows: 0; trial-level wins (diagnostic granularity of commit 8325db4): acc 9873, kdey 11192, leaf_em 12531, pacc 10299, sld 28490, sld_ts 17089.*
**CEB (qeb)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins | printed mean rank |
|---|---|---|---|---|---|---|---|
| sld | 0.3481 | 1 | 1.00 | 1 | 17 | 1 | 1.06 |
| kdey | 0.4336 | 2 | 2.29 | 2 | 0 | 4 | 2.29 |
| pacc | 0.4524 | 3 | 3.24 | 3 | 0 | 4 | 3.18 |
| acc | 0.4813 | 4 | 4.35 | 4.5 | 0 | 4 | 4.35 |
| leaf_em | 0.4817 | 5 | 4.35 | 4.5 | 0 | 4 | 4.35 |
| sld_ts | 0.6671 | 6 | 5.76 | 6 | 0 | 4 | 5.76 |

*Tied-minimum (no-win) rows: 0; trial-level wins (diagnostic granularity of commit 8325db4): acc 9862, kdey 11249, leaf_em 12472, pacc 10475, sld 28328, sld_ts 17183.*

SLD's split personality is visible in the Gini blocks: mean AE puts sld last-to-third, per-cell wins put it near first, and the paper's mean rank — the statistic that produced the printed ordering — puts it in between.  Which statistic a reader quotes changes the verdict; the tables make that visible.

## Table 2 — all (tree, estimator) combos pooled

Same cells, ranked across every tree at once — the paper's pooled `Mean Rank` row.  Binary = 7 x 3 = 21 combos; multiclass = 6 x 3 = 18 (no HDy).


### Binary pooled (21 combos, n = 40 datasets; Nemenyi CD = 4.9518)


| tree/estimator | mean AE | by AE | mean rank | by rank | wins | by wins | printed mean rank |
|---|---|---|---|---|---|---|---|
| qcqb/sld | 0.1478 | 1 | 4.45 | 1 | 8 | 3 | 4.47 |
| gini/leaf_em | 0.1550 | 4 | 4.70 | 2 | 10 | 2 | 4.70 |
| qeb/sld | 0.1491 | 2 | 4.75 | 3 | 4 | 4 | 4.72 |
| gini/hdx | 0.1588 | 6 | 5.50 | 4 | 1 | 6.5 | 5.50 |
| gini/pacc | 0.1552 | 5 | 5.83 | 5 | 3 | 5 | 5.83 |
| gini/kdey | 0.1595 | 7 | 5.88 | 6 | 1 | 6.5 | 5.88 |
| gini/sld | 0.1549 | 3 | 6.50 | 7 | 11 | 1 | 6.47 |
| qcqb/pacc | 0.1894 | 8 | 10.30 | 8 | 0 | 14.5 | 10.28 |
| qcqb/kdey | 0.1956 | 10 | 11.55 | 9 | 0 | 14.5 | 11.55 |
| qeb/pacc | 0.1923 | 9 | 11.72 | 10 | 0 | 14.5 | 11.75 |
| qeb/kdey | 0.1979 | 11 | 12.43 | 11 | 0 | 14.5 | 12.43 |
| qcqb/hdx | 0.2000 | 12 | 12.93 | 12 | 0 | 14.5 | 12.90 |
| gini/sld_ts | 0.2163 | 19 | 13.05 | 13 | 0 | 14.5 | 13.05 |
| gini/acc | 0.2044 | 14 | 13.40 | 14 | 0 | 14.5 | 13.38 |
| qcqb/leaf_em | 0.2083 | 16 | 13.71 | 15 | 0 | 14.5 | 13.66 |
| qeb/hdx | 0.2021 | 13 | 14.03 | 16 | 0 | 14.5 | 14.03 |
| qeb/leaf_em | 0.2106 | 18 | 14.71 | 17 | 0 | 14.5 | 14.76 |
| qcqb/acc | 0.2057 | 15 | 15.25 | 18 | 0 | 14.5 | 15.30 |
| qcqb/sld_ts | 0.2264 | 20 | 16.50 | 19 | 0 | 14.5 | 16.50 |
| qeb/acc | 0.2097 | 17 | 16.88 | 20 | 0 | 14.5 | 16.90 |
| qeb/sld_ts | 0.2286 | 21 | 16.95 | 21 | 0 | 14.5 | 16.95 |

*Tied-minimum (no-win) rows: 2; most wins: gini/sld (11), gini/leaf_em (10), qcqb/sld (8), qeb/sld (4).*

### Multiclass pooled (18 combos, n = 17 datasets; Nemenyi CD = 6.3881)


| tree/estimator | mean AE | by AE | mean rank | by rank | wins | by wins | printed mean rank |
|---|---|---|---|---|---|---|---|
| gini/sld | 0.3010 | 1 | 1.65 | 1 | 12 | 1 | 1.65 |
| qcqb/sld | 0.3262 | 2 | 2.82 | 2 | 3 | 2 | 2.88 |
| gini/kdey | 0.3614 | 4 | 4.24 | 3 | 0 | 11.5 | 4.24 |
| qeb/sld | 0.3481 | 3 | 4.59 | 4 | 1 | 3.5 | 4.65 |
| gini/pacc | 0.3767 | 5 | 5.65 | 5 | 1 | 3.5 | 5.59 |
| gini/acc | 0.3928 | 6 | 6.41 | 6 | 0 | 11.5 | 6.41 |
| qcqb/kdey | 0.4072 | 8 | 7.71 | 7 | 0 | 11.5 | 7.76 |
| gini/leaf_em | 0.4002 | 7 | 8.47 | 8 | 0 | 11.5 | 8.29 |
| qcqb/pacc | 0.4223 | 9 | 8.76 | 9 | 0 | 11.5 | 8.71 |
| qeb/kdey | 0.4336 | 10 | 9.94 | 10 | 0 | 11.5 | 9.94 |
| qcqb/acc | 0.4417 | 11 | 11.12 | 11 | 0 | 11.5 | 11.24 |
| qcqb/leaf_em | 0.4545 | 13 | 11.35 | 12 | 0 | 11.5 | 11.47 |
| qeb/pacc | 0.4524 | 12 | 11.82 | 13 | 0 | 11.5 | 11.71 |
| qeb/leaf_em | 0.4817 | 15 | 13.47 | 14 | 0 | 11.5 | 13.47 |
| qeb/acc | 0.4813 | 14 | 14.41 | 15 | 0 | 11.5 | 14.41 |
| gini/sld_ts | 0.6108 | 16 | 15.65 | 16 | 0 | 11.5 | 15.65 |
| qcqb/sld_ts | 0.6507 | 17 | 16.12 | 17 | 0 | 11.5 | 16.12 |
| qeb/sld_ts | 0.6671 | 18 | 16.82 | 18 | 0 | 11.5 | 16.82 |

*Tied-minimum (no-win) rows: 0; most wins: gini/sld (12), qcqb/sld (3), qeb/sld (1), gini/pacc (1).*

### SLD+CQB sanity check

* paper's statistic (mean within-cell rank): (qcqb, sld) is **1 of 21** — recomputed 4.45 vs printed 4.47; top combo qcqb/sld at 4.45; top four recomputed ['qcqb/sld', 'gini/leaf_em', 'qeb/sld', 'gini/hdx'] vs printed ['qcqb/sld', 'gini/leaf_em', 'qeb/sld', 'gini/hdx'].
* by mean AE (qcqb, sld) is 1 of 21; by pooled unique-min wins 3 of 21.  The README's claim (paper/README.md:165) is made in the paper's statistic — mean rank — and it is that ordering this table reproduces.
* max recomputed-vs-printed mean-rank drift: binary 0.05 pooled / 0.03 within-tree; multiclass 0.18 / 0.06.  The README allows 0.30 for a table printed to 3 decimals (paper/README.md:63-67).

## Appendix A — the min_cal ∈ {0,5} variant (what upstream analysis.py actually does)

Emitted because paper/README.md:23-25 and quantification_paper/analysis.py:340-342 disagree about min_cal; the reproduction table above says this is NOT the paper's population.  Same cells otherwise; rows sorted by mean rank.


### Binary pooled, min_cal in {0,5}


| tree/estimator | mean AE | by AE | mean rank | by rank | wins | by wins |
|---|---|---|---|---|---|---|
| gini/hdx | 0.1933 | 3 | 4.35 | 1 | 9 | 1 |
| gini/kdey | 0.1922 | 2 | 4.42 | 2.5 | 5 | 4 |
| gini/pacc | 0.1900 | 1 | 4.42 | 2.5 | 7 | 2.5 |
| gini/acc | 0.2136 | 4 | 7.33 | 4 | 0 | 16 |
| gini/leaf_em | 0.2233 | 5 | 8.05 | 5 | 7 | 2.5 |
| qcqb/pacc | 0.2376 | 7 | 9.12 | 6 | 0 | 16 |
| qcqb/hdx | 0.2398 | 9 | 9.22 | 7 | 0 | 16 |
| qcqb/kdey | 0.2394 | 8 | 9.72 | 8 | 3 | 5.5 |
| qcqb/acc | 0.2373 | 6 | 10.10 | 9.5 | 0 | 16 |
| qeb/hdx | 0.2414 | 12 | 10.10 | 9.5 | 1 | 9 |
| qeb/pacc | 0.2400 | 10 | 10.30 | 11 | 0 | 16 |
| qcqb/sld | 0.2610 | 14 | 10.80 | 12 | 2 | 7 |
| qeb/kdey | 0.2414 | 13 | 10.88 | 13 | 0 | 16 |
| qeb/sld | 0.2634 | 15 | 11.50 | 14 | 1 | 9 |
| qeb/acc | 0.2400 | 11 | 11.57 | 15 | 0 | 16 |
| gini/sld | 0.2714 | 16 | 12.00 | 16 | 3 | 5.5 |
| qcqb/leaf_em | 0.3137 | 17 | 14.49 | 17 | 0 | 16 |
| qeb/leaf_em | 0.3169 | 18 | 15.51 | 18 | 1 | 9 |
| gini/sld_ts | 0.4204 | 19 | 18.70 | 19 | 0 | 16 |
| qcqb/sld_ts | 0.4301 | 20 | 18.85 | 20 | 0 | 16 |
| qeb/sld_ts | 0.4341 | 21 | 19.55 | 21 | 0 | 16 |

*Tied-min rows: 1.*

**Gini (gini)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins |
|---|---|---|---|---|---|---|
| hdx | 0.1933 | 3 | 2.48 | 1.5 | 11 | 1 |
| kdey | 0.1922 | 2 | 2.48 | 1.5 | 7 | 4 |
| pacc | 0.1900 | 1 | 2.60 | 3 | 8 | 2.5 |
| leaf_em | 0.2233 | 5 | 4.12 | 4 | 8 | 2.5 |
| acc | 0.2136 | 4 | 4.55 | 5 | 0 | 7 |
| sld | 0.2714 | 6 | 5.03 | 6 | 5 | 5 |
| sld_ts | 0.4204 | 7 | 6.75 | 7 | 1 | 6 |

**CQB (qcqb)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins |
|---|---|---|---|---|---|---|
| hdx | 0.2398 | 4 | 2.85 | 1 | 11 | 2 |
| pacc | 0.2376 | 2 | 3.02 | 2 | 6 | 3 |
| kdey | 0.2394 | 3 | 3.08 | 3 | 4 | 4 |
| acc | 0.2373 | 1 | 3.48 | 4 | 3 | 5.5 |
| sld | 0.2610 | 5 | 3.73 | 5 | 12 | 1 |
| leaf_em | 0.3137 | 6 | 5.10 | 6 | 3 | 5.5 |
| sld_ts | 0.4301 | 7 | 6.75 | 7 | 1 | 7 |

**CEB (qeb)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins |
|---|---|---|---|---|---|---|
| hdx | 0.2414 | 3 | 2.83 | 1 | 11 | 2 |
| pacc | 0.2400 | 1 | 2.98 | 2 | 6 | 3 |
| kdey | 0.2414 | 4 | 3.08 | 3 | 5 | 4 |
| acc | 0.2400 | 2 | 3.50 | 4 | 2 | 6 |
| sld | 0.2634 | 5 | 3.70 | 5 | 12 | 1 |
| leaf_em | 0.3169 | 6 | 5.15 | 6 | 3 | 5 |
| sld_ts | 0.4341 | 7 | 6.78 | 7 | 1 | 7 |

### Multiclass pooled, min_cal in {0,5}


| tree/estimator | mean AE | by AE | mean rank | by rank | wins | by wins |
|---|---|---|---|---|---|---|
| gini/kdey | 0.4076 | 3 | 3.94 | 1 | 5 | 1.5 |
| gini/pacc | 0.4175 | 5 | 4.53 | 2.5 | 2 | 4 |
| gini/sld | 0.3830 | 1 | 4.53 | 2.5 | 5 | 1.5 |
| qcqb/sld | 0.3872 | 2 | 4.71 | 4 | 3 | 3 |
| qcqb/kdey | 0.4246 | 6 | 4.94 | 5 | 1 | 5.5 |
| gini/acc | 0.4258 | 7 | 5.29 | 6 | 1 | 5.5 |
| qeb/sld | 0.4133 | 4 | 6.65 | 7 | 0 | 12.5 |
| qeb/kdey | 0.4552 | 8 | 7.76 | 8 | 0 | 12.5 |
| qcqb/pacc | 0.4602 | 10 | 8.06 | 9.5 | 0 | 12.5 |
| qcqb/acc | 0.4587 | 9 | 8.06 | 9.5 | 0 | 12.5 |
| qeb/pacc | 0.4908 | 11 | 10.82 | 11 | 0 | 12.5 |
| gini/leaf_em | 0.5019 | 13 | 10.94 | 12 | 0 | 12.5 |
| qeb/acc | 0.4935 | 12 | 11.35 | 13 | 0 | 12.5 |
| qcqb/leaf_em | 0.6056 | 14 | 14.24 | 14 | 0 | 12.5 |
| qeb/leaf_em | 0.6464 | 15 | 15.24 | 15 | 0 | 12.5 |
| gini/sld_ts | 0.7240 | 16 | 15.94 | 16 | 0 | 12.5 |
| qcqb/sld_ts | 0.7761 | 17 | 16.76 | 17 | 0 | 12.5 |
| qeb/sld_ts | 0.7905 | 18 | 17.24 | 18 | 0 | 12.5 |

*Tied-min rows: 0.*

**Gini (gini)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins |
|---|---|---|---|---|---|---|
| kdey | 0.4076 | 2 | 2.18 | 1 | 5 | 2 |
| sld | 0.3830 | 1 | 2.53 | 2 | 8 | 1 |
| pacc | 0.4175 | 3 | 2.59 | 3 | 3 | 3 |
| acc | 0.4258 | 4 | 3.00 | 4 | 1 | 4 |
| leaf_em | 0.5019 | 5 | 4.76 | 5 | 0 | 5.5 |
| sld_ts | 0.7240 | 6 | 5.94 | 6 | 0 | 5.5 |

**CQB (qcqb)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins |
|---|---|---|---|---|---|---|
| kdey | 0.4246 | 2 | 1.82 | 1 | 4 | 2 |
| sld | 0.3872 | 1 | 1.88 | 2 | 11 | 1 |
| pacc | 0.4602 | 4 | 3.12 | 3 | 2 | 3 |
| acc | 0.4587 | 3 | 3.18 | 4 | 0 | 5 |
| leaf_em | 0.6056 | 5 | 5.12 | 5 | 0 | 5 |
| sld_ts | 0.7761 | 6 | 5.88 | 6 | 0 | 5 |

**CEB (qeb)**

| estimator | mean AE | by AE | mean rank | by rank | wins | by wins |
|---|---|---|---|---|---|---|
| kdey | 0.4552 | 2 | 1.76 | 1 | 5 | 2 |
| sld | 0.4133 | 1 | 1.88 | 2 | 11 | 1 |
| pacc | 0.4908 | 3 | 3.00 | 3 | 1 | 3 |
| acc | 0.4935 | 4 | 3.35 | 4 | 0 | 5 |
| leaf_em | 0.6464 | 5 | 5.12 | 5 | 0 | 5 |
| sld_ts | 0.7905 | 6 | 5.88 | 6 | 0 | 5 |


## Appendix B — leaf_em_dynamic_pruning (in the raw CSVs, NOT in the paper)

Present in the frozen arm, never printed (paper/README.md:33-34).  Ranked among all eight estimators — ranks/wins below are over that 8-estimator set (24/21 combos), which is a *different table* from the paper's, not a reproduction check.  Top 9 combos per table by mean within-cell rank of the 8-set:

**Binary**

| tree/estimator | mean AE | by AE | mean rank | by rank | wins | by wins |
|---|---|---|---|---|---|---|
| qcqb/sld | 0.1478 | 1 | 4.90 | 1 | 8 | 2 |
| qeb/sld | 0.1491 | 2 | 5.20 | 2 | 4 | 3 |
| gini/leaf_em_dynamic_pruning | 0.1550 | 4.5 | 5.35 | 3.5 | 0 | 15.5 |
| gini/leaf_em | 0.1550 | 4.5 | 5.35 | 3.5 | 0 | 15.5 |
| gini/hdx | 0.1588 | 7 | 6.38 | 5 | 1 | 5.5 |
| gini/pacc | 0.1552 | 6 | 6.80 | 6.5 | 3 | 4 |
| gini/kdey | 0.1595 | 8 | 6.80 | 6.5 | 1 | 5.5 |
| gini/sld | 0.1549 | 3 | 7.25 | 8 | 11 | 1 |
| qcqb/pacc | 0.1894 | 9 | 11.80 | 9 | 0 | 15.5 |

**Multiclass**

| tree/estimator | mean AE | by AE | mean rank | by rank | wins | by wins |
|---|---|---|---|---|---|---|
| gini/sld | 0.3010 | 1 | 1.65 | 1 | 12 | 1 |
| qcqb/sld | 0.3262 | 2 | 3.00 | 2 | 3 | 2 |
| gini/kdey | 0.3614 | 4 | 4.82 | 3 | 0 | 13 |
| qeb/sld | 0.3481 | 3 | 4.88 | 4 | 1 | 3.5 |
| gini/pacc | 0.3767 | 5 | 6.47 | 5 | 1 | 3.5 |
| gini/acc | 0.3928 | 7 | 7.24 | 6 | 0 | 13 |
| gini/leaf_em_dynamic_pruning | 0.3830 | 6 | 8.00 | 7 | 0 | 13 |
| qcqb/kdey | 0.4072 | 9 | 8.82 | 8 | 0 | 13 |
| gini/leaf_em | 0.4002 | 8 | 9.71 | 9 | 0 | 13 |

## Definitions used, with sources

* **Metric: raw AE** = sum of |p_true − p_hat| over classes (range 0–2, no scale normalisation): src/leafem/experiment/runner_matrix.py:423-424 (`_ae`); paper/README.md:21-22.  RAE/NKLD are in the CSVs but no printed ranking uses them (scripts/paper_tables.py:225-226 averages `.AE`).
* **min_calibration_samples == 5** for the printed tables: scripts/paper_tables.py:49; paper/README.md:23-25 — confirmed empirically by the reproduction table at the top.  Upstream analysis.py:340-342 instead keeps {0,5}: a real README/code disagreement; appendix A is that variant's full tables.
* **Degenerate rows dropped per column, not per trial** (`n_leaves_retained <= 1`): scripts/paper_tables.py:50, 183, 218-226; upstream quantification_paper/analysis.py:357, 407.  The paper's prose reading (whole-trial) does not reproduce the tables — paper/README.md:88-132; re-measured here as `pub_any`.
* **Aggregation**: cell = mean AE over the surviving trials of (dataset, tree, estimator) — micro over seed, dt_ratio, train_distribution, test_distribution (scripts/paper_tables.py:182, 225-226); the dataset is the unit of ranking, macro and equally weighted across datasets (paper/README.md:30-31; scripts/paper_tables.py:250-271).
* **Printed ranking statistic: mean within-cell rank** (rank per dataset row with average ties, then averaged over datasets): scripts/paper_tables.py:243-271 (`mean_ranks`); upstream create_latex_rank.py:56-57.  Not mean error, not win count — both disagree with it here, which is why all three orderings are printed side by side.
* **Wins (task definition)**: unique lowest value in a dataset row of the printed table; exact ties at the row minimum award nothing and are counted; never broken by column order (rule of commit 8325db4).  `wins_trial` columns are the trial-level granularity of the variant reports, diagnostic only.
* **`rank_cells.py` does not exist** in either repo (both trees searched); the rank code of record is `scripts/paper_tables.py::mean_ranks` / upstream `create_latex_rank.py`.
* **leaf_em_dynamic_pruning is not in the printed tables**: paper/README.md:33-34; scripts/paper_tables.py:45-48 (upstream likewise excludes it from plots: analysis.py:174-175).
* **Binary and multiclass are never pooled** — shared row labels denote different datasets (paper/README.md:37-48); the "7 x 3 = 21" pooled table is the binary one.

Nemenyi CDs quoted per block come from scripts/paper_tables.py:274-287 (`nemensyi_cd`, with the load-bearing /sqrt(2)).  Under this checkout's scipy (1.17.1) they land at 4.9518 / 1.4242 / 6.3881 / 1.8286 against the paper's printed 4.9518 / 1.4245 / 6.3887 / 1.8288 — the binary pooled CD exactly, the other three differ in the 4th decimal.  The repo's own results/paper_check_*.json artifacts show the identical drift, so this is a scipy studentized_range ppf difference and not a recipe difference; paper/README.md:68-71's 'reproduces all four to 4 decimals' therefore holds to the printed precision except in that last digit, in this environment.


## Appendix C — per min_calibration_samples, per dataset (mean AE ± SD)

The paper's published tables average ONE stratum: `min_calibration_samples == 5` (scripts/paper_tables.py:49; paper/README.md:23-29).  This appendix recomputes the same cells under each min_cal the raw grid actually swept — 0, 1 and 5 — with the identical recipe otherwise, per dataset, and adds the spread the printed tables never carried.  Read the summary table first, because it doubles as the evidence for the filter itself: all three strata are compared against the SAME printed cells of `paper/tables/ae_*.csv` — the printed cells are keyed by dataset x tree x estimator, not by stratum — and only min_cal 5 lands at the printed rounding (mean |Δ| 0.00031 binary / 0.00055 multiclass, 99.2% / 92.5% within 0.0015, the same two figures the recipe table at the top of this report measures independently), while min_cal 0 sits at 0.14359 / 0.14619 and min_cal 1 at 0.09286 / 0.09329, agreeing in only 5.0% / 0.3% and 6.4% / 3.3% of cells with the printed rounding.  That gap is the quantifier of what a wrong min_cal costs, and it is the reason min_cal 0 and 1 are shown as their own strata rather than as a check on Table 1.  The strata are also not equally populated AFTER the filter, and not because the design differs: every stratum holds ~2,880 rows per dataset x tree x estimator, but the published own-tree degeneracy filter removes a different fraction of each — 5.9% of min_cal 0 rows are single-node, against 9.8% at min_cal 1 and 23.1% at min_cal 5, so a median cell keeps 2,880 / 2,741 / 2,315 rows respectively in the binary table.  An SD quoted for min_cal 5 therefore averages fewer and differently-selected rows than one quoted for min_cal 0: they are not the same spread, and the `median rows/cell` column is printed in every block so no one has to assume 60.

Cell format is `mean ± SD`.  SD is the SAMPLE standard deviation (ddof=1) over the surviving trial rows that build one dataset x tree x estimator cell inside the stratum — that is, over seed, dt_ratio and the train/test distribution pair — after the published own-tree degeneracy filter.  It is not an SD across datasets, not a standard error, and not the ± of any printed cell in the paper.

Ordered below by stratum, then by table.  `rows` is the number of raw trial rows the stratum averages over; `median rows/cell` is what one dataset x tree x estimator cell is built from, and it is the honest answer to "is the SD over 60 rows or 20" — it is neither, see the note above.  `mean SD` is the average of the ± values, so a stratum whose cells are internally noisy shows here even when its means agree.  `vs printed` columns are against `paper/tables/ae_*.csv`.  In Appendix C every stratum has a value there, because a printed cell is keyed by dataset x tree x estimator and not by stratum: the min_cal 0 and 1 rows say how far the paper's printed table sits from a different min_cal, which is a measurement and not a reproduction check.  In Appendix D they are em-dashed — the paper printed no per-split-ratio figure anywhere, and borrowing the pooled Table 1 values would flatter all four strata at once, since those pooled values average exactly them.  Neither appendix has a paper SD to compare against (`grep -n '\.std(' analysis.py create_latex.py create_latex_rank.py` in the paper repo is empty), so every ± here is ours.  `top by mean rank` is the stratum's winner under the paper's statistic, and `Spearman vs printed ordering` is the rank correlation against the ordering of Table 1 / Table 2 (min_cal 5), i.e. whether the stratum reorders the paper's result at all.


| min_calibration_samples | table | rows | median rows/cell | cells | mean AE | mean SD | printed cells | mean \|Δ\| vs printed | within 0.0015 | top by mean rank | Spearman vs printed ordering |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | binary | 2,268,806 | 2,880 | 840 | 0.3279 | 0.3243 | 840 | 0.14359 | 5.0% | gini/pacc | 0.3052 |
| 0 | multiclass | 180,972 | 600 | 306 | 0.5773 | 0.3384 | 306 | 0.14619 | 0.3% | qcqb/kdey | 0.6773 |
| 1 | binary | 2,166,528 | 2,741 | 840 | 0.2787 | 0.2880 | 840 | 0.09286 | 6.4% | gini/pacc | 0.7403 |
| 1 | multiclass | 178,769 | 600 | 306 | 0.5287 | 0.3159 | 306 | 0.09329 | 3.3% | gini/kdey | 0.8989 |
| 5 | binary | 1,834,403 | 2,315 | 840 | 0.1889 | 0.2106 | 840 | 0.00031 | 99.2% | qcqb/sld | 0.9468 |
| 5 | multiclass | 165,885 | 571 | 306 | 0.4450 | 0.2952 | 306 | 0.00055 | 92.5% | gini/sld | 0.9567 |

### min_calibration_samples = 0


**Binary (n = 40 datasets).  Winner under the paper's statistic: gini/pacc at mean rank 4.47; mean AE winner gini/pacc.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.059 ± 0.079 | 0.061 ± 0.080 | 0.062 ± 0.081 | 0.131 ± 0.110 | 0.058 ± 0.079 | 0.373 ± 0.288 | 0.728 ± 0.626 |
| avila | 0.056 ± 0.092 | 0.056 ± 0.093 | 0.056 ± 0.092 | 0.111 ± 0.145 | 0.056 ± 0.092 | 0.252 ± 0.261 | 0.382 ± 0.493 |
| bike_binary | 0.064 ± 0.113 | 0.064 ± 0.113 | 0.064 ± 0.113 | 0.095 ± 0.113 | 0.064 ± 0.113 | 0.251 ± 0.216 | 0.459 ± 0.532 |
| blog_feedback_binary | 0.061 ± 0.081 | 0.061 ± 0.081 | 0.064 ± 0.084 | 0.183 ± 0.150 | 0.061 ± 0.081 | 0.429 ± 0.333 | 0.797 ± 0.643 |
| breast_cancer_cont | 0.214 ± 0.267 | 0.223 ± 0.310 | 0.216 ± 0.271 | 0.148 ± 0.220 | 0.214 ± 0.267 | 0.203 ± 0.231 | 0.309 ± 0.435 |
| breast_cancer_int | 0.173 ± 0.216 | 0.183 ± 0.261 | 0.175 ± 0.225 | 0.117 ± 0.134 | 0.173 ± 0.216 | 0.155 ± 0.171 | 0.274 ± 0.411 |
| cars_binary | 0.132 ± 0.228 | 0.137 ± 0.252 | 0.132 ± 0.228 | 0.118 ± 0.184 | 0.132 ± 0.228 | 0.157 ± 0.217 | 0.247 ± 0.424 |
| concrete_binary | 0.311 ± 0.375 | 0.311 ± 0.394 | 0.310 ± 0.374 | 0.280 ± 0.305 | 0.310 ± 0.375 | 0.391 ± 0.340 | 0.622 ± 0.613 |
| contraceptive_binary | 0.500 ± 0.475 | 0.481 ± 0.473 | 0.493 ± 0.471 | 0.521 ± 0.447 | 0.498 ± 0.473 | 0.571 ± 0.423 | 0.903 ± 0.669 |
| credit_appl | 0.330 ± 0.374 | 0.333 ± 0.395 | 0.331 ± 0.375 | 0.227 ± 0.299 | 0.330 ± 0.374 | 0.368 ± 0.331 | 0.638 ± 0.603 |
| credit_cards | 0.173 ± 0.217 | 0.173 ± 0.216 | 0.175 ± 0.217 | 0.433 ± 0.349 | 0.173 ± 0.217 | 0.576 ± 0.433 | 0.887 ± 0.698 |
| diamonds_binary | 0.041 ± 0.058 | 0.041 ± 0.059 | 0.041 ± 0.058 | 0.107 ± 0.082 | 0.041 ± 0.058 | 0.324 ± 0.271 | 0.621 ± 0.622 |
| dota2 | 0.444 ± 0.452 | 0.457 ± 0.470 | 0.456 ± 0.469 | 0.869 ± 0.622 | 0.444 ± 0.452 | 0.691 ± 0.508 | 0.919 ± 0.669 |
| drugs_binary | 0.268 ± 0.313 | 0.268 ± 0.318 | 0.268 ± 0.313 | 0.236 ± 0.267 | 0.268 ± 0.313 | 0.424 ± 0.340 | 0.726 ± 0.625 |
| energy_binary | 0.093 ± 0.150 | 0.093 ± 0.151 | 0.093 ± 0.151 | 0.281 ± 0.275 | 0.093 ± 0.150 | 0.411 ± 0.345 | 0.716 ± 0.651 |
| fifa19_binary | 0.084 ± 0.107 | 0.084 ± 0.107 | 0.084 ± 0.107 | 0.124 ± 0.103 | 0.084 ± 0.107 | 0.388 ± 0.308 | 0.730 ± 0.626 |
| flare | 0.634 ± 0.528 | 0.642 ± 0.512 | 0.613 ± 0.500 | 0.578 ± 0.479 | 0.608 ± 0.518 | 0.579 ± 0.438 | 0.905 ± 0.649 |
| grid_stability | 0.117 ± 0.177 | 0.118 ± 0.179 | 0.117 ± 0.177 | 0.224 ± 0.238 | 0.117 ± 0.177 | 0.387 ± 0.323 | 0.680 ± 0.622 |
| internet_ads | 0.174 ± 0.248 | 0.205 ± 0.329 | 0.174 ± 0.248 | 0.224 ± 0.297 | 0.174 ± 0.248 | 0.269 ± 0.310 | 0.262 ± 0.373 |
| magic | 0.098 ± 0.141 | 0.098 ± 0.142 | 0.098 ± 0.141 | 0.163 ± 0.148 | 0.098 ± 0.141 | 0.392 ± 0.311 | 0.720 ± 0.626 |
| mini_boone | 0.023 ± 0.037 | 0.022 ± 0.038 | 0.023 ± 0.037 | 0.049 ± 0.047 | 0.023 ± 0.037 | 0.243 ± 0.206 | 0.453 ± 0.514 |
| mushroom | 0.013 ± 0.033 | 0.011 ± 0.034 | 0.013 ± 0.033 | 0.018 ± 0.022 | 0.013 ± 0.033 | 0.013 ± 0.033 | 0.014 ± 0.038 |
| music | 0.647 ± 0.539 | 0.653 ± 0.556 | 0.648 ± 0.540 | 0.725 ± 0.575 | 0.647 ± 0.539 | 0.623 ± 0.465 | 0.920 ± 0.661 |
| musk | 0.153 ± 0.238 | 0.159 ± 0.261 | 0.153 ± 0.238 | 0.211 ± 0.272 | 0.153 ± 0.238 | 0.312 ± 0.298 | 0.433 ± 0.503 |
| news_popularity_binary | 0.247 ± 0.307 | 0.249 ± 0.315 | 0.249 ± 0.315 | 0.626 ± 0.511 | 0.247 ± 0.307 | 0.622 ± 0.461 | 0.890 ± 0.696 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.013 ± 0.020 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.017 ± 0.033 | 0.016 ± 0.034 | 0.017 ± 0.033 | 0.018 ± 0.018 | 0.017 ± 0.033 | 0.032 ± 0.045 | 0.034 ± 0.064 |
| phishing | 0.046 ± 0.070 | 0.045 ± 0.069 | 0.049 ± 0.072 | 0.041 ± 0.038 | 0.046 ± 0.070 | 0.134 ± 0.119 | 0.190 ± 0.299 |
| skillcraft_binary | 0.247 ± 0.294 | 0.249 ± 0.305 | 0.247 ± 0.294 | 0.275 ± 0.247 | 0.247 ± 0.294 | 0.460 ± 0.354 | 0.819 ± 0.655 |
| spambase | 0.106 ± 0.162 | 0.107 ± 0.164 | 0.107 ± 0.162 | 0.119 ± 0.139 | 0.106 ± 0.162 | 0.252 ± 0.223 | 0.395 ± 0.478 |
| student_alcohol | 0.552 ± 0.500 | 0.541 ± 0.511 | 0.552 ± 0.500 | 0.619 ± 0.509 | 0.552 ± 0.500 | 0.580 ± 0.440 | 0.906 ± 0.665 |
| student_performance | 0.270 ± 0.307 | 0.268 ± 0.328 | 0.270 ± 0.307 | 0.192 ± 0.202 | 0.270 ± 0.307 | 0.345 ± 0.283 | 0.568 ± 0.562 |
| superconductor_binary | 0.041 ± 0.062 | 0.041 ± 0.063 | 0.043 ± 0.064 | 0.045 ± 0.045 | 0.040 ± 0.062 | 0.190 ± 0.171 | 0.283 ± 0.365 |
| telco_churn | 0.228 ± 0.283 | 0.228 ± 0.285 | 0.226 ± 0.281 | 0.304 ± 0.257 | 0.227 ± 0.283 | 0.507 ± 0.385 | 0.882 ± 0.694 |
| theorem_binary | 0.513 ± 0.491 | 0.506 ± 0.499 | 0.514 ± 0.491 | 0.625 ± 0.527 | 0.513 ± 0.491 | 0.561 ± 0.435 | 0.831 ± 0.645 |
| turk_student_eval_binary | 0.573 ± 0.520 | 0.579 ± 0.460 | 0.533 ± 0.458 | 0.706 ± 0.545 | 0.565 ± 0.513 | 0.607 ± 0.443 | 0.929 ± 0.668 |
| video_game_sales_binary | 0.216 ± 0.270 | 0.216 ± 0.271 | 0.216 ± 0.270 | 0.492 ± 0.412 | 0.216 ± 0.270 | 0.538 ± 0.418 | 0.877 ± 0.688 |
| voice_gender | 0.064 ± 0.100 | 0.063 ± 0.097 | 0.064 ± 0.100 | 0.038 ± 0.052 | 0.064 ± 0.100 | 0.099 ± 0.102 | 0.134 ± 0.229 |
| wine_binary | 0.231 ± 0.286 | 0.231 ± 0.287 | 0.232 ± 0.288 | 0.406 ± 0.349 | 0.231 ± 0.286 | 0.523 ± 0.406 | 0.873 ± 0.683 |
| yeast_binary | 0.458 ± 0.458 | 0.466 ± 0.472 | 0.458 ± 0.458 | 0.521 ± 0.445 | 0.458 ± 0.458 | 0.558 ± 0.416 | 0.882 ± 0.670 |

**CQB (qcqb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.077 ± 0.122 | 0.072 ± 0.111 | 0.082 ± 0.125 | 0.192 ± 0.214 | 0.078 ± 0.122 | 0.172 ± 0.171 | 0.366 ± 0.418 |
| avila | 0.186 ± 0.322 | 0.200 ± 0.373 | 0.198 ± 0.358 | 0.423 ± 0.479 | 0.184 ± 0.318 | 0.295 ± 0.354 | 0.481 ± 0.503 |
| bike_binary | 0.111 ± 0.190 | 0.095 ± 0.166 | 0.112 ± 0.194 | 0.221 ± 0.239 | 0.111 ± 0.189 | 0.213 ± 0.200 | 0.562 ± 0.580 |
| blog_feedback_binary | 0.068 ± 0.102 | 0.058 ± 0.092 | 0.104 ± 0.130 | 0.300 ± 0.265 | 0.070 ± 0.104 | 0.299 ± 0.249 | 0.793 ± 0.676 |
| breast_cancer_cont | 0.259 ± 0.307 | 0.276 ± 0.360 | 0.261 ± 0.311 | 0.187 ± 0.233 | 0.259 ± 0.307 | 0.265 ± 0.270 | 0.410 ± 0.493 |
| breast_cancer_int | 0.171 ± 0.216 | 0.174 ± 0.249 | 0.170 ± 0.224 | 0.117 ± 0.136 | 0.170 ± 0.216 | 0.143 ± 0.172 | 0.283 ± 0.419 |
| cars_binary | 0.137 ± 0.192 | 0.129 ± 0.175 | 0.128 ± 0.168 | 0.133 ± 0.183 | 0.136 ± 0.195 | 0.102 ± 0.132 | 0.171 ± 0.276 |
| concrete_binary | 0.395 ± 0.413 | 0.437 ± 0.483 | 0.413 ± 0.443 | 0.511 ± 0.474 | 0.413 ± 0.438 | 0.428 ± 0.373 | 0.717 ± 0.622 |
| contraceptive_binary | 0.445 ± 0.415 | 0.507 ± 0.483 | 0.444 ± 0.400 | 0.634 ± 0.501 | 0.462 ± 0.432 | 0.505 ± 0.401 | 0.692 ± 0.583 |
| credit_appl | 0.419 ± 0.417 | 0.417 ± 0.458 | 0.426 ± 0.439 | 0.436 ± 0.451 | 0.435 ± 0.437 | 0.418 ± 0.357 | 0.776 ± 0.642 |
| credit_cards | 0.374 ± 0.459 | 0.395 ± 0.508 | 0.403 ± 0.509 | 0.701 ± 0.606 | 0.395 ± 0.470 | 0.535 ± 0.457 | 0.837 ± 0.669 |
| diamonds_binary | 0.086 ± 0.219 | 0.095 ± 0.289 | 0.101 ± 0.258 | 0.110 ± 0.220 | 0.086 ± 0.217 | 0.156 ± 0.263 | 0.225 ± 0.370 |
| dota2 | 0.479 ± 0.421 | 0.589 ± 0.576 | 0.582 ± 0.556 | 0.644 ± 0.469 | 0.530 ± 0.418 | 0.662 ± 0.428 | 0.830 ± 0.592 |
| drugs_binary | 0.336 ± 0.388 | 0.321 ± 0.393 | 0.335 ± 0.393 | 0.446 ± 0.413 | 0.343 ± 0.397 | 0.418 ± 0.343 | 0.823 ± 0.664 |
| energy_binary | 0.195 ± 0.282 | 0.191 ± 0.283 | 0.210 ± 0.307 | 0.564 ± 0.487 | 0.198 ± 0.284 | 0.390 ± 0.327 | 0.769 ± 0.668 |
| fifa19_binary | 0.089 ± 0.125 | 0.065 ± 0.089 | 0.100 ± 0.120 | 0.245 ± 0.215 | 0.092 ± 0.127 | 0.324 ± 0.279 | 0.810 ± 0.675 |
| flare | 0.530 ± 0.477 | 0.578 ± 0.490 | 0.547 ± 0.465 | 0.648 ± 0.517 | 0.558 ± 0.489 | 0.465 ± 0.370 | 0.793 ± 0.619 |
| grid_stability | 0.405 ± 0.477 | 0.408 ± 0.499 | 0.422 ± 0.508 | 0.656 ± 0.572 | 0.411 ± 0.483 | 0.523 ± 0.431 | 0.822 ± 0.677 |
| internet_ads | 0.189 ± 0.259 | 0.212 ± 0.323 | 0.189 ± 0.260 | 0.272 ± 0.334 | 0.189 ± 0.261 | 0.286 ± 0.313 | 0.302 ± 0.393 |
| magic | 0.180 ± 0.283 | 0.192 ± 0.336 | 0.198 ± 0.308 | 0.372 ± 0.389 | 0.182 ± 0.283 | 0.348 ± 0.296 | 0.741 ± 0.650 |
| mini_boone | 0.029 ± 0.048 | 0.022 ± 0.036 | 0.055 ± 0.061 | 0.162 ± 0.163 | 0.030 ± 0.049 | 0.213 ± 0.192 | 0.550 ± 0.518 |
| mushroom | 0.016 ± 0.042 | 0.014 ± 0.042 | 0.016 ± 0.042 | 0.022 ± 0.036 | 0.016 ± 0.042 | 0.016 ± 0.042 | 0.023 ± 0.097 |
| music | 0.695 ± 0.548 | 0.691 ± 0.559 | 0.695 ± 0.554 | 0.830 ± 0.602 | 0.710 ± 0.555 | 0.639 ± 0.473 | 0.950 ± 0.647 |
| musk | 0.196 ± 0.271 | 0.195 ± 0.286 | 0.195 ± 0.272 | 0.356 ± 0.349 | 0.198 ± 0.272 | 0.344 ± 0.317 | 0.548 ± 0.534 |
| news_popularity_binary | 0.440 ± 0.447 | 0.498 ± 0.540 | 0.490 ± 0.524 | 0.827 ± 0.626 | 0.470 ± 0.455 | 0.634 ± 0.477 | 0.850 ± 0.659 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.013 ± 0.020 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.014 ± 0.028 | 0.013 ± 0.029 | 0.015 ± 0.029 | 0.012 ± 0.018 | 0.014 ± 0.027 | 0.014 ± 0.027 | 0.016 ± 0.038 |
| phishing | 0.080 ± 0.152 | 0.076 ± 0.148 | 0.080 ± 0.150 | 0.072 ± 0.117 | 0.080 ± 0.152 | 0.055 ± 0.089 | 0.100 ± 0.203 |
| skillcraft_binary | 0.256 ± 0.307 | 0.216 ± 0.283 | 0.253 ± 0.323 | 0.421 ± 0.348 | 0.267 ± 0.319 | 0.422 ± 0.338 | 0.828 ± 0.670 |
| spambase | 0.126 ± 0.182 | 0.115 ± 0.178 | 0.123 ± 0.179 | 0.202 ± 0.183 | 0.128 ± 0.184 | 0.280 ± 0.242 | 0.602 ± 0.586 |
| student_alcohol | 0.617 ± 0.530 | 0.609 ± 0.534 | 0.600 ± 0.520 | 0.777 ± 0.562 | 0.643 ± 0.542 | 0.584 ± 0.425 | 0.824 ± 0.637 |
| student_performance | 0.302 ± 0.340 | 0.300 ± 0.362 | 0.317 ± 0.372 | 0.288 ± 0.251 | 0.318 ± 0.375 | 0.295 ± 0.277 | 0.626 ± 0.600 |
| superconductor_binary | 0.090 ± 0.192 | 0.082 ± 0.183 | 0.099 ± 0.199 | 0.192 ± 0.294 | 0.092 ± 0.198 | 0.212 ± 0.232 | 0.447 ± 0.544 |
| telco_churn | 0.188 ± 0.230 | 0.184 ± 0.237 | 0.188 ± 0.235 | 0.371 ± 0.315 | 0.202 ± 0.252 | 0.357 ± 0.283 | 0.702 ± 0.635 |
| theorem_binary | 0.541 ± 0.494 | 0.539 ± 0.508 | 0.556 ± 0.510 | 0.729 ± 0.569 | 0.554 ± 0.507 | 0.572 ± 0.442 | 0.822 ± 0.641 |
| turk_student_eval_binary | 0.365 ± 0.401 | 0.417 ± 0.353 | 0.366 ± 0.362 | 0.435 ± 0.424 | 0.467 ± 0.449 | 0.482 ± 0.288 | 0.570 ± 0.497 |
| video_game_sales_binary | 0.264 ± 0.318 | 0.252 ± 0.314 | 0.274 ± 0.342 | 0.632 ± 0.517 | 0.278 ± 0.326 | 0.489 ± 0.385 | 0.842 ± 0.675 |
| voice_gender | 0.089 ± 0.129 | 0.088 ± 0.133 | 0.088 ± 0.128 | 0.061 ± 0.069 | 0.089 ± 0.132 | 0.140 ± 0.131 | 0.218 ± 0.322 |
| wine_binary | 0.349 ± 0.428 | 0.342 ± 0.435 | 0.366 ± 0.449 | 0.630 ± 0.536 | 0.366 ± 0.442 | 0.505 ± 0.415 | 0.836 ± 0.666 |
| yeast_binary | 0.516 ± 0.455 | 0.529 ± 0.479 | 0.528 ± 0.455 | 0.679 ± 0.500 | 0.546 ± 0.482 | 0.539 ± 0.397 | 0.829 ± 0.623 |

**CEB (qeb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.078 ± 0.122 | 0.074 ± 0.112 | 0.083 ± 0.124 | 0.212 ± 0.227 | 0.079 ± 0.123 | 0.184 ± 0.179 | 0.408 ± 0.449 |
| avila | 0.186 ± 0.322 | 0.200 ± 0.373 | 0.199 ± 0.359 | 0.425 ± 0.479 | 0.184 ± 0.318 | 0.295 ± 0.354 | 0.482 ± 0.504 |
| bike_binary | 0.111 ± 0.191 | 0.093 ± 0.163 | 0.113 ± 0.196 | 0.232 ± 0.245 | 0.111 ± 0.190 | 0.223 ± 0.206 | 0.583 ± 0.591 |
| blog_feedback_binary | 0.068 ± 0.102 | 0.058 ± 0.092 | 0.104 ± 0.130 | 0.304 ± 0.266 | 0.070 ± 0.104 | 0.302 ± 0.250 | 0.797 ± 0.679 |
| breast_cancer_cont | 0.259 ± 0.307 | 0.276 ± 0.360 | 0.261 ± 0.311 | 0.187 ± 0.233 | 0.259 ± 0.307 | 0.265 ± 0.270 | 0.411 ± 0.493 |
| breast_cancer_int | 0.171 ± 0.217 | 0.173 ± 0.248 | 0.171 ± 0.225 | 0.116 ± 0.135 | 0.170 ± 0.217 | 0.144 ± 0.174 | 0.284 ± 0.419 |
| cars_binary | 0.148 ± 0.203 | 0.143 ± 0.192 | 0.142 ± 0.186 | 0.152 ± 0.216 | 0.149 ± 0.213 | 0.127 ± 0.147 | 0.225 ± 0.345 |
| concrete_binary | 0.400 ± 0.416 | 0.438 ± 0.484 | 0.417 ± 0.446 | 0.522 ± 0.475 | 0.418 ± 0.440 | 0.432 ± 0.374 | 0.724 ± 0.625 |
| contraceptive_binary | 0.452 ± 0.418 | 0.519 ± 0.486 | 0.455 ± 0.406 | 0.642 ± 0.498 | 0.473 ± 0.441 | 0.509 ± 0.402 | 0.692 ± 0.583 |
| credit_appl | 0.427 ± 0.419 | 0.426 ± 0.461 | 0.435 ± 0.442 | 0.457 ± 0.456 | 0.443 ± 0.439 | 0.433 ± 0.360 | 0.798 ± 0.643 |
| credit_cards | 0.374 ± 0.459 | 0.397 ± 0.508 | 0.405 ± 0.510 | 0.703 ± 0.606 | 0.395 ± 0.470 | 0.536 ± 0.457 | 0.836 ± 0.670 |
| diamonds_binary | 0.086 ± 0.219 | 0.095 ± 0.289 | 0.100 ± 0.258 | 0.111 ± 0.219 | 0.086 ± 0.217 | 0.164 ± 0.261 | 0.231 ± 0.371 |
| dota2 | 0.477 ± 0.416 | 0.587 ± 0.574 | 0.589 ± 0.558 | 0.649 ± 0.470 | 0.527 ± 0.415 | 0.661 ± 0.427 | 0.835 ± 0.596 |
| drugs_binary | 0.346 ± 0.393 | 0.327 ± 0.396 | 0.344 ± 0.397 | 0.466 ± 0.417 | 0.354 ± 0.401 | 0.434 ± 0.347 | 0.833 ± 0.666 |
| energy_binary | 0.195 ± 0.282 | 0.192 ± 0.283 | 0.210 ± 0.307 | 0.564 ± 0.487 | 0.198 ± 0.285 | 0.390 ± 0.327 | 0.770 ± 0.668 |
| fifa19_binary | 0.088 ± 0.123 | 0.064 ± 0.089 | 0.099 ± 0.119 | 0.247 ± 0.215 | 0.091 ± 0.125 | 0.325 ± 0.280 | 0.813 ± 0.677 |
| flare | 0.530 ± 0.473 | 0.574 ± 0.490 | 0.545 ± 0.466 | 0.647 ± 0.517 | 0.557 ± 0.490 | 0.464 ± 0.369 | 0.799 ± 0.618 |
| grid_stability | 0.405 ± 0.477 | 0.408 ± 0.499 | 0.422 ± 0.508 | 0.656 ± 0.572 | 0.411 ± 0.483 | 0.523 ± 0.431 | 0.822 ± 0.677 |
| internet_ads | 0.186 ± 0.254 | 0.210 ± 0.320 | 0.187 ± 0.256 | 0.271 ± 0.331 | 0.187 ± 0.256 | 0.286 ± 0.311 | 0.306 ± 0.395 |
| magic | 0.180 ± 0.283 | 0.192 ± 0.336 | 0.198 ± 0.308 | 0.372 ± 0.389 | 0.182 ± 0.283 | 0.348 ± 0.296 | 0.741 ± 0.650 |
| mini_boone | 0.029 ± 0.048 | 0.022 ± 0.036 | 0.055 ± 0.061 | 0.162 ± 0.163 | 0.030 ± 0.049 | 0.213 ± 0.192 | 0.550 ± 0.518 |
| mushroom | 0.016 ± 0.041 | 0.015 ± 0.042 | 0.016 ± 0.041 | 0.023 ± 0.037 | 0.016 ± 0.041 | 0.017 ± 0.043 | 0.025 ± 0.100 |
| music | 0.695 ± 0.548 | 0.691 ± 0.559 | 0.695 ± 0.554 | 0.830 ± 0.602 | 0.710 ± 0.555 | 0.639 ± 0.473 | 0.950 ± 0.647 |
| musk | 0.197 ± 0.271 | 0.196 ± 0.286 | 0.195 ± 0.272 | 0.356 ± 0.349 | 0.198 ± 0.272 | 0.344 ± 0.317 | 0.548 ± 0.532 |
| news_popularity_binary | 0.440 ± 0.447 | 0.499 ± 0.540 | 0.491 ± 0.524 | 0.827 ± 0.626 | 0.470 ± 0.455 | 0.635 ± 0.477 | 0.850 ± 0.659 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.013 ± 0.020 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.014 ± 0.027 | 0.013 ± 0.028 | 0.014 ± 0.028 | 0.012 ± 0.018 | 0.014 ± 0.027 | 0.014 ± 0.027 | 0.016 ± 0.038 |
| phishing | 0.080 ± 0.151 | 0.076 ± 0.149 | 0.080 ± 0.150 | 0.075 ± 0.119 | 0.080 ± 0.151 | 0.060 ± 0.092 | 0.109 ± 0.218 |
| skillcraft_binary | 0.256 ± 0.307 | 0.216 ± 0.283 | 0.252 ± 0.323 | 0.421 ± 0.348 | 0.266 ± 0.319 | 0.422 ± 0.338 | 0.828 ± 0.670 |
| spambase | 0.127 ± 0.180 | 0.116 ± 0.176 | 0.124 ± 0.178 | 0.206 ± 0.183 | 0.128 ± 0.182 | 0.283 ± 0.242 | 0.610 ± 0.589 |
| student_alcohol | 0.620 ± 0.532 | 0.608 ± 0.530 | 0.600 ± 0.518 | 0.780 ± 0.567 | 0.646 ± 0.541 | 0.587 ± 0.426 | 0.825 ± 0.634 |
| student_performance | 0.304 ± 0.343 | 0.297 ± 0.359 | 0.315 ± 0.374 | 0.297 ± 0.256 | 0.323 ± 0.379 | 0.302 ± 0.279 | 0.637 ± 0.602 |
| superconductor_binary | 0.090 ± 0.191 | 0.081 ± 0.183 | 0.099 ± 0.199 | 0.192 ± 0.294 | 0.092 ± 0.198 | 0.212 ± 0.232 | 0.448 ± 0.544 |
| telco_churn | 0.190 ± 0.229 | 0.184 ± 0.238 | 0.188 ± 0.237 | 0.377 ± 0.318 | 0.203 ± 0.248 | 0.360 ± 0.285 | 0.704 ± 0.635 |
| theorem_binary | 0.543 ± 0.495 | 0.539 ± 0.509 | 0.558 ± 0.510 | 0.729 ± 0.569 | 0.556 ± 0.508 | 0.573 ± 0.443 | 0.821 ± 0.641 |
| turk_student_eval_binary | 0.378 ± 0.424 | 0.418 ± 0.358 | 0.371 ± 0.362 | 0.439 ± 0.412 | 0.479 ± 0.467 | 0.488 ± 0.288 | 0.576 ± 0.511 |
| video_game_sales_binary | 0.264 ± 0.317 | 0.250 ± 0.313 | 0.274 ± 0.340 | 0.634 ± 0.519 | 0.278 ± 0.326 | 0.491 ± 0.385 | 0.843 ± 0.672 |
| voice_gender | 0.089 ± 0.129 | 0.088 ± 0.133 | 0.088 ± 0.128 | 0.061 ± 0.069 | 0.089 ± 0.132 | 0.140 ± 0.131 | 0.218 ± 0.322 |
| wine_binary | 0.351 ± 0.430 | 0.345 ± 0.436 | 0.368 ± 0.449 | 0.633 ± 0.535 | 0.367 ± 0.443 | 0.507 ± 0.416 | 0.838 ± 0.665 |
| yeast_binary | 0.527 ± 0.457 | 0.536 ± 0.480 | 0.537 ± 0.456 | 0.682 ± 0.501 | 0.554 ± 0.481 | 0.542 ± 0.399 | 0.833 ± 0.621 |

**Multiclass (n = 17 datasets).  Winner under the paper's statistic: qcqb/kdey at mean rank 3.76; mean AE winner qcqb/kdey.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.213 ± 0.226 | 0.220 ± 0.237 | 0.477 ± 0.242 | 0.213 ± 0.226 | 0.307 ± 0.223 | 0.639 ± 0.455 |
| blog_feedback | 0.297 ± 0.241 | 0.284 ± 0.229 | 0.574 ± 0.276 | 0.296 ± 0.242 | 0.392 ± 0.206 | 0.695 ± 0.472 |
| concrete | 0.475 ± 0.407 | 0.477 ± 0.410 | 0.578 ± 0.415 | 0.473 ± 0.408 | 0.493 ± 0.335 | 0.833 ± 0.581 |
| contraceptive | 0.779 ± 0.461 | 0.773 ± 0.466 | 0.725 ± 0.436 | 0.784 ± 0.464 | 0.650 ± 0.393 | 1.311 ± 0.480 |
| diamonds | 0.060 ± 0.049 | 0.060 ± 0.050 | 0.149 ± 0.070 | 0.060 ± 0.049 | 0.310 ± 0.180 | 0.504 ± 0.482 |
| drugs | 0.427 ± 0.377 | 0.430 ± 0.374 | 0.480 ± 0.386 | 0.427 ± 0.377 | 0.490 ± 0.313 | 0.885 ± 0.572 |
| energy | 0.212 ± 0.237 | 0.215 ± 0.237 | 0.601 ± 0.464 | 0.212 ± 0.237 | 0.558 ± 0.346 | 0.994 ± 0.604 |
| fifa19 | 0.357 ± 0.259 | 0.359 ± 0.256 | 0.460 ± 0.222 | 0.357 ± 0.259 | 0.376 ± 0.182 | 0.693 ± 0.474 |
| news_popularity | 0.680 ± 0.388 | 0.682 ± 0.387 | 0.806 ± 0.433 | 0.679 ± 0.388 | 0.585 ± 0.362 | 0.835 ± 0.434 |
| nursery | 0.025 ± 0.045 | 0.025 ± 0.045 | 0.217 ± 0.169 | 0.025 ± 0.045 | 0.074 ± 0.103 | 0.145 ± 0.257 |
| skillcraft | 0.476 ± 0.374 | 0.474 ± 0.386 | 0.663 ± 0.478 | 0.476 ± 0.374 | 0.585 ± 0.344 | 1.031 ± 0.569 |
| superconductor | 0.124 ± 0.138 | 0.115 ± 0.122 | 0.334 ± 0.180 | 0.122 ± 0.138 | 0.228 ± 0.133 | 0.542 ± 0.405 |
| theorem | 0.750 ± 0.370 | 0.744 ± 0.377 | 1.002 ± 0.447 | 0.752 ± 0.370 | 0.661 ± 0.335 | 1.021 ± 0.551 |
| turk_student_eval | 0.798 ± 0.464 | 0.704 ± 0.385 | 0.845 ± 0.467 | 0.801 ± 0.462 | 0.669 ± 0.389 | 1.401 ± 0.445 |
| video_game_sales | 0.658 ± 0.339 | 0.660 ± 0.341 | 0.745 ± 0.339 | 0.658 ± 0.339 | 0.497 ± 0.278 | 0.816 ± 0.454 |
| wine | 0.759 ± 0.358 | 0.774 ± 0.363 | 0.767 ± 0.375 | 0.760 ± 0.358 | 0.540 ± 0.289 | 0.913 ± 0.460 |
| yeast | 0.601 ± 0.322 | 0.616 ± 0.342 | 0.715 ± 0.356 | 0.600 ± 0.320 | 0.386 ± 0.231 | 0.794 ± 0.482 |

**CQB (qcqb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.386 ± 0.306 | 0.349 ± 0.268 | 0.759 ± 0.297 | 0.396 ± 0.304 | 0.377 ± 0.254 | 0.825 ± 0.399 |
| blog_feedback | 0.366 ± 0.277 | 0.277 ± 0.207 | 0.622 ± 0.307 | 0.388 ± 0.276 | 0.352 ± 0.208 | 0.906 ± 0.384 |
| concrete | 0.573 ± 0.460 | 0.564 ± 0.451 | 0.765 ± 0.551 | 0.595 ± 0.473 | 0.536 ± 0.361 | 0.922 ± 0.527 |
| contraceptive | 0.678 ± 0.422 | 0.634 ± 0.407 | 0.902 ± 0.515 | 0.720 ± 0.438 | 0.602 ± 0.388 | 1.188 ± 0.522 |
| diamonds | 0.058 ± 0.055 | 0.056 ± 0.050 | 0.179 ± 0.128 | 0.059 ± 0.057 | 0.150 ± 0.105 | 0.370 ± 0.342 |
| drugs | 0.443 ± 0.366 | 0.438 ± 0.359 | 0.675 ± 0.453 | 0.450 ± 0.370 | 0.508 ± 0.322 | 1.038 ± 0.477 |
| energy | 0.255 ± 0.278 | 0.271 ± 0.293 | 0.916 ± 0.493 | 0.268 ± 0.292 | 0.510 ± 0.324 | 1.041 ± 0.451 |
| fifa19 | 0.350 ± 0.253 | 0.284 ± 0.222 | 0.543 ± 0.306 | 0.378 ± 0.257 | 0.335 ± 0.166 | 0.809 ± 0.465 |
| news_popularity | 0.696 ± 0.392 | 0.696 ± 0.376 | 1.037 ± 0.434 | 0.732 ± 0.390 | 0.581 ± 0.367 | 0.942 ± 0.401 |
| nursery | 0.059 ± 0.091 | 0.057 ± 0.094 | 0.154 ± 0.174 | 0.061 ± 0.095 | 0.076 ± 0.127 | 0.107 ± 0.216 |
| skillcraft | 0.449 ± 0.379 | 0.419 ± 0.373 | 0.839 ± 0.522 | 0.477 ± 0.398 | 0.569 ± 0.334 | 1.155 ± 0.462 |
| superconductor | 0.165 ± 0.180 | 0.154 ± 0.153 | 0.402 ± 0.254 | 0.172 ± 0.190 | 0.227 ± 0.141 | 0.612 ± 0.347 |
| theorem | 0.767 ± 0.377 | 0.734 ± 0.388 | 1.149 ± 0.512 | 0.777 ± 0.382 | 0.659 ± 0.328 | 1.033 ± 0.538 |
| turk_student_eval | 0.720 ± 0.408 | 0.611 ± 0.306 | 0.993 ± 0.518 | 0.768 ± 0.420 | 0.576 ± 0.318 | 1.383 ± 0.464 |
| video_game_sales | 0.683 ± 0.353 | 0.633 ± 0.343 | 0.911 ± 0.357 | 0.689 ± 0.347 | 0.496 ± 0.284 | 0.941 ± 0.411 |
| wine | 0.757 ± 0.376 | 0.730 ± 0.364 | 0.988 ± 0.414 | 0.788 ± 0.380 | 0.548 ± 0.300 | 0.987 ± 0.449 |
| yeast | 0.629 ± 0.352 | 0.557 ± 0.350 | 0.810 ± 0.411 | 0.664 ± 0.363 | 0.426 ± 0.268 | 0.872 ± 0.469 |

**CEB (qeb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.422 ± 0.298 | 0.385 ± 0.272 | 0.832 ± 0.298 | 0.435 ± 0.297 | 0.402 ± 0.268 | 0.833 ± 0.398 |
| blog_feedback | 0.363 ± 0.264 | 0.286 ± 0.219 | 0.732 ± 0.312 | 0.375 ± 0.265 | 0.391 ± 0.227 | 0.812 ± 0.417 |
| concrete | 0.613 ± 0.470 | 0.598 ± 0.460 | 0.806 ± 0.555 | 0.645 ± 0.483 | 0.576 ± 0.360 | 1.006 ± 0.515 |
| contraceptive | 0.679 ± 0.407 | 0.646 ± 0.418 | 0.945 ± 0.516 | 0.723 ± 0.420 | 0.615 ± 0.392 | 1.196 ± 0.531 |
| diamonds | 0.066 ± 0.061 | 0.061 ± 0.054 | 0.237 ± 0.148 | 0.068 ± 0.065 | 0.221 ± 0.147 | 0.466 ± 0.371 |
| drugs | 0.524 ± 0.402 | 0.517 ± 0.403 | 0.759 ± 0.450 | 0.531 ± 0.402 | 0.546 ± 0.322 | 1.088 ± 0.484 |
| energy | 0.285 ± 0.307 | 0.304 ± 0.325 | 0.977 ± 0.493 | 0.289 ± 0.307 | 0.533 ± 0.334 | 1.056 ± 0.466 |
| fifa19 | 0.368 ± 0.249 | 0.349 ± 0.242 | 0.729 ± 0.324 | 0.388 ± 0.256 | 0.389 ± 0.199 | 0.760 ± 0.462 |
| news_popularity | 0.769 ± 0.404 | 0.793 ± 0.405 | 1.017 ± 0.499 | 0.787 ± 0.403 | 0.598 ± 0.372 | 0.880 ± 0.451 |
| nursery | 0.066 ± 0.101 | 0.073 ± 0.149 | 0.195 ± 0.198 | 0.070 ± 0.116 | 0.109 ± 0.163 | 0.155 ± 0.259 |
| skillcraft | 0.475 ± 0.386 | 0.446 ± 0.398 | 0.853 ± 0.525 | 0.515 ± 0.408 | 0.589 ± 0.346 | 1.218 ± 0.452 |
| superconductor | 0.182 ± 0.187 | 0.168 ± 0.155 | 0.500 ± 0.268 | 0.186 ± 0.188 | 0.270 ± 0.168 | 0.630 ± 0.396 |
| theorem | 0.782 ± 0.379 | 0.755 ± 0.387 | 1.155 ± 0.513 | 0.786 ± 0.380 | 0.662 ± 0.335 | 1.016 ± 0.557 |
| turk_student_eval | 0.747 ± 0.452 | 0.608 ± 0.311 | 0.994 ± 0.524 | 0.833 ± 0.452 | 0.591 ± 0.329 | 1.383 ± 0.465 |
| video_game_sales | 0.720 ± 0.360 | 0.671 ± 0.359 | 0.941 ± 0.362 | 0.731 ± 0.358 | 0.511 ± 0.295 | 0.914 ± 0.421 |
| wine | 0.814 ± 0.383 | 0.784 ± 0.365 | 1.034 ± 0.410 | 0.849 ± 0.388 | 0.584 ± 0.327 | 1.031 ± 0.470 |
| yeast | 0.677 ± 0.345 | 0.612 ± 0.357 | 0.862 ± 0.407 | 0.704 ± 0.344 | 0.463 ± 0.283 | 0.894 ± 0.487 |

### min_calibration_samples = 1


**Binary (n = 40 datasets).  Winner under the paper's statistic: gini/pacc at mean rank 4.50; mean AE winner gini/pacc.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.056 ± 0.084 | 0.047 ± 0.068 | 0.044 ± 0.068 | 0.050 ± 0.058 | 0.046 ± 0.069 | 0.114 ± 0.100 | 0.196 ± 0.182 |
| avila | 0.078 ± 0.114 | 0.094 ± 0.130 | 0.080 ± 0.123 | 0.096 ± 0.117 | 0.070 ± 0.100 | 0.165 ± 0.179 | 0.246 ± 0.342 |
| bike_binary | 0.080 ± 0.135 | 0.084 ± 0.122 | 0.069 ± 0.111 | 0.077 ± 0.110 | 0.068 ± 0.106 | 0.141 ± 0.138 | 0.248 ± 0.305 |
| blog_feedback_binary | 0.060 ± 0.088 | 0.049 ± 0.063 | 0.049 ± 0.062 | 0.079 ± 0.069 | 0.049 ± 0.068 | 0.185 ± 0.137 | 0.401 ± 0.320 |
| breast_cancer_cont | 0.193 ± 0.238 | 0.188 ± 0.236 | 0.192 ± 0.238 | 0.140 ± 0.194 | 0.191 ± 0.237 | 0.153 ± 0.187 | 0.265 ± 0.389 |
| breast_cancer_int | 0.155 ± 0.188 | 0.150 ± 0.182 | 0.154 ± 0.186 | 0.118 ± 0.137 | 0.152 ± 0.187 | 0.119 ± 0.144 | 0.210 ± 0.322 |
| cars_binary | 0.157 ± 0.247 | 0.146 ± 0.240 | 0.154 ± 0.248 | 0.117 ± 0.181 | 0.140 ± 0.239 | 0.117 ± 0.189 | 0.197 ± 0.337 |
| concrete_binary | 0.298 ± 0.355 | 0.303 ± 0.345 | 0.310 ± 0.358 | 0.228 ± 0.276 | 0.280 ± 0.352 | 0.291 ± 0.265 | 0.554 ± 0.564 |
| contraceptive_binary | 0.464 ± 0.432 | 0.469 ± 0.402 | 0.441 ± 0.402 | 0.417 ± 0.370 | 0.422 ± 0.432 | 0.451 ± 0.353 | 0.795 ± 0.623 |
| credit_appl | 0.296 ± 0.359 | 0.249 ± 0.315 | 0.260 ± 0.326 | 0.177 ± 0.244 | 0.270 ± 0.334 | 0.228 ± 0.248 | 0.505 ± 0.553 |
| credit_cards | 0.189 ± 0.269 | 0.155 ± 0.168 | 0.162 ± 0.194 | 0.236 ± 0.189 | 0.136 ± 0.174 | 0.383 ± 0.291 | 0.788 ± 0.633 |
| diamonds_binary | 0.043 ± 0.070 | 0.033 ± 0.048 | 0.029 ± 0.038 | 0.041 ± 0.032 | 0.033 ± 0.049 | 0.138 ± 0.121 | 0.260 ± 0.224 |
| dota2 | 0.713 ± 0.587 | 0.498 ± 0.418 | 0.476 ± 0.460 | 0.742 ± 0.565 | 0.648 ± 0.552 | 0.631 ± 0.464 | 0.849 ± 0.633 |
| drugs_binary | 0.265 ± 0.333 | 0.214 ± 0.266 | 0.221 ± 0.277 | 0.157 ± 0.210 | 0.231 ± 0.297 | 0.253 ± 0.234 | 0.554 ± 0.564 |
| energy_binary | 0.126 ± 0.198 | 0.147 ± 0.194 | 0.145 ± 0.209 | 0.213 ± 0.224 | 0.111 ± 0.177 | 0.288 ± 0.245 | 0.600 ± 0.534 |
| fifa19_binary | 0.081 ± 0.122 | 0.062 ± 0.081 | 0.068 ± 0.088 | 0.068 ± 0.066 | 0.069 ± 0.089 | 0.191 ± 0.160 | 0.461 ± 0.453 |
| flare | 0.607 ± 0.512 | 0.549 ± 0.467 | 0.540 ± 0.473 | 0.510 ± 0.460 | 0.531 ± 0.496 | 0.469 ± 0.392 | 0.767 ± 0.603 |
| grid_stability | 0.125 ± 0.190 | 0.164 ± 0.209 | 0.145 ± 0.212 | 0.168 ± 0.197 | 0.114 ± 0.172 | 0.301 ± 0.257 | 0.552 ± 0.496 |
| internet_ads | 0.173 ± 0.245 | 0.174 ± 0.251 | 0.174 ± 0.251 | 0.167 ± 0.217 | 0.170 ± 0.242 | 0.143 ± 0.190 | 0.225 ± 0.333 |
| magic | 0.105 ± 0.158 | 0.114 ± 0.124 | 0.101 ± 0.119 | 0.106 ± 0.099 | 0.090 ± 0.133 | 0.241 ± 0.193 | 0.487 ± 0.425 |
| mini_boone | 0.021 ± 0.034 | 0.018 ± 0.028 | 0.024 ± 0.032 | 0.029 ± 0.034 | 0.020 ± 0.033 | 0.133 ± 0.110 | 0.193 ± 0.175 |
| mushroom | 0.024 ± 0.053 | 0.019 ± 0.047 | 0.023 ± 0.051 | 0.020 ± 0.029 | 0.023 ± 0.051 | 0.013 ± 0.031 | 0.023 ± 0.065 |
| music | 0.639 ± 0.546 | 0.627 ± 0.512 | 0.638 ± 0.522 | 0.643 ± 0.527 | 0.650 ± 0.552 | 0.583 ± 0.431 | 0.882 ± 0.640 |
| musk | 0.168 ± 0.251 | 0.174 ± 0.254 | 0.180 ± 0.261 | 0.177 ± 0.237 | 0.167 ± 0.253 | 0.242 ± 0.253 | 0.375 ± 0.444 |
| news_popularity_binary | 0.257 ± 0.338 | 0.274 ± 0.263 | 0.309 ± 0.325 | 0.443 ± 0.353 | 0.207 ± 0.266 | 0.522 ± 0.380 | 0.860 ± 0.664 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.013 ± 0.020 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.015 ± 0.031 | 0.012 ± 0.025 | 0.016 ± 0.034 | 0.015 ± 0.022 | 0.014 ± 0.028 | 0.011 ± 0.020 | 0.019 ± 0.043 |
| phishing | 0.048 ± 0.072 | 0.043 ± 0.058 | 0.043 ± 0.066 | 0.047 ± 0.042 | 0.042 ± 0.061 | 0.065 ± 0.066 | 0.094 ± 0.143 |
| skillcraft_binary | 0.237 ± 0.293 | 0.228 ± 0.247 | 0.223 ± 0.267 | 0.193 ± 0.197 | 0.213 ± 0.267 | 0.319 ± 0.253 | 0.681 ± 0.581 |
| spambase | 0.110 ± 0.168 | 0.106 ± 0.158 | 0.110 ± 0.168 | 0.097 ± 0.130 | 0.106 ± 0.165 | 0.149 ± 0.159 | 0.277 ± 0.392 |
| student_alcohol | 0.558 ± 0.486 | 0.559 ± 0.465 | 0.553 ± 0.478 | 0.540 ± 0.473 | 0.541 ± 0.504 | 0.512 ± 0.397 | 0.857 ± 0.639 |
| student_performance | 0.253 ± 0.287 | 0.241 ± 0.263 | 0.247 ± 0.273 | 0.152 ± 0.182 | 0.225 ± 0.268 | 0.227 ± 0.200 | 0.404 ± 0.473 |
| superconductor_binary | 0.043 ± 0.069 | 0.043 ± 0.062 | 0.046 ± 0.071 | 0.037 ± 0.042 | 0.039 ± 0.058 | 0.108 ± 0.105 | 0.150 ± 0.196 |
| telco_churn | 0.219 ± 0.289 | 0.232 ± 0.239 | 0.188 ± 0.236 | 0.168 ± 0.160 | 0.181 ± 0.245 | 0.343 ± 0.265 | 0.740 ± 0.582 |
| theorem_binary | 0.507 ± 0.492 | 0.524 ± 0.472 | 0.528 ± 0.483 | 0.532 ± 0.487 | 0.499 ± 0.497 | 0.492 ± 0.395 | 0.801 ± 0.626 |
| turk_student_eval_binary | 0.608 ± 0.530 | 0.498 ± 0.425 | 0.461 ± 0.437 | 0.592 ± 0.510 | 0.509 ± 0.502 | 0.527 ± 0.401 | 0.840 ± 0.628 |
| video_game_sales_binary | 0.243 ± 0.305 | 0.234 ± 0.248 | 0.215 ± 0.262 | 0.274 ± 0.257 | 0.191 ± 0.235 | 0.325 ± 0.257 | 0.723 ± 0.619 |
| voice_gender | 0.063 ± 0.092 | 0.056 ± 0.082 | 0.060 ± 0.086 | 0.045 ± 0.065 | 0.059 ± 0.086 | 0.058 ± 0.071 | 0.097 ± 0.167 |
| wine_binary | 0.247 ± 0.311 | 0.266 ± 0.284 | 0.254 ± 0.305 | 0.278 ± 0.262 | 0.222 ± 0.288 | 0.385 ± 0.310 | 0.785 ± 0.642 |
| yeast_binary | 0.419 ± 0.427 | 0.426 ± 0.394 | 0.420 ± 0.403 | 0.388 ± 0.367 | 0.385 ± 0.415 | 0.417 ± 0.337 | 0.765 ± 0.614 |

**CQB (qcqb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.076 ± 0.122 | 0.086 ± 0.130 | 0.082 ± 0.129 | 0.112 ± 0.148 | 0.074 ± 0.117 | 0.084 ± 0.097 | 0.175 ± 0.238 |
| avila | 0.187 ± 0.344 | 0.232 ± 0.375 | 0.208 ± 0.375 | 0.303 ± 0.399 | 0.175 ± 0.320 | 0.217 ± 0.321 | 0.357 ± 0.439 |
| bike_binary | 0.110 ± 0.184 | 0.115 ± 0.160 | 0.110 ± 0.164 | 0.150 ± 0.182 | 0.103 ± 0.171 | 0.121 ± 0.131 | 0.300 ± 0.407 |
| blog_feedback_binary | 0.068 ± 0.107 | 0.083 ± 0.121 | 0.073 ± 0.112 | 0.176 ± 0.167 | 0.061 ± 0.098 | 0.129 ± 0.113 | 0.353 ± 0.352 |
| breast_cancer_cont | 0.220 ± 0.274 | 0.235 ± 0.277 | 0.241 ± 0.287 | 0.159 ± 0.211 | 0.220 ± 0.278 | 0.159 ± 0.196 | 0.323 ± 0.442 |
| breast_cancer_int | 0.155 ± 0.208 | 0.153 ± 0.201 | 0.157 ± 0.212 | 0.114 ± 0.130 | 0.154 ± 0.206 | 0.105 ± 0.141 | 0.216 ± 0.340 |
| cars_binary | 0.148 ± 0.217 | 0.134 ± 0.176 | 0.135 ± 0.176 | 0.138 ± 0.184 | 0.142 ± 0.207 | 0.094 ± 0.120 | 0.157 ± 0.250 |
| concrete_binary | 0.396 ± 0.450 | 0.424 ± 0.424 | 0.410 ± 0.432 | 0.385 ± 0.396 | 0.381 ± 0.439 | 0.300 ± 0.291 | 0.618 ± 0.588 |
| contraceptive_binary | 0.409 ± 0.425 | 0.430 ± 0.375 | 0.419 ± 0.390 | 0.467 ± 0.405 | 0.393 ± 0.410 | 0.359 ± 0.303 | 0.565 ± 0.536 |
| credit_appl | 0.402 ± 0.430 | 0.382 ± 0.394 | 0.382 ± 0.404 | 0.340 ± 0.388 | 0.386 ± 0.431 | 0.278 ± 0.289 | 0.624 ± 0.612 |
| credit_cards | 0.340 ± 0.445 | 0.409 ± 0.470 | 0.379 ± 0.477 | 0.555 ± 0.521 | 0.326 ± 0.430 | 0.409 ± 0.399 | 0.689 ± 0.600 |
| diamonds_binary | 0.057 ± 0.171 | 0.065 ± 0.213 | 0.062 ± 0.216 | 0.066 ± 0.171 | 0.056 ± 0.173 | 0.074 ± 0.202 | 0.116 ± 0.306 |
| dota2 | 0.476 ± 0.433 | 0.648 ± 0.527 | 0.654 ± 0.559 | 0.574 ± 0.373 | 0.446 ± 0.396 | 0.615 ± 0.411 | 0.671 ± 0.511 |
| drugs_binary | 0.322 ± 0.383 | 0.335 ± 0.363 | 0.325 ± 0.371 | 0.318 ± 0.336 | 0.298 ± 0.369 | 0.280 ± 0.267 | 0.624 ± 0.601 |
| energy_binary | 0.209 ± 0.298 | 0.300 ± 0.344 | 0.247 ± 0.334 | 0.432 ± 0.397 | 0.203 ± 0.291 | 0.282 ± 0.253 | 0.619 ± 0.589 |
| fifa19_binary | 0.086 ± 0.129 | 0.100 ± 0.128 | 0.082 ± 0.119 | 0.146 ± 0.146 | 0.077 ± 0.109 | 0.145 ± 0.131 | 0.382 ± 0.423 |
| flare | 0.535 ± 0.500 | 0.542 ± 0.458 | 0.528 ± 0.463 | 0.560 ± 0.480 | 0.530 ± 0.492 | 0.395 ± 0.346 | 0.693 ± 0.587 |
| grid_stability | 0.366 ± 0.462 | 0.420 ± 0.470 | 0.384 ± 0.484 | 0.504 ± 0.515 | 0.345 ± 0.450 | 0.399 ± 0.390 | 0.761 ± 0.660 |
| internet_ads | 0.189 ± 0.248 | 0.212 ± 0.271 | 0.208 ± 0.267 | 0.187 ± 0.233 | 0.184 ± 0.245 | 0.150 ± 0.183 | 0.258 ± 0.360 |
| magic | 0.158 ± 0.266 | 0.205 ± 0.285 | 0.182 ± 0.290 | 0.240 ± 0.280 | 0.147 ± 0.249 | 0.195 ± 0.192 | 0.495 ± 0.535 |
| mini_boone | 0.029 ± 0.050 | 0.034 ± 0.051 | 0.034 ± 0.044 | 0.093 ± 0.100 | 0.027 ± 0.046 | 0.089 ± 0.080 | 0.168 ± 0.153 |
| mushroom | 0.028 ± 0.076 | 0.024 ± 0.072 | 0.028 ± 0.079 | 0.025 ± 0.056 | 0.027 ± 0.072 | 0.016 ± 0.048 | 0.028 ± 0.093 |
| music | 0.678 ± 0.556 | 0.657 ± 0.497 | 0.649 ± 0.511 | 0.724 ± 0.547 | 0.678 ± 0.557 | 0.582 ± 0.438 | 0.898 ± 0.629 |
| musk | 0.207 ± 0.279 | 0.247 ± 0.284 | 0.222 ± 0.288 | 0.269 ± 0.287 | 0.197 ± 0.267 | 0.241 ± 0.239 | 0.408 ± 0.464 |
| news_popularity_binary | 0.412 ± 0.460 | 0.528 ± 0.489 | 0.518 ± 0.508 | 0.696 ± 0.535 | 0.396 ± 0.439 | 0.554 ± 0.438 | 0.813 ± 0.669 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.013 ± 0.020 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.015 ± 0.030 | 0.012 ± 0.024 | 0.016 ± 0.032 | 0.012 ± 0.019 | 0.013 ± 0.024 | 0.008 ± 0.014 | 0.012 ± 0.028 |
| phishing | 0.076 ± 0.139 | 0.074 ± 0.139 | 0.077 ± 0.139 | 0.068 ± 0.114 | 0.075 ± 0.139 | 0.049 ± 0.083 | 0.084 ± 0.163 |
| skillcraft_binary | 0.243 ± 0.300 | 0.273 ± 0.294 | 0.252 ± 0.303 | 0.273 ± 0.257 | 0.218 ± 0.275 | 0.236 ± 0.211 | 0.599 ± 0.576 |
| spambase | 0.128 ± 0.182 | 0.147 ± 0.182 | 0.128 ± 0.188 | 0.130 ± 0.136 | 0.114 ± 0.164 | 0.138 ± 0.144 | 0.290 ± 0.397 |
| student_alcohol | 0.638 ± 0.553 | 0.610 ± 0.473 | 0.607 ± 0.490 | 0.637 ± 0.499 | 0.620 ± 0.549 | 0.490 ± 0.370 | 0.805 ± 0.625 |
| student_performance | 0.268 ± 0.317 | 0.276 ± 0.300 | 0.278 ± 0.310 | 0.222 ± 0.215 | 0.260 ± 0.313 | 0.179 ± 0.176 | 0.418 ± 0.484 |
| superconductor_binary | 0.091 ± 0.194 | 0.110 ± 0.203 | 0.096 ± 0.202 | 0.133 ± 0.223 | 0.084 ± 0.180 | 0.114 ± 0.145 | 0.242 ± 0.384 |
| telco_churn | 0.171 ± 0.203 | 0.209 ± 0.208 | 0.179 ± 0.210 | 0.239 ± 0.224 | 0.167 ± 0.206 | 0.206 ± 0.187 | 0.526 ± 0.540 |
| theorem_binary | 0.552 ± 0.509 | 0.576 ± 0.478 | 0.562 ± 0.492 | 0.619 ± 0.515 | 0.532 ± 0.502 | 0.493 ± 0.398 | 0.778 ± 0.614 |
| turk_student_eval_binary | 0.394 ± 0.444 | 0.429 ± 0.318 | 0.361 ± 0.335 | 0.406 ± 0.366 | 0.385 ± 0.416 | 0.409 ± 0.263 | 0.463 ± 0.508 |
| video_game_sales_binary | 0.289 ± 0.384 | 0.371 ± 0.405 | 0.341 ± 0.413 | 0.450 ± 0.419 | 0.277 ± 0.372 | 0.339 ± 0.308 | 0.732 ± 0.641 |
| voice_gender | 0.085 ± 0.111 | 0.082 ± 0.103 | 0.081 ± 0.107 | 0.057 ± 0.073 | 0.079 ± 0.102 | 0.067 ± 0.076 | 0.132 ± 0.232 |
| wine_binary | 0.330 ± 0.421 | 0.389 ± 0.421 | 0.354 ± 0.429 | 0.461 ± 0.441 | 0.310 ± 0.403 | 0.349 ± 0.324 | 0.728 ± 0.635 |
| yeast_binary | 0.493 ± 0.463 | 0.504 ± 0.415 | 0.490 ± 0.429 | 0.528 ± 0.423 | 0.479 ± 0.456 | 0.411 ± 0.312 | 0.721 ± 0.604 |

**CEB (qeb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.077 ± 0.121 | 0.089 ± 0.134 | 0.083 ± 0.130 | 0.123 ± 0.157 | 0.074 ± 0.116 | 0.087 ± 0.100 | 0.190 ± 0.251 |
| avila | 0.188 ± 0.344 | 0.232 ± 0.375 | 0.209 ± 0.374 | 0.304 ± 0.399 | 0.175 ± 0.319 | 0.217 ± 0.322 | 0.356 ± 0.437 |
| bike_binary | 0.110 ± 0.181 | 0.118 ± 0.161 | 0.110 ± 0.165 | 0.159 ± 0.190 | 0.103 ± 0.170 | 0.125 ± 0.134 | 0.317 ± 0.426 |
| blog_feedback_binary | 0.068 ± 0.107 | 0.083 ± 0.121 | 0.073 ± 0.112 | 0.178 ± 0.168 | 0.061 ± 0.098 | 0.129 ± 0.113 | 0.358 ± 0.355 |
| breast_cancer_cont | 0.220 ± 0.274 | 0.235 ± 0.277 | 0.241 ± 0.287 | 0.159 ± 0.211 | 0.220 ± 0.278 | 0.159 ± 0.196 | 0.323 ± 0.442 |
| breast_cancer_int | 0.157 ± 0.210 | 0.154 ± 0.203 | 0.159 ± 0.214 | 0.114 ± 0.129 | 0.155 ± 0.208 | 0.104 ± 0.143 | 0.216 ± 0.338 |
| cars_binary | 0.159 ± 0.236 | 0.149 ± 0.195 | 0.151 ± 0.199 | 0.148 ± 0.209 | 0.150 ± 0.219 | 0.112 ± 0.140 | 0.204 ± 0.338 |
| concrete_binary | 0.402 ± 0.456 | 0.431 ± 0.425 | 0.417 ± 0.436 | 0.392 ± 0.400 | 0.385 ± 0.443 | 0.303 ± 0.292 | 0.632 ± 0.593 |
| contraceptive_binary | 0.428 ± 0.436 | 0.443 ± 0.378 | 0.428 ± 0.391 | 0.481 ± 0.402 | 0.411 ± 0.423 | 0.365 ± 0.306 | 0.576 ± 0.543 |
| credit_appl | 0.417 ± 0.435 | 0.400 ± 0.398 | 0.400 ± 0.408 | 0.359 ± 0.398 | 0.397 ± 0.435 | 0.291 ± 0.293 | 0.647 ± 0.615 |
| credit_cards | 0.341 ± 0.445 | 0.411 ± 0.470 | 0.379 ± 0.477 | 0.557 ± 0.520 | 0.327 ± 0.430 | 0.409 ± 0.400 | 0.691 ± 0.599 |
| diamonds_binary | 0.057 ± 0.171 | 0.066 ± 0.213 | 0.062 ± 0.216 | 0.066 ± 0.170 | 0.056 ± 0.172 | 0.078 ± 0.202 | 0.118 ± 0.306 |
| dota2 | 0.478 ± 0.437 | 0.648 ± 0.528 | 0.660 ± 0.556 | 0.576 ± 0.378 | 0.442 ± 0.376 | 0.611 ± 0.409 | 0.671 ± 0.518 |
| drugs_binary | 0.334 ± 0.396 | 0.348 ± 0.369 | 0.335 ± 0.378 | 0.334 ± 0.342 | 0.311 ± 0.385 | 0.293 ± 0.273 | 0.646 ± 0.603 |
| energy_binary | 0.209 ± 0.299 | 0.299 ± 0.344 | 0.246 ± 0.333 | 0.433 ± 0.397 | 0.203 ± 0.291 | 0.282 ± 0.253 | 0.620 ± 0.589 |
| fifa19_binary | 0.086 ± 0.130 | 0.100 ± 0.129 | 0.082 ± 0.121 | 0.147 ± 0.146 | 0.076 ± 0.110 | 0.145 ± 0.131 | 0.382 ± 0.422 |
| flare | 0.539 ± 0.497 | 0.540 ± 0.457 | 0.528 ± 0.461 | 0.561 ± 0.482 | 0.533 ± 0.490 | 0.392 ± 0.345 | 0.693 ± 0.581 |
| grid_stability | 0.366 ± 0.462 | 0.420 ± 0.470 | 0.384 ± 0.484 | 0.504 ± 0.515 | 0.345 ± 0.450 | 0.399 ± 0.390 | 0.761 ± 0.660 |
| internet_ads | 0.185 ± 0.240 | 0.210 ± 0.266 | 0.206 ± 0.263 | 0.187 ± 0.229 | 0.179 ± 0.236 | 0.147 ± 0.178 | 0.263 ± 0.365 |
| magic | 0.158 ± 0.266 | 0.205 ± 0.285 | 0.182 ± 0.290 | 0.240 ± 0.280 | 0.147 ± 0.249 | 0.195 ± 0.192 | 0.495 ± 0.534 |
| mini_boone | 0.029 ± 0.050 | 0.034 ± 0.051 | 0.034 ± 0.044 | 0.093 ± 0.100 | 0.027 ± 0.046 | 0.089 ± 0.080 | 0.168 ± 0.153 |
| mushroom | 0.030 ± 0.077 | 0.026 ± 0.072 | 0.031 ± 0.079 | 0.026 ± 0.055 | 0.028 ± 0.072 | 0.016 ± 0.047 | 0.029 ± 0.093 |
| music | 0.678 ± 0.556 | 0.657 ± 0.497 | 0.649 ± 0.511 | 0.724 ± 0.547 | 0.678 ± 0.557 | 0.582 ± 0.438 | 0.898 ± 0.629 |
| musk | 0.208 ± 0.280 | 0.248 ± 0.286 | 0.222 ± 0.289 | 0.269 ± 0.287 | 0.198 ± 0.269 | 0.239 ± 0.239 | 0.404 ± 0.460 |
| news_popularity_binary | 0.413 ± 0.459 | 0.529 ± 0.489 | 0.519 ± 0.507 | 0.697 ± 0.535 | 0.397 ± 0.439 | 0.554 ± 0.438 | 0.813 ± 0.669 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.013 ± 0.020 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.015 ± 0.029 | 0.012 ± 0.024 | 0.016 ± 0.032 | 0.012 ± 0.019 | 0.013 ± 0.023 | 0.008 ± 0.014 | 0.012 ± 0.028 |
| phishing | 0.077 ± 0.140 | 0.076 ± 0.138 | 0.078 ± 0.139 | 0.070 ± 0.115 | 0.076 ± 0.140 | 0.051 ± 0.084 | 0.090 ± 0.179 |
| skillcraft_binary | 0.242 ± 0.300 | 0.273 ± 0.294 | 0.252 ± 0.303 | 0.273 ± 0.257 | 0.218 ± 0.275 | 0.236 ± 0.211 | 0.599 ± 0.576 |
| spambase | 0.128 ± 0.180 | 0.147 ± 0.180 | 0.127 ± 0.186 | 0.132 ± 0.135 | 0.113 ± 0.161 | 0.139 ± 0.143 | 0.294 ± 0.399 |
| student_alcohol | 0.646 ± 0.555 | 0.612 ± 0.473 | 0.610 ± 0.494 | 0.640 ± 0.497 | 0.614 ± 0.550 | 0.492 ± 0.369 | 0.806 ± 0.623 |
| student_performance | 0.271 ± 0.320 | 0.277 ± 0.298 | 0.279 ± 0.310 | 0.224 ± 0.215 | 0.259 ± 0.313 | 0.179 ± 0.173 | 0.418 ± 0.481 |
| superconductor_binary | 0.091 ± 0.193 | 0.110 ± 0.203 | 0.096 ± 0.201 | 0.133 ± 0.223 | 0.084 ± 0.180 | 0.114 ± 0.145 | 0.243 ± 0.385 |
| telco_churn | 0.172 ± 0.206 | 0.211 ± 0.212 | 0.182 ± 0.213 | 0.243 ± 0.227 | 0.167 ± 0.206 | 0.206 ± 0.187 | 0.523 ± 0.537 |
| theorem_binary | 0.554 ± 0.508 | 0.575 ± 0.479 | 0.562 ± 0.493 | 0.619 ± 0.515 | 0.532 ± 0.502 | 0.493 ± 0.398 | 0.777 ± 0.614 |
| turk_student_eval_binary | 0.400 ± 0.441 | 0.428 ± 0.328 | 0.375 ± 0.360 | 0.409 ± 0.363 | 0.403 ± 0.439 | 0.412 ± 0.264 | 0.479 ± 0.505 |
| video_game_sales_binary | 0.288 ± 0.382 | 0.367 ± 0.401 | 0.336 ± 0.410 | 0.452 ± 0.419 | 0.273 ± 0.367 | 0.336 ± 0.306 | 0.735 ± 0.640 |
| voice_gender | 0.085 ± 0.111 | 0.082 ± 0.103 | 0.081 ± 0.107 | 0.057 ± 0.073 | 0.079 ± 0.102 | 0.067 ± 0.076 | 0.132 ± 0.232 |
| wine_binary | 0.332 ± 0.422 | 0.391 ± 0.422 | 0.355 ± 0.429 | 0.464 ± 0.440 | 0.312 ± 0.404 | 0.351 ± 0.324 | 0.733 ± 0.637 |
| yeast_binary | 0.501 ± 0.467 | 0.507 ± 0.414 | 0.492 ± 0.428 | 0.534 ± 0.423 | 0.476 ± 0.450 | 0.415 ± 0.315 | 0.728 ± 0.605 |

**Multiclass (n = 17 datasets).  Winner under the paper's statistic: gini/kdey at mean rank 3.29; mean AE winner gini/sld.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.248 ± 0.273 | 0.218 ± 0.218 | 0.336 ± 0.252 | 0.222 ± 0.262 | 0.222 ± 0.192 | 0.496 ± 0.328 |
| blog_feedback | 0.302 ± 0.239 | 0.225 ± 0.155 | 0.339 ± 0.187 | 0.270 ± 0.228 | 0.266 ± 0.159 | 0.792 ± 0.430 |
| concrete | 0.460 ± 0.400 | 0.474 ± 0.379 | 0.548 ± 0.453 | 0.468 ± 0.408 | 0.449 ± 0.335 | 0.717 ± 0.525 |
| contraceptive | 0.677 ± 0.435 | 0.625 ± 0.390 | 0.688 ± 0.416 | 0.655 ± 0.426 | 0.539 ± 0.346 | 1.140 ± 0.520 |
| diamonds | 0.054 ± 0.043 | 0.052 ± 0.043 | 0.086 ± 0.070 | 0.049 ± 0.041 | 0.130 ± 0.074 | 0.392 ± 0.341 |
| drugs | 0.386 ± 0.347 | 0.375 ± 0.335 | 0.387 ± 0.346 | 0.370 ± 0.351 | 0.338 ± 0.246 | 0.744 ± 0.493 |
| energy | 0.260 ± 0.292 | 0.318 ± 0.313 | 0.532 ± 0.420 | 0.248 ± 0.291 | 0.461 ± 0.295 | 0.928 ± 0.429 |
| fifa19 | 0.305 ± 0.237 | 0.208 ± 0.120 | 0.316 ± 0.168 | 0.303 ± 0.238 | 0.251 ± 0.118 | 0.734 ± 0.478 |
| news_popularity | 0.656 ± 0.399 | 0.498 ± 0.340 | 0.657 ± 0.344 | 0.643 ± 0.402 | 0.522 ± 0.334 | 0.949 ± 0.399 |
| nursery | 0.035 ± 0.045 | 0.031 ± 0.048 | 0.216 ± 0.181 | 0.031 ± 0.042 | 0.045 ± 0.060 | 0.070 ± 0.115 |
| skillcraft | 0.444 ± 0.366 | 0.439 ± 0.340 | 0.544 ± 0.413 | 0.427 ± 0.372 | 0.489 ± 0.301 | 0.916 ± 0.460 |
| superconductor | 0.129 ± 0.142 | 0.126 ± 0.100 | 0.250 ± 0.155 | 0.120 ± 0.135 | 0.169 ± 0.105 | 0.465 ± 0.345 |
| theorem | 0.772 ± 0.365 | 0.706 ± 0.348 | 0.921 ± 0.405 | 0.750 ± 0.346 | 0.606 ± 0.314 | 1.060 ± 0.515 |
| turk_student_eval | 0.754 ± 0.459 | 0.629 ± 0.369 | 0.797 ± 0.418 | 0.665 ± 0.430 | 0.590 ± 0.337 | 1.321 ± 0.456 |
| video_game_sales | 0.657 ± 0.338 | 0.506 ± 0.273 | 0.647 ± 0.317 | 0.650 ± 0.338 | 0.431 ± 0.247 | 1.033 ± 0.406 |
| wine | 0.708 ± 0.360 | 0.615 ± 0.318 | 0.758 ± 0.379 | 0.718 ± 0.366 | 0.510 ± 0.266 | 1.069 ± 0.443 |
| yeast | 0.544 ± 0.309 | 0.446 ± 0.292 | 0.627 ± 0.349 | 0.545 ± 0.310 | 0.324 ± 0.221 | 0.870 ± 0.460 |

**CQB (qcqb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.406 ± 0.306 | 0.346 ± 0.261 | 0.582 ± 0.272 | 0.385 ± 0.295 | 0.310 ± 0.242 | 0.893 ± 0.334 |
| blog_feedback | 0.372 ± 0.282 | 0.278 ± 0.180 | 0.509 ± 0.290 | 0.352 ± 0.265 | 0.268 ± 0.185 | 0.928 ± 0.350 |
| concrete | 0.546 ± 0.441 | 0.562 ± 0.414 | 0.689 ± 0.521 | 0.551 ± 0.443 | 0.495 ± 0.363 | 0.897 ± 0.529 |
| contraceptive | 0.690 ± 0.431 | 0.636 ± 0.401 | 0.738 ± 0.451 | 0.699 ± 0.446 | 0.533 ± 0.349 | 1.197 ± 0.509 |
| diamonds | 0.058 ± 0.055 | 0.060 ± 0.055 | 0.114 ± 0.083 | 0.053 ± 0.049 | 0.075 ± 0.057 | 0.206 ± 0.243 |
| drugs | 0.417 ± 0.346 | 0.452 ± 0.369 | 0.538 ± 0.420 | 0.413 ± 0.360 | 0.390 ± 0.292 | 0.823 ± 0.489 |
| energy | 0.295 ± 0.325 | 0.383 ± 0.356 | 0.711 ± 0.442 | 0.276 ± 0.303 | 0.421 ± 0.290 | 0.938 ± 0.456 |
| fifa19 | 0.331 ± 0.255 | 0.245 ± 0.149 | 0.411 ± 0.248 | 0.315 ± 0.243 | 0.236 ± 0.120 | 0.800 ± 0.445 |
| news_popularity | 0.696 ± 0.392 | 0.567 ± 0.379 | 0.871 ± 0.428 | 0.685 ± 0.374 | 0.534 ± 0.349 | 1.013 ± 0.382 |
| nursery | 0.068 ± 0.129 | 0.068 ± 0.119 | 0.132 ± 0.152 | 0.066 ± 0.123 | 0.057 ± 0.106 | 0.081 ± 0.182 |
| skillcraft | 0.420 ± 0.366 | 0.467 ± 0.367 | 0.649 ± 0.454 | 0.417 ± 0.378 | 0.435 ± 0.263 | 0.891 ± 0.495 |
| superconductor | 0.181 ± 0.196 | 0.167 ± 0.126 | 0.327 ± 0.207 | 0.165 ± 0.183 | 0.167 ± 0.107 | 0.585 ± 0.339 |
| theorem | 0.785 ± 0.364 | 0.727 ± 0.360 | 0.982 ± 0.446 | 0.770 ± 0.367 | 0.610 ± 0.316 | 1.042 ± 0.492 |
| turk_student_eval | 0.733 ± 0.441 | 0.606 ± 0.326 | 0.835 ± 0.425 | 0.733 ± 0.413 | 0.525 ± 0.271 | 1.365 ± 0.473 |
| video_game_sales | 0.675 ± 0.345 | 0.516 ± 0.282 | 0.710 ± 0.314 | 0.668 ± 0.341 | 0.445 ± 0.250 | 1.062 ± 0.367 |
| wine | 0.764 ± 0.382 | 0.648 ± 0.346 | 0.876 ± 0.398 | 0.767 ± 0.379 | 0.540 ± 0.300 | 1.081 ± 0.414 |
| yeast | 0.604 ± 0.351 | 0.500 ± 0.312 | 0.704 ± 0.380 | 0.626 ± 0.370 | 0.387 ± 0.265 | 0.901 ± 0.452 |

**CEB (qeb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.458 ± 0.332 | 0.368 ± 0.277 | 0.610 ± 0.247 | 0.428 ± 0.324 | 0.322 ± 0.252 | 0.925 ± 0.329 |
| blog_feedback | 0.386 ± 0.275 | 0.299 ± 0.202 | 0.555 ± 0.286 | 0.349 ± 0.263 | 0.284 ± 0.188 | 0.918 ± 0.359 |
| concrete | 0.612 ± 0.462 | 0.629 ± 0.411 | 0.746 ± 0.516 | 0.608 ± 0.464 | 0.547 ± 0.366 | 0.969 ± 0.515 |
| contraceptive | 0.702 ± 0.442 | 0.628 ± 0.408 | 0.762 ± 0.457 | 0.694 ± 0.434 | 0.550 ± 0.363 | 1.215 ± 0.501 |
| diamonds | 0.060 ± 0.050 | 0.072 ± 0.067 | 0.152 ± 0.098 | 0.056 ± 0.048 | 0.111 ± 0.081 | 0.265 ± 0.254 |
| drugs | 0.490 ± 0.401 | 0.527 ± 0.382 | 0.613 ± 0.426 | 0.466 ± 0.393 | 0.427 ± 0.301 | 0.939 ± 0.494 |
| energy | 0.329 ± 0.349 | 0.397 ± 0.359 | 0.760 ± 0.435 | 0.314 ± 0.340 | 0.423 ± 0.294 | 1.005 ± 0.461 |
| fifa19 | 0.373 ± 0.245 | 0.293 ± 0.164 | 0.506 ± 0.250 | 0.369 ± 0.261 | 0.262 ± 0.135 | 0.833 ± 0.422 |
| news_popularity | 0.772 ± 0.412 | 0.610 ± 0.384 | 0.895 ± 0.448 | 0.708 ± 0.383 | 0.537 ± 0.343 | 0.966 ± 0.415 |
| nursery | 0.079 ± 0.112 | 0.084 ± 0.134 | 0.155 ± 0.159 | 0.074 ± 0.117 | 0.074 ± 0.120 | 0.109 ± 0.216 |
| skillcraft | 0.448 ± 0.372 | 0.478 ± 0.363 | 0.672 ± 0.467 | 0.430 ± 0.369 | 0.433 ± 0.265 | 0.915 ± 0.495 |
| superconductor | 0.207 ± 0.202 | 0.218 ± 0.174 | 0.354 ± 0.208 | 0.180 ± 0.177 | 0.189 ± 0.136 | 0.606 ± 0.354 |
| theorem | 0.800 ± 0.372 | 0.726 ± 0.359 | 0.979 ± 0.431 | 0.764 ± 0.369 | 0.594 ± 0.309 | 1.014 ± 0.504 |
| turk_student_eval | 0.735 ± 0.431 | 0.606 ± 0.329 | 0.822 ± 0.436 | 0.712 ± 0.417 | 0.538 ± 0.286 | 1.370 ± 0.472 |
| video_game_sales | 0.695 ± 0.354 | 0.521 ± 0.286 | 0.706 ± 0.322 | 0.700 ± 0.363 | 0.443 ± 0.256 | 1.035 ± 0.378 |
| wine | 0.823 ± 0.382 | 0.692 ± 0.365 | 0.923 ± 0.409 | 0.798 ± 0.380 | 0.567 ± 0.315 | 1.071 ± 0.412 |
| yeast | 0.658 ± 0.361 | 0.526 ± 0.329 | 0.747 ± 0.386 | 0.660 ± 0.369 | 0.427 ± 0.291 | 0.919 ± 0.449 |

### min_calibration_samples = 5


**Binary (n = 40 datasets).  Winner under the paper's statistic: qcqb/sld at mean rank 4.45; mean AE winner qcqb/sld.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.058 ± 0.089 | 0.033 ± 0.046 | 0.038 ± 0.052 | 0.030 ± 0.041 | 0.045 ± 0.067 | 0.031 ± 0.034 | 0.041 ± 0.068 |
| avila | 0.093 ± 0.150 | 0.067 ± 0.096 | 0.066 ± 0.095 | 0.064 ± 0.087 | 0.072 ± 0.103 | 0.090 ± 0.103 | 0.089 ± 0.136 |
| bike_binary | 0.104 ± 0.161 | 0.074 ± 0.113 | 0.069 ± 0.113 | 0.070 ± 0.110 | 0.076 ± 0.117 | 0.071 ± 0.086 | 0.088 ± 0.160 |
| blog_feedback_binary | 0.061 ± 0.095 | 0.035 ± 0.044 | 0.038 ± 0.045 | 0.035 ± 0.039 | 0.043 ± 0.058 | 0.056 ± 0.046 | 0.057 ± 0.053 |
| breast_cancer_cont | 0.133 ± 0.128 | 0.133 ± 0.128 | 0.133 ± 0.128 | 0.114 ± 0.108 | 0.133 ± 0.128 | 0.097 ± 0.095 | 0.138 ± 0.194 |
| breast_cancer_int | 0.115 ± 0.120 | 0.111 ± 0.119 | 0.112 ± 0.120 | 0.102 ± 0.108 | 0.113 ± 0.120 | 0.072 ± 0.073 | 0.129 ± 0.186 |
| cars_binary | 0.211 ± 0.270 | 0.121 ± 0.215 | 0.124 ± 0.220 | 0.149 ± 0.216 | 0.137 ± 0.224 | 0.087 ± 0.157 | 0.129 ± 0.237 |
| concrete_binary | 0.279 ± 0.298 | 0.235 ± 0.279 | 0.231 ± 0.280 | 0.202 ± 0.245 | 0.224 ± 0.276 | 0.183 ± 0.186 | 0.297 ± 0.373 |
| contraceptive_binary | 0.429 ± 0.361 | 0.384 ± 0.384 | 0.379 ± 0.393 | 0.361 ± 0.364 | 0.368 ± 0.397 | 0.318 ± 0.295 | 0.458 ± 0.439 |
| credit_appl | 0.203 ± 0.233 | 0.134 ± 0.143 | 0.136 ± 0.147 | 0.134 ± 0.140 | 0.145 ± 0.164 | 0.101 ± 0.102 | 0.183 ± 0.276 |
| credit_cards | 0.214 ± 0.291 | 0.090 ± 0.113 | 0.091 ± 0.120 | 0.089 ± 0.098 | 0.095 ± 0.129 | 0.141 ± 0.120 | 0.203 ± 0.221 |
| diamonds_binary | 0.050 ± 0.111 | 0.021 ± 0.026 | 0.022 ± 0.025 | 0.023 ± 0.025 | 0.024 ± 0.035 | 0.029 ± 0.028 | 0.035 ± 0.033 |
| dota2 | 0.527 ± 0.449 | 0.363 ± 0.343 | 0.407 ± 0.452 | 0.489 ± 0.406 | 0.249 ± 0.278 | 0.492 ± 0.375 | 0.574 ± 0.522 |
| drugs_binary | 0.243 ± 0.272 | 0.146 ± 0.164 | 0.147 ± 0.168 | 0.125 ± 0.147 | 0.159 ± 0.179 | 0.111 ± 0.117 | 0.182 ± 0.250 |
| energy_binary | 0.171 ± 0.247 | 0.100 ± 0.132 | 0.100 ± 0.138 | 0.100 ± 0.127 | 0.099 ± 0.139 | 0.149 ± 0.140 | 0.196 ± 0.240 |
| fifa19_binary | 0.090 ± 0.146 | 0.046 ± 0.061 | 0.047 ± 0.061 | 0.044 ± 0.055 | 0.055 ± 0.071 | 0.047 ± 0.054 | 0.070 ± 0.108 |
| flare | 0.473 ± 0.371 | 0.429 ± 0.420 | 0.423 ± 0.419 | 0.414 ± 0.409 | 0.416 ± 0.428 | 0.315 ± 0.300 | 0.486 ± 0.473 |
| grid_stability | 0.173 ± 0.237 | 0.134 ± 0.173 | 0.120 ± 0.175 | 0.115 ± 0.155 | 0.119 ± 0.170 | 0.203 ± 0.185 | 0.202 ± 0.240 |
| internet_ads | 0.147 ± 0.195 | 0.132 ± 0.172 | 0.133 ± 0.170 | 0.135 ± 0.165 | 0.133 ± 0.171 | 0.089 ± 0.121 | 0.155 ± 0.247 |
| magic | 0.129 ± 0.199 | 0.080 ± 0.091 | 0.076 ± 0.093 | 0.070 ± 0.078 | 0.081 ± 0.108 | 0.116 ± 0.104 | 0.107 ± 0.130 |
| mini_boone | 0.022 ± 0.037 | 0.015 ± 0.026 | 0.022 ± 0.028 | 0.016 ± 0.022 | 0.019 ± 0.030 | 0.050 ± 0.043 | 0.035 ± 0.039 |
| mushroom | 0.041 ± 0.087 | 0.034 ± 0.072 | 0.036 ± 0.072 | 0.035 ± 0.068 | 0.038 ± 0.074 | 0.022 ± 0.043 | 0.035 ± 0.072 |
| music | 0.536 ± 0.479 | 0.515 ± 0.479 | 0.515 ± 0.482 | 0.503 ± 0.461 | 0.520 ± 0.495 | 0.461 ± 0.348 | 0.701 ± 0.586 |
| musk | 0.164 ± 0.224 | 0.150 ± 0.212 | 0.148 ± 0.212 | 0.143 ± 0.188 | 0.149 ± 0.212 | 0.152 ± 0.183 | 0.187 ± 0.284 |
| news_popularity_binary | 0.295 ± 0.356 | 0.175 ± 0.194 | 0.180 ± 0.231 | 0.196 ± 0.188 | 0.140 ± 0.182 | 0.313 ± 0.237 | 0.469 ± 0.489 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.013 ± 0.020 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.012 ± 0.018 | 0.009 ± 0.017 | 0.010 ± 0.016 | 0.015 ± 0.025 | 0.012 ± 0.018 | 0.007 ± 0.011 | 0.010 ± 0.023 |
| phishing | 0.056 ± 0.103 | 0.032 ± 0.040 | 0.033 ± 0.045 | 0.046 ± 0.047 | 0.040 ± 0.052 | 0.025 ± 0.027 | 0.034 ± 0.052 |
| skillcraft_binary | 0.219 ± 0.254 | 0.156 ± 0.178 | 0.152 ± 0.181 | 0.137 ± 0.148 | 0.157 ± 0.185 | 0.161 ± 0.142 | 0.212 ± 0.261 |
| spambase | 0.107 ± 0.150 | 0.094 ± 0.133 | 0.095 ± 0.136 | 0.086 ± 0.121 | 0.097 ± 0.135 | 0.084 ± 0.097 | 0.119 ± 0.210 |
| student_alcohol | 0.468 ± 0.379 | 0.459 ± 0.420 | 0.452 ± 0.424 | 0.443 ± 0.426 | 0.449 ± 0.435 | 0.372 ± 0.321 | 0.565 ± 0.514 |
| student_performance | 0.211 ± 0.225 | 0.165 ± 0.165 | 0.164 ± 0.166 | 0.134 ± 0.144 | 0.167 ± 0.171 | 0.119 ± 0.113 | 0.164 ± 0.210 |
| superconductor_binary | 0.050 ± 0.093 | 0.036 ± 0.052 | 0.037 ± 0.053 | 0.031 ± 0.044 | 0.038 ± 0.057 | 0.045 ± 0.051 | 0.041 ± 0.056 |
| telco_churn | 0.217 ± 0.257 | 0.144 ± 0.168 | 0.133 ± 0.168 | 0.108 ± 0.126 | 0.134 ± 0.171 | 0.164 ± 0.150 | 0.208 ± 0.206 |
| theorem_binary | 0.423 ± 0.401 | 0.405 ± 0.406 | 0.404 ± 0.403 | 0.381 ± 0.381 | 0.393 ± 0.402 | 0.349 ± 0.291 | 0.537 ± 0.485 |
| turk_student_eval_binary | 0.507 ± 0.407 | 0.407 ± 0.389 | 0.418 ± 0.434 | 0.391 ± 0.384 | 0.382 ± 0.410 | 0.398 ± 0.337 | 0.536 ± 0.475 |
| video_game_sales_binary | 0.252 ± 0.288 | 0.158 ± 0.177 | 0.154 ± 0.179 | 0.154 ± 0.173 | 0.155 ± 0.185 | 0.181 ± 0.170 | 0.245 ± 0.297 |
| voice_gender | 0.055 ± 0.068 | 0.046 ± 0.058 | 0.047 ± 0.058 | 0.044 ± 0.060 | 0.051 ± 0.062 | 0.029 ± 0.034 | 0.046 ± 0.087 |
| wine_binary | 0.255 ± 0.297 | 0.177 ± 0.223 | 0.175 ± 0.234 | 0.160 ± 0.198 | 0.172 ± 0.222 | 0.201 ± 0.193 | 0.279 ± 0.319 |
| yeast_binary | 0.382 ± 0.350 | 0.307 ± 0.360 | 0.308 ± 0.369 | 0.298 ± 0.332 | 0.308 ± 0.371 | 0.257 ± 0.265 | 0.408 ± 0.415 |

**CQB (qcqb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.075 ± 0.112 | 0.074 ± 0.105 | 0.074 ± 0.107 | 0.076 ± 0.108 | 0.072 ± 0.107 | 0.047 ± 0.067 | 0.080 ± 0.125 |
| avila | 0.125 ± 0.188 | 0.132 ± 0.180 | 0.119 ± 0.181 | 0.160 ± 0.202 | 0.115 ± 0.178 | 0.095 ± 0.132 | 0.168 ± 0.265 |
| bike_binary | 0.112 ± 0.167 | 0.104 ± 0.157 | 0.101 ± 0.157 | 0.111 ± 0.153 | 0.103 ± 0.160 | 0.080 ± 0.116 | 0.125 ± 0.199 |
| blog_feedback_binary | 0.067 ± 0.099 | 0.060 ± 0.086 | 0.058 ± 0.085 | 0.079 ± 0.094 | 0.057 ± 0.084 | 0.037 ± 0.043 | 0.067 ± 0.090 |
| breast_cancer_cont | 0.180 ± 0.184 | 0.180 ± 0.183 | 0.180 ± 0.182 | 0.152 ± 0.154 | 0.178 ± 0.181 | 0.100 ± 0.096 | 0.163 ± 0.197 |
| breast_cancer_int | 0.118 ± 0.122 | 0.117 ± 0.121 | 0.117 ± 0.121 | 0.103 ± 0.108 | 0.117 ± 0.122 | 0.070 ± 0.068 | 0.107 ± 0.130 |
| cars_binary | 0.195 ± 0.273 | 0.178 ± 0.262 | 0.179 ± 0.262 | 0.181 ± 0.249 | 0.187 ± 0.267 | 0.115 ± 0.170 | 0.192 ± 0.314 |
| concrete_binary | 0.289 ± 0.318 | 0.275 ± 0.304 | 0.273 ± 0.307 | 0.267 ± 0.306 | 0.268 ± 0.307 | 0.169 ± 0.178 | 0.301 ± 0.370 |
| contraceptive_binary | 0.368 ± 0.374 | 0.369 ± 0.347 | 0.359 ± 0.359 | 0.381 ± 0.363 | 0.352 ± 0.360 | 0.270 ± 0.266 | 0.403 ± 0.425 |
| credit_appl | 0.287 ± 0.325 | 0.269 ± 0.297 | 0.267 ± 0.306 | 0.255 ± 0.294 | 0.262 ± 0.307 | 0.169 ± 0.182 | 0.301 ± 0.373 |
| credit_cards | 0.222 ± 0.322 | 0.237 ± 0.321 | 0.221 ± 0.322 | 0.283 ± 0.311 | 0.206 ± 0.313 | 0.194 ± 0.244 | 0.293 ± 0.395 |
| diamonds_binary | 0.025 ± 0.045 | 0.020 ± 0.037 | 0.020 ± 0.036 | 0.022 ± 0.036 | 0.021 ± 0.038 | 0.013 ± 0.029 | 0.020 ± 0.051 |
| dota2 | 0.400 ± 0.450 | 0.431 ± 0.453 | 0.441 ± 0.494 | 0.500 ± 0.309 | 0.320 ± 0.354 | 0.456 ± 0.288 | 0.366 ± 0.470 |
| drugs_binary | 0.223 ± 0.260 | 0.220 ± 0.260 | 0.214 ± 0.256 | 0.217 ± 0.257 | 0.214 ± 0.264 | 0.154 ± 0.181 | 0.253 ± 0.330 |
| energy_binary | 0.191 ± 0.265 | 0.214 ± 0.273 | 0.189 ± 0.267 | 0.265 ± 0.282 | 0.181 ± 0.260 | 0.170 ± 0.189 | 0.248 ± 0.325 |
| fifa19_binary | 0.079 ± 0.109 | 0.069 ± 0.089 | 0.065 ± 0.087 | 0.072 ± 0.090 | 0.066 ± 0.088 | 0.045 ± 0.062 | 0.072 ± 0.105 |
| flare | 0.428 ± 0.414 | 0.422 ± 0.406 | 0.419 ± 0.410 | 0.439 ± 0.418 | 0.421 ± 0.415 | 0.280 ± 0.292 | 0.475 ± 0.470 |
| grid_stability | 0.184 ± 0.271 | 0.203 ± 0.271 | 0.178 ± 0.268 | 0.217 ± 0.271 | 0.169 ± 0.263 | 0.157 ± 0.172 | 0.261 ± 0.348 |
| internet_ads | 0.177 ± 0.218 | 0.173 ± 0.217 | 0.172 ± 0.216 | 0.162 ± 0.200 | 0.172 ± 0.215 | 0.111 ± 0.137 | 0.182 ± 0.254 |
| magic | 0.113 ± 0.176 | 0.123 ± 0.178 | 0.113 ± 0.176 | 0.129 ± 0.173 | 0.106 ± 0.167 | 0.084 ± 0.113 | 0.129 ± 0.213 |
| mini_boone | 0.029 ± 0.044 | 0.026 ± 0.040 | 0.027 ± 0.039 | 0.037 ± 0.047 | 0.026 ± 0.039 | 0.020 ± 0.022 | 0.029 ± 0.043 |
| mushroom | 0.045 ± 0.076 | 0.039 ± 0.071 | 0.041 ± 0.073 | 0.037 ± 0.064 | 0.043 ± 0.072 | 0.023 ± 0.042 | 0.038 ± 0.068 |
| music | 0.647 ± 0.546 | 0.573 ± 0.479 | 0.576 ± 0.496 | 0.575 ± 0.464 | 0.591 ± 0.526 | 0.449 ± 0.363 | 0.724 ± 0.572 |
| musk | 0.199 ± 0.241 | 0.197 ± 0.234 | 0.185 ± 0.236 | 0.193 ± 0.225 | 0.183 ± 0.235 | 0.152 ± 0.179 | 0.204 ± 0.276 |
| news_popularity_binary | 0.248 ± 0.308 | 0.282 ± 0.310 | 0.278 ± 0.344 | 0.395 ± 0.330 | 0.208 ± 0.267 | 0.286 ± 0.267 | 0.450 ± 0.473 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.013 ± 0.020 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.016 ± 0.031 | 0.014 ± 0.031 | 0.015 ± 0.030 | 0.015 ± 0.028 | 0.015 ± 0.030 | 0.009 ± 0.018 | 0.013 ± 0.030 |
| phishing | 0.063 ± 0.098 | 0.062 ± 0.098 | 0.062 ± 0.098 | 0.060 ± 0.092 | 0.062 ± 0.098 | 0.043 ± 0.066 | 0.065 ± 0.107 |
| skillcraft_binary | 0.184 ± 0.204 | 0.169 ± 0.186 | 0.163 ± 0.184 | 0.160 ± 0.165 | 0.162 ± 0.187 | 0.104 ± 0.110 | 0.186 ± 0.250 |
| spambase | 0.119 ± 0.152 | 0.112 ± 0.141 | 0.108 ± 0.141 | 0.101 ± 0.119 | 0.108 ± 0.143 | 0.070 ± 0.089 | 0.120 ± 0.200 |
| student_alcohol | 0.547 ± 0.491 | 0.507 ± 0.441 | 0.514 ± 0.461 | 0.523 ± 0.451 | 0.513 ± 0.482 | 0.362 ± 0.328 | 0.633 ± 0.572 |
| student_performance | 0.194 ± 0.193 | 0.189 ± 0.188 | 0.189 ± 0.189 | 0.171 ± 0.169 | 0.188 ± 0.188 | 0.121 ± 0.111 | 0.203 ± 0.244 |
| superconductor_binary | 0.076 ± 0.145 | 0.072 ± 0.140 | 0.066 ± 0.138 | 0.070 ± 0.131 | 0.068 ± 0.139 | 0.049 ± 0.093 | 0.079 ± 0.191 |
| telco_churn | 0.152 ± 0.168 | 0.150 ± 0.154 | 0.143 ± 0.155 | 0.149 ± 0.146 | 0.140 ± 0.158 | 0.103 ± 0.105 | 0.167 ± 0.212 |
| theorem_binary | 0.502 ± 0.476 | 0.447 ± 0.418 | 0.457 ± 0.437 | 0.457 ± 0.428 | 0.450 ± 0.452 | 0.320 ± 0.293 | 0.524 ± 0.500 |
| turk_student_eval_binary | 0.379 ± 0.430 | 0.378 ± 0.337 | 0.350 ± 0.354 | 0.370 ± 0.325 | 0.350 ± 0.407 | 0.301 ± 0.256 | 0.345 ± 0.443 |
| video_game_sales_binary | 0.204 ± 0.276 | 0.205 ± 0.263 | 0.195 ± 0.261 | 0.214 ± 0.235 | 0.187 ± 0.261 | 0.147 ± 0.168 | 0.258 ± 0.325 |
| voice_gender | 0.091 ± 0.119 | 0.082 ± 0.108 | 0.081 ± 0.107 | 0.071 ± 0.096 | 0.084 ± 0.108 | 0.045 ± 0.058 | 0.077 ± 0.139 |
| wine_binary | 0.232 ± 0.290 | 0.218 ± 0.263 | 0.205 ± 0.264 | 0.240 ± 0.273 | 0.201 ± 0.255 | 0.173 ± 0.211 | 0.257 ± 0.309 |
| yeast_binary | 0.445 ± 0.437 | 0.404 ± 0.390 | 0.407 ± 0.408 | 0.412 ± 0.396 | 0.409 ± 0.418 | 0.315 ± 0.284 | 0.481 ± 0.503 |

**CEB (qeb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.077 ± 0.113 | 0.074 ± 0.105 | 0.074 ± 0.106 | 0.079 ± 0.110 | 0.073 ± 0.106 | 0.047 ± 0.067 | 0.081 ± 0.126 |
| avila | 0.126 ± 0.188 | 0.132 ± 0.180 | 0.120 ± 0.181 | 0.161 ± 0.202 | 0.116 ± 0.178 | 0.095 ± 0.131 | 0.168 ± 0.264 |
| bike_binary | 0.112 ± 0.169 | 0.106 ± 0.158 | 0.103 ± 0.158 | 0.115 ± 0.159 | 0.104 ± 0.161 | 0.080 ± 0.114 | 0.124 ± 0.198 |
| blog_feedback_binary | 0.067 ± 0.099 | 0.061 ± 0.086 | 0.058 ± 0.085 | 0.080 ± 0.094 | 0.057 ± 0.084 | 0.037 ± 0.043 | 0.067 ± 0.090 |
| breast_cancer_cont | 0.180 ± 0.184 | 0.180 ± 0.183 | 0.180 ± 0.182 | 0.152 ± 0.154 | 0.178 ± 0.181 | 0.100 ± 0.096 | 0.163 ± 0.197 |
| breast_cancer_int | 0.120 ± 0.125 | 0.119 ± 0.123 | 0.118 ± 0.123 | 0.103 ± 0.110 | 0.119 ± 0.124 | 0.070 ± 0.069 | 0.107 ± 0.130 |
| cars_binary | 0.222 ± 0.304 | 0.204 ± 0.291 | 0.205 ± 0.293 | 0.202 ± 0.277 | 0.209 ± 0.294 | 0.128 ± 0.189 | 0.225 ± 0.357 |
| concrete_binary | 0.295 ± 0.322 | 0.278 ± 0.305 | 0.275 ± 0.308 | 0.271 ± 0.307 | 0.272 ± 0.309 | 0.169 ± 0.178 | 0.302 ± 0.374 |
| contraceptive_binary | 0.380 ± 0.388 | 0.374 ± 0.350 | 0.370 ± 0.362 | 0.389 ± 0.366 | 0.359 ± 0.367 | 0.284 ± 0.307 | 0.415 ± 0.448 |
| credit_appl | 0.302 ± 0.334 | 0.280 ± 0.304 | 0.277 ± 0.312 | 0.267 ± 0.303 | 0.273 ± 0.315 | 0.178 ± 0.187 | 0.315 ± 0.384 |
| credit_cards | 0.225 ± 0.323 | 0.239 ± 0.322 | 0.221 ± 0.323 | 0.285 ± 0.312 | 0.207 ± 0.313 | 0.196 ± 0.245 | 0.293 ± 0.395 |
| diamonds_binary | 0.025 ± 0.045 | 0.021 ± 0.037 | 0.020 ± 0.035 | 0.022 ± 0.035 | 0.021 ± 0.038 | 0.014 ± 0.029 | 0.019 ± 0.051 |
| dota2 | 0.413 ± 0.467 | 0.423 ± 0.455 | 0.438 ± 0.492 | 0.502 ± 0.311 | 0.321 ± 0.354 | 0.451 ± 0.288 | 0.367 ± 0.472 |
| drugs_binary | 0.240 ± 0.281 | 0.235 ± 0.279 | 0.225 ± 0.277 | 0.230 ± 0.276 | 0.227 ± 0.284 | 0.163 ± 0.197 | 0.266 ± 0.343 |
| energy_binary | 0.191 ± 0.265 | 0.213 ± 0.272 | 0.188 ± 0.266 | 0.266 ± 0.281 | 0.180 ± 0.259 | 0.170 ± 0.189 | 0.246 ± 0.322 |
| fifa19_binary | 0.080 ± 0.110 | 0.069 ± 0.089 | 0.065 ± 0.086 | 0.072 ± 0.090 | 0.066 ± 0.088 | 0.045 ± 0.062 | 0.071 ± 0.104 |
| flare | 0.429 ± 0.415 | 0.418 ± 0.403 | 0.416 ± 0.408 | 0.434 ± 0.417 | 0.419 ± 0.411 | 0.280 ± 0.292 | 0.472 ± 0.467 |
| grid_stability | 0.184 ± 0.271 | 0.203 ± 0.271 | 0.178 ± 0.268 | 0.217 ± 0.271 | 0.169 ± 0.263 | 0.157 ± 0.172 | 0.261 ± 0.348 |
| internet_ads | 0.178 ± 0.219 | 0.174 ± 0.217 | 0.172 ± 0.215 | 0.162 ± 0.199 | 0.172 ± 0.215 | 0.112 ± 0.139 | 0.181 ± 0.256 |
| magic | 0.113 ± 0.176 | 0.123 ± 0.178 | 0.113 ± 0.176 | 0.129 ± 0.173 | 0.106 ± 0.167 | 0.084 ± 0.113 | 0.129 ± 0.213 |
| mini_boone | 0.029 ± 0.044 | 0.026 ± 0.040 | 0.027 ± 0.039 | 0.037 ± 0.047 | 0.026 ± 0.039 | 0.020 ± 0.022 | 0.029 ± 0.043 |
| mushroom | 0.046 ± 0.075 | 0.040 ± 0.071 | 0.041 ± 0.071 | 0.037 ± 0.063 | 0.043 ± 0.070 | 0.024 ± 0.041 | 0.038 ± 0.071 |
| music | 0.647 ± 0.546 | 0.573 ± 0.479 | 0.576 ± 0.496 | 0.575 ± 0.464 | 0.591 ± 0.526 | 0.449 ± 0.363 | 0.724 ± 0.572 |
| musk | 0.203 ± 0.244 | 0.201 ± 0.237 | 0.188 ± 0.239 | 0.196 ± 0.227 | 0.186 ± 0.238 | 0.152 ± 0.178 | 0.206 ± 0.280 |
| news_popularity_binary | 0.248 ± 0.310 | 0.283 ± 0.310 | 0.279 ± 0.343 | 0.395 ± 0.330 | 0.208 ± 0.267 | 0.286 ± 0.267 | 0.449 ± 0.473 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.013 ± 0.020 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.016 ± 0.031 | 0.014 ± 0.031 | 0.015 ± 0.030 | 0.015 ± 0.028 | 0.015 ± 0.030 | 0.009 ± 0.018 | 0.013 ± 0.030 |
| phishing | 0.064 ± 0.099 | 0.063 ± 0.099 | 0.063 ± 0.098 | 0.061 ± 0.092 | 0.063 ± 0.099 | 0.043 ± 0.066 | 0.066 ± 0.106 |
| skillcraft_binary | 0.184 ± 0.204 | 0.169 ± 0.186 | 0.163 ± 0.184 | 0.160 ± 0.165 | 0.162 ± 0.187 | 0.104 ± 0.110 | 0.186 ± 0.250 |
| spambase | 0.121 ± 0.156 | 0.114 ± 0.146 | 0.109 ± 0.146 | 0.103 ± 0.121 | 0.109 ± 0.147 | 0.070 ± 0.090 | 0.121 ± 0.201 |
| student_alcohol | 0.561 ± 0.497 | 0.516 ± 0.445 | 0.524 ± 0.465 | 0.530 ± 0.454 | 0.531 ± 0.493 | 0.363 ± 0.334 | 0.634 ± 0.567 |
| student_performance | 0.192 ± 0.189 | 0.187 ± 0.183 | 0.187 ± 0.184 | 0.170 ± 0.166 | 0.185 ± 0.183 | 0.120 ± 0.111 | 0.200 ± 0.235 |
| superconductor_binary | 0.076 ± 0.144 | 0.072 ± 0.140 | 0.066 ± 0.138 | 0.070 ± 0.132 | 0.067 ± 0.138 | 0.049 ± 0.093 | 0.079 ± 0.191 |
| telco_churn | 0.154 ± 0.170 | 0.150 ± 0.156 | 0.144 ± 0.157 | 0.150 ± 0.149 | 0.141 ± 0.160 | 0.103 ± 0.106 | 0.168 ± 0.212 |
| theorem_binary | 0.503 ± 0.476 | 0.448 ± 0.418 | 0.456 ± 0.438 | 0.456 ± 0.428 | 0.452 ± 0.453 | 0.320 ± 0.293 | 0.528 ± 0.501 |
| turk_student_eval_binary | 0.398 ± 0.447 | 0.382 ± 0.353 | 0.360 ± 0.366 | 0.370 ± 0.336 | 0.367 ± 0.429 | 0.293 ± 0.254 | 0.337 ± 0.443 |
| video_game_sales_binary | 0.206 ± 0.275 | 0.205 ± 0.263 | 0.196 ± 0.262 | 0.215 ± 0.236 | 0.188 ± 0.261 | 0.146 ± 0.168 | 0.258 ± 0.329 |
| voice_gender | 0.091 ± 0.119 | 0.082 ± 0.108 | 0.081 ± 0.107 | 0.071 ± 0.096 | 0.084 ± 0.108 | 0.045 ± 0.058 | 0.077 ± 0.139 |
| wine_binary | 0.236 ± 0.291 | 0.223 ± 0.266 | 0.208 ± 0.267 | 0.245 ± 0.275 | 0.203 ± 0.257 | 0.175 ± 0.212 | 0.260 ± 0.310 |
| yeast_binary | 0.454 ± 0.442 | 0.414 ± 0.395 | 0.419 ± 0.416 | 0.418 ± 0.396 | 0.423 ± 0.427 | 0.329 ± 0.298 | 0.496 ± 0.512 |

**Multiclass (n = 17 datasets).  Winner under the paper's statistic: gini/sld at mean rank 1.65; mean AE winner gini/sld.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.326 ± 0.292 | 0.270 ± 0.271 | 0.337 ± 0.277 | 0.283 ± 0.281 | 0.209 ± 0.225 | 0.434 ± 0.398 |
| blog_feedback | 0.308 ± 0.262 | 0.169 ± 0.128 | 0.168 ± 0.122 | 0.217 ± 0.200 | 0.142 ± 0.095 | 0.387 ± 0.237 |
| concrete | 0.412 ± 0.304 | 0.417 ± 0.360 | 0.477 ± 0.404 | 0.418 ± 0.346 | 0.396 ± 0.348 | 0.573 ± 0.484 |
| contraceptive | 0.554 ± 0.381 | 0.599 ± 0.416 | 0.600 ± 0.413 | 0.576 ± 0.407 | 0.476 ± 0.337 | 0.817 ± 0.541 |
| diamonds | 0.053 ± 0.056 | 0.044 ± 0.044 | 0.055 ± 0.052 | 0.048 ± 0.053 | 0.037 ± 0.027 | 0.092 ± 0.129 |
| drugs | 0.323 ± 0.263 | 0.328 ± 0.309 | 0.324 ± 0.289 | 0.319 ± 0.278 | 0.267 ± 0.249 | 0.447 ± 0.465 |
| energy | 0.292 ± 0.290 | 0.266 ± 0.267 | 0.339 ± 0.297 | 0.243 ± 0.262 | 0.311 ± 0.234 | 0.597 ± 0.397 |
| fifa19 | 0.264 ± 0.212 | 0.161 ± 0.114 | 0.187 ± 0.124 | 0.214 ± 0.172 | 0.127 ± 0.076 | 0.339 ± 0.301 |
| news_popularity | 0.593 ± 0.382 | 0.426 ± 0.311 | 0.438 ± 0.308 | 0.513 ± 0.336 | 0.383 ± 0.265 | 1.019 ± 0.367 |
| nursery | 0.041 ± 0.063 | 0.022 ± 0.030 | 0.159 ± 0.147 | 0.031 ± 0.042 | 0.019 ± 0.031 | 0.020 ± 0.022 |
| skillcraft | 0.374 ± 0.288 | 0.355 ± 0.296 | 0.387 ± 0.327 | 0.351 ± 0.296 | 0.341 ± 0.246 | 0.608 ± 0.453 |
| superconductor | 0.156 ± 0.169 | 0.119 ± 0.115 | 0.167 ± 0.118 | 0.133 ± 0.146 | 0.106 ± 0.078 | 0.287 ± 0.307 |
| theorem | 0.702 ± 0.328 | 0.713 ± 0.361 | 0.778 ± 0.381 | 0.706 ± 0.346 | 0.590 ± 0.337 | 1.006 ± 0.488 |
| turk_student_eval | 0.621 ± 0.406 | 0.575 ± 0.371 | 0.596 ± 0.353 | 0.583 ± 0.390 | 0.478 ± 0.292 | 0.980 ± 0.478 |
| video_game_sales | 0.574 ± 0.326 | 0.566 ± 0.315 | 0.578 ± 0.323 | 0.595 ± 0.325 | 0.437 ± 0.260 | 0.994 ± 0.417 |
| wine | 0.639 ± 0.380 | 0.677 ± 0.377 | 0.750 ± 0.405 | 0.709 ± 0.405 | 0.519 ± 0.286 | 1.077 ± 0.454 |
| yeast | 0.444 ± 0.250 | 0.439 ± 0.269 | 0.462 ± 0.264 | 0.465 ± 0.257 | 0.278 ± 0.156 | 0.707 ± 0.419 |

**CQB (qcqb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.430 ± 0.317 | 0.341 ± 0.278 | 0.394 ± 0.270 | 0.377 ± 0.292 | 0.275 ± 0.239 | 0.591 ± 0.363 |
| blog_feedback | 0.356 ± 0.283 | 0.232 ± 0.171 | 0.295 ± 0.192 | 0.316 ± 0.260 | 0.195 ± 0.141 | 0.498 ± 0.332 |
| concrete | 0.493 ± 0.371 | 0.478 ± 0.352 | 0.549 ± 0.419 | 0.464 ± 0.359 | 0.411 ± 0.318 | 0.709 ± 0.523 |
| contraceptive | 0.574 ± 0.388 | 0.538 ± 0.353 | 0.539 ± 0.352 | 0.558 ± 0.372 | 0.428 ± 0.305 | 0.757 ± 0.552 |
| diamonds | 0.056 ± 0.057 | 0.052 ± 0.052 | 0.065 ± 0.058 | 0.052 ± 0.051 | 0.037 ± 0.035 | 0.063 ± 0.128 |
| drugs | 0.367 ± 0.280 | 0.364 ± 0.318 | 0.390 ± 0.340 | 0.348 ± 0.283 | 0.289 ± 0.275 | 0.454 ± 0.441 |
| energy | 0.320 ± 0.345 | 0.341 ± 0.332 | 0.470 ± 0.378 | 0.281 ± 0.308 | 0.331 ± 0.288 | 0.629 ± 0.427 |
| fifa19 | 0.298 ± 0.237 | 0.211 ± 0.161 | 0.251 ± 0.183 | 0.274 ± 0.231 | 0.158 ± 0.108 | 0.395 ± 0.350 |
| news_popularity | 0.644 ± 0.380 | 0.548 ± 0.355 | 0.585 ± 0.361 | 0.579 ± 0.364 | 0.447 ± 0.316 | 0.995 ± 0.399 |
| nursery | 0.091 ± 0.168 | 0.079 ± 0.142 | 0.105 ± 0.144 | 0.085 ± 0.144 | 0.053 ± 0.098 | 0.078 ± 0.167 |
| skillcraft | 0.366 ± 0.306 | 0.358 ± 0.303 | 0.460 ± 0.386 | 0.345 ± 0.304 | 0.305 ± 0.255 | 0.539 ± 0.444 |
| superconductor | 0.205 ± 0.202 | 0.164 ± 0.158 | 0.215 ± 0.152 | 0.182 ± 0.200 | 0.133 ± 0.123 | 0.384 ± 0.364 |
| theorem | 0.777 ± 0.363 | 0.750 ± 0.376 | 0.851 ± 0.413 | 0.768 ± 0.375 | 0.611 ± 0.338 | 0.973 ± 0.450 |
| turk_student_eval | 0.690 ± 0.448 | 0.639 ± 0.379 | 0.667 ± 0.361 | 0.658 ± 0.430 | 0.453 ± 0.270 | 1.159 ± 0.466 |
| video_game_sales | 0.606 ± 0.349 | 0.585 ± 0.334 | 0.577 ± 0.316 | 0.612 ± 0.332 | 0.465 ± 0.281 | 0.974 ± 0.407 |
| wine | 0.709 ± 0.392 | 0.691 ± 0.377 | 0.725 ± 0.402 | 0.723 ± 0.412 | 0.543 ± 0.321 | 1.053 ± 0.449 |
| yeast | 0.525 ± 0.307 | 0.552 ± 0.337 | 0.587 ± 0.335 | 0.556 ± 0.306 | 0.411 ± 0.280 | 0.811 ± 0.472 |

**CEB (qeb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.466 ± 0.319 | 0.372 ± 0.297 | 0.420 ± 0.294 | 0.417 ± 0.304 | 0.285 ± 0.233 | 0.602 ± 0.350 |
| blog_feedback | 0.370 ± 0.280 | 0.255 ± 0.199 | 0.303 ± 0.191 | 0.312 ± 0.263 | 0.205 ± 0.144 | 0.523 ± 0.289 |
| concrete | 0.559 ± 0.390 | 0.528 ± 0.374 | 0.613 ± 0.433 | 0.547 ± 0.398 | 0.449 ± 0.338 | 0.725 ± 0.519 |
| contraceptive | 0.618 ± 0.406 | 0.562 ± 0.372 | 0.573 ± 0.377 | 0.578 ± 0.370 | 0.442 ± 0.315 | 0.801 ± 0.543 |
| diamonds | 0.067 ± 0.079 | 0.059 ± 0.054 | 0.078 ± 0.061 | 0.057 ± 0.063 | 0.048 ± 0.041 | 0.067 ± 0.118 |
| drugs | 0.461 ± 0.338 | 0.444 ± 0.346 | 0.481 ± 0.367 | 0.432 ± 0.339 | 0.366 ± 0.314 | 0.620 ± 0.494 |
| energy | 0.344 ± 0.325 | 0.353 ± 0.323 | 0.516 ± 0.374 | 0.313 ± 0.314 | 0.312 ± 0.269 | 0.623 ± 0.429 |
| fifa19 | 0.391 ± 0.276 | 0.265 ± 0.174 | 0.283 ± 0.173 | 0.339 ± 0.253 | 0.191 ± 0.124 | 0.507 ± 0.326 |
| news_popularity | 0.692 ± 0.397 | 0.605 ± 0.371 | 0.625 ± 0.371 | 0.618 ± 0.362 | 0.467 ± 0.312 | 0.959 ± 0.415 |
| nursery | 0.099 ± 0.152 | 0.085 ± 0.126 | 0.110 ± 0.144 | 0.092 ± 0.164 | 0.063 ± 0.111 | 0.086 ± 0.176 |
| skillcraft | 0.390 ± 0.308 | 0.362 ± 0.308 | 0.458 ± 0.384 | 0.344 ± 0.288 | 0.297 ± 0.259 | 0.521 ± 0.427 |
| superconductor | 0.262 ± 0.268 | 0.200 ± 0.182 | 0.226 ± 0.162 | 0.208 ± 0.211 | 0.140 ± 0.123 | 0.393 ± 0.342 |
| theorem | 0.788 ± 0.361 | 0.760 ± 0.368 | 0.857 ± 0.399 | 0.778 ± 0.361 | 0.622 ± 0.349 | 0.929 ± 0.443 |
| turk_student_eval | 0.700 ± 0.424 | 0.636 ± 0.387 | 0.665 ± 0.375 | 0.668 ± 0.409 | 0.472 ± 0.277 | 1.173 ± 0.472 |
| video_game_sales | 0.607 ± 0.354 | 0.566 ± 0.348 | 0.571 ± 0.330 | 0.617 ± 0.322 | 0.468 ± 0.278 | 0.929 ± 0.394 |
| wine | 0.767 ± 0.429 | 0.730 ± 0.379 | 0.781 ± 0.403 | 0.770 ± 0.403 | 0.620 ± 0.333 | 1.048 ± 0.427 |
| yeast | 0.600 ± 0.354 | 0.588 ± 0.336 | 0.628 ± 0.341 | 0.599 ± 0.331 | 0.471 ± 0.316 | 0.836 ± 0.468 |

The same numbers as data, one row per stratum x table x dataset x tree x estimator with `rows`, `mean_ae`, `sd_ae`: `results/appendix_c_by_min_cal.csv`.


## Appendix D — per train/test split ratio, per dataset (mean AE ± SD)

Same construction, sliced by the train/test split ratio, holding the published min_cal == 5 population fixed.  Two corrections to the request this appendix answers, stated here rather than buried: (a) `dt_ratio` in this experiment is a SPLIT FRACTION, not a subsample size — the four strata are named in the table below and they are not 0.02/0.05/0.10/0.20; (b) the paper prints no per-dt_ratio table anywhere, in either repo, so there is no printed column to place beside ours and the `vs printed` columns are em-dashed rather than borrowed from the pooled Table 1 values, which average over exactly these strata and would flatter every one of them.  What IS reported is the comparison that can be made honestly: each stratum's winner under the paper's own statistic, and the Spearman correlation of its ordering with Table 1 / Table 2.

Ordered below by stratum, then by table.  `rows` is the number of raw trial rows the stratum averages over; `median rows/cell` is what one dataset x tree x estimator cell is built from, and it is the honest answer to "is the SD over 60 rows or 20" — it is neither, see the note above.  `mean SD` is the average of the ± values, so a stratum whose cells are internally noisy shows here even when its means agree.  `vs printed` columns are against `paper/tables/ae_*.csv`.  In Appendix C every stratum has a value there, because a printed cell is keyed by dataset x tree x estimator and not by stratum: the min_cal 0 and 1 rows say how far the paper's printed table sits from a different min_cal, which is a measurement and not a reproduction check.  In Appendix D they are em-dashed — the paper printed no per-split-ratio figure anywhere, and borrowing the pooled Table 1 values would flatter all four strata at once, since those pooled values average exactly them.  Neither appendix has a paper SD to compare against (`grep -n '\.std(' analysis.py create_latex.py create_latex_rank.py` in the paper repo is empty), so every ± here is ours.  `top by mean rank` is the stratum's winner under the paper's statistic, and `Spearman vs printed ordering` is the rank correlation against the ordering of Table 1 / Table 2 (min_cal 5), i.e. whether the stratum reorders the paper's result at all.


| dt_ratio | table | rows | median rows/cell | cells | mean AE | mean SD | printed cells | mean \|Δ\| vs printed | within 0.0015 | top by mean rank | Spearman vs printed ordering |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.1/0.9 | binary | 377,200 | 476 | 840 | 0.2908 | 0.2715 | — | — | — | qcqb/sld | 0.9331 |
| 0.1/0.9 | multiclass | 36,105 | 132 | 306 | 0.5833 | 0.3382 | — | — | — | qcqb/sld | 0.9313 |
| 0.3/0.7 | binary | 464,669 | 581 | 840 | 0.1922 | 0.2000 | — | — | — | qcqb/sld | 0.9455 |
| 0.3/0.7 | multiclass | 42,336 | 146 | 306 | 0.4629 | 0.2867 | — | — | — | gini/sld | 0.9587 |
| 0.5/0.5 | binary | 490,175 | 631 | 840 | 0.1584 | 0.1705 | — | — | — | gini/leaf_em | 0.9299 |
| 0.5/0.5 | multiclass | 43,494 | 150 | 306 | 0.3984 | 0.2545 | — | — | — | gini/sld | 0.9623 |
| 0.7/0.3 | binary | 502,359 | 656 | 840 | 0.1466 | 0.1627 | — | — | — | gini/leaf_em | 0.9091 |
| 0.7/0.3 | multiclass | 43,950 | 150 | 306 | 0.3689 | 0.2410 | — | — | — | gini/sld | 0.9608 |

### dt_ratio = 0.1/0.9


**Binary (n = 40 datasets).  Winner under the paper's statistic: qcqb/sld at mean rank 3.66; mean AE winner gini/sld.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.099 ± 0.133 | 0.060 ± 0.069 | 0.062 ± 0.076 | 0.052 ± 0.065 | 0.077 ± 0.098 | 0.046 ± 0.047 | 0.076 ± 0.120 |
| avila | 0.191 ± 0.244 | 0.136 ± 0.153 | 0.127 ± 0.150 | 0.123 ± 0.140 | 0.136 ± 0.161 | 0.166 ± 0.149 | 0.196 ± 0.215 |
| bike_binary | 0.193 ± 0.221 | 0.154 ± 0.192 | 0.156 ± 0.193 | 0.162 ± 0.182 | 0.156 ± 0.192 | 0.135 ± 0.130 | 0.224 ± 0.292 |
| blog_feedback_binary | 0.110 ± 0.145 | 0.064 ± 0.066 | 0.062 ± 0.066 | 0.056 ± 0.057 | 0.076 ± 0.087 | 0.075 ± 0.066 | 0.085 ± 0.077 |
| breast_cancer_cont | 0.158 ± 0.142 | 0.158 ± 0.143 | 0.158 ± 0.142 | 0.185 ± 0.123 | 0.158 ± 0.142 | 0.099 ± 0.071 | 0.227 ± 0.258 |
| breast_cancer_int | 0.212 ± 0.149 | 0.213 ± 0.148 | 0.213 ± 0.148 | 0.162 ± 0.158 | 0.212 ± 0.149 | 0.087 ± 0.068 | 0.220 ± 0.319 |
| cars_binary | 0.376 ± 0.323 | 0.289 ± 0.354 | 0.294 ± 0.359 | 0.346 ± 0.351 | 0.302 ± 0.369 | 0.215 ± 0.287 | 0.354 ± 0.435 |
| concrete_binary | 0.485 ± 0.428 | 0.476 ± 0.451 | 0.486 ± 0.442 | 0.456 ± 0.416 | 0.491 ± 0.441 | 0.271 ± 0.242 | 0.573 ± 0.519 |
| contraceptive_binary | 0.533 ± 0.414 | 0.617 ± 0.505 | 0.613 ± 0.505 | 0.586 ± 0.503 | 0.590 ± 0.504 | 0.469 ± 0.347 | 0.676 ± 0.557 |
| credit_appl | 0.220 ± 0.210 | 0.208 ± 0.200 | 0.208 ± 0.200 | 0.217 ± 0.194 | 0.208 ± 0.200 | 0.121 ± 0.137 | 0.180 ± 0.235 |
| credit_cards | 0.299 ± 0.326 | 0.146 ± 0.172 | 0.146 ± 0.187 | 0.129 ± 0.141 | 0.161 ± 0.197 | 0.162 ± 0.147 | 0.303 ± 0.321 |
| diamonds_binary | 0.100 ± 0.188 | 0.035 ± 0.037 | 0.034 ± 0.036 | 0.037 ± 0.035 | 0.042 ± 0.056 | 0.036 ± 0.038 | 0.047 ± 0.045 |
| dota2 | 0.610 ± 0.466 | 0.546 ± 0.446 | 0.606 ± 0.522 | 0.573 ± 0.461 | 0.409 ± 0.392 | 0.526 ± 0.403 | 0.606 ± 0.529 |
| drugs_binary | 0.245 ± 0.255 | 0.219 ± 0.233 | 0.220 ± 0.235 | 0.191 ± 0.227 | 0.223 ± 0.240 | 0.163 ± 0.168 | 0.267 ± 0.312 |
| energy_binary | 0.265 ± 0.295 | 0.178 ± 0.206 | 0.166 ± 0.205 | 0.164 ± 0.196 | 0.167 ± 0.210 | 0.227 ± 0.208 | 0.355 ± 0.388 |
| fifa19_binary | 0.150 ± 0.209 | 0.085 ± 0.098 | 0.084 ± 0.099 | 0.078 ± 0.087 | 0.095 ± 0.105 | 0.074 ± 0.085 | 0.115 ± 0.181 |
| flare | 0.650 ± 0.408 | 0.705 ± 0.602 | 0.713 ± 0.600 | 0.688 ± 0.611 | 0.692 ± 0.600 | 0.535 ± 0.448 | 0.705 ± 0.629 |
| grid_stability | 0.299 ± 0.315 | 0.237 ± 0.261 | 0.226 ± 0.269 | 0.210 ± 0.237 | 0.211 ± 0.259 | 0.288 ± 0.246 | 0.363 ± 0.369 |
| internet_ads | 0.225 ± 0.259 | 0.194 ± 0.240 | 0.191 ± 0.229 | 0.199 ± 0.232 | 0.193 ± 0.226 | 0.133 ± 0.166 | 0.269 ± 0.393 |
| magic | 0.232 ± 0.280 | 0.133 ± 0.137 | 0.130 ± 0.144 | 0.113 ± 0.120 | 0.138 ± 0.166 | 0.151 ± 0.135 | 0.176 ± 0.212 |
| mini_boone | 0.039 ± 0.060 | 0.029 ± 0.040 | 0.031 ± 0.042 | 0.026 ± 0.033 | 0.034 ± 0.048 | 0.067 ± 0.062 | 0.053 ± 0.062 |
| mushroom | 0.096 ± 0.148 | 0.079 ± 0.122 | 0.081 ± 0.123 | 0.079 ± 0.118 | 0.084 ± 0.123 | 0.050 ± 0.073 | 0.077 ± 0.124 |
| music | 0.638 ± 0.546 | 0.705 ± 0.563 | 0.686 ± 0.561 | 0.718 ± 0.548 | 0.684 ± 0.559 | 0.509 ± 0.333 | 0.754 ± 0.566 |
| musk | 0.271 ± 0.302 | 0.253 ± 0.296 | 0.250 ± 0.296 | 0.233 ± 0.256 | 0.246 ± 0.297 | 0.224 ± 0.232 | 0.327 ± 0.396 |
| news_popularity_binary | 0.398 ± 0.382 | 0.301 ± 0.285 | 0.311 ± 0.330 | 0.300 ± 0.266 | 0.249 ± 0.267 | 0.403 ± 0.307 | 0.576 ± 0.547 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.029 ± 0.032 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.019 ± 0.027 | 0.018 ± 0.027 | 0.018 ± 0.026 | 0.031 ± 0.042 | 0.019 ± 0.029 | 0.010 ± 0.017 | 0.019 ± 0.041 |
| phishing | 0.110 ± 0.174 | 0.055 ± 0.058 | 0.058 ± 0.069 | 0.068 ± 0.068 | 0.065 ± 0.072 | 0.042 ± 0.038 | 0.067 ± 0.085 |
| skillcraft_binary | 0.285 ± 0.274 | 0.243 ± 0.253 | 0.244 ± 0.253 | 0.212 ± 0.203 | 0.236 ± 0.250 | 0.189 ± 0.175 | 0.296 ± 0.354 |
| spambase | 0.193 ± 0.224 | 0.192 ± 0.222 | 0.191 ± 0.223 | 0.177 ± 0.206 | 0.187 ± 0.219 | 0.138 ± 0.135 | 0.257 ± 0.340 |
| student_alcohol | 0.595 ± 0.444 | 0.736 ± 0.531 | 0.734 ± 0.529 | 0.758 ± 0.545 | 0.750 ± 0.526 | 0.540 ± 0.425 | 0.699 ± 0.542 |
| student_performance | 0.310 ± 0.234 | 0.308 ± 0.235 | 0.308 ± 0.236 | 0.276 ± 0.222 | 0.320 ± 0.239 | 0.197 ± 0.162 | 0.345 ± 0.332 |
| superconductor_binary | 0.100 ± 0.155 | 0.068 ± 0.084 | 0.068 ± 0.082 | 0.059 ± 0.071 | 0.071 ± 0.088 | 0.069 ± 0.075 | 0.074 ± 0.088 |
| telco_churn | 0.314 ± 0.299 | 0.227 ± 0.251 | 0.226 ± 0.252 | 0.189 ± 0.195 | 0.224 ± 0.260 | 0.189 ± 0.178 | 0.298 ± 0.295 |
| theorem_binary | 0.557 ± 0.422 | 0.631 ± 0.429 | 0.604 ± 0.427 | 0.591 ± 0.420 | 0.603 ± 0.432 | 0.337 ± 0.256 | 0.674 ± 0.483 |
| turk_student_eval_binary | 0.617 ± 0.449 | 0.586 ± 0.487 | 0.584 ± 0.503 | 0.555 ± 0.479 | 0.601 ± 0.524 | 0.510 ± 0.404 | 0.659 ± 0.544 |
| video_game_sales_binary | 0.313 ± 0.301 | 0.263 ± 0.249 | 0.260 ± 0.251 | 0.255 ± 0.252 | 0.250 ± 0.255 | 0.271 ± 0.235 | 0.410 ± 0.454 |
| voice_gender | 0.076 ± 0.073 | 0.074 ± 0.072 | 0.073 ± 0.072 | 0.069 ± 0.076 | 0.075 ± 0.072 | 0.047 ± 0.047 | 0.077 ± 0.154 |
| wine_binary | 0.349 ± 0.325 | 0.306 ± 0.338 | 0.313 ± 0.357 | 0.271 ± 0.294 | 0.290 ± 0.321 | 0.272 ± 0.276 | 0.415 ± 0.444 |
| yeast_binary | 0.579 ± 0.437 | 0.568 ± 0.514 | 0.568 ± 0.521 | 0.601 ± 0.507 | 0.601 ± 0.529 | 0.413 ± 0.345 | 0.705 ± 0.566 |

**CQB (qcqb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.126 ± 0.157 | 0.121 ± 0.143 | 0.121 ± 0.146 | 0.117 ± 0.148 | 0.121 ± 0.148 | 0.072 ± 0.099 | 0.139 ± 0.185 |
| avila | 0.228 ± 0.281 | 0.232 ± 0.253 | 0.220 ± 0.268 | 0.262 ± 0.292 | 0.211 ± 0.265 | 0.161 ± 0.177 | 0.307 ± 0.383 |
| bike_binary | 0.187 ± 0.211 | 0.174 ± 0.202 | 0.170 ± 0.202 | 0.196 ± 0.218 | 0.174 ± 0.204 | 0.143 ± 0.164 | 0.223 ± 0.275 |
| blog_feedback_binary | 0.117 ± 0.147 | 0.110 ± 0.128 | 0.102 ± 0.127 | 0.119 ± 0.136 | 0.097 ± 0.123 | 0.057 ± 0.065 | 0.106 ± 0.128 |
| breast_cancer_cont | 0.244 ± 0.301 | 0.242 ± 0.301 | 0.244 ± 0.301 | 0.207 ± 0.313 | 0.244 ± 0.301 | 0.142 ± 0.111 | 0.217 ± 0.242 |
| breast_cancer_int | 0.160 ± 0.138 | 0.160 ± 0.138 | 0.159 ± 0.139 | 0.137 ± 0.123 | 0.160 ± 0.138 | 0.081 ± 0.075 | 0.111 ± 0.127 |
| cars_binary | 0.477 ± 0.448 | 0.465 ± 0.438 | 0.467 ± 0.436 | 0.446 ± 0.418 | 0.466 ± 0.445 | 0.300 ± 0.290 | 0.549 ± 0.551 |
| concrete_binary | 0.542 ± 0.453 | 0.520 ± 0.451 | 0.538 ± 0.451 | 0.513 ± 0.455 | 0.546 ± 0.452 | 0.272 ± 0.238 | 0.504 ± 0.492 |
| contraceptive_binary | 0.585 ± 0.504 | 0.543 ± 0.466 | 0.576 ± 0.492 | 0.568 ± 0.504 | 0.572 ± 0.489 | 0.431 ± 0.393 | 0.679 ± 0.528 |
| credit_appl | 0.698 ± 0.466 | 0.706 ± 0.467 | 0.700 ± 0.468 | 0.718 ± 0.483 | 0.698 ± 0.466 | 0.386 ± 0.364 | 0.771 ± 0.435 |
| credit_cards | 0.296 ± 0.371 | 0.319 ± 0.367 | 0.290 ± 0.371 | 0.323 ± 0.329 | 0.282 ± 0.353 | 0.229 ± 0.226 | 0.342 ± 0.424 |
| diamonds_binary | 0.039 ± 0.048 | 0.033 ± 0.034 | 0.032 ± 0.033 | 0.032 ± 0.033 | 0.033 ± 0.035 | 0.020 ± 0.018 | 0.030 ± 0.036 |
| dota2 | 0.668 ± 0.558 | 0.627 ± 0.502 | 0.680 ± 0.566 | 0.565 ± 0.364 | 0.513 ± 0.425 | 0.477 ± 0.298 | 0.587 ± 0.579 |
| drugs_binary | 0.393 ± 0.392 | 0.387 ± 0.397 | 0.379 ± 0.389 | 0.379 ± 0.401 | 0.402 ± 0.412 | 0.267 ± 0.277 | 0.437 ± 0.468 |
| energy_binary | 0.265 ± 0.341 | 0.296 ± 0.342 | 0.253 ± 0.340 | 0.335 ± 0.342 | 0.244 ± 0.344 | 0.216 ± 0.235 | 0.341 ± 0.395 |
| fifa19_binary | 0.121 ± 0.149 | 0.114 ± 0.130 | 0.110 ± 0.128 | 0.106 ± 0.123 | 0.108 ± 0.127 | 0.076 ± 0.101 | 0.121 ± 0.163 |
| flare | 0.669 ± 0.551 | 0.722 ± 0.589 | 0.703 ± 0.584 | 0.718 ± 0.610 | 0.696 ± 0.580 | 0.370 ± 0.395 | 0.539 ± 0.546 |
| grid_stability | 0.246 ± 0.281 | 0.267 ± 0.277 | 0.239 ± 0.267 | 0.277 ± 0.297 | 0.217 ± 0.259 | 0.200 ± 0.202 | 0.361 ± 0.399 |
| internet_ads | 0.243 ± 0.279 | 0.250 ± 0.283 | 0.244 ± 0.276 | 0.233 ± 0.262 | 0.239 ± 0.276 | 0.150 ± 0.183 | 0.251 ± 0.326 |
| magic | 0.154 ± 0.197 | 0.172 ± 0.205 | 0.159 ± 0.200 | 0.170 ± 0.209 | 0.145 ± 0.190 | 0.131 ± 0.158 | 0.182 ± 0.264 |
| mini_boone | 0.046 ± 0.068 | 0.041 ± 0.058 | 0.039 ± 0.055 | 0.046 ± 0.061 | 0.040 ± 0.060 | 0.030 ± 0.033 | 0.046 ± 0.066 |
| mushroom | 0.091 ± 0.120 | 0.086 ± 0.115 | 0.089 ± 0.122 | 0.083 ± 0.106 | 0.089 ± 0.113 | 0.050 ± 0.067 | 0.079 ± 0.112 |
| music | 0.716 ± 0.544 | 0.711 ± 0.565 | 0.726 ± 0.548 | 0.711 ± 0.540 | 0.713 ± 0.544 | 0.566 ± 0.458 | 0.847 ± 0.591 |
| musk | 0.336 ± 0.327 | 0.332 ± 0.306 | 0.316 ± 0.318 | 0.319 ± 0.297 | 0.323 ± 0.330 | 0.261 ± 0.254 | 0.378 ± 0.408 |
| news_popularity_binary | 0.366 ± 0.381 | 0.405 ± 0.330 | 0.387 ± 0.387 | 0.474 ± 0.362 | 0.304 ± 0.325 | 0.339 ± 0.276 | 0.559 ± 0.540 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.029 ± 0.032 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.032 ± 0.052 | 0.031 ± 0.052 | 0.031 ± 0.051 | 0.031 ± 0.047 | 0.031 ± 0.050 | 0.018 ± 0.033 | 0.027 ± 0.052 |
| phishing | 0.087 ± 0.111 | 0.087 ± 0.113 | 0.087 ± 0.112 | 0.086 ± 0.111 | 0.087 ± 0.113 | 0.058 ± 0.074 | 0.097 ± 0.138 |
| skillcraft_binary | 0.238 ± 0.228 | 0.230 ± 0.218 | 0.225 ± 0.219 | 0.208 ± 0.195 | 0.222 ± 0.219 | 0.136 ± 0.138 | 0.266 ± 0.315 |
| spambase | 0.219 ± 0.222 | 0.212 ± 0.215 | 0.207 ± 0.215 | 0.182 ± 0.174 | 0.203 ± 0.216 | 0.132 ± 0.144 | 0.251 ± 0.336 |
| student_alcohol | 0.734 ± 0.501 | 0.725 ± 0.515 | 0.733 ± 0.507 | 0.739 ± 0.522 | 0.727 ± 0.511 | 0.523 ± 0.469 | 0.796 ± 0.551 |
| student_performance | 0.298 ± 0.223 | 0.299 ± 0.225 | 0.298 ± 0.225 | 0.286 ± 0.214 | 0.296 ± 0.223 | 0.181 ± 0.154 | 0.296 ± 0.271 |
| superconductor_binary | 0.105 ± 0.155 | 0.092 ± 0.143 | 0.082 ± 0.138 | 0.085 ± 0.129 | 0.087 ± 0.144 | 0.061 ± 0.105 | 0.093 ± 0.187 |
| telco_churn | 0.233 ± 0.229 | 0.233 ± 0.201 | 0.226 ± 0.204 | 0.232 ± 0.196 | 0.220 ± 0.221 | 0.157 ± 0.139 | 0.254 ± 0.291 |
| theorem_binary | 0.633 ± 0.461 | 0.624 ± 0.416 | 0.638 ± 0.438 | 0.635 ± 0.424 | 0.608 ± 0.435 | 0.409 ± 0.331 | 0.646 ± 0.482 |
| turk_student_eval_binary | 0.628 ± 0.571 | 0.548 ± 0.453 | 0.531 ± 0.475 | 0.509 ± 0.443 | 0.601 ± 0.545 | 0.425 ± 0.341 | 0.642 ± 0.575 |
| video_game_sales_binary | 0.267 ± 0.283 | 0.251 ± 0.237 | 0.242 ± 0.236 | 0.271 ± 0.265 | 0.231 ± 0.239 | 0.180 ± 0.186 | 0.369 ± 0.410 |
| voice_gender | 0.173 ± 0.175 | 0.166 ± 0.168 | 0.164 ± 0.165 | 0.144 ± 0.155 | 0.159 ± 0.160 | 0.089 ± 0.094 | 0.167 ± 0.252 |
| wine_binary | 0.353 ± 0.347 | 0.307 ± 0.290 | 0.302 ± 0.299 | 0.310 ± 0.290 | 0.294 ± 0.284 | 0.234 ± 0.229 | 0.401 ± 0.430 |
| yeast_binary | 0.725 ± 0.599 | 0.662 ± 0.560 | 0.676 ± 0.572 | 0.663 ± 0.559 | 0.705 ± 0.586 | 0.527 ± 0.372 | 0.674 ± 0.586 |

**CEB (qeb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.129 ± 0.156 | 0.122 ± 0.143 | 0.120 ± 0.145 | 0.119 ± 0.150 | 0.121 ± 0.147 | 0.073 ± 0.098 | 0.140 ± 0.185 |
| avila | 0.228 ± 0.280 | 0.232 ± 0.252 | 0.220 ± 0.267 | 0.263 ± 0.291 | 0.212 ± 0.264 | 0.160 ± 0.177 | 0.305 ± 0.379 |
| bike_binary | 0.189 ± 0.216 | 0.180 ± 0.209 | 0.175 ± 0.208 | 0.208 ± 0.233 | 0.177 ± 0.208 | 0.141 ± 0.160 | 0.220 ± 0.273 |
| blog_feedback_binary | 0.118 ± 0.146 | 0.110 ± 0.127 | 0.102 ± 0.126 | 0.120 ± 0.136 | 0.098 ± 0.122 | 0.057 ± 0.065 | 0.107 ± 0.128 |
| breast_cancer_cont | 0.244 ± 0.301 | 0.242 ± 0.301 | 0.244 ± 0.301 | 0.207 ± 0.313 | 0.244 ± 0.301 | 0.142 ± 0.111 | 0.217 ± 0.242 |
| breast_cancer_int | 0.162 ± 0.149 | 0.161 ± 0.148 | 0.161 ± 0.150 | 0.134 ± 0.121 | 0.162 ± 0.149 | 0.082 ± 0.078 | 0.107 ± 0.119 |
| cars_binary | 0.528 ± 0.483 | 0.511 ± 0.459 | 0.516 ± 0.461 | 0.500 ± 0.428 | 0.515 ± 0.467 | 0.320 ± 0.316 | 0.600 ± 0.575 |
| concrete_binary | 0.549 ± 0.453 | 0.528 ± 0.450 | 0.546 ± 0.451 | 0.520 ± 0.457 | 0.553 ± 0.453 | 0.275 ± 0.242 | 0.508 ± 0.496 |
| contraceptive_binary | 0.567 ± 0.505 | 0.540 ± 0.464 | 0.573 ± 0.495 | 0.558 ± 0.496 | 0.559 ± 0.492 | 0.488 ± 0.466 | 0.716 ± 0.584 |
| credit_appl | 0.723 ± 0.481 | 0.731 ± 0.481 | 0.725 ± 0.482 | 0.742 ± 0.497 | 0.723 ± 0.481 | 0.390 ± 0.366 | 0.763 ± 0.439 |
| credit_cards | 0.295 ± 0.371 | 0.322 ± 0.367 | 0.288 ± 0.373 | 0.326 ± 0.330 | 0.281 ± 0.354 | 0.231 ± 0.227 | 0.346 ± 0.425 |
| diamonds_binary | 0.041 ± 0.048 | 0.033 ± 0.031 | 0.031 ± 0.030 | 0.031 ± 0.030 | 0.034 ± 0.034 | 0.020 ± 0.018 | 0.029 ± 0.033 |
| dota2 | 0.692 ± 0.572 | 0.626 ± 0.497 | 0.674 ± 0.563 | 0.566 ± 0.366 | 0.521 ± 0.424 | 0.473 ± 0.300 | 0.595 ± 0.577 |
| drugs_binary | 0.442 ± 0.424 | 0.441 ± 0.433 | 0.431 ± 0.431 | 0.435 ± 0.442 | 0.455 ± 0.446 | 0.302 ± 0.307 | 0.490 ± 0.496 |
| energy_binary | 0.264 ± 0.340 | 0.296 ± 0.342 | 0.251 ± 0.340 | 0.335 ± 0.342 | 0.243 ± 0.344 | 0.215 ± 0.235 | 0.338 ± 0.392 |
| fifa19_binary | 0.122 ± 0.150 | 0.114 ± 0.130 | 0.109 ± 0.128 | 0.107 ± 0.122 | 0.107 ± 0.128 | 0.076 ± 0.101 | 0.119 ± 0.162 |
| flare | 0.660 ± 0.557 | 0.687 ± 0.568 | 0.685 ± 0.579 | 0.682 ± 0.605 | 0.663 ± 0.567 | 0.359 ± 0.380 | 0.544 ± 0.549 |
| grid_stability | 0.246 ± 0.281 | 0.267 ± 0.277 | 0.239 ± 0.267 | 0.277 ± 0.297 | 0.217 ± 0.259 | 0.200 ± 0.202 | 0.361 ± 0.399 |
| internet_ads | 0.237 ± 0.277 | 0.246 ± 0.279 | 0.241 ± 0.273 | 0.228 ± 0.258 | 0.234 ± 0.272 | 0.149 ± 0.181 | 0.244 ± 0.322 |
| magic | 0.154 ± 0.197 | 0.172 ± 0.204 | 0.159 ± 0.200 | 0.170 ± 0.209 | 0.145 ± 0.190 | 0.131 ± 0.158 | 0.182 ± 0.264 |
| mini_boone | 0.046 ± 0.068 | 0.041 ± 0.058 | 0.039 ± 0.055 | 0.046 ± 0.061 | 0.040 ± 0.060 | 0.030 ± 0.033 | 0.046 ± 0.065 |
| mushroom | 0.089 ± 0.117 | 0.085 ± 0.115 | 0.086 ± 0.118 | 0.082 ± 0.103 | 0.087 ± 0.110 | 0.050 ± 0.065 | 0.079 ± 0.118 |
| music | 0.716 ± 0.544 | 0.711 ± 0.565 | 0.726 ± 0.548 | 0.711 ± 0.540 | 0.713 ± 0.544 | 0.566 ± 0.458 | 0.847 ± 0.591 |
| musk | 0.341 ± 0.329 | 0.337 ± 0.307 | 0.321 ± 0.320 | 0.322 ± 0.299 | 0.328 ± 0.331 | 0.261 ± 0.253 | 0.385 ± 0.412 |
| news_popularity_binary | 0.365 ± 0.385 | 0.406 ± 0.329 | 0.389 ± 0.387 | 0.474 ± 0.361 | 0.303 ± 0.326 | 0.338 ± 0.277 | 0.552 ± 0.538 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.029 ± 0.032 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.032 ± 0.052 | 0.031 ± 0.052 | 0.031 ± 0.051 | 0.031 ± 0.047 | 0.031 ± 0.051 | 0.017 ± 0.033 | 0.027 ± 0.053 |
| phishing | 0.090 ± 0.112 | 0.089 ± 0.113 | 0.088 ± 0.113 | 0.087 ± 0.111 | 0.088 ± 0.114 | 0.060 ± 0.074 | 0.097 ± 0.134 |
| skillcraft_binary | 0.238 ± 0.228 | 0.230 ± 0.218 | 0.225 ± 0.219 | 0.208 ± 0.195 | 0.222 ± 0.219 | 0.136 ± 0.138 | 0.266 ± 0.315 |
| spambase | 0.225 ± 0.236 | 0.218 ± 0.228 | 0.213 ± 0.229 | 0.186 ± 0.179 | 0.210 ± 0.231 | 0.133 ± 0.147 | 0.254 ± 0.340 |
| student_alcohol | 0.754 ± 0.501 | 0.743 ± 0.514 | 0.753 ± 0.508 | 0.753 ± 0.514 | 0.749 ± 0.513 | 0.516 ± 0.466 | 0.792 ± 0.549 |
| student_performance | 0.294 ± 0.222 | 0.294 ± 0.224 | 0.293 ± 0.224 | 0.279 ± 0.213 | 0.292 ± 0.223 | 0.178 ± 0.153 | 0.290 ± 0.271 |
| superconductor_binary | 0.106 ± 0.156 | 0.092 ± 0.143 | 0.082 ± 0.138 | 0.085 ± 0.129 | 0.087 ± 0.144 | 0.061 ± 0.106 | 0.094 ± 0.187 |
| telco_churn | 0.237 ± 0.233 | 0.235 ± 0.208 | 0.229 ± 0.210 | 0.235 ± 0.203 | 0.223 ± 0.226 | 0.161 ± 0.143 | 0.259 ± 0.292 |
| theorem_binary | 0.633 ± 0.455 | 0.624 ± 0.416 | 0.638 ± 0.438 | 0.634 ± 0.423 | 0.608 ± 0.435 | 0.408 ± 0.331 | 0.652 ± 0.487 |
| turk_student_eval_binary | 0.682 ± 0.579 | 0.559 ± 0.478 | 0.560 ± 0.493 | 0.516 ± 0.457 | 0.651 ± 0.568 | 0.416 ± 0.341 | 0.621 ± 0.585 |
| video_game_sales_binary | 0.271 ± 0.281 | 0.249 ± 0.237 | 0.245 ± 0.235 | 0.269 ± 0.266 | 0.235 ± 0.237 | 0.182 ± 0.185 | 0.375 ± 0.424 |
| voice_gender | 0.173 ± 0.175 | 0.166 ± 0.168 | 0.164 ± 0.165 | 0.144 ± 0.155 | 0.159 ± 0.160 | 0.089 ± 0.094 | 0.167 ± 0.252 |
| wine_binary | 0.357 ± 0.352 | 0.316 ± 0.300 | 0.310 ± 0.306 | 0.320 ± 0.298 | 0.299 ± 0.290 | 0.237 ± 0.232 | 0.406 ± 0.433 |
| yeast_binary | 0.722 ± 0.591 | 0.657 ± 0.549 | 0.673 ± 0.559 | 0.656 ± 0.556 | 0.713 ± 0.577 | 0.534 ± 0.383 | 0.667 ± 0.587 |

**Multiclass (n = 17 datasets).  Winner under the paper's statistic: qcqb/sld at mean rank 2.47; mean AE winner gini/sld.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.503 ± 0.356 | 0.544 ± 0.349 | 0.609 ± 0.334 | 0.549 ± 0.343 | 0.413 ± 0.307 | 0.834 ± 0.432 |
| blog_feedback | 0.402 ± 0.298 | 0.257 ± 0.174 | 0.266 ± 0.162 | 0.335 ± 0.241 | 0.183 ± 0.133 | 0.510 ± 0.305 |
| concrete | 0.630 ± 0.391 | 0.792 ± 0.561 | 0.905 ± 0.612 | 0.761 ± 0.476 | 0.782 ± 0.488 | 1.226 ± 0.563 |
| contraceptive | 0.554 ± 0.347 | 0.703 ± 0.405 | 0.695 ± 0.423 | 0.649 ± 0.382 | 0.669 ± 0.380 | 1.001 ± 0.486 |
| diamonds | 0.095 ± 0.080 | 0.076 ± 0.061 | 0.088 ± 0.074 | 0.085 ± 0.077 | 0.050 ± 0.035 | 0.119 ± 0.176 |
| drugs | 0.462 ± 0.292 | 0.565 ± 0.362 | 0.533 ± 0.335 | 0.523 ± 0.322 | 0.491 ± 0.311 | 0.919 ± 0.498 |
| energy | 0.475 ± 0.370 | 0.450 ± 0.374 | 0.497 ± 0.400 | 0.469 ± 0.382 | 0.445 ± 0.337 | 0.813 ± 0.489 |
| fifa19 | 0.374 ± 0.256 | 0.250 ± 0.147 | 0.295 ± 0.148 | 0.359 ± 0.195 | 0.168 ± 0.106 | 0.432 ± 0.334 |
| news_popularity | 0.692 ± 0.349 | 0.540 ± 0.378 | 0.609 ± 0.390 | 0.633 ± 0.381 | 0.438 ± 0.300 | 1.099 ± 0.415 |
| nursery | 0.080 ± 0.102 | 0.041 ± 0.048 | 0.223 ± 0.180 | 0.059 ± 0.064 | 0.034 ± 0.056 | 0.036 ± 0.033 |
| skillcraft | 0.523 ± 0.391 | 0.509 ± 0.356 | 0.530 ± 0.406 | 0.515 ± 0.396 | 0.385 ± 0.268 | 0.895 ± 0.513 |
| superconductor | 0.306 ± 0.223 | 0.222 ± 0.154 | 0.269 ± 0.150 | 0.254 ± 0.203 | 0.173 ± 0.102 | 0.442 ± 0.329 |
| theorem | 0.768 ± 0.322 | 0.861 ± 0.362 | 0.996 ± 0.416 | 0.826 ± 0.355 | 0.791 ± 0.338 | 1.266 ± 0.412 |
| turk_student_eval | 0.744 ± 0.429 | 0.776 ± 0.412 | 0.801 ± 0.409 | 0.823 ± 0.431 | 0.645 ± 0.342 | 1.117 ± 0.498 |
| video_game_sales | 0.652 ± 0.357 | 0.669 ± 0.359 | 0.698 ± 0.376 | 0.648 ± 0.358 | 0.540 ± 0.325 | 1.149 ± 0.478 |
| wine | 0.638 ± 0.434 | 0.738 ± 0.388 | 0.849 ± 0.454 | 0.688 ± 0.405 | 0.625 ± 0.402 | 1.082 ± 0.436 |
| yeast | 0.548 ± 0.326 | 0.649 ± 0.393 | 0.808 ± 0.483 | 0.543 ± 0.319 | 0.389 ± 0.207 | 1.236 ± 0.433 |

**CQB (qcqb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.591 ± 0.379 | 0.492 ± 0.353 | 0.549 ± 0.342 | 0.553 ± 0.342 | 0.384 ± 0.303 | 0.860 ± 0.378 |
| blog_feedback | 0.434 ± 0.303 | 0.306 ± 0.218 | 0.365 ± 0.220 | 0.390 ± 0.287 | 0.233 ± 0.179 | 0.596 ± 0.380 |
| concrete | 0.675 ± 0.404 | 0.687 ± 0.437 | 0.685 ± 0.464 | 0.669 ± 0.409 | 0.528 ± 0.256 | 1.080 ± 0.494 |
| contraceptive | 0.746 ± 0.422 | 0.735 ± 0.438 | 0.718 ± 0.434 | 0.744 ± 0.398 | 0.645 ± 0.392 | 1.122 ± 0.555 |
| diamonds | 0.092 ± 0.078 | 0.090 ± 0.075 | 0.106 ± 0.082 | 0.087 ± 0.068 | 0.060 ± 0.052 | 0.120 ± 0.229 |
| drugs | 0.578 ± 0.339 | 0.593 ± 0.352 | 0.568 ± 0.356 | 0.581 ± 0.337 | 0.426 ± 0.277 | 0.835 ± 0.511 |
| energy | 0.529 ± 0.456 | 0.483 ± 0.373 | 0.564 ± 0.422 | 0.442 ± 0.397 | 0.468 ± 0.344 | 0.919 ± 0.475 |
| fifa19 | 0.455 ± 0.263 | 0.300 ± 0.205 | 0.347 ± 0.210 | 0.408 ± 0.257 | 0.203 ± 0.143 | 0.475 ± 0.358 |
| news_popularity | 0.721 ± 0.399 | 0.586 ± 0.382 | 0.638 ± 0.408 | 0.708 ± 0.420 | 0.498 ± 0.354 | 1.065 ± 0.451 |
| nursery | 0.193 ± 0.291 | 0.158 ± 0.243 | 0.211 ± 0.241 | 0.173 ± 0.245 | 0.117 ± 0.170 | 0.176 ± 0.297 |
| skillcraft | 0.546 ± 0.373 | 0.501 ± 0.359 | 0.598 ± 0.459 | 0.542 ± 0.387 | 0.412 ± 0.329 | 0.751 ± 0.519 |
| superconductor | 0.334 ± 0.248 | 0.264 ± 0.213 | 0.297 ± 0.175 | 0.308 ± 0.255 | 0.231 ± 0.180 | 0.526 ± 0.340 |
| theorem | 0.874 ± 0.367 | 0.873 ± 0.375 | 1.034 ± 0.394 | 0.898 ± 0.373 | 0.743 ± 0.352 | 1.208 ± 0.405 |
| turk_student_eval | 0.809 ± 0.495 | 0.796 ± 0.428 | 0.827 ± 0.390 | 0.862 ± 0.463 | 0.616 ± 0.329 | 1.206 ± 0.504 |
| video_game_sales | 0.647 ± 0.356 | 0.709 ± 0.361 | 0.709 ± 0.354 | 0.675 ± 0.341 | 0.571 ± 0.349 | 1.081 ± 0.457 |
| wine | 0.641 ± 0.434 | 0.693 ± 0.414 | 0.752 ± 0.460 | 0.655 ± 0.442 | 0.692 ± 0.406 | 1.163 ± 0.474 |
| yeast | 0.567 ± 0.277 | 0.650 ± 0.318 | 0.693 ± 0.344 | 0.558 ± 0.267 | 0.507 ± 0.269 | 1.254 ± 0.411 |

**CEB (qeb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.590 ± 0.355 | 0.549 ± 0.375 | 0.600 ± 0.380 | 0.619 ± 0.339 | 0.405 ± 0.299 | 0.845 ± 0.381 |
| blog_feedback | 0.476 ± 0.324 | 0.340 ± 0.271 | 0.365 ± 0.259 | 0.477 ± 0.328 | 0.253 ± 0.193 | 0.615 ± 0.343 |
| concrete | 0.746 ± 0.441 | 0.741 ± 0.475 | 0.763 ± 0.492 | 0.743 ± 0.442 | 0.603 ± 0.326 | 0.985 ± 0.496 |
| contraceptive | 0.817 ± 0.417 | 0.809 ± 0.436 | 0.794 ± 0.431 | 0.795 ± 0.390 | 0.659 ± 0.376 | 1.099 ± 0.548 |
| diamonds | 0.118 ± 0.124 | 0.107 ± 0.071 | 0.115 ± 0.079 | 0.097 ± 0.096 | 0.075 ± 0.059 | 0.123 ± 0.201 |
| drugs | 0.703 ± 0.365 | 0.676 ± 0.355 | 0.704 ± 0.384 | 0.680 ± 0.360 | 0.566 ± 0.355 | 1.059 ± 0.516 |
| energy | 0.573 ± 0.413 | 0.532 ± 0.370 | 0.639 ± 0.440 | 0.531 ± 0.399 | 0.438 ± 0.322 | 0.872 ± 0.509 |
| fifa19 | 0.505 ± 0.311 | 0.363 ± 0.226 | 0.371 ± 0.232 | 0.456 ± 0.266 | 0.254 ± 0.169 | 0.644 ± 0.347 |
| news_popularity | 0.750 ± 0.411 | 0.642 ± 0.418 | 0.680 ± 0.416 | 0.738 ± 0.395 | 0.522 ± 0.336 | 1.075 ± 0.429 |
| nursery | 0.211 ± 0.248 | 0.163 ± 0.198 | 0.215 ± 0.241 | 0.200 ± 0.283 | 0.144 ± 0.192 | 0.205 ± 0.309 |
| skillcraft | 0.523 ± 0.385 | 0.495 ± 0.376 | 0.575 ± 0.459 | 0.506 ± 0.381 | 0.390 ± 0.340 | 0.733 ± 0.478 |
| superconductor | 0.478 ± 0.362 | 0.344 ± 0.243 | 0.335 ± 0.194 | 0.369 ± 0.266 | 0.242 ± 0.179 | 0.550 ± 0.354 |
| theorem | 0.882 ± 0.338 | 0.905 ± 0.317 | 1.039 ± 0.356 | 0.910 ± 0.331 | 0.814 ± 0.348 | 1.180 ± 0.403 |
| turk_student_eval | 0.776 ± 0.489 | 0.782 ± 0.434 | 0.803 ± 0.416 | 0.790 ± 0.420 | 0.626 ± 0.354 | 1.181 ± 0.498 |
| video_game_sales | 0.687 ± 0.348 | 0.716 ± 0.375 | 0.709 ± 0.377 | 0.703 ± 0.357 | 0.592 ± 0.321 | 1.048 ± 0.447 |
| wine | 0.732 ± 0.446 | 0.784 ± 0.434 | 0.843 ± 0.443 | 0.738 ± 0.452 | 0.814 ± 0.431 | 1.161 ± 0.466 |
| yeast | 0.613 ± 0.317 | 0.664 ± 0.345 | 0.747 ± 0.386 | 0.600 ± 0.315 | 0.588 ± 0.323 | 1.196 ± 0.470 |

### dt_ratio = 0.3/0.7


**Binary (n = 40 datasets).  Winner under the paper's statistic: qcqb/sld at mean rank 4.45; mean AE winner qcqb/sld.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.057 ± 0.084 | 0.032 ± 0.038 | 0.036 ± 0.048 | 0.029 ± 0.034 | 0.045 ± 0.064 | 0.032 ± 0.034 | 0.037 ± 0.040 |
| avila | 0.081 ± 0.104 | 0.064 ± 0.069 | 0.061 ± 0.069 | 0.058 ± 0.061 | 0.064 ± 0.074 | 0.093 ± 0.090 | 0.084 ± 0.111 |
| bike_binary | 0.110 ± 0.159 | 0.076 ± 0.096 | 0.067 ± 0.096 | 0.072 ± 0.094 | 0.076 ± 0.100 | 0.075 ± 0.081 | 0.074 ± 0.099 |
| blog_feedback_binary | 0.055 ± 0.080 | 0.034 ± 0.035 | 0.035 ± 0.037 | 0.033 ± 0.031 | 0.039 ± 0.047 | 0.055 ± 0.040 | 0.055 ± 0.045 |
| breast_cancer_cont | 0.160 ± 0.143 | 0.160 ± 0.143 | 0.159 ± 0.143 | 0.130 ± 0.122 | 0.160 ± 0.143 | 0.099 ± 0.087 | 0.196 ± 0.274 |
| breast_cancer_int | 0.133 ± 0.132 | 0.128 ± 0.129 | 0.130 ± 0.131 | 0.118 ± 0.116 | 0.130 ± 0.130 | 0.076 ± 0.076 | 0.154 ± 0.207 |
| cars_binary | 0.219 ± 0.277 | 0.108 ± 0.201 | 0.112 ± 0.210 | 0.150 ± 0.180 | 0.124 ± 0.204 | 0.071 ± 0.113 | 0.096 ± 0.133 |
| concrete_binary | 0.279 ± 0.271 | 0.247 ± 0.264 | 0.237 ± 0.262 | 0.197 ± 0.211 | 0.224 ± 0.258 | 0.209 ± 0.203 | 0.315 ± 0.374 |
| contraceptive_binary | 0.483 ± 0.371 | 0.396 ± 0.370 | 0.397 ± 0.373 | 0.397 ± 0.359 | 0.403 ± 0.398 | 0.321 ± 0.308 | 0.461 ± 0.436 |
| credit_appl | 0.207 ± 0.215 | 0.146 ± 0.136 | 0.147 ± 0.140 | 0.148 ± 0.132 | 0.155 ± 0.150 | 0.095 ± 0.090 | 0.175 ± 0.242 |
| credit_cards | 0.206 ± 0.282 | 0.085 ± 0.088 | 0.085 ± 0.093 | 0.086 ± 0.086 | 0.088 ± 0.106 | 0.138 ± 0.119 | 0.192 ± 0.185 |
| diamonds_binary | 0.042 ± 0.084 | 0.021 ± 0.023 | 0.021 ± 0.022 | 0.022 ± 0.022 | 0.021 ± 0.025 | 0.030 ± 0.026 | 0.033 ± 0.029 |
| dota2 | 0.531 ± 0.456 | 0.367 ± 0.311 | 0.395 ± 0.435 | 0.484 ± 0.397 | 0.235 ± 0.235 | 0.494 ± 0.375 | 0.575 ± 0.524 |
| drugs_binary | 0.257 ± 0.271 | 0.157 ± 0.174 | 0.158 ± 0.174 | 0.133 ± 0.141 | 0.170 ± 0.185 | 0.113 ± 0.114 | 0.202 ± 0.275 |
| energy_binary | 0.185 ± 0.264 | 0.103 ± 0.113 | 0.101 ± 0.127 | 0.099 ± 0.113 | 0.100 ± 0.125 | 0.147 ± 0.121 | 0.193 ± 0.193 |
| fifa19_binary | 0.087 ± 0.142 | 0.038 ± 0.037 | 0.040 ± 0.037 | 0.037 ± 0.034 | 0.048 ± 0.050 | 0.042 ± 0.040 | 0.058 ± 0.066 |
| flare | 0.467 ± 0.362 | 0.453 ± 0.419 | 0.444 ± 0.419 | 0.438 ± 0.408 | 0.445 ± 0.434 | 0.297 ± 0.307 | 0.505 ± 0.499 |
| grid_stability | 0.185 ± 0.242 | 0.131 ± 0.146 | 0.118 ± 0.151 | 0.108 ± 0.129 | 0.115 ± 0.140 | 0.202 ± 0.171 | 0.191 ± 0.182 |
| internet_ads | 0.152 ± 0.184 | 0.138 ± 0.166 | 0.140 ± 0.164 | 0.145 ± 0.159 | 0.136 ± 0.161 | 0.086 ± 0.119 | 0.156 ± 0.225 |
| magic | 0.125 ± 0.187 | 0.075 ± 0.072 | 0.067 ± 0.068 | 0.063 ± 0.058 | 0.075 ± 0.084 | 0.117 ± 0.097 | 0.098 ± 0.094 |
| mini_boone | 0.020 ± 0.028 | 0.014 ± 0.019 | 0.021 ± 0.022 | 0.015 ± 0.018 | 0.017 ± 0.023 | 0.049 ± 0.038 | 0.033 ± 0.029 |
| mushroom | 0.031 ± 0.053 | 0.025 ± 0.041 | 0.027 ± 0.040 | 0.025 ± 0.033 | 0.029 ± 0.045 | 0.018 ± 0.028 | 0.026 ± 0.039 |
| music | 0.620 ± 0.510 | 0.576 ± 0.515 | 0.590 ± 0.518 | 0.547 ± 0.474 | 0.602 ± 0.538 | 0.473 ± 0.348 | 0.704 ± 0.596 |
| musk | 0.178 ± 0.230 | 0.157 ± 0.217 | 0.154 ± 0.216 | 0.146 ± 0.180 | 0.158 ± 0.218 | 0.159 ± 0.185 | 0.191 ± 0.269 |
| news_popularity_binary | 0.308 ± 0.377 | 0.173 ± 0.158 | 0.169 ± 0.186 | 0.194 ± 0.167 | 0.128 ± 0.151 | 0.315 ± 0.231 | 0.476 ± 0.496 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.005 | 0.010 ± 0.012 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.010 ± 0.013 | 0.007 ± 0.012 | 0.009 ± 0.012 | 0.013 ± 0.016 | 0.011 ± 0.013 | 0.007 ± 0.007 | 0.009 ± 0.013 |
| phishing | 0.050 ± 0.072 | 0.029 ± 0.031 | 0.030 ± 0.034 | 0.045 ± 0.041 | 0.037 ± 0.045 | 0.024 ± 0.024 | 0.031 ± 0.038 |
| skillcraft_binary | 0.233 ± 0.262 | 0.155 ± 0.166 | 0.154 ± 0.167 | 0.133 ± 0.128 | 0.157 ± 0.170 | 0.165 ± 0.148 | 0.233 ± 0.293 |
| spambase | 0.110 ± 0.142 | 0.097 ± 0.114 | 0.097 ± 0.124 | 0.087 ± 0.099 | 0.097 ± 0.116 | 0.090 ± 0.102 | 0.126 ± 0.212 |
| student_alcohol | 0.494 ± 0.417 | 0.509 ± 0.439 | 0.515 ± 0.449 | 0.485 ± 0.423 | 0.526 ± 0.468 | 0.402 ± 0.322 | 0.622 ± 0.532 |
| student_performance | 0.244 ± 0.228 | 0.180 ± 0.158 | 0.180 ± 0.156 | 0.145 ± 0.134 | 0.180 ± 0.160 | 0.119 ± 0.101 | 0.175 ± 0.193 |
| superconductor_binary | 0.042 ± 0.066 | 0.030 ± 0.034 | 0.033 ± 0.040 | 0.026 ± 0.028 | 0.033 ± 0.042 | 0.045 ± 0.045 | 0.034 ± 0.039 |
| telco_churn | 0.217 ± 0.251 | 0.149 ± 0.151 | 0.135 ± 0.149 | 0.102 ± 0.094 | 0.137 ± 0.147 | 0.174 ± 0.157 | 0.213 ± 0.180 |
| theorem_binary | 0.485 ± 0.447 | 0.452 ± 0.438 | 0.465 ± 0.450 | 0.441 ± 0.450 | 0.464 ± 0.458 | 0.353 ± 0.306 | 0.587 ± 0.508 |
| turk_student_eval_binary | 0.497 ± 0.366 | 0.397 ± 0.364 | 0.422 ± 0.426 | 0.378 ± 0.361 | 0.369 ± 0.364 | 0.404 ± 0.325 | 0.510 ± 0.470 |
| video_game_sales_binary | 0.270 ± 0.296 | 0.160 ± 0.168 | 0.155 ± 0.171 | 0.154 ± 0.158 | 0.160 ± 0.186 | 0.183 ± 0.162 | 0.248 ± 0.264 |
| voice_gender | 0.057 ± 0.077 | 0.049 ± 0.068 | 0.049 ± 0.069 | 0.047 ± 0.070 | 0.054 ± 0.072 | 0.031 ± 0.034 | 0.046 ± 0.076 |
| wine_binary | 0.267 ± 0.299 | 0.167 ± 0.176 | 0.160 ± 0.184 | 0.152 ± 0.159 | 0.165 ± 0.191 | 0.203 ± 0.175 | 0.287 ± 0.299 |
| yeast_binary | 0.430 ± 0.349 | 0.313 ± 0.345 | 0.320 ± 0.352 | 0.302 ± 0.302 | 0.323 ± 0.366 | 0.261 ± 0.280 | 0.419 ± 0.395 |

**CQB (qcqb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.073 ± 0.108 | 0.072 ± 0.102 | 0.071 ± 0.105 | 0.075 ± 0.107 | 0.069 ± 0.103 | 0.046 ± 0.062 | 0.075 ± 0.113 |
| avila | 0.105 ± 0.141 | 0.121 ± 0.155 | 0.101 ± 0.137 | 0.149 ± 0.168 | 0.095 ± 0.133 | 0.087 ± 0.103 | 0.162 ± 0.242 |
| bike_binary | 0.117 ± 0.161 | 0.114 ± 0.156 | 0.110 ± 0.157 | 0.119 ± 0.146 | 0.108 ± 0.153 | 0.080 ± 0.108 | 0.127 ± 0.185 |
| blog_feedback_binary | 0.059 ± 0.083 | 0.053 ± 0.067 | 0.051 ± 0.069 | 0.073 ± 0.078 | 0.051 ± 0.074 | 0.036 ± 0.036 | 0.061 ± 0.080 |
| breast_cancer_cont | 0.188 ± 0.175 | 0.192 ± 0.175 | 0.191 ± 0.174 | 0.158 ± 0.142 | 0.187 ± 0.174 | 0.100 ± 0.095 | 0.165 ± 0.184 |
| breast_cancer_int | 0.134 ± 0.130 | 0.134 ± 0.129 | 0.133 ± 0.130 | 0.118 ± 0.115 | 0.133 ± 0.130 | 0.078 ± 0.071 | 0.120 ± 0.137 |
| cars_binary | 0.167 ± 0.198 | 0.145 ± 0.160 | 0.146 ± 0.161 | 0.154 ± 0.157 | 0.159 ± 0.179 | 0.085 ± 0.100 | 0.146 ± 0.170 |
| concrete_binary | 0.311 ± 0.316 | 0.289 ± 0.273 | 0.284 ± 0.276 | 0.277 ± 0.282 | 0.269 ± 0.275 | 0.177 ± 0.168 | 0.319 ± 0.380 |
| contraceptive_binary | 0.388 ± 0.370 | 0.377 ± 0.353 | 0.364 ± 0.348 | 0.375 ± 0.343 | 0.357 ± 0.359 | 0.268 ± 0.217 | 0.405 ± 0.419 |
| credit_appl | 0.356 ± 0.389 | 0.331 ± 0.349 | 0.337 ± 0.373 | 0.304 ± 0.315 | 0.329 ± 0.371 | 0.200 ± 0.207 | 0.341 ± 0.389 |
| credit_cards | 0.221 ± 0.304 | 0.231 ± 0.300 | 0.223 ± 0.309 | 0.283 ± 0.304 | 0.199 ± 0.299 | 0.184 ± 0.237 | 0.287 ± 0.385 |
| diamonds_binary | 0.021 ± 0.025 | 0.019 ± 0.020 | 0.019 ± 0.019 | 0.020 ± 0.020 | 0.018 ± 0.020 | 0.012 ± 0.009 | 0.017 ± 0.019 |
| dota2 | 0.337 ± 0.333 | 0.448 ± 0.419 | 0.413 ± 0.427 | 0.516 ± 0.291 | 0.300 ± 0.291 | 0.458 ± 0.290 | 0.309 ± 0.416 |
| drugs_binary | 0.216 ± 0.222 | 0.209 ± 0.223 | 0.208 ± 0.221 | 0.208 ± 0.204 | 0.199 ± 0.214 | 0.151 ± 0.158 | 0.233 ± 0.281 |
| energy_binary | 0.204 ± 0.276 | 0.224 ± 0.274 | 0.197 ± 0.270 | 0.276 ± 0.279 | 0.186 ± 0.256 | 0.174 ± 0.191 | 0.256 ± 0.332 |
| fifa19_binary | 0.076 ± 0.096 | 0.058 ± 0.068 | 0.055 ± 0.065 | 0.062 ± 0.071 | 0.057 ± 0.066 | 0.037 ± 0.041 | 0.060 ± 0.073 |
| flare | 0.439 ± 0.404 | 0.434 ± 0.375 | 0.425 ± 0.376 | 0.445 ± 0.392 | 0.429 ± 0.399 | 0.267 ± 0.299 | 0.491 ± 0.505 |
| grid_stability | 0.188 ± 0.286 | 0.211 ± 0.291 | 0.180 ± 0.286 | 0.198 ± 0.211 | 0.175 ± 0.284 | 0.141 ± 0.129 | 0.234 ± 0.302 |
| internet_ads | 0.179 ± 0.210 | 0.172 ± 0.203 | 0.172 ± 0.203 | 0.161 ± 0.188 | 0.174 ± 0.205 | 0.105 ± 0.118 | 0.178 ± 0.221 |
| magic | 0.107 ± 0.144 | 0.117 ± 0.146 | 0.106 ± 0.147 | 0.124 ± 0.152 | 0.102 ± 0.150 | 0.079 ± 0.093 | 0.125 ± 0.224 |
| mini_boone | 0.029 ± 0.039 | 0.026 ± 0.035 | 0.028 ± 0.037 | 0.038 ± 0.048 | 0.026 ± 0.034 | 0.019 ± 0.018 | 0.027 ± 0.032 |
| mushroom | 0.041 ± 0.059 | 0.033 ± 0.043 | 0.034 ± 0.042 | 0.028 ± 0.035 | 0.037 ± 0.049 | 0.022 ± 0.032 | 0.032 ± 0.045 |
| music | 0.692 ± 0.557 | 0.588 ± 0.489 | 0.593 ± 0.497 | 0.580 ± 0.466 | 0.637 ± 0.562 | 0.433 ± 0.325 | 0.734 ± 0.572 |
| musk | 0.207 ± 0.238 | 0.194 ± 0.234 | 0.186 ± 0.238 | 0.187 ± 0.221 | 0.183 ± 0.230 | 0.148 ± 0.165 | 0.208 ± 0.259 |
| news_popularity_binary | 0.250 ± 0.315 | 0.299 ± 0.330 | 0.281 ± 0.369 | 0.412 ± 0.351 | 0.206 ± 0.293 | 0.283 ± 0.250 | 0.474 ± 0.500 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.005 | 0.010 ± 0.012 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.014 ± 0.025 | 0.012 ± 0.026 | 0.014 ± 0.024 | 0.013 ± 0.021 | 0.014 ± 0.024 | 0.007 ± 0.010 | 0.012 ± 0.024 |
| phishing | 0.058 ± 0.085 | 0.057 ± 0.086 | 0.057 ± 0.085 | 0.055 ± 0.078 | 0.058 ± 0.085 | 0.045 ± 0.075 | 0.059 ± 0.089 |
| skillcraft_binary | 0.187 ± 0.210 | 0.168 ± 0.182 | 0.161 ± 0.180 | 0.157 ± 0.157 | 0.163 ± 0.187 | 0.102 ± 0.106 | 0.199 ± 0.269 |
| spambase | 0.115 ± 0.133 | 0.106 ± 0.116 | 0.103 ± 0.120 | 0.098 ± 0.105 | 0.104 ± 0.122 | 0.066 ± 0.067 | 0.113 ± 0.157 |
| student_alcohol | 0.568 ± 0.494 | 0.530 ± 0.450 | 0.548 ± 0.481 | 0.558 ± 0.480 | 0.568 ± 0.505 | 0.399 ± 0.330 | 0.647 ± 0.567 |
| student_performance | 0.209 ± 0.193 | 0.201 ± 0.184 | 0.201 ± 0.183 | 0.179 ± 0.161 | 0.202 ± 0.184 | 0.121 ± 0.099 | 0.212 ± 0.234 |
| superconductor_binary | 0.071 ± 0.152 | 0.069 ± 0.151 | 0.062 ± 0.152 | 0.065 ± 0.128 | 0.065 ± 0.152 | 0.047 ± 0.088 | 0.081 ± 0.225 |
| telco_churn | 0.150 ± 0.167 | 0.152 ± 0.160 | 0.145 ± 0.161 | 0.144 ± 0.135 | 0.138 ± 0.155 | 0.098 ± 0.093 | 0.177 ± 0.223 |
| theorem_binary | 0.571 ± 0.512 | 0.526 ± 0.487 | 0.554 ± 0.515 | 0.556 ± 0.514 | 0.553 ± 0.526 | 0.357 ± 0.333 | 0.584 ± 0.507 |
| turk_student_eval_binary | 0.313 ± 0.328 | 0.321 ± 0.234 | 0.299 ± 0.251 | 0.330 ± 0.226 | 0.263 ± 0.281 | 0.275 ± 0.176 | 0.261 ± 0.357 |
| video_game_sales_binary | 0.195 ± 0.224 | 0.200 ± 0.223 | 0.186 ± 0.220 | 0.216 ± 0.226 | 0.177 ± 0.217 | 0.139 ± 0.147 | 0.264 ± 0.322 |
| voice_gender | 0.085 ± 0.111 | 0.076 ± 0.097 | 0.074 ± 0.095 | 0.064 ± 0.077 | 0.078 ± 0.100 | 0.042 ± 0.047 | 0.070 ± 0.104 |
| wine_binary | 0.238 ± 0.306 | 0.243 ± 0.303 | 0.223 ± 0.298 | 0.261 ± 0.312 | 0.211 ± 0.278 | 0.178 ± 0.230 | 0.249 ± 0.266 |
| yeast_binary | 0.458 ± 0.428 | 0.405 ± 0.369 | 0.410 ± 0.385 | 0.402 ± 0.384 | 0.381 ± 0.385 | 0.298 ± 0.259 | 0.514 ± 0.537 |

**CEB (qeb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.076 ± 0.113 | 0.072 ± 0.102 | 0.071 ± 0.103 | 0.078 ± 0.109 | 0.070 ± 0.103 | 0.046 ± 0.061 | 0.078 ± 0.115 |
| avila | 0.106 ± 0.140 | 0.120 ± 0.156 | 0.102 ± 0.137 | 0.150 ± 0.169 | 0.096 ± 0.132 | 0.086 ± 0.103 | 0.162 ± 0.240 |
| bike_binary | 0.115 ± 0.155 | 0.115 ± 0.153 | 0.109 ± 0.150 | 0.121 ± 0.143 | 0.107 ± 0.150 | 0.080 ± 0.103 | 0.123 ± 0.182 |
| blog_feedback_binary | 0.059 ± 0.083 | 0.053 ± 0.067 | 0.051 ± 0.069 | 0.074 ± 0.079 | 0.051 ± 0.074 | 0.036 ± 0.036 | 0.061 ± 0.080 |
| breast_cancer_cont | 0.188 ± 0.175 | 0.192 ± 0.175 | 0.191 ± 0.174 | 0.158 ± 0.142 | 0.187 ± 0.174 | 0.100 ± 0.095 | 0.165 ± 0.184 |
| breast_cancer_int | 0.139 ± 0.134 | 0.138 ± 0.133 | 0.137 ± 0.134 | 0.121 ± 0.121 | 0.138 ± 0.134 | 0.079 ± 0.070 | 0.122 ± 0.138 |
| cars_binary | 0.201 ± 0.228 | 0.179 ± 0.190 | 0.182 ± 0.197 | 0.172 ± 0.191 | 0.183 ± 0.192 | 0.101 ± 0.119 | 0.211 ± 0.283 |
| concrete_binary | 0.322 ± 0.324 | 0.291 ± 0.275 | 0.285 ± 0.274 | 0.280 ± 0.282 | 0.272 ± 0.275 | 0.176 ± 0.167 | 0.320 ± 0.388 |
| contraceptive_binary | 0.411 ± 0.421 | 0.385 ± 0.355 | 0.367 ± 0.353 | 0.393 ± 0.351 | 0.367 ± 0.373 | 0.263 ± 0.231 | 0.411 ± 0.428 |
| credit_appl | 0.373 ± 0.398 | 0.340 ± 0.352 | 0.345 ± 0.375 | 0.319 ± 0.323 | 0.339 ± 0.373 | 0.215 ± 0.213 | 0.370 ± 0.414 |
| credit_cards | 0.225 ± 0.304 | 0.234 ± 0.300 | 0.223 ± 0.309 | 0.287 ± 0.306 | 0.203 ± 0.301 | 0.186 ± 0.238 | 0.289 ± 0.385 |
| diamonds_binary | 0.022 ± 0.026 | 0.020 ± 0.021 | 0.018 ± 0.019 | 0.021 ± 0.020 | 0.018 ± 0.020 | 0.012 ± 0.009 | 0.016 ± 0.019 |
| dota2 | 0.356 ± 0.358 | 0.439 ± 0.421 | 0.405 ± 0.434 | 0.515 ± 0.286 | 0.295 ± 0.281 | 0.455 ± 0.287 | 0.300 ± 0.420 |
| drugs_binary | 0.232 ± 0.247 | 0.223 ± 0.236 | 0.214 ± 0.234 | 0.216 ± 0.209 | 0.207 ± 0.230 | 0.158 ± 0.175 | 0.247 ± 0.295 |
| energy_binary | 0.204 ± 0.276 | 0.223 ± 0.272 | 0.196 ± 0.270 | 0.276 ± 0.277 | 0.186 ± 0.256 | 0.174 ± 0.192 | 0.257 ± 0.332 |
| fifa19_binary | 0.076 ± 0.096 | 0.059 ± 0.068 | 0.055 ± 0.065 | 0.063 ± 0.072 | 0.056 ± 0.065 | 0.037 ± 0.040 | 0.060 ± 0.073 |
| flare | 0.442 ± 0.405 | 0.438 ± 0.380 | 0.423 ± 0.376 | 0.446 ± 0.393 | 0.426 ± 0.391 | 0.267 ± 0.299 | 0.485 ± 0.498 |
| grid_stability | 0.188 ± 0.286 | 0.211 ± 0.291 | 0.180 ± 0.286 | 0.198 ± 0.211 | 0.175 ± 0.284 | 0.141 ± 0.129 | 0.234 ± 0.302 |
| internet_ads | 0.182 ± 0.208 | 0.173 ± 0.200 | 0.172 ± 0.201 | 0.160 ± 0.185 | 0.174 ± 0.204 | 0.108 ± 0.123 | 0.176 ± 0.221 |
| magic | 0.107 ± 0.144 | 0.118 ± 0.146 | 0.106 ± 0.147 | 0.124 ± 0.152 | 0.103 ± 0.150 | 0.079 ± 0.093 | 0.125 ± 0.224 |
| mini_boone | 0.029 ± 0.039 | 0.026 ± 0.035 | 0.028 ± 0.037 | 0.038 ± 0.048 | 0.026 ± 0.034 | 0.019 ± 0.018 | 0.027 ± 0.032 |
| mushroom | 0.043 ± 0.057 | 0.034 ± 0.044 | 0.034 ± 0.043 | 0.029 ± 0.036 | 0.038 ± 0.048 | 0.022 ± 0.033 | 0.032 ± 0.045 |
| music | 0.692 ± 0.557 | 0.588 ± 0.489 | 0.593 ± 0.497 | 0.580 ± 0.466 | 0.637 ± 0.562 | 0.433 ± 0.325 | 0.734 ± 0.572 |
| musk | 0.210 ± 0.240 | 0.198 ± 0.235 | 0.189 ± 0.240 | 0.191 ± 0.223 | 0.187 ± 0.231 | 0.147 ± 0.165 | 0.210 ± 0.261 |
| news_popularity_binary | 0.253 ± 0.315 | 0.301 ± 0.330 | 0.285 ± 0.368 | 0.412 ± 0.352 | 0.210 ± 0.292 | 0.284 ± 0.250 | 0.477 ± 0.502 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.005 | 0.010 ± 0.012 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.014 ± 0.025 | 0.012 ± 0.025 | 0.014 ± 0.024 | 0.013 ± 0.021 | 0.014 ± 0.024 | 0.008 ± 0.010 | 0.012 ± 0.024 |
| phishing | 0.061 ± 0.086 | 0.058 ± 0.086 | 0.059 ± 0.086 | 0.057 ± 0.079 | 0.059 ± 0.086 | 0.046 ± 0.075 | 0.060 ± 0.089 |
| skillcraft_binary | 0.187 ± 0.210 | 0.168 ± 0.182 | 0.161 ± 0.180 | 0.157 ± 0.157 | 0.163 ± 0.187 | 0.102 ± 0.106 | 0.199 ± 0.269 |
| spambase | 0.115 ± 0.129 | 0.107 ± 0.114 | 0.103 ± 0.116 | 0.099 ± 0.102 | 0.104 ± 0.119 | 0.067 ± 0.067 | 0.112 ± 0.153 |
| student_alcohol | 0.598 ± 0.503 | 0.556 ± 0.464 | 0.567 ± 0.495 | 0.576 ± 0.490 | 0.601 ± 0.512 | 0.405 ± 0.338 | 0.636 ± 0.554 |
| student_performance | 0.209 ± 0.188 | 0.197 ± 0.174 | 0.198 ± 0.175 | 0.176 ± 0.152 | 0.201 ± 0.177 | 0.120 ± 0.101 | 0.206 ± 0.220 |
| superconductor_binary | 0.071 ± 0.152 | 0.068 ± 0.151 | 0.063 ± 0.152 | 0.065 ± 0.128 | 0.065 ± 0.152 | 0.047 ± 0.088 | 0.081 ± 0.225 |
| telco_churn | 0.152 ± 0.168 | 0.153 ± 0.159 | 0.144 ± 0.161 | 0.145 ± 0.135 | 0.140 ± 0.156 | 0.098 ± 0.093 | 0.176 ± 0.222 |
| theorem_binary | 0.570 ± 0.511 | 0.526 ± 0.489 | 0.552 ± 0.516 | 0.555 ± 0.516 | 0.550 ± 0.527 | 0.357 ± 0.334 | 0.589 ± 0.508 |
| turk_student_eval_binary | 0.312 ± 0.335 | 0.339 ± 0.247 | 0.298 ± 0.241 | 0.330 ± 0.240 | 0.264 ± 0.285 | 0.276 ± 0.173 | 0.260 ± 0.358 |
| video_game_sales_binary | 0.196 ± 0.223 | 0.202 ± 0.223 | 0.188 ± 0.220 | 0.220 ± 0.227 | 0.178 ± 0.218 | 0.137 ± 0.146 | 0.265 ± 0.321 |
| voice_gender | 0.085 ± 0.111 | 0.076 ± 0.097 | 0.074 ± 0.095 | 0.064 ± 0.077 | 0.078 ± 0.100 | 0.042 ± 0.047 | 0.070 ± 0.104 |
| wine_binary | 0.246 ± 0.306 | 0.247 ± 0.304 | 0.225 ± 0.299 | 0.266 ± 0.312 | 0.216 ± 0.277 | 0.180 ± 0.230 | 0.253 ± 0.265 |
| yeast_binary | 0.471 ± 0.444 | 0.407 ± 0.371 | 0.408 ± 0.394 | 0.404 ± 0.382 | 0.402 ± 0.404 | 0.304 ± 0.266 | 0.518 ± 0.536 |

**Multiclass (n = 17 datasets).  Winner under the paper's statistic: gini/sld at mean rank 2.12; mean AE winner gini/sld.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.388 ± 0.305 | 0.267 ± 0.200 | 0.365 ± 0.219 | 0.313 ± 0.240 | 0.199 ± 0.171 | 0.496 ± 0.354 |
| blog_feedback | 0.314 ± 0.256 | 0.170 ± 0.107 | 0.163 ± 0.094 | 0.240 ± 0.198 | 0.139 ± 0.082 | 0.371 ± 0.206 |
| concrete | 0.531 ± 0.364 | 0.513 ± 0.367 | 0.534 ± 0.381 | 0.535 ± 0.375 | 0.436 ± 0.326 | 0.670 ± 0.470 |
| contraceptive | 0.607 ± 0.398 | 0.681 ± 0.472 | 0.682 ± 0.466 | 0.633 ± 0.443 | 0.533 ± 0.345 | 0.938 ± 0.557 |
| diamonds | 0.049 ± 0.041 | 0.040 ± 0.035 | 0.049 ± 0.038 | 0.044 ± 0.040 | 0.035 ± 0.022 | 0.100 ± 0.141 |
| drugs | 0.350 ± 0.283 | 0.337 ± 0.324 | 0.362 ± 0.322 | 0.329 ± 0.285 | 0.267 ± 0.220 | 0.402 ± 0.406 |
| energy | 0.309 ± 0.278 | 0.285 ± 0.249 | 0.346 ± 0.301 | 0.242 ± 0.191 | 0.314 ± 0.211 | 0.649 ± 0.394 |
| fifa19 | 0.257 ± 0.179 | 0.166 ± 0.092 | 0.179 ± 0.095 | 0.190 ± 0.139 | 0.118 ± 0.061 | 0.310 ± 0.298 |
| news_popularity | 0.605 ± 0.399 | 0.409 ± 0.298 | 0.399 ± 0.277 | 0.540 ± 0.378 | 0.381 ± 0.257 | 0.997 ± 0.356 |
| nursery | 0.036 ± 0.041 | 0.021 ± 0.023 | 0.158 ± 0.137 | 0.030 ± 0.032 | 0.019 ± 0.016 | 0.019 ± 0.017 |
| skillcraft | 0.404 ± 0.270 | 0.375 ± 0.287 | 0.422 ± 0.340 | 0.364 ± 0.271 | 0.382 ± 0.277 | 0.602 ± 0.420 |
| superconductor | 0.135 ± 0.127 | 0.117 ± 0.086 | 0.163 ± 0.089 | 0.120 ± 0.100 | 0.101 ± 0.064 | 0.277 ± 0.304 |
| theorem | 0.776 ± 0.346 | 0.759 ± 0.387 | 0.822 ± 0.371 | 0.795 ± 0.380 | 0.599 ± 0.340 | 1.026 ± 0.449 |
| turk_student_eval | 0.633 ± 0.403 | 0.590 ± 0.315 | 0.605 ± 0.301 | 0.603 ± 0.365 | 0.503 ± 0.272 | 0.989 ± 0.472 |
| video_game_sales | 0.563 ± 0.346 | 0.608 ± 0.334 | 0.625 ± 0.327 | 0.609 ± 0.338 | 0.431 ± 0.222 | 0.990 ± 0.381 |
| wine | 0.682 ± 0.400 | 0.769 ± 0.433 | 0.848 ± 0.464 | 0.800 ± 0.438 | 0.549 ± 0.286 | 1.229 ± 0.472 |
| yeast | 0.465 ± 0.273 | 0.490 ± 0.257 | 0.500 ± 0.246 | 0.477 ± 0.248 | 0.335 ± 0.169 | 0.807 ± 0.367 |

**CQB (qcqb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.452 ± 0.307 | 0.356 ± 0.277 | 0.410 ± 0.281 | 0.410 ± 0.274 | 0.274 ± 0.237 | 0.635 ± 0.315 |
| blog_feedback | 0.345 ± 0.265 | 0.224 ± 0.164 | 0.281 ± 0.169 | 0.294 ± 0.227 | 0.193 ± 0.141 | 0.497 ± 0.298 |
| concrete | 0.580 ± 0.416 | 0.542 ± 0.345 | 0.566 ± 0.398 | 0.543 ± 0.404 | 0.479 ± 0.285 | 0.708 ± 0.492 |
| contraceptive | 0.588 ± 0.381 | 0.544 ± 0.337 | 0.565 ± 0.363 | 0.583 ± 0.386 | 0.458 ± 0.294 | 0.782 ± 0.551 |
| diamonds | 0.054 ± 0.044 | 0.047 ± 0.037 | 0.057 ± 0.041 | 0.048 ± 0.043 | 0.034 ± 0.023 | 0.056 ± 0.072 |
| drugs | 0.372 ± 0.288 | 0.338 ± 0.288 | 0.356 ± 0.324 | 0.318 ± 0.246 | 0.297 ± 0.303 | 0.410 ± 0.398 |
| energy | 0.295 ± 0.287 | 0.379 ± 0.375 | 0.534 ± 0.413 | 0.274 ± 0.287 | 0.392 ± 0.345 | 0.682 ± 0.421 |
| fifa19 | 0.284 ± 0.207 | 0.209 ± 0.136 | 0.250 ± 0.169 | 0.266 ± 0.209 | 0.162 ± 0.097 | 0.392 ± 0.345 |
| news_popularity | 0.647 ± 0.367 | 0.535 ± 0.364 | 0.590 ± 0.364 | 0.566 ± 0.346 | 0.445 ± 0.301 | 1.005 ± 0.387 |
| nursery | 0.073 ± 0.089 | 0.067 ± 0.088 | 0.094 ± 0.076 | 0.071 ± 0.082 | 0.038 ± 0.042 | 0.050 ± 0.068 |
| skillcraft | 0.378 ± 0.326 | 0.379 ± 0.314 | 0.481 ± 0.417 | 0.355 ± 0.310 | 0.338 ± 0.264 | 0.563 ± 0.441 |
| superconductor | 0.195 ± 0.164 | 0.176 ± 0.147 | 0.216 ± 0.143 | 0.176 ± 0.185 | 0.119 ± 0.085 | 0.374 ± 0.367 |
| theorem | 0.799 ± 0.326 | 0.764 ± 0.354 | 0.860 ± 0.379 | 0.808 ± 0.368 | 0.640 ± 0.347 | 0.986 ± 0.418 |
| turk_student_eval | 0.740 ± 0.470 | 0.632 ± 0.348 | 0.669 ± 0.359 | 0.737 ± 0.452 | 0.457 ± 0.250 | 1.191 ± 0.455 |
| video_game_sales | 0.620 ± 0.365 | 0.609 ± 0.348 | 0.594 ± 0.317 | 0.644 ± 0.334 | 0.446 ± 0.251 | 0.966 ± 0.386 |
| wine | 0.702 ± 0.369 | 0.705 ± 0.362 | 0.747 ± 0.401 | 0.727 ± 0.391 | 0.557 ± 0.344 | 1.031 ± 0.475 |
| yeast | 0.593 ± 0.364 | 0.639 ± 0.373 | 0.701 ± 0.371 | 0.660 ± 0.357 | 0.490 ± 0.310 | 0.860 ± 0.440 |

**CEB (qeb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.513 ± 0.322 | 0.384 ± 0.304 | 0.414 ± 0.302 | 0.437 ± 0.294 | 0.285 ± 0.219 | 0.620 ± 0.299 |
| blog_feedback | 0.385 ± 0.263 | 0.256 ± 0.181 | 0.289 ± 0.154 | 0.262 ± 0.210 | 0.204 ± 0.138 | 0.507 ± 0.271 |
| concrete | 0.619 ± 0.407 | 0.617 ± 0.373 | 0.670 ± 0.417 | 0.646 ± 0.419 | 0.498 ± 0.328 | 0.795 ± 0.507 |
| contraceptive | 0.634 ± 0.416 | 0.541 ± 0.344 | 0.554 ± 0.381 | 0.598 ± 0.380 | 0.477 ± 0.317 | 0.833 ± 0.552 |
| diamonds | 0.062 ± 0.053 | 0.050 ± 0.038 | 0.071 ± 0.051 | 0.054 ± 0.048 | 0.044 ± 0.031 | 0.062 ± 0.087 |
| drugs | 0.492 ± 0.361 | 0.455 ± 0.368 | 0.483 ± 0.419 | 0.474 ± 0.388 | 0.401 ± 0.322 | 0.663 ± 0.504 |
| energy | 0.331 ± 0.270 | 0.369 ± 0.323 | 0.534 ± 0.379 | 0.307 ± 0.268 | 0.354 ± 0.319 | 0.658 ± 0.410 |
| fifa19 | 0.408 ± 0.245 | 0.269 ± 0.150 | 0.275 ± 0.139 | 0.345 ± 0.237 | 0.183 ± 0.106 | 0.489 ± 0.320 |
| news_popularity | 0.701 ± 0.404 | 0.603 ± 0.378 | 0.635 ± 0.367 | 0.647 ± 0.398 | 0.464 ± 0.312 | 0.968 ± 0.417 |
| nursery | 0.086 ± 0.089 | 0.079 ± 0.093 | 0.102 ± 0.080 | 0.075 ± 0.082 | 0.046 ± 0.047 | 0.056 ± 0.068 |
| skillcraft | 0.417 ± 0.330 | 0.388 ± 0.324 | 0.484 ± 0.403 | 0.347 ± 0.294 | 0.333 ± 0.278 | 0.536 ± 0.414 |
| superconductor | 0.239 ± 0.187 | 0.203 ± 0.156 | 0.213 ± 0.153 | 0.204 ± 0.185 | 0.128 ± 0.080 | 0.374 ± 0.331 |
| theorem | 0.803 ± 0.356 | 0.796 ± 0.356 | 0.863 ± 0.381 | 0.846 ± 0.364 | 0.664 ± 0.360 | 0.921 ± 0.402 |
| turk_student_eval | 0.728 ± 0.400 | 0.591 ± 0.341 | 0.651 ± 0.370 | 0.671 ± 0.407 | 0.479 ± 0.252 | 1.200 ± 0.450 |
| video_game_sales | 0.606 ± 0.363 | 0.575 ± 0.345 | 0.573 ± 0.340 | 0.639 ± 0.299 | 0.451 ± 0.255 | 0.939 ± 0.382 |
| wine | 0.766 ± 0.414 | 0.764 ± 0.365 | 0.838 ± 0.401 | 0.792 ± 0.400 | 0.660 ± 0.345 | 1.075 ± 0.428 |
| yeast | 0.674 ± 0.408 | 0.694 ± 0.360 | 0.721 ± 0.346 | 0.661 ± 0.368 | 0.560 ± 0.371 | 0.929 ± 0.456 |

### dt_ratio = 0.5/0.5


**Binary (n = 40 datasets).  Winner under the paper's statistic: gini/leaf_em at mean rank 4.85; mean AE winner gini/pacc.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.042 ± 0.056 | 0.022 ± 0.027 | 0.029 ± 0.036 | 0.022 ± 0.023 | 0.032 ± 0.043 | 0.025 ± 0.024 | 0.027 ± 0.027 |
| avila | 0.066 ± 0.098 | 0.043 ± 0.053 | 0.044 ± 0.061 | 0.045 ± 0.053 | 0.053 ± 0.075 | 0.061 ± 0.057 | 0.053 ± 0.056 |
| bike_binary | 0.077 ± 0.134 | 0.050 ± 0.055 | 0.042 ± 0.050 | 0.042 ± 0.045 | 0.051 ± 0.064 | 0.050 ± 0.051 | 0.048 ± 0.064 |
| blog_feedback_binary | 0.041 ± 0.054 | 0.023 ± 0.026 | 0.028 ± 0.029 | 0.026 ± 0.025 | 0.030 ± 0.035 | 0.048 ± 0.033 | 0.046 ± 0.035 |
| breast_cancer_cont | 0.123 ± 0.113 | 0.123 ± 0.113 | 0.123 ± 0.113 | 0.106 ± 0.093 | 0.123 ± 0.113 | 0.093 ± 0.092 | 0.109 ± 0.129 |
| breast_cancer_int | 0.099 ± 0.104 | 0.098 ± 0.104 | 0.097 ± 0.104 | 0.092 ± 0.092 | 0.098 ± 0.104 | 0.067 ± 0.069 | 0.122 ± 0.177 |
| cars_binary | 0.153 ± 0.222 | 0.075 ± 0.108 | 0.076 ± 0.108 | 0.091 ± 0.106 | 0.092 ± 0.123 | 0.052 ± 0.065 | 0.076 ± 0.106 |
| concrete_binary | 0.249 ± 0.266 | 0.196 ± 0.228 | 0.191 ± 0.230 | 0.167 ± 0.182 | 0.188 ± 0.229 | 0.169 ± 0.169 | 0.264 ± 0.347 |
| contraceptive_binary | 0.385 ± 0.321 | 0.312 ± 0.311 | 0.319 ± 0.340 | 0.281 ± 0.258 | 0.301 ± 0.342 | 0.271 ± 0.251 | 0.404 ± 0.377 |
| credit_appl | 0.209 ± 0.254 | 0.129 ± 0.149 | 0.131 ± 0.152 | 0.127 ± 0.138 | 0.139 ± 0.173 | 0.098 ± 0.101 | 0.196 ± 0.326 |
| credit_cards | 0.178 ± 0.267 | 0.068 ± 0.071 | 0.070 ± 0.076 | 0.072 ± 0.069 | 0.067 ± 0.073 | 0.137 ± 0.108 | 0.169 ± 0.157 |
| diamonds_binary | 0.030 ± 0.045 | 0.015 ± 0.016 | 0.018 ± 0.016 | 0.018 ± 0.016 | 0.017 ± 0.020 | 0.026 ± 0.023 | 0.031 ± 0.025 |
| dota2 | 0.498 ± 0.438 | 0.283 ± 0.257 | 0.314 ± 0.386 | 0.456 ± 0.379 | 0.180 ± 0.180 | 0.479 ± 0.362 | 0.557 ± 0.517 |
| drugs_binary | 0.241 ± 0.276 | 0.124 ± 0.124 | 0.124 ± 0.128 | 0.105 ± 0.106 | 0.138 ± 0.146 | 0.097 ± 0.102 | 0.150 ± 0.214 |
| energy_binary | 0.127 ± 0.195 | 0.070 ± 0.079 | 0.072 ± 0.091 | 0.076 ± 0.080 | 0.074 ± 0.097 | 0.121 ± 0.091 | 0.139 ± 0.118 |
| fifa19_binary | 0.065 ± 0.095 | 0.030 ± 0.030 | 0.032 ± 0.031 | 0.030 ± 0.028 | 0.041 ± 0.047 | 0.037 ± 0.033 | 0.055 ± 0.061 |
| flare | 0.448 ± 0.363 | 0.388 ± 0.374 | 0.383 ± 0.371 | 0.374 ± 0.359 | 0.380 ± 0.389 | 0.289 ± 0.266 | 0.458 ± 0.440 |
| grid_stability | 0.116 ± 0.160 | 0.093 ± 0.100 | 0.080 ± 0.092 | 0.079 ± 0.089 | 0.084 ± 0.103 | 0.172 ± 0.145 | 0.144 ± 0.136 |
| internet_ads | 0.139 ± 0.193 | 0.124 ± 0.162 | 0.126 ± 0.163 | 0.125 ± 0.150 | 0.127 ± 0.168 | 0.080 ± 0.107 | 0.139 ± 0.200 |
| magic | 0.090 ± 0.143 | 0.062 ± 0.056 | 0.056 ± 0.057 | 0.055 ± 0.049 | 0.058 ± 0.062 | 0.105 ± 0.086 | 0.080 ± 0.068 |
| mini_boone | 0.015 ± 0.019 | 0.009 ± 0.015 | 0.018 ± 0.020 | 0.012 ± 0.013 | 0.013 ± 0.016 | 0.043 ± 0.030 | 0.028 ± 0.024 |
| mushroom | 0.022 ± 0.035 | 0.019 ± 0.033 | 0.021 ± 0.033 | 0.019 ± 0.026 | 0.022 ± 0.033 | 0.011 ± 0.019 | 0.020 ± 0.030 |
| music | 0.487 ± 0.445 | 0.468 ± 0.436 | 0.471 ± 0.442 | 0.448 ± 0.420 | 0.461 ± 0.447 | 0.452 ± 0.354 | 0.701 ± 0.590 |
| musk | 0.136 ± 0.195 | 0.124 ± 0.174 | 0.123 ± 0.177 | 0.123 ± 0.169 | 0.125 ± 0.176 | 0.134 ± 0.165 | 0.160 ± 0.249 |
| news_popularity_binary | 0.261 ± 0.349 | 0.126 ± 0.113 | 0.133 ± 0.155 | 0.153 ± 0.124 | 0.098 ± 0.112 | 0.278 ± 0.192 | 0.424 ± 0.460 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.007 ± 0.008 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.009 ± 0.014 | 0.005 ± 0.010 | 0.007 ± 0.007 | 0.009 ± 0.010 | 0.009 ± 0.012 | 0.006 ± 0.006 | 0.007 ± 0.009 |
| phishing | 0.038 ± 0.052 | 0.026 ± 0.029 | 0.026 ± 0.031 | 0.039 ± 0.035 | 0.031 ± 0.041 | 0.018 ± 0.017 | 0.022 ± 0.026 |
| skillcraft_binary | 0.190 ± 0.235 | 0.132 ± 0.150 | 0.126 ± 0.156 | 0.114 ± 0.123 | 0.135 ± 0.161 | 0.153 ± 0.123 | 0.180 ± 0.196 |
| spambase | 0.079 ± 0.109 | 0.065 ± 0.077 | 0.066 ± 0.082 | 0.060 ± 0.070 | 0.070 ± 0.085 | 0.065 ± 0.067 | 0.076 ± 0.115 |
| student_alcohol | 0.442 ± 0.361 | 0.401 ± 0.363 | 0.390 ± 0.369 | 0.383 ± 0.382 | 0.371 ± 0.373 | 0.346 ± 0.293 | 0.540 ± 0.518 |
| student_performance | 0.168 ± 0.197 | 0.131 ± 0.126 | 0.131 ± 0.128 | 0.103 ± 0.100 | 0.129 ± 0.131 | 0.110 ± 0.101 | 0.132 ± 0.173 |
| superconductor_binary | 0.032 ± 0.044 | 0.024 ± 0.027 | 0.026 ± 0.027 | 0.021 ± 0.021 | 0.026 ± 0.033 | 0.034 ± 0.031 | 0.028 ± 0.031 |
| telco_churn | 0.178 ± 0.225 | 0.115 ± 0.109 | 0.096 ± 0.102 | 0.079 ± 0.076 | 0.096 ± 0.103 | 0.153 ± 0.134 | 0.172 ± 0.159 |
| theorem_binary | 0.388 ± 0.367 | 0.376 ± 0.396 | 0.380 ± 0.398 | 0.355 ± 0.353 | 0.356 ± 0.389 | 0.360 ± 0.290 | 0.541 ± 0.479 |
| turk_student_eval_binary | 0.472 ± 0.409 | 0.352 ± 0.338 | 0.346 ± 0.376 | 0.340 ± 0.333 | 0.287 ± 0.315 | 0.356 ± 0.302 | 0.506 ± 0.448 |
| video_game_sales_binary | 0.227 ± 0.277 | 0.121 ± 0.125 | 0.119 ± 0.126 | 0.118 ± 0.118 | 0.120 ± 0.134 | 0.148 ± 0.127 | 0.192 ± 0.204 |
| voice_gender | 0.048 ± 0.057 | 0.037 ± 0.043 | 0.039 ± 0.044 | 0.036 ± 0.044 | 0.042 ± 0.049 | 0.023 ± 0.025 | 0.037 ± 0.055 |
| wine_binary | 0.218 ± 0.282 | 0.136 ± 0.170 | 0.135 ± 0.173 | 0.121 ± 0.153 | 0.136 ± 0.182 | 0.174 ± 0.153 | 0.238 ± 0.266 |
| yeast_binary | 0.330 ± 0.312 | 0.251 ± 0.286 | 0.249 ± 0.299 | 0.228 ± 0.231 | 0.235 ± 0.276 | 0.221 ± 0.227 | 0.344 ± 0.359 |

**CQB (qcqb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.056 ± 0.078 | 0.056 ± 0.075 | 0.056 ± 0.075 | 0.060 ± 0.079 | 0.054 ± 0.076 | 0.036 ± 0.046 | 0.057 ± 0.080 |
| avila | 0.094 ± 0.149 | 0.101 ± 0.144 | 0.087 ± 0.143 | 0.127 ± 0.156 | 0.086 ± 0.142 | 0.072 ± 0.105 | 0.121 ± 0.192 |
| bike_binary | 0.083 ± 0.136 | 0.076 ± 0.129 | 0.074 ± 0.129 | 0.080 ± 0.108 | 0.077 ± 0.133 | 0.059 ± 0.086 | 0.091 ± 0.156 |
| blog_feedback_binary | 0.047 ± 0.066 | 0.041 ± 0.055 | 0.041 ± 0.055 | 0.063 ± 0.068 | 0.040 ± 0.057 | 0.030 ± 0.028 | 0.052 ± 0.066 |
| breast_cancer_cont | 0.174 ± 0.173 | 0.171 ± 0.171 | 0.170 ± 0.171 | 0.146 ± 0.139 | 0.171 ± 0.170 | 0.099 ± 0.093 | 0.159 ± 0.194 |
| breast_cancer_int | 0.111 ± 0.112 | 0.110 ± 0.111 | 0.109 ± 0.111 | 0.097 ± 0.097 | 0.109 ± 0.112 | 0.065 ± 0.066 | 0.101 ± 0.129 |
| cars_binary | 0.125 ± 0.133 | 0.108 ± 0.123 | 0.108 ± 0.123 | 0.117 ± 0.120 | 0.119 ± 0.129 | 0.068 ± 0.073 | 0.103 ± 0.125 |
| concrete_binary | 0.226 ± 0.236 | 0.213 ± 0.238 | 0.210 ± 0.238 | 0.210 ± 0.238 | 0.203 ± 0.228 | 0.133 ± 0.153 | 0.246 ± 0.309 |
| contraceptive_binary | 0.281 ± 0.260 | 0.300 ± 0.251 | 0.273 ± 0.241 | 0.296 ± 0.251 | 0.260 ± 0.235 | 0.208 ± 0.170 | 0.268 ± 0.310 |
| credit_appl | 0.238 ± 0.249 | 0.224 ± 0.206 | 0.215 ± 0.200 | 0.211 ± 0.224 | 0.203 ± 0.209 | 0.142 ± 0.128 | 0.261 ± 0.347 |
| credit_cards | 0.185 ± 0.283 | 0.200 ± 0.280 | 0.183 ± 0.278 | 0.262 ± 0.299 | 0.169 ± 0.273 | 0.175 ± 0.237 | 0.276 ± 0.395 |
| diamonds_binary | 0.017 ± 0.019 | 0.013 ± 0.014 | 0.014 ± 0.012 | 0.017 ± 0.019 | 0.015 ± 0.016 | 0.011 ± 0.046 | 0.013 ± 0.017 |
| dota2 | 0.165 ± 0.132 | 0.217 ± 0.145 | 0.209 ± 0.172 | 0.415 ± 0.231 | 0.137 ± 0.105 | 0.407 ± 0.232 | 0.155 ± 0.116 |
| drugs_binary | 0.174 ± 0.200 | 0.178 ± 0.195 | 0.169 ± 0.193 | 0.173 ± 0.194 | 0.166 ± 0.193 | 0.121 ± 0.139 | 0.214 ± 0.295 |
| energy_binary | 0.162 ± 0.215 | 0.184 ± 0.230 | 0.164 ± 0.224 | 0.245 ± 0.256 | 0.159 ± 0.216 | 0.157 ± 0.164 | 0.219 ± 0.286 |
| fifa19_binary | 0.064 ± 0.088 | 0.052 ± 0.061 | 0.048 ± 0.056 | 0.059 ± 0.074 | 0.051 ± 0.062 | 0.033 ± 0.036 | 0.052 ± 0.064 |
| flare | 0.396 ± 0.391 | 0.383 ± 0.376 | 0.382 ± 0.383 | 0.408 ± 0.384 | 0.386 ± 0.382 | 0.274 ± 0.270 | 0.480 ± 0.455 |
| grid_stability | 0.155 ± 0.244 | 0.168 ± 0.243 | 0.147 ± 0.250 | 0.195 ± 0.280 | 0.145 ± 0.245 | 0.145 ± 0.174 | 0.242 ± 0.341 |
| internet_ads | 0.166 ± 0.201 | 0.160 ± 0.200 | 0.161 ± 0.200 | 0.151 ± 0.189 | 0.160 ± 0.198 | 0.107 ± 0.133 | 0.180 ± 0.264 |
| magic | 0.095 ± 0.164 | 0.103 ± 0.151 | 0.093 ± 0.150 | 0.112 ± 0.153 | 0.086 ± 0.142 | 0.066 ± 0.091 | 0.103 ± 0.155 |
| mini_boone | 0.021 ± 0.027 | 0.019 ± 0.027 | 0.022 ± 0.028 | 0.033 ± 0.038 | 0.019 ± 0.025 | 0.016 ± 0.014 | 0.022 ± 0.028 |
| mushroom | 0.026 ± 0.043 | 0.021 ± 0.036 | 0.023 ± 0.036 | 0.020 ± 0.029 | 0.025 ± 0.040 | 0.012 ± 0.019 | 0.022 ± 0.035 |
| music | 0.643 ± 0.552 | 0.565 ± 0.445 | 0.558 ± 0.481 | 0.590 ± 0.443 | 0.587 ± 0.515 | 0.438 ± 0.343 | 0.703 ± 0.564 |
| musk | 0.153 ± 0.192 | 0.162 ± 0.201 | 0.149 ± 0.196 | 0.157 ± 0.185 | 0.140 ± 0.184 | 0.119 ± 0.133 | 0.151 ± 0.210 |
| news_popularity_binary | 0.197 ± 0.257 | 0.236 ± 0.296 | 0.239 ± 0.325 | 0.357 ± 0.313 | 0.170 ± 0.207 | 0.262 ± 0.266 | 0.406 ± 0.436 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.007 ± 0.008 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.010 ± 0.016 | 0.006 ± 0.011 | 0.008 ± 0.009 | 0.008 ± 0.010 | 0.009 ± 0.010 | 0.005 ± 0.005 | 0.007 ± 0.009 |
| phishing | 0.058 ± 0.098 | 0.057 ± 0.098 | 0.058 ± 0.098 | 0.054 ± 0.087 | 0.058 ± 0.098 | 0.036 ± 0.060 | 0.058 ± 0.099 |
| skillcraft_binary | 0.164 ± 0.192 | 0.149 ± 0.174 | 0.144 ± 0.172 | 0.143 ± 0.152 | 0.141 ± 0.176 | 0.096 ± 0.098 | 0.153 ± 0.204 |
| spambase | 0.087 ± 0.107 | 0.079 ± 0.088 | 0.075 ± 0.088 | 0.074 ± 0.080 | 0.078 ± 0.096 | 0.049 ± 0.051 | 0.077 ± 0.109 |
| student_alcohol | 0.544 ± 0.505 | 0.476 ± 0.425 | 0.486 ± 0.454 | 0.477 ± 0.419 | 0.492 ± 0.476 | 0.320 ± 0.265 | 0.615 ± 0.581 |
| student_performance | 0.166 ± 0.168 | 0.165 ± 0.171 | 0.166 ± 0.173 | 0.148 ± 0.151 | 0.163 ± 0.167 | 0.115 ± 0.107 | 0.179 ± 0.240 |
| superconductor_binary | 0.065 ± 0.134 | 0.068 ± 0.146 | 0.062 ± 0.140 | 0.069 ± 0.143 | 0.062 ± 0.136 | 0.046 ± 0.091 | 0.074 ± 0.191 |
| telco_churn | 0.116 ± 0.114 | 0.112 ± 0.101 | 0.104 ± 0.100 | 0.114 ± 0.101 | 0.103 ± 0.098 | 0.082 ± 0.081 | 0.127 ± 0.148 |
| theorem_binary | 0.458 ± 0.466 | 0.384 ± 0.363 | 0.379 ± 0.377 | 0.381 ± 0.369 | 0.388 ± 0.421 | 0.304 ± 0.269 | 0.496 ± 0.513 |
| turk_student_eval_binary | 0.243 ± 0.204 | 0.295 ± 0.190 | 0.242 ± 0.187 | 0.293 ± 0.188 | 0.218 ± 0.178 | 0.221 ± 0.161 | 0.152 ± 0.133 |
| video_game_sales_binary | 0.177 ± 0.285 | 0.187 ± 0.284 | 0.177 ± 0.282 | 0.196 ± 0.231 | 0.169 ± 0.283 | 0.142 ± 0.179 | 0.217 ± 0.278 |
| voice_gender | 0.067 ± 0.077 | 0.058 ± 0.062 | 0.058 ± 0.063 | 0.051 ± 0.056 | 0.061 ± 0.069 | 0.031 ± 0.034 | 0.051 ± 0.063 |
| wine_binary | 0.187 ± 0.253 | 0.186 ± 0.232 | 0.169 ± 0.232 | 0.211 ± 0.249 | 0.169 ± 0.237 | 0.147 ± 0.184 | 0.205 ± 0.254 |
| yeast_binary | 0.379 ± 0.371 | 0.335 ± 0.310 | 0.342 ± 0.345 | 0.356 ± 0.327 | 0.354 ± 0.362 | 0.265 ± 0.246 | 0.428 ± 0.464 |

**CEB (qeb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.056 ± 0.079 | 0.055 ± 0.075 | 0.056 ± 0.077 | 0.062 ± 0.080 | 0.054 ± 0.076 | 0.036 ± 0.046 | 0.058 ± 0.081 |
| avila | 0.095 ± 0.148 | 0.100 ± 0.143 | 0.088 ± 0.143 | 0.128 ± 0.156 | 0.086 ± 0.142 | 0.072 ± 0.105 | 0.123 ± 0.194 |
| bike_binary | 0.084 ± 0.138 | 0.076 ± 0.128 | 0.074 ± 0.129 | 0.082 ± 0.107 | 0.077 ± 0.132 | 0.060 ± 0.087 | 0.091 ± 0.157 |
| blog_feedback_binary | 0.048 ± 0.065 | 0.042 ± 0.055 | 0.041 ± 0.055 | 0.064 ± 0.069 | 0.041 ± 0.057 | 0.030 ± 0.028 | 0.051 ± 0.066 |
| breast_cancer_cont | 0.174 ± 0.173 | 0.171 ± 0.171 | 0.170 ± 0.171 | 0.146 ± 0.139 | 0.171 ± 0.170 | 0.099 ± 0.093 | 0.159 ± 0.194 |
| breast_cancer_int | 0.116 ± 0.117 | 0.114 ± 0.117 | 0.114 ± 0.117 | 0.101 ± 0.104 | 0.114 ± 0.118 | 0.065 ± 0.071 | 0.102 ± 0.135 |
| cars_binary | 0.133 ± 0.142 | 0.117 ± 0.151 | 0.116 ± 0.151 | 0.122 ± 0.148 | 0.125 ± 0.158 | 0.075 ± 0.079 | 0.112 ± 0.136 |
| concrete_binary | 0.225 ± 0.237 | 0.214 ± 0.235 | 0.210 ± 0.235 | 0.210 ± 0.236 | 0.205 ± 0.228 | 0.134 ± 0.151 | 0.246 ± 0.309 |
| contraceptive_binary | 0.311 ± 0.279 | 0.308 ± 0.260 | 0.300 ± 0.248 | 0.317 ± 0.275 | 0.287 ± 0.256 | 0.215 ± 0.183 | 0.286 ± 0.312 |
| credit_appl | 0.251 ± 0.255 | 0.232 ± 0.210 | 0.222 ± 0.204 | 0.218 ± 0.226 | 0.209 ± 0.217 | 0.147 ± 0.131 | 0.274 ± 0.354 |
| credit_cards | 0.189 ± 0.284 | 0.200 ± 0.280 | 0.183 ± 0.279 | 0.264 ± 0.299 | 0.170 ± 0.274 | 0.177 ± 0.237 | 0.275 ± 0.393 |
| diamonds_binary | 0.017 ± 0.019 | 0.013 ± 0.015 | 0.014 ± 0.013 | 0.017 ± 0.019 | 0.015 ± 0.016 | 0.011 ± 0.046 | 0.013 ± 0.018 |
| dota2 | 0.168 ± 0.160 | 0.195 ± 0.149 | 0.205 ± 0.167 | 0.424 ± 0.239 | 0.125 ± 0.113 | 0.399 ± 0.227 | 0.145 ± 0.119 |
| drugs_binary | 0.185 ± 0.204 | 0.186 ± 0.195 | 0.175 ± 0.193 | 0.178 ± 0.194 | 0.171 ± 0.195 | 0.127 ± 0.140 | 0.216 ± 0.285 |
| energy_binary | 0.163 ± 0.215 | 0.184 ± 0.231 | 0.164 ± 0.225 | 0.245 ± 0.257 | 0.159 ± 0.217 | 0.157 ± 0.164 | 0.217 ± 0.283 |
| fifa19_binary | 0.065 ± 0.090 | 0.052 ± 0.060 | 0.047 ± 0.054 | 0.060 ± 0.073 | 0.052 ± 0.064 | 0.033 ± 0.036 | 0.052 ± 0.065 |
| flare | 0.395 ± 0.388 | 0.381 ± 0.377 | 0.383 ± 0.383 | 0.405 ± 0.386 | 0.391 ± 0.382 | 0.275 ± 0.275 | 0.485 ± 0.461 |
| grid_stability | 0.155 ± 0.244 | 0.168 ± 0.243 | 0.147 ± 0.250 | 0.195 ± 0.280 | 0.145 ± 0.245 | 0.145 ± 0.174 | 0.242 ± 0.341 |
| internet_ads | 0.169 ± 0.203 | 0.163 ± 0.202 | 0.162 ± 0.202 | 0.153 ± 0.191 | 0.163 ± 0.200 | 0.108 ± 0.133 | 0.181 ± 0.264 |
| magic | 0.095 ± 0.164 | 0.103 ± 0.151 | 0.093 ± 0.150 | 0.112 ± 0.153 | 0.086 ± 0.142 | 0.066 ± 0.091 | 0.103 ± 0.155 |
| mini_boone | 0.021 ± 0.027 | 0.019 ± 0.027 | 0.022 ± 0.028 | 0.033 ± 0.038 | 0.019 ± 0.025 | 0.016 ± 0.014 | 0.022 ± 0.028 |
| mushroom | 0.028 ± 0.043 | 0.023 ± 0.036 | 0.024 ± 0.036 | 0.021 ± 0.029 | 0.027 ± 0.040 | 0.012 ± 0.019 | 0.023 ± 0.035 |
| music | 0.643 ± 0.552 | 0.565 ± 0.445 | 0.558 ± 0.481 | 0.590 ± 0.443 | 0.587 ± 0.515 | 0.438 ± 0.343 | 0.703 ± 0.564 |
| musk | 0.159 ± 0.200 | 0.166 ± 0.205 | 0.153 ± 0.202 | 0.160 ± 0.186 | 0.145 ± 0.190 | 0.118 ± 0.133 | 0.155 ± 0.218 |
| news_popularity_binary | 0.198 ± 0.257 | 0.236 ± 0.296 | 0.240 ± 0.324 | 0.357 ± 0.312 | 0.170 ± 0.206 | 0.262 ± 0.266 | 0.406 ± 0.437 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.004 | 0.007 ± 0.008 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.010 ± 0.016 | 0.007 ± 0.011 | 0.008 ± 0.009 | 0.008 ± 0.010 | 0.009 ± 0.010 | 0.005 ± 0.005 | 0.007 ± 0.009 |
| phishing | 0.059 ± 0.098 | 0.058 ± 0.098 | 0.058 ± 0.098 | 0.055 ± 0.087 | 0.058 ± 0.098 | 0.037 ± 0.060 | 0.059 ± 0.099 |
| skillcraft_binary | 0.164 ± 0.192 | 0.149 ± 0.174 | 0.144 ± 0.172 | 0.143 ± 0.152 | 0.141 ± 0.176 | 0.096 ± 0.098 | 0.153 ± 0.204 |
| spambase | 0.087 ± 0.107 | 0.079 ± 0.089 | 0.075 ± 0.089 | 0.074 ± 0.081 | 0.077 ± 0.094 | 0.049 ± 0.052 | 0.076 ± 0.108 |
| student_alcohol | 0.532 ± 0.495 | 0.474 ± 0.421 | 0.487 ± 0.447 | 0.477 ± 0.415 | 0.492 ± 0.486 | 0.318 ± 0.276 | 0.617 ± 0.579 |
| student_performance | 0.164 ± 0.161 | 0.162 ± 0.161 | 0.163 ± 0.163 | 0.147 ± 0.149 | 0.159 ± 0.158 | 0.113 ± 0.107 | 0.177 ± 0.230 |
| superconductor_binary | 0.065 ± 0.134 | 0.068 ± 0.146 | 0.062 ± 0.140 | 0.070 ± 0.144 | 0.061 ± 0.136 | 0.046 ± 0.092 | 0.074 ± 0.191 |
| telco_churn | 0.117 ± 0.115 | 0.110 ± 0.102 | 0.104 ± 0.101 | 0.113 ± 0.101 | 0.103 ± 0.099 | 0.081 ± 0.080 | 0.126 ± 0.148 |
| theorem_binary | 0.459 ± 0.468 | 0.381 ± 0.358 | 0.378 ± 0.378 | 0.378 ± 0.363 | 0.393 ± 0.422 | 0.302 ± 0.269 | 0.508 ± 0.519 |
| turk_student_eval_binary | 0.240 ± 0.196 | 0.293 ± 0.192 | 0.243 ± 0.203 | 0.292 ± 0.199 | 0.213 ± 0.181 | 0.209 ± 0.152 | 0.150 ± 0.124 |
| video_game_sales_binary | 0.178 ± 0.285 | 0.185 ± 0.284 | 0.176 ± 0.283 | 0.196 ± 0.231 | 0.169 ± 0.283 | 0.141 ± 0.179 | 0.213 ± 0.276 |
| voice_gender | 0.067 ± 0.077 | 0.058 ± 0.062 | 0.058 ± 0.063 | 0.051 ± 0.056 | 0.061 ± 0.069 | 0.031 ± 0.034 | 0.051 ± 0.063 |
| wine_binary | 0.190 ± 0.253 | 0.190 ± 0.232 | 0.170 ± 0.231 | 0.216 ± 0.249 | 0.171 ± 0.236 | 0.149 ± 0.184 | 0.206 ± 0.254 |
| yeast_binary | 0.381 ± 0.372 | 0.358 ± 0.327 | 0.370 ± 0.365 | 0.367 ± 0.326 | 0.364 ± 0.366 | 0.285 ± 0.256 | 0.468 ± 0.496 |

**Multiclass (n = 17 datasets).  Winner under the paper's statistic: gini/sld at mean rank 2.41; mean AE winner gini/sld.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.242 ± 0.185 | 0.156 ± 0.129 | 0.215 ± 0.145 | 0.152 ± 0.133 | 0.129 ± 0.124 | 0.250 ± 0.203 |
| blog_feedback | 0.263 ± 0.227 | 0.130 ± 0.085 | 0.127 ± 0.075 | 0.155 ± 0.138 | 0.122 ± 0.074 | 0.344 ± 0.200 |
| concrete | 0.344 ± 0.231 | 0.363 ± 0.301 | 0.422 ± 0.357 | 0.351 ± 0.273 | 0.352 ± 0.307 | 0.482 ± 0.401 |
| contraceptive | 0.535 ± 0.389 | 0.553 ± 0.388 | 0.565 ± 0.389 | 0.551 ± 0.414 | 0.425 ± 0.312 | 0.751 ± 0.532 |
| diamonds | 0.038 ± 0.033 | 0.032 ± 0.027 | 0.045 ± 0.036 | 0.035 ± 0.033 | 0.032 ± 0.022 | 0.078 ± 0.088 |
| drugs | 0.296 ± 0.256 | 0.273 ± 0.269 | 0.273 ± 0.236 | 0.278 ± 0.256 | 0.208 ± 0.211 | 0.347 ± 0.420 |
| energy | 0.224 ± 0.225 | 0.189 ± 0.161 | 0.289 ± 0.206 | 0.150 ± 0.141 | 0.265 ± 0.159 | 0.519 ± 0.312 |
| fifa19 | 0.221 ± 0.178 | 0.116 ± 0.076 | 0.138 ± 0.086 | 0.158 ± 0.127 | 0.113 ± 0.056 | 0.314 ± 0.285 |
| news_popularity | 0.535 ± 0.369 | 0.378 ± 0.274 | 0.376 ± 0.243 | 0.460 ± 0.275 | 0.360 ± 0.248 | 1.000 ± 0.345 |
| nursery | 0.027 ± 0.033 | 0.014 ± 0.015 | 0.133 ± 0.122 | 0.019 ± 0.022 | 0.012 ± 0.009 | 0.014 ± 0.013 |
| skillcraft | 0.315 ± 0.216 | 0.309 ± 0.262 | 0.330 ± 0.271 | 0.295 ± 0.250 | 0.315 ± 0.232 | 0.521 ± 0.424 |
| superconductor | 0.105 ± 0.105 | 0.076 ± 0.060 | 0.125 ± 0.075 | 0.088 ± 0.092 | 0.079 ± 0.044 | 0.226 ± 0.284 |
| theorem | 0.647 ± 0.299 | 0.658 ± 0.300 | 0.709 ± 0.336 | 0.661 ± 0.296 | 0.525 ± 0.298 | 0.904 ± 0.479 |
| turk_student_eval | 0.558 ± 0.386 | 0.470 ± 0.311 | 0.510 ± 0.313 | 0.481 ± 0.338 | 0.402 ± 0.240 | 0.904 ± 0.469 |
| video_game_sales | 0.547 ± 0.277 | 0.515 ± 0.267 | 0.531 ± 0.278 | 0.599 ± 0.309 | 0.403 ± 0.223 | 0.926 ± 0.388 |
| wine | 0.626 ± 0.368 | 0.641 ± 0.375 | 0.697 ± 0.380 | 0.710 ± 0.433 | 0.490 ± 0.252 | 0.995 ± 0.426 |
| yeast | 0.447 ± 0.245 | 0.390 ± 0.230 | 0.439 ± 0.219 | 0.465 ± 0.246 | 0.251 ± 0.138 | 0.649 ± 0.410 |

**CQB (qcqb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.363 ± 0.248 | 0.289 ± 0.206 | 0.335 ± 0.184 | 0.301 ± 0.212 | 0.235 ± 0.186 | 0.476 ± 0.304 |
| blog_feedback | 0.333 ± 0.289 | 0.195 ± 0.130 | 0.268 ± 0.169 | 0.313 ± 0.287 | 0.188 ± 0.129 | 0.468 ± 0.305 |
| concrete | 0.447 ± 0.328 | 0.437 ± 0.326 | 0.537 ± 0.418 | 0.403 ± 0.295 | 0.376 ± 0.329 | 0.643 ± 0.509 |
| contraceptive | 0.519 ± 0.367 | 0.480 ± 0.285 | 0.465 ± 0.285 | 0.509 ± 0.369 | 0.335 ± 0.208 | 0.654 ± 0.514 |
| diamonds | 0.043 ± 0.045 | 0.037 ± 0.032 | 0.049 ± 0.037 | 0.039 ± 0.039 | 0.028 ± 0.021 | 0.042 ± 0.048 |
| drugs | 0.308 ± 0.225 | 0.295 ± 0.284 | 0.349 ± 0.313 | 0.284 ± 0.229 | 0.251 ± 0.234 | 0.397 ± 0.383 |
| energy | 0.266 ± 0.294 | 0.282 ± 0.265 | 0.412 ± 0.340 | 0.232 ± 0.251 | 0.266 ± 0.202 | 0.539 ± 0.374 |
| fifa19 | 0.214 ± 0.178 | 0.166 ± 0.119 | 0.204 ± 0.157 | 0.190 ± 0.185 | 0.137 ± 0.081 | 0.360 ± 0.336 |
| news_popularity | 0.609 ± 0.338 | 0.508 ± 0.304 | 0.555 ± 0.327 | 0.523 ± 0.326 | 0.429 ± 0.313 | 0.971 ± 0.390 |
| nursery | 0.053 ± 0.057 | 0.049 ± 0.055 | 0.060 ± 0.040 | 0.052 ± 0.056 | 0.031 ± 0.035 | 0.044 ± 0.058 |
| skillcraft | 0.292 ± 0.211 | 0.307 ± 0.270 | 0.415 ± 0.330 | 0.265 ± 0.207 | 0.249 ± 0.207 | 0.465 ± 0.375 |
| superconductor | 0.166 ± 0.185 | 0.116 ± 0.099 | 0.178 ± 0.130 | 0.147 ± 0.163 | 0.095 ± 0.062 | 0.337 ± 0.371 |
| theorem | 0.744 ± 0.371 | 0.725 ± 0.376 | 0.789 ± 0.414 | 0.742 ± 0.360 | 0.545 ± 0.311 | 0.900 ± 0.447 |
| turk_student_eval | 0.662 ± 0.401 | 0.634 ± 0.355 | 0.618 ± 0.319 | 0.567 ± 0.368 | 0.371 ± 0.216 | 1.135 ± 0.445 |
| video_game_sales | 0.618 ± 0.367 | 0.526 ± 0.325 | 0.529 ± 0.289 | 0.600 ± 0.362 | 0.416 ± 0.234 | 0.908 ± 0.364 |
| wine | 0.756 ± 0.392 | 0.713 ± 0.398 | 0.750 ± 0.415 | 0.761 ± 0.406 | 0.476 ± 0.253 | 1.004 ± 0.440 |
| yeast | 0.494 ± 0.300 | 0.510 ± 0.324 | 0.536 ± 0.309 | 0.522 ± 0.286 | 0.368 ± 0.266 | 0.691 ± 0.414 |

**CEB (qeb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.432 ± 0.277 | 0.312 ± 0.218 | 0.366 ± 0.192 | 0.332 ± 0.235 | 0.240 ± 0.185 | 0.493 ± 0.290 |
| blog_feedback | 0.319 ± 0.245 | 0.219 ± 0.151 | 0.282 ± 0.163 | 0.293 ± 0.232 | 0.185 ± 0.111 | 0.502 ± 0.270 |
| concrete | 0.514 ± 0.357 | 0.492 ± 0.343 | 0.585 ± 0.413 | 0.485 ± 0.361 | 0.406 ± 0.333 | 0.660 ± 0.518 |
| contraceptive | 0.567 ± 0.381 | 0.489 ± 0.316 | 0.516 ± 0.337 | 0.497 ± 0.298 | 0.334 ± 0.199 | 0.703 ± 0.477 |
| diamonds | 0.045 ± 0.041 | 0.039 ± 0.033 | 0.064 ± 0.047 | 0.041 ± 0.038 | 0.037 ± 0.027 | 0.044 ± 0.043 |
| drugs | 0.391 ± 0.300 | 0.360 ± 0.279 | 0.406 ± 0.293 | 0.342 ± 0.259 | 0.296 ± 0.252 | 0.509 ± 0.408 |
| energy | 0.273 ± 0.287 | 0.289 ± 0.258 | 0.479 ± 0.345 | 0.237 ± 0.256 | 0.260 ± 0.210 | 0.526 ± 0.358 |
| fifa19 | 0.312 ± 0.245 | 0.225 ± 0.130 | 0.250 ± 0.130 | 0.276 ± 0.226 | 0.163 ± 0.093 | 0.470 ± 0.313 |
| news_popularity | 0.673 ± 0.404 | 0.583 ± 0.345 | 0.592 ± 0.341 | 0.550 ± 0.308 | 0.447 ± 0.310 | 0.911 ± 0.417 |
| nursery | 0.052 ± 0.056 | 0.053 ± 0.057 | 0.064 ± 0.043 | 0.052 ± 0.054 | 0.034 ± 0.035 | 0.043 ± 0.052 |
| skillcraft | 0.339 ± 0.228 | 0.324 ± 0.269 | 0.429 ± 0.341 | 0.288 ± 0.193 | 0.254 ± 0.207 | 0.436 ± 0.363 |
| superconductor | 0.177 ± 0.167 | 0.134 ± 0.098 | 0.182 ± 0.117 | 0.142 ± 0.148 | 0.098 ± 0.064 | 0.339 ± 0.322 |
| theorem | 0.771 ± 0.335 | 0.696 ± 0.366 | 0.792 ± 0.392 | 0.728 ± 0.339 | 0.535 ± 0.308 | 0.885 ± 0.433 |
| turk_student_eval | 0.653 ± 0.372 | 0.637 ± 0.403 | 0.638 ± 0.344 | 0.639 ± 0.396 | 0.391 ± 0.204 | 1.163 ± 0.448 |
| video_game_sales | 0.582 ± 0.354 | 0.514 ± 0.332 | 0.521 ± 0.287 | 0.587 ± 0.297 | 0.423 ± 0.237 | 0.861 ± 0.363 |
| wine | 0.839 ± 0.432 | 0.723 ± 0.379 | 0.802 ± 0.409 | 0.803 ± 0.404 | 0.548 ± 0.271 | 1.034 ± 0.415 |
| yeast | 0.569 ± 0.317 | 0.531 ± 0.296 | 0.585 ± 0.311 | 0.587 ± 0.291 | 0.419 ± 0.290 | 0.757 ± 0.417 |

### dt_ratio = 0.7/0.3


**Binary (n = 40 datasets).  Winner under the paper's statistic: gini/leaf_em at mean rank 4.78; mean AE winner gini/pacc.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.033 ± 0.039 | 0.019 ± 0.024 | 0.024 ± 0.029 | 0.018 ± 0.021 | 0.026 ± 0.032 | 0.023 ± 0.022 | 0.024 ± 0.024 |
| avila | 0.049 ± 0.062 | 0.035 ± 0.043 | 0.039 ± 0.049 | 0.038 ± 0.042 | 0.042 ± 0.051 | 0.050 ± 0.053 | 0.038 ± 0.040 |
| bike_binary | 0.061 ± 0.104 | 0.039 ± 0.050 | 0.035 ± 0.044 | 0.031 ± 0.037 | 0.043 ± 0.062 | 0.043 ± 0.048 | 0.043 ± 0.048 |
| blog_feedback_binary | 0.039 ± 0.050 | 0.021 ± 0.023 | 0.027 ± 0.027 | 0.025 ± 0.024 | 0.028 ± 0.033 | 0.045 ± 0.031 | 0.043 ± 0.030 |
| breast_cancer_cont | 0.120 ± 0.124 | 0.119 ± 0.124 | 0.119 ± 0.124 | 0.101 ± 0.104 | 0.120 ± 0.124 | 0.098 ± 0.104 | 0.113 ± 0.150 |
| breast_cancer_int | 0.098 ± 0.107 | 0.092 ± 0.106 | 0.092 ± 0.106 | 0.087 ± 0.097 | 0.095 ± 0.107 | 0.071 ± 0.075 | 0.099 ± 0.127 |
| cars_binary | 0.147 ± 0.214 | 0.068 ± 0.094 | 0.069 ± 0.097 | 0.072 ± 0.089 | 0.081 ± 0.108 | 0.051 ± 0.064 | 0.063 ± 0.095 |
| concrete_binary | 0.234 ± 0.261 | 0.178 ± 0.198 | 0.173 ± 0.203 | 0.151 ± 0.176 | 0.165 ± 0.191 | 0.146 ± 0.149 | 0.218 ± 0.278 |
| contraceptive_binary | 0.353 ± 0.325 | 0.280 ± 0.279 | 0.261 ± 0.285 | 0.251 ± 0.247 | 0.251 ± 0.277 | 0.256 ± 0.243 | 0.358 ± 0.342 |
| credit_appl | 0.190 ± 0.231 | 0.114 ± 0.119 | 0.117 ± 0.126 | 0.111 ± 0.125 | 0.129 ± 0.152 | 0.104 ± 0.102 | 0.177 ± 0.257 |
| credit_cards | 0.175 ± 0.267 | 0.059 ± 0.061 | 0.063 ± 0.060 | 0.067 ± 0.062 | 0.063 ± 0.071 | 0.127 ± 0.100 | 0.150 ± 0.141 |
| diamonds_binary | 0.028 ± 0.043 | 0.014 ± 0.015 | 0.017 ± 0.016 | 0.017 ± 0.016 | 0.017 ± 0.019 | 0.025 ± 0.022 | 0.028 ± 0.024 |
| dota2 | 0.472 ± 0.423 | 0.259 ± 0.245 | 0.319 ± 0.393 | 0.446 ± 0.369 | 0.173 ± 0.187 | 0.471 ± 0.358 | 0.558 ± 0.517 |
| drugs_binary | 0.233 ± 0.278 | 0.114 ± 0.121 | 0.116 ± 0.133 | 0.097 ± 0.108 | 0.132 ± 0.148 | 0.091 ± 0.083 | 0.146 ± 0.198 |
| energy_binary | 0.123 ± 0.202 | 0.062 ± 0.066 | 0.069 ± 0.087 | 0.069 ± 0.072 | 0.064 ± 0.079 | 0.111 ± 0.088 | 0.118 ± 0.098 |
| fifa19_binary | 0.060 ± 0.089 | 0.030 ± 0.030 | 0.031 ± 0.030 | 0.029 ± 0.028 | 0.038 ± 0.046 | 0.036 ± 0.030 | 0.051 ± 0.054 |
| flare | 0.461 ± 0.367 | 0.394 ± 0.390 | 0.387 ± 0.390 | 0.376 ± 0.377 | 0.372 ± 0.392 | 0.304 ± 0.267 | 0.454 ± 0.433 |
| grid_stability | 0.097 ± 0.141 | 0.079 ± 0.090 | 0.065 ± 0.077 | 0.067 ± 0.077 | 0.071 ± 0.093 | 0.155 ± 0.134 | 0.119 ± 0.116 |
| internet_ads | 0.117 ± 0.160 | 0.108 ± 0.141 | 0.111 ± 0.142 | 0.110 ± 0.136 | 0.110 ± 0.145 | 0.080 ± 0.106 | 0.122 ± 0.203 |
| magic | 0.074 ± 0.109 | 0.054 ± 0.053 | 0.051 ± 0.053 | 0.051 ± 0.043 | 0.054 ± 0.063 | 0.094 ± 0.080 | 0.075 ± 0.064 |
| mini_boone | 0.014 ± 0.017 | 0.007 ± 0.012 | 0.017 ± 0.017 | 0.010 ± 0.010 | 0.012 ± 0.014 | 0.040 ± 0.027 | 0.027 ± 0.022 |
| mushroom | 0.018 ± 0.032 | 0.016 ± 0.031 | 0.018 ± 0.032 | 0.017 ± 0.027 | 0.019 ± 0.033 | 0.010 ± 0.017 | 0.017 ± 0.030 |
| music | 0.455 ± 0.421 | 0.411 ± 0.399 | 0.405 ± 0.402 | 0.411 ± 0.398 | 0.423 ± 0.429 | 0.434 ± 0.347 | 0.673 ± 0.584 |
| musk | 0.103 ± 0.132 | 0.094 ± 0.120 | 0.094 ± 0.121 | 0.095 ± 0.122 | 0.096 ± 0.120 | 0.113 ± 0.137 | 0.110 ± 0.176 |
| news_popularity_binary | 0.215 ± 0.282 | 0.102 ± 0.096 | 0.112 ± 0.154 | 0.140 ± 0.113 | 0.086 ± 0.103 | 0.260 ± 0.174 | 0.402 ± 0.428 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.005 | 0.005 ± 0.007 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.008 ± 0.009 | 0.005 ± 0.009 | 0.007 ± 0.009 | 0.007 ± 0.008 | 0.008 ± 0.009 | 0.005 ± 0.006 | 0.007 ± 0.009 |
| phishing | 0.033 ± 0.045 | 0.020 ± 0.024 | 0.021 ± 0.025 | 0.036 ± 0.030 | 0.028 ± 0.038 | 0.018 ± 0.017 | 0.019 ± 0.021 |
| skillcraft_binary | 0.187 ± 0.238 | 0.119 ± 0.122 | 0.112 ± 0.122 | 0.110 ± 0.121 | 0.124 ± 0.149 | 0.144 ± 0.125 | 0.165 ± 0.182 |
| spambase | 0.073 ± 0.100 | 0.056 ± 0.063 | 0.057 ± 0.066 | 0.052 ± 0.058 | 0.065 ± 0.085 | 0.059 ± 0.067 | 0.064 ± 0.092 |
| student_alcohol | 0.427 ± 0.328 | 0.379 ± 0.364 | 0.365 ± 0.359 | 0.359 ± 0.364 | 0.359 ± 0.367 | 0.314 ± 0.278 | 0.496 ± 0.472 |
| student_performance | 0.182 ± 0.228 | 0.125 ± 0.127 | 0.122 ± 0.131 | 0.095 ± 0.101 | 0.128 ± 0.137 | 0.096 ± 0.092 | 0.108 ± 0.134 |
| superconductor_binary | 0.027 ± 0.033 | 0.021 ± 0.024 | 0.024 ± 0.026 | 0.019 ± 0.020 | 0.023 ± 0.026 | 0.032 ± 0.028 | 0.026 ± 0.029 |
| telco_churn | 0.169 ± 0.225 | 0.090 ± 0.091 | 0.083 ± 0.094 | 0.071 ± 0.066 | 0.088 ± 0.097 | 0.143 ± 0.125 | 0.157 ± 0.132 |
| theorem_binary | 0.365 ± 0.370 | 0.325 ± 0.349 | 0.319 ± 0.329 | 0.296 ± 0.297 | 0.307 ± 0.318 | 0.339 ± 0.292 | 0.453 ± 0.459 |
| turk_student_eval_binary | 0.441 ± 0.380 | 0.297 ± 0.273 | 0.320 ± 0.369 | 0.292 ± 0.286 | 0.275 ± 0.313 | 0.323 ± 0.275 | 0.467 ± 0.407 |
| video_game_sales_binary | 0.212 ± 0.272 | 0.109 ± 0.112 | 0.104 ± 0.119 | 0.110 ± 0.111 | 0.110 ± 0.126 | 0.142 ± 0.122 | 0.166 ± 0.166 |
| voice_gender | 0.046 ± 0.062 | 0.033 ± 0.036 | 0.033 ± 0.037 | 0.033 ± 0.041 | 0.040 ± 0.049 | 0.021 ± 0.023 | 0.032 ± 0.042 |
| wine_binary | 0.204 ± 0.264 | 0.121 ± 0.130 | 0.116 ± 0.132 | 0.112 ± 0.118 | 0.116 ± 0.130 | 0.167 ± 0.137 | 0.197 ± 0.202 |
| yeast_binary | 0.294 ± 0.291 | 0.227 ± 0.276 | 0.227 ± 0.285 | 0.213 ± 0.228 | 0.220 ± 0.276 | 0.211 ± 0.207 | 0.316 ± 0.318 |

**CQB (qcqb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.048 ± 0.064 | 0.048 ± 0.066 | 0.049 ± 0.068 | 0.053 ± 0.071 | 0.046 ± 0.062 | 0.032 ± 0.036 | 0.049 ± 0.066 |
| avila | 0.078 ± 0.100 | 0.082 ± 0.100 | 0.074 ± 0.098 | 0.107 ± 0.122 | 0.074 ± 0.101 | 0.064 ± 0.108 | 0.090 ± 0.133 |
| bike_binary | 0.081 ± 0.146 | 0.071 ± 0.124 | 0.071 ± 0.128 | 0.073 ± 0.112 | 0.074 ± 0.138 | 0.055 ± 0.087 | 0.086 ± 0.155 |
| blog_feedback_binary | 0.044 ± 0.057 | 0.038 ± 0.051 | 0.038 ± 0.049 | 0.061 ± 0.064 | 0.038 ± 0.051 | 0.027 ± 0.025 | 0.048 ± 0.058 |
| breast_cancer_cont | 0.174 ± 0.183 | 0.173 ± 0.181 | 0.173 ± 0.180 | 0.147 ± 0.149 | 0.172 ± 0.178 | 0.096 ± 0.097 | 0.161 ± 0.202 |
| breast_cancer_int | 0.106 ± 0.119 | 0.104 ± 0.116 | 0.104 ± 0.116 | 0.090 ± 0.107 | 0.105 ± 0.117 | 0.068 ± 0.066 | 0.103 ± 0.125 |
| cars_binary | 0.107 ± 0.129 | 0.092 ± 0.122 | 0.094 ± 0.121 | 0.098 ± 0.115 | 0.101 ± 0.125 | 0.068 ± 0.080 | 0.093 ± 0.122 |
| concrete_binary | 0.205 ± 0.226 | 0.201 ± 0.216 | 0.190 ± 0.216 | 0.191 ± 0.213 | 0.190 ± 0.218 | 0.144 ± 0.151 | 0.242 ± 0.308 |
| contraceptive_binary | 0.237 ± 0.207 | 0.271 ± 0.213 | 0.242 ± 0.201 | 0.300 ± 0.239 | 0.236 ± 0.199 | 0.187 ± 0.158 | 0.291 ± 0.297 |
| credit_appl | 0.199 ± 0.209 | 0.179 ± 0.177 | 0.178 ± 0.184 | 0.169 ± 0.179 | 0.182 ± 0.188 | 0.128 ± 0.103 | 0.224 ± 0.304 |
| credit_cards | 0.198 ± 0.320 | 0.210 ± 0.325 | 0.200 ± 0.322 | 0.269 ± 0.312 | 0.184 ± 0.314 | 0.192 ± 0.267 | 0.272 ± 0.375 |
| diamonds_binary | 0.021 ± 0.068 | 0.017 ± 0.059 | 0.017 ± 0.059 | 0.018 ± 0.056 | 0.019 ± 0.062 | 0.011 ± 0.030 | 0.019 ± 0.092 |
| dota2 | 0.198 ± 0.227 | 0.252 ± 0.422 | 0.249 ± 0.424 | 0.439 ± 0.252 | 0.159 ± 0.229 | 0.456 ± 0.311 | 0.220 ± 0.325 |
| drugs_binary | 0.171 ± 0.189 | 0.167 ± 0.186 | 0.160 ± 0.182 | 0.166 ± 0.191 | 0.158 ± 0.183 | 0.118 ± 0.125 | 0.197 ± 0.255 |
| energy_binary | 0.154 ± 0.222 | 0.174 ± 0.236 | 0.159 ± 0.231 | 0.224 ± 0.246 | 0.150 ± 0.218 | 0.146 ± 0.165 | 0.200 ± 0.280 |
| fifa19_binary | 0.057 ± 0.077 | 0.053 ± 0.065 | 0.049 ± 0.060 | 0.059 ± 0.074 | 0.049 ± 0.065 | 0.034 ± 0.037 | 0.053 ± 0.068 |
| flare | 0.379 ± 0.371 | 0.360 ± 0.349 | 0.367 ± 0.363 | 0.380 ± 0.365 | 0.367 ± 0.366 | 0.269 ± 0.267 | 0.439 ± 0.432 |
| grid_stability | 0.151 ± 0.261 | 0.168 ± 0.262 | 0.149 ± 0.261 | 0.199 ± 0.280 | 0.141 ± 0.257 | 0.141 ± 0.169 | 0.212 ± 0.325 |
| internet_ads | 0.153 ± 0.199 | 0.149 ± 0.198 | 0.148 ± 0.199 | 0.138 ± 0.175 | 0.148 ± 0.197 | 0.101 ± 0.129 | 0.154 ± 0.223 |
| magic | 0.099 ± 0.189 | 0.103 ± 0.194 | 0.095 ± 0.192 | 0.114 ± 0.165 | 0.092 ± 0.177 | 0.062 ± 0.084 | 0.109 ± 0.189 |
| mini_boone | 0.018 ± 0.023 | 0.017 ± 0.024 | 0.020 ± 0.025 | 0.030 ± 0.035 | 0.017 ± 0.022 | 0.016 ± 0.015 | 0.021 ± 0.027 |
| mushroom | 0.023 ± 0.036 | 0.018 ± 0.034 | 0.021 ± 0.033 | 0.018 ± 0.027 | 0.022 ± 0.035 | 0.011 ± 0.017 | 0.019 ± 0.030 |
| music | 0.565 ± 0.521 | 0.477 ± 0.416 | 0.480 ± 0.451 | 0.468 ± 0.401 | 0.473 ± 0.464 | 0.399 ± 0.329 | 0.659 ± 0.556 |
| musk | 0.143 ± 0.166 | 0.141 ± 0.161 | 0.128 ± 0.155 | 0.148 ± 0.167 | 0.128 ± 0.151 | 0.114 ± 0.129 | 0.131 ± 0.155 |
| news_popularity_binary | 0.182 ± 0.226 | 0.192 ± 0.234 | 0.205 ± 0.254 | 0.340 ± 0.273 | 0.155 ± 0.196 | 0.262 ± 0.269 | 0.367 ± 0.383 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.005 | 0.005 ± 0.007 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.008 ± 0.009 | 0.006 ± 0.010 | 0.008 ± 0.007 | 0.007 ± 0.008 | 0.008 ± 0.008 | 0.005 ± 0.005 | 0.006 ± 0.007 |
| phishing | 0.051 ± 0.094 | 0.050 ± 0.093 | 0.051 ± 0.094 | 0.048 ± 0.087 | 0.050 ± 0.094 | 0.034 ± 0.051 | 0.051 ± 0.096 |
| skillcraft_binary | 0.160 ± 0.186 | 0.145 ± 0.166 | 0.140 ± 0.162 | 0.147 ± 0.154 | 0.137 ± 0.163 | 0.090 ± 0.098 | 0.150 ± 0.203 |
| spambase | 0.076 ± 0.089 | 0.072 ± 0.080 | 0.066 ± 0.077 | 0.067 ± 0.074 | 0.066 ± 0.078 | 0.044 ± 0.048 | 0.066 ± 0.082 |
| student_alcohol | 0.435 ± 0.437 | 0.405 ± 0.360 | 0.400 ± 0.375 | 0.425 ± 0.368 | 0.372 ± 0.394 | 0.288 ± 0.257 | 0.559 ± 0.564 |
| student_performance | 0.170 ± 0.189 | 0.163 ± 0.177 | 0.162 ± 0.178 | 0.146 ± 0.155 | 0.160 ± 0.181 | 0.105 ± 0.097 | 0.187 ± 0.237 |
| superconductor_binary | 0.063 ± 0.133 | 0.061 ± 0.116 | 0.057 ± 0.118 | 0.063 ± 0.123 | 0.058 ± 0.121 | 0.043 ± 0.086 | 0.067 ± 0.156 |
| telco_churn | 0.113 ± 0.113 | 0.108 ± 0.100 | 0.103 ± 0.102 | 0.112 ± 0.102 | 0.104 ± 0.101 | 0.079 ± 0.078 | 0.115 ± 0.122 |
| theorem_binary | 0.430 ± 0.439 | 0.367 ± 0.366 | 0.372 ± 0.369 | 0.369 ± 0.351 | 0.355 ± 0.375 | 0.268 ± 0.244 | 0.448 ± 0.473 |
| turk_student_eval_binary | 0.187 ± 0.174 | 0.249 ± 0.193 | 0.221 ± 0.200 | 0.265 ± 0.201 | 0.176 ± 0.165 | 0.211 ± 0.148 | 0.154 ± 0.122 |
| video_game_sales_binary | 0.188 ± 0.297 | 0.191 ± 0.293 | 0.182 ± 0.291 | 0.182 ± 0.213 | 0.177 ± 0.289 | 0.131 ± 0.158 | 0.201 ± 0.265 |
| voice_gender | 0.062 ± 0.079 | 0.050 ± 0.054 | 0.051 ± 0.056 | 0.044 ± 0.050 | 0.057 ± 0.065 | 0.029 ± 0.032 | 0.045 ± 0.059 |
| wine_binary | 0.173 ± 0.220 | 0.157 ± 0.198 | 0.147 ± 0.200 | 0.191 ± 0.226 | 0.149 ± 0.202 | 0.147 ± 0.191 | 0.200 ± 0.237 |
| yeast_binary | 0.336 ± 0.302 | 0.318 ± 0.274 | 0.309 ± 0.283 | 0.328 ± 0.278 | 0.315 ± 0.280 | 0.254 ± 0.214 | 0.395 ± 0.423 |

**CEB (qeb)**

| dataset | acc | hdx | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|---|
| adult | 0.047 ± 0.065 | 0.048 ± 0.067 | 0.049 ± 0.068 | 0.055 ± 0.074 | 0.046 ± 0.063 | 0.033 ± 0.037 | 0.049 ± 0.066 |
| avila | 0.079 ± 0.101 | 0.083 ± 0.100 | 0.074 ± 0.099 | 0.108 ± 0.122 | 0.074 ± 0.101 | 0.064 ± 0.108 | 0.091 ± 0.136 |
| bike_binary | 0.082 ± 0.150 | 0.071 ± 0.124 | 0.071 ± 0.127 | 0.075 ± 0.116 | 0.074 ± 0.139 | 0.055 ± 0.087 | 0.086 ± 0.155 |
| blog_feedback_binary | 0.043 ± 0.057 | 0.038 ± 0.051 | 0.038 ± 0.049 | 0.062 ± 0.064 | 0.037 ± 0.051 | 0.027 ± 0.025 | 0.048 ± 0.058 |
| breast_cancer_cont | 0.174 ± 0.183 | 0.173 ± 0.181 | 0.173 ± 0.180 | 0.147 ± 0.149 | 0.172 ± 0.178 | 0.096 ± 0.097 | 0.161 ± 0.202 |
| breast_cancer_int | 0.102 ± 0.115 | 0.101 ± 0.110 | 0.100 ± 0.109 | 0.087 ± 0.100 | 0.101 ± 0.111 | 0.066 ± 0.065 | 0.100 ± 0.120 |
| cars_binary | 0.115 ± 0.131 | 0.097 ± 0.122 | 0.096 ± 0.121 | 0.100 ± 0.118 | 0.104 ± 0.126 | 0.071 ± 0.080 | 0.097 ± 0.124 |
| concrete_binary | 0.209 ± 0.228 | 0.203 ± 0.217 | 0.191 ± 0.216 | 0.195 ± 0.214 | 0.192 ± 0.218 | 0.143 ± 0.151 | 0.243 ± 0.313 |
| contraceptive_binary | 0.245 ± 0.214 | 0.272 ± 0.219 | 0.251 ± 0.208 | 0.299 ± 0.244 | 0.235 ± 0.205 | 0.184 ± 0.161 | 0.280 ± 0.290 |
| credit_appl | 0.213 ± 0.217 | 0.190 ± 0.182 | 0.187 ± 0.190 | 0.179 ± 0.185 | 0.192 ± 0.195 | 0.138 ± 0.110 | 0.231 ± 0.308 |
| credit_cards | 0.200 ± 0.324 | 0.210 ± 0.325 | 0.200 ± 0.323 | 0.270 ± 0.312 | 0.182 ± 0.312 | 0.193 ± 0.268 | 0.272 ± 0.377 |
| diamonds_binary | 0.021 ± 0.068 | 0.017 ± 0.059 | 0.017 ± 0.059 | 0.018 ± 0.056 | 0.018 ± 0.062 | 0.011 ± 0.030 | 0.019 ± 0.092 |
| dota2 | 0.194 ± 0.228 | 0.240 ± 0.424 | 0.259 ± 0.422 | 0.443 ± 0.257 | 0.164 ± 0.225 | 0.450 ± 0.312 | 0.228 ± 0.324 |
| drugs_binary | 0.177 ± 0.191 | 0.165 ± 0.185 | 0.156 ± 0.183 | 0.167 ± 0.190 | 0.159 ± 0.183 | 0.117 ± 0.125 | 0.196 ± 0.257 |
| energy_binary | 0.153 ± 0.219 | 0.173 ± 0.234 | 0.158 ± 0.228 | 0.225 ± 0.246 | 0.149 ± 0.216 | 0.146 ± 0.165 | 0.197 ± 0.273 |
| fifa19_binary | 0.057 ± 0.075 | 0.052 ± 0.064 | 0.048 ± 0.060 | 0.060 ± 0.074 | 0.049 ± 0.064 | 0.034 ± 0.037 | 0.052 ± 0.066 |
| flare | 0.378 ± 0.372 | 0.355 ± 0.349 | 0.360 ± 0.357 | 0.375 ± 0.366 | 0.364 ± 0.370 | 0.272 ± 0.269 | 0.430 ± 0.417 |
| grid_stability | 0.151 ± 0.261 | 0.168 ± 0.262 | 0.149 ± 0.261 | 0.199 ± 0.280 | 0.141 ± 0.257 | 0.141 ± 0.169 | 0.212 ± 0.325 |
| internet_ads | 0.154 ± 0.204 | 0.149 ± 0.201 | 0.147 ± 0.201 | 0.138 ± 0.177 | 0.148 ± 0.200 | 0.102 ± 0.130 | 0.156 ± 0.232 |
| magic | 0.099 ± 0.189 | 0.103 ± 0.194 | 0.095 ± 0.192 | 0.114 ± 0.165 | 0.092 ± 0.177 | 0.062 ± 0.084 | 0.109 ± 0.189 |
| mini_boone | 0.018 ± 0.023 | 0.017 ± 0.024 | 0.020 ± 0.025 | 0.030 ± 0.035 | 0.017 ± 0.022 | 0.016 ± 0.015 | 0.021 ± 0.027 |
| mushroom | 0.023 ± 0.036 | 0.019 ± 0.033 | 0.021 ± 0.033 | 0.019 ± 0.027 | 0.022 ± 0.034 | 0.011 ± 0.017 | 0.019 ± 0.031 |
| music | 0.565 ± 0.521 | 0.477 ± 0.416 | 0.480 ± 0.451 | 0.468 ± 0.401 | 0.473 ± 0.464 | 0.399 ± 0.329 | 0.659 ± 0.556 |
| musk | 0.143 ± 0.169 | 0.143 ± 0.164 | 0.129 ± 0.159 | 0.147 ± 0.167 | 0.128 ± 0.153 | 0.112 ± 0.126 | 0.130 ± 0.155 |
| news_popularity_binary | 0.180 ± 0.226 | 0.193 ± 0.233 | 0.205 ± 0.252 | 0.340 ± 0.273 | 0.154 ± 0.196 | 0.262 ± 0.269 | 0.366 ± 0.384 |
| nursery_binary | 0.000 ± 0.000 | 0.000 ± 0.000 | 0.001 ± 0.005 | 0.005 ± 0.007 | 0.000 ± 0.000 | 0.006 ± 0.008 | 0.000 ± 0.000 |
| occupancy | 0.008 ± 0.009 | 0.006 ± 0.010 | 0.008 ± 0.007 | 0.007 ± 0.008 | 0.008 ± 0.008 | 0.005 ± 0.005 | 0.006 ± 0.007 |
| phishing | 0.052 ± 0.095 | 0.051 ± 0.094 | 0.051 ± 0.093 | 0.049 ± 0.086 | 0.051 ± 0.094 | 0.034 ± 0.051 | 0.052 ± 0.097 |
| skillcraft_binary | 0.160 ± 0.186 | 0.145 ± 0.166 | 0.140 ± 0.162 | 0.147 ± 0.154 | 0.137 ± 0.163 | 0.090 ± 0.099 | 0.150 ± 0.203 |
| spambase | 0.077 ± 0.089 | 0.072 ± 0.081 | 0.067 ± 0.079 | 0.068 ± 0.075 | 0.067 ± 0.079 | 0.044 ± 0.047 | 0.067 ± 0.083 |
| student_alcohol | 0.456 ± 0.458 | 0.404 ± 0.357 | 0.401 ± 0.375 | 0.427 ± 0.375 | 0.392 ± 0.419 | 0.288 ± 0.263 | 0.575 ± 0.562 |
| student_performance | 0.169 ± 0.188 | 0.163 ± 0.177 | 0.162 ± 0.178 | 0.147 ± 0.155 | 0.157 ± 0.179 | 0.103 ± 0.096 | 0.186 ± 0.231 |
| superconductor_binary | 0.063 ± 0.133 | 0.061 ± 0.117 | 0.057 ± 0.119 | 0.063 ± 0.124 | 0.058 ± 0.121 | 0.042 ± 0.086 | 0.067 ± 0.156 |
| telco_churn | 0.115 ± 0.114 | 0.108 ± 0.101 | 0.103 ± 0.102 | 0.112 ± 0.104 | 0.104 ± 0.102 | 0.078 ± 0.078 | 0.115 ± 0.122 |
| theorem_binary | 0.433 ± 0.440 | 0.371 ± 0.368 | 0.372 ± 0.371 | 0.370 ± 0.353 | 0.357 ± 0.378 | 0.270 ± 0.244 | 0.444 ± 0.467 |
| turk_student_eval_binary | 0.193 ± 0.190 | 0.235 ± 0.190 | 0.225 ± 0.187 | 0.257 ± 0.202 | 0.176 ± 0.160 | 0.198 ± 0.144 | 0.154 ± 0.121 |
| video_game_sales_binary | 0.189 ± 0.297 | 0.192 ± 0.294 | 0.183 ± 0.291 | 0.185 ± 0.215 | 0.178 ± 0.289 | 0.130 ± 0.157 | 0.201 ± 0.264 |
| voice_gender | 0.062 ± 0.079 | 0.050 ± 0.054 | 0.051 ± 0.056 | 0.044 ± 0.050 | 0.057 ± 0.065 | 0.029 ± 0.032 | 0.045 ± 0.059 |
| wine_binary | 0.174 ± 0.221 | 0.158 ± 0.198 | 0.147 ± 0.200 | 0.193 ± 0.226 | 0.148 ± 0.202 | 0.147 ± 0.191 | 0.201 ± 0.238 |
| yeast_binary | 0.355 ± 0.325 | 0.332 ± 0.303 | 0.327 ± 0.311 | 0.339 ± 0.293 | 0.330 ± 0.313 | 0.273 ± 0.249 | 0.408 ± 0.433 |

**Multiclass (n = 17 datasets).  Winner under the paper's statistic: gini/sld at mean rank 2.88; mean AE winner gini/sld.  Cell = mean AE ± SD over the rows listed for that cell; `—` = the cell does not exist (HDy is binary-only; a stratum can also lose a cell to the degeneracy filter).**


**Gini (gini)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.174 ± 0.150 | 0.118 ± 0.081 | 0.164 ± 0.097 | 0.120 ± 0.097 | 0.099 ± 0.072 | 0.160 ± 0.104 |
| blog_feedback | 0.255 ± 0.235 | 0.118 ± 0.071 | 0.118 ± 0.071 | 0.139 ± 0.139 | 0.125 ± 0.066 | 0.321 ± 0.170 |
| concrete | 0.341 ± 0.243 | 0.320 ± 0.291 | 0.400 ± 0.358 | 0.325 ± 0.287 | 0.331 ± 0.321 | 0.456 ± 0.438 |
| contraceptive | 0.518 ± 0.374 | 0.500 ± 0.359 | 0.497 ± 0.345 | 0.501 ± 0.364 | 0.357 ± 0.261 | 0.653 ± 0.507 |
| diamonds | 0.032 ± 0.032 | 0.027 ± 0.024 | 0.039 ± 0.032 | 0.030 ± 0.030 | 0.033 ± 0.021 | 0.072 ± 0.085 |
| drugs | 0.237 ± 0.182 | 0.225 ± 0.201 | 0.206 ± 0.175 | 0.220 ± 0.181 | 0.184 ± 0.168 | 0.291 ± 0.330 |
| energy | 0.184 ± 0.179 | 0.159 ± 0.136 | 0.241 ± 0.189 | 0.138 ± 0.132 | 0.236 ± 0.140 | 0.432 ± 0.271 |
| fifa19 | 0.206 ± 0.184 | 0.111 ± 0.065 | 0.138 ± 0.086 | 0.150 ± 0.127 | 0.112 ± 0.053 | 0.300 ± 0.267 |
| news_popularity | 0.539 ± 0.390 | 0.377 ± 0.256 | 0.369 ± 0.231 | 0.421 ± 0.250 | 0.354 ± 0.246 | 0.978 ± 0.338 |
| nursery | 0.020 ± 0.021 | 0.011 ± 0.009 | 0.123 ± 0.120 | 0.017 ± 0.016 | 0.011 ± 0.008 | 0.012 ± 0.010 |
| skillcraft | 0.286 ± 0.212 | 0.259 ± 0.227 | 0.295 ± 0.245 | 0.264 ± 0.202 | 0.293 ± 0.195 | 0.471 ± 0.350 |
| superconductor | 0.077 ± 0.076 | 0.064 ± 0.055 | 0.112 ± 0.068 | 0.070 ± 0.073 | 0.070 ± 0.039 | 0.200 ± 0.249 |
| theorem | 0.634 ± 0.319 | 0.613 ± 0.349 | 0.644 ± 0.328 | 0.575 ± 0.297 | 0.497 ± 0.308 | 0.897 ± 0.515 |
| turk_student_eval | 0.552 ± 0.377 | 0.470 ± 0.357 | 0.475 ± 0.290 | 0.431 ± 0.299 | 0.366 ± 0.220 | 0.916 ± 0.446 |
| video_game_sales | 0.546 ± 0.319 | 0.490 ± 0.270 | 0.480 ± 0.275 | 0.532 ± 0.290 | 0.393 ± 0.248 | 0.936 ± 0.396 |
| wine | 0.619 ± 0.350 | 0.609 ± 0.305 | 0.676 ± 0.327 | 0.645 ± 0.339 | 0.474 ± 0.236 | 1.029 ± 0.447 |
| yeast | 0.405 ± 0.212 | 0.406 ± 0.263 | 0.390 ± 0.202 | 0.440 ± 0.259 | 0.239 ± 0.129 | 0.587 ± 0.372 |

**CQB (qcqb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.315 ± 0.247 | 0.228 ± 0.167 | 0.282 ± 0.155 | 0.244 ± 0.223 | 0.209 ± 0.172 | 0.396 ± 0.260 |
| blog_feedback | 0.313 ± 0.261 | 0.204 ± 0.136 | 0.268 ± 0.189 | 0.267 ± 0.217 | 0.165 ± 0.094 | 0.432 ± 0.321 |
| concrete | 0.393 ± 0.311 | 0.380 ± 0.300 | 0.495 ± 0.413 | 0.374 ± 0.308 | 0.340 ± 0.335 | 0.631 ± 0.517 |
| contraceptive | 0.482 ± 0.349 | 0.439 ± 0.295 | 0.449 ± 0.271 | 0.439 ± 0.276 | 0.324 ± 0.224 | 0.559 ± 0.447 |
| diamonds | 0.037 ± 0.031 | 0.034 ± 0.029 | 0.047 ± 0.038 | 0.034 ± 0.028 | 0.026 ± 0.020 | 0.035 ± 0.036 |
| drugs | 0.289 ± 0.208 | 0.312 ± 0.292 | 0.348 ± 0.337 | 0.290 ± 0.250 | 0.235 ± 0.261 | 0.312 ± 0.342 |
| energy | 0.221 ± 0.255 | 0.243 ± 0.256 | 0.389 ± 0.307 | 0.201 ± 0.236 | 0.220 ± 0.156 | 0.424 ± 0.265 |
| fifa19 | 0.239 ± 0.214 | 0.169 ± 0.132 | 0.202 ± 0.156 | 0.230 ± 0.208 | 0.129 ± 0.084 | 0.355 ± 0.352 |
| news_popularity | 0.603 ± 0.405 | 0.565 ± 0.364 | 0.561 ± 0.341 | 0.526 ± 0.334 | 0.418 ± 0.291 | 0.941 ± 0.357 |
| nursery | 0.046 ± 0.056 | 0.042 ± 0.053 | 0.055 ± 0.042 | 0.042 ± 0.053 | 0.027 ± 0.029 | 0.042 ± 0.059 |
| skillcraft | 0.263 ± 0.206 | 0.255 ± 0.198 | 0.357 ± 0.282 | 0.234 ± 0.177 | 0.230 ± 0.152 | 0.392 ± 0.352 |
| superconductor | 0.123 ± 0.126 | 0.098 ± 0.082 | 0.169 ± 0.122 | 0.096 ± 0.100 | 0.086 ± 0.059 | 0.299 ± 0.340 |
| theorem | 0.708 ± 0.369 | 0.656 ± 0.372 | 0.750 ± 0.413 | 0.647 ± 0.362 | 0.537 ± 0.308 | 0.835 ± 0.444 |
| turk_student_eval | 0.553 ± 0.383 | 0.498 ± 0.325 | 0.559 ± 0.323 | 0.472 ± 0.318 | 0.372 ± 0.192 | 1.107 ± 0.458 |
| video_game_sales | 0.542 ± 0.299 | 0.510 ± 0.268 | 0.493 ± 0.263 | 0.537 ± 0.271 | 0.441 ± 0.265 | 0.953 ± 0.407 |
| wine | 0.706 ± 0.386 | 0.657 ± 0.347 | 0.663 ± 0.350 | 0.721 ± 0.417 | 0.513 ± 0.279 | 1.059 ± 0.410 |
| yeast | 0.469 ± 0.251 | 0.457 ± 0.290 | 0.473 ± 0.264 | 0.491 ± 0.266 | 0.327 ± 0.232 | 0.645 ± 0.432 |

**CEB (qeb)**

| dataset | acc | kdey | leaf_em | pacc | sld | sld_ts |
|---|---|---|---|---|---|---|
| bike | 0.331 ± 0.254 | 0.246 ± 0.154 | 0.301 ± 0.160 | 0.282 ± 0.220 | 0.213 ± 0.160 | 0.451 ± 0.281 |
| blog_feedback | 0.301 ± 0.249 | 0.203 ± 0.138 | 0.277 ± 0.157 | 0.216 ± 0.180 | 0.176 ± 0.104 | 0.467 ± 0.245 |
| concrete | 0.482 ± 0.360 | 0.410 ± 0.309 | 0.537 ± 0.428 | 0.449 ± 0.356 | 0.393 ± 0.338 | 0.633 ± 0.505 |
| contraceptive | 0.495 ± 0.352 | 0.460 ± 0.308 | 0.475 ± 0.289 | 0.467 ± 0.332 | 0.341 ± 0.256 | 0.633 ± 0.496 |
| diamonds | 0.042 ± 0.037 | 0.037 ± 0.031 | 0.064 ± 0.048 | 0.036 ± 0.030 | 0.037 ± 0.026 | 0.038 ± 0.037 |
| drugs | 0.357 ± 0.249 | 0.374 ± 0.317 | 0.418 ± 0.321 | 0.334 ± 0.259 | 0.283 ± 0.278 | 0.424 ± 0.363 |
| energy | 0.236 ± 0.214 | 0.250 ± 0.271 | 0.434 ± 0.306 | 0.213 ± 0.231 | 0.215 ± 0.139 | 0.476 ± 0.333 |
| fifa19 | 0.339 ± 0.260 | 0.204 ± 0.124 | 0.236 ± 0.138 | 0.281 ± 0.243 | 0.165 ± 0.087 | 0.424 ± 0.279 |
| news_popularity | 0.650 ± 0.366 | 0.594 ± 0.344 | 0.595 ± 0.355 | 0.546 ± 0.307 | 0.437 ± 0.287 | 0.889 ± 0.377 |
| nursery | 0.047 ± 0.052 | 0.046 ± 0.058 | 0.060 ± 0.042 | 0.044 ± 0.049 | 0.028 ± 0.029 | 0.041 ± 0.054 |
| skillcraft | 0.292 ± 0.218 | 0.254 ± 0.193 | 0.353 ± 0.290 | 0.251 ± 0.187 | 0.219 ± 0.148 | 0.396 ± 0.372 |
| superconductor | 0.155 ± 0.166 | 0.120 ± 0.090 | 0.175 ± 0.119 | 0.117 ± 0.119 | 0.089 ± 0.058 | 0.308 ± 0.312 |
| theorem | 0.708 ± 0.392 | 0.666 ± 0.383 | 0.762 ± 0.408 | 0.649 ± 0.353 | 0.505 ± 0.298 | 0.766 ± 0.434 |
| turk_student_eval | 0.646 ± 0.419 | 0.537 ± 0.321 | 0.568 ± 0.330 | 0.573 ± 0.387 | 0.393 ± 0.210 | 1.150 ± 0.494 |
| video_game_sales | 0.565 ± 0.343 | 0.477 ± 0.297 | 0.497 ± 0.278 | 0.551 ± 0.322 | 0.422 ± 0.268 | 0.884 ± 0.363 |
| wine | 0.717 ± 0.425 | 0.671 ± 0.350 | 0.671 ± 0.354 | 0.736 ± 0.372 | 0.541 ± 0.252 | 0.970 ± 0.402 |
| yeast | 0.552 ± 0.342 | 0.505 ± 0.311 | 0.520 ± 0.297 | 0.550 ± 0.333 | 0.378 ± 0.229 | 0.640 ± 0.397 |

The same numbers as data, one row per stratum x table x dataset x tree x estimator with `rows`, `mean_ae`, `sd_ae`: `results/appendix_d_by_dt_ratio.csv`.
