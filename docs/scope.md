# Phase-1 scope — what this reproduction covers, and what it cannot

Written for the paper's reproducibility appendix (plan **R-STEP-1**).  Every "cannot"
below is a measured failure of the surviving code, not a judgement.

## In scope: the surviving pipeline

Everything that a runner in this repo can actually execute:

| axis | values | where it comes from |
|---|---|---|
| datasets | **57** (`data/data_index.csv`, checksummed) | `DATASET_LIST` |
| seeds | 10 — `{42, 512, 879, 1337, 1812, 4055, 666, 711, 4711, 90210}` | `GLOBAL_SEEDS` |
| train/test ratios | 4 — `0.1/0.9, 0.3/0.7, 0.5/0.5, 0.7/0.3` | `TRAIN_TEST_RATIOS` |
| training distributions | 6 (binary) / 3 (4-class) per dataset | `TRAINING_DISTRIBUTIONS` |
| test distributions | 12 (binary) / 3 (4-class) per dataset | `TEST_DISTRIBUTIONS` |
| → units | **125,400** = 57 × 10 × 4 × \|T\|·\|S\| | `test_grid_shapes` |
| trees | `gini`, `qeb`, `qcqb`, `lr` | `_frozen/tree.py`, `_frozen/tree_variants.py` |
| LeafEM solvers | `leaf_em` (CCsEM/EM), `acc`, `pacc` | `_frozen/solvers.py` + runner-inline |
| baseline quantifiers | `kdey`, `sld`, `sld_ts`, `hdx` | quapy 0.2.0 (`acc/pacc/sld/sld_ts/kdey/hdx`) |
| calibration floor | `min_calibration_samples ∈ {1,5}` (raw also carries `0`) | runner defaults |
| ensemble runner | 9 estimators incl. `platt_sld`, `lr_platt_sld`, `n_ensemble_splits=10` | `_frozen` ensemble port |

Baselines the paper reports through the QuantIFy toolbox (AEE/SLD variants not in the
list above) are **out of scope**: `QFY/QUANTIFIER_DICT` is empty and the toolbox does not
import (see below), so no surviving code can produce them.

## Out of scope, with the reason

| item | failure observed |
|---|---|
| `QFY/classification_models/qtree_em.py`, `qforest_em.py` | files **absent** from the repo — never committed under those names; `QFY/classification_models/__init__.py` imports them, so `import QFY` dies at import time |
| `QFY/` (the QuantIFy toolbox) in general | `QUANTIFIER_DICT = {}` in `QFY/__init__.py`; `run.py` / `run_lequa.py` / `run_clf.py` / `tune_clfs.py` therefore have no quantifiers to run; `quapy`-era API drift adds `sklearn.linear_model.base` (removed) and `SVC(probability=)` failures |
| `ConditionNumberTree` (**C-07**, and **C-01**: its `parent_cond` is never compared and `_compute_transfer_matrix`'s round-robin fallback yields a split-independent P — verified, which is exactly why no KNN-κ row in the paper can come from this code) | present in `_frozen/tree_variants.py`, referenced by no runner — the paper's KNN-κ row cannot come from this code |
| `RandomForestTree` | same: exported, never called |
| WEKA/JRipsov jar path (`_frozen/weka_tree.py`, `jar_path=`) | no runner passes a jar; `java` is not installed on the compute nodes |
| `TreeBinQuantifier` (**M-07**) | ported and tested (it is where **S-02** bites) but no runner uses it |
| `min_conf_*`, `dynamic_pruning` estimator columns in *old* raw dirs | produced by a runner version that no longer exists; `results/raw_2026-06-05` still carries `leaf_em_dynamic_pruning` rows, which this repo can only replay by re-implementing dead code — they are kept in the join, never regenerated |
| `raw_ensemble` at full grid | the job ran `--array=0-3999` with `--n-tasks 30000` (**P0-01**), so ≈15.9% of the intended ensemble grid exists; its aggregates are documented as non-reproducible rather than re-derived (L4, plan §5.5) |
| `results/summary*.csv` regenerated 2026-07-14 | matches no surviving raw directory (max \|Δ AE\| ≥ 0.28); treated as a stale regeneration, not as a target |
| `results/presented_results/pivot_AE*.csv` | stale: 139 rows (a value block, a rank block, and a partial third block) where the surviving aggregation emits 57 — see the L3 diff in `docs/provenance.md` |

## What "reproduced" means here

A row is reproduced when the ported runner, given the same unit key, emits the same
`n_leaves_retained` and the same prevalence vectors, with AE/RAE/NKLD inside the
per-estimator tolerance of `scripts/ladder.py`.  Aggregates are reproduced when the
replayed CSV is byte-identical to the published one (the L3 gate: 12 of 15 artefacts,
`docs/provenance.md` §3).  Numbers in the paper that no surviving code can emit are
listed above instead of being approximated.
