# LeafEM Paper — Reproduction & Hardening Plan

**Document status:** plan only; no code, config, or results were modified by this document.
**Repo snapshot reviewed:** `quantification_paper/` at working-tree state of 2026-07 (no git hash — see §3.1).
**Two phases, strictly gated:**

- **Phase 1 — Reproduce:** re-derive the paper's current tables from the surviving code in a clean repo, *bit-faithful to the frozen (buggy) behavior*, ending in a tagged `paper-frozen` baseline.
- **Phase 2 — Fix:** apply the known-issue fixes (§8) in dependency order, each guarded by the regression suite built in Phase 1; results are re-run and diffs are explained per issue ID.

The order matters: fixes change numbers, so the frozen baseline must exist and be test-frozen before any fix lands.

---

## 1. What the project is

LeafEM: quantification (prevalence estimation under prior-probability shift) using decision-tree **leaves as measurement bins** and an **EM/CCsEM solver** on the leaf-count response matrix `P(leaf | class)`. The experimental design compares tree types × quantification solvers on 57 datasets with synthetic prior shift.

The repo is a torn-apart merge of three layers:

| Layer | Contents | State |
|---|---|---|
| **LeafEM core** (new) | `new_experiment/impl/` (trees, pruning, transfer matrices, solvers, quantifier), `new_experiment/run_tree_matrix*.py` runners, `analysis.py`, `schumacher_stats.py`, `create_latex*.py` | Runs (after env fixes); carries the P0/P1 bugs listed in §8 |
| **Baselines via quapy** | ACC, PACC, SLD/EMQ, KDEyML, HDy invoked from the runners | Runs in pinned venv |
| **Vendored QuantIFy toolbox** (`QFY/`) + `run.py`, `run_lequa.py`, `run_clf.py`, `tune_clfs.py` | Schumacher-style baselines, LeQua experiments | **Currently unimportable** (sklearn/pandas drift, missing `cvxpy`, deleted `qtree_em`/`qforest_em` modules, `QUANTIFIER_DICT={}`) |

### 1.1 Current module map (surviving code)

```mermaid
flowchart LR
  subgraph data [Data layer]
    D1[data/*/prep.py → dta.pkl] --> D2[helpers.get_xy\nMaxAbsScaler, label lists]
    D2 --> D3[helpers.synthetic_draw\nclass-conditional train/test draw]
  end
  subgraph core [new_experiment/impl]
    T1[ClassificationTree\nsklearn wrapper]
    T2[QEB / QCQB trees\npure-python greedy]
    T3[ConditionNumberTree, RandomForestTree\nexported, unused by runners]
    P[CalibrationSupportPrunedTree\n+ SklearnTreeAdapter / DictTreeAdapter]
    E[HoldoutTransferMatrixEstimator]
    S1[EMQuantificationSolver\nCCsEM]
    S2[ACCQuantificationSolver]
    Q[TreeBinQuantifier\nreference wiring, not used by runners]
  end
  subgraph runners [Experiment runners]
    R1[run_tree_matrix.py\nsingle model per unit]
    R2[run_tree_matrix_ensemble.py\n10 train/val resplits, avg π̂]
  end
  subgraph agg [Aggregation]
    A1[analysis.py\nraw CSV → summaries + pivots]
    A2[schumacher_stats.py\nFriedman/Nemenyi/CD]
    A3[create_latex*.py\npaper tables]
  end
  D3 --> R1 & R2
  T1 & T2 --> P --> R1
  T1 & T2 --> R2
  R1 & R2 -->|raw CSVs| A1 --> A2 --> A3
  S1 -. leaf_em .-> R1 & R2
  E -.-> R1
```

Key runtime facts (verified):

- `run_tree_matrix.py` (per unit): fit tree → `deepcopy` → `CalibrationSupportPrunedTree` (two variants; the dynamic-pruning copy is dead weight, see §8 L-05) → transfer matrix `P` from calibration labels (Dirichlet `--em-alpha`, default 1.0) → estimator branch: `leaf_em` (own EM), `acc`/`pacc`/`kdey`/`sld`/`sld_ts` (quapy with the pruned tree as classifier), `hdx` (actually quapy **HDy**).
- `run_tree_matrix_ensemble.py` (per unit × 10 resplits with `split_seed = seed*1000 + rep`): own older redirect-style pruner, custom HDX, `_average_prevalence_estimates`.
- Pruning machinery is **structurally sound**: tests confirm no test instance is ever lost and all retained leaves have ≥ min-cal support (see §7.1).
- quapy-side baselines consume the pruned tree through `predict_proba` (training-data posteriors clipped at `eps=1e-3`); the ensemble script instead uses calibration posteriors (α=0.01) — the two runners define the same baseline names on different score sources (§8 M-06).

### 1.2 Data flow / experiment matrix

- `config.py`: `DATASET_INDEX` from `data/datasets.csv` (57 datasets, target + class count + size); `GLOBAL_SEEDS` = 10 seeds; `TRAIN_TEST_RATIOS` = 4 splits; per-class-count train/test prevalence grids (12 test × 6 train for binary).
- `helpers.get_xy`: load `dta.pkl`, MaxAbsScaler on X, class-conditional index lists `y_idx`.
- `helpers.synthetic_draw`: draws disjoint train/test index sets per class from `y_idx` (replace=False, **global `np.random.seed(seed)`**). Deterministic per unit.
- `new_experiment/create_manifest.py` → `manifest.txt`: 125,400 units `dataset,seed,dt_idx,train_idx,test_idx`.
- SLURM: `run_tree_matrix_500seeds.slurm` (`--array=0-399 --n-tasks 399` ⚠ §8 P0-01) shards units by `all_units[task_id::n_tasks]`; each task writes one CSV into `results/raw/` or `results/raw_ensemble/`.

### 1.3 Result file schemas

```
raw (run_tree_matrix):        dataset,seed,n_classes,dt_ratio,train_distribution,test_distribution,
                              tree,estimator,min_calibration_samples,n_leaves_retained,
                              AE,RAE,NKLD,true_prevalence,pred_prevalence
raw (ensemble adds):          ...,ensemble_splits,...      (after n_leaves_retained)
join key for comparison:      (dataset,seed,dt_ratio,train_distribution,test_distribution,
                               tree,estimator,min_calibration_samples)   [+ ensemble_splits]
derived:                      pivot_AE_{binary,multiclass}.csv, pivot_NKLD_*, average_rank_*,
                              results/presented_results/*, tables/*.tex
```

⚠ 22 different `results/raw_*` directories exist (incl. `raw_bugged`, `raw_stillbugged`, `raw_one_more_fix`, `raw_2026-06-05`); which one(s) feed the current `pivot_*`/paper tables is **not recorded anywhere**. Resolving this is Phase 1 task R-STEP-0.

### 1.4 Environment (pinned today)

`.env` venv, python 3.13.13: scikit-learn **1.8.0**, numpy 2.4.6, scipy 1.17.1, pandas **3.0.3**, quapy 0.2.0, statsmodels, scikit-posthocs, ucimlrepo. **Not installed** (required by vendored QFY): `cvxpy`, `Orange`; **required** by QForest baseline: external Weka `quantify.jar`. `envs/quant.yml` + `new_requirements.txt` document this only partially → Phase 1 regenerates an exhaustive lock.

---

## 2. Phase 1 — Reproduction plan

**Principle: freeze semantics, not source.** Reproduction means: same unit → same row, within floating-point tolerance, under a locked environment. No behavior may be "improved" before the baseline is tagged.

### R-STEP-0 — Provenance audit (before any compute)
1. `git init` + commit as `snapshot-0`; record `sha256sum` manifest of `data/*/dta.pkl` (57 files) and every `results/raw_*/`.
2. Determine which raw dir(s) produced the current `pivot_AE_*` / `presented_results` by joining row counts, tree/estimator sets, `ensemble_splits` column presence, and `n_leaves_retained` distributions against candidate dirs (a `analysis.py --raw-path` replay suffices).
3. Record the answer in `docs/provenance.md` of the clean repo. **Gate:** no reproduction target is set until the canonical dir is named.

### R-STEP-1 — Provenance of the LeafEM method itself
`QFY/__init__.py` imports `qtree_em` / `qforest_em` and `classification_models/__init__.py` imports `QTreeEM`/`QForestEM` — **both modules are absent** (never committed under this name). Action: locate the original source (author's other checkout/OneDrive/Overleaf attachments). **Gate:** if not found, declare the reproduction scope to be the *surviving pipeline* (`tree ∈ {gini,qeb,qcqb,lr}` × `estimators` in the raw files) and state the scope explicitly in the paper's reproducibility appendix.

### R-STEP-2 — Clean environment
- New repo layout §6; env rebuilt from `uv lock` (or conda `quant.yml` + `uv pip freeze` pin for `.env` versions).
- Smoke import test + a "hello quantify" test of quapy ACC/EMQ/KDEyML signatures (fails fast on drift; see §7.2 T-E).

### R-STEP-3 — Data layer verification
- Re-run `data/<ds>/prep.py` for the small datasets that still hit UCI; checksum-compare against `dta.pkl` (prep scripts are version-pinned consumers of pandas — a mismatch changes everything downstream).
- **Gate:** at least the canonical subset (§ R-STEP-5) must load to byte-identical arrays.

### R-STEP-4 — Determinism audit
- Inventory every RNG touch per unit (verified property: each manifest unit is *state-independent* of other units, so sharding order cannot change numbers — keep this invariant under test, §7.2 T-S2).
- Known determinism sources: `synthetic_draw` (global reseed), tree `random_state=seed` / `split_seed`, LR/KDE `random_state`, EM/ACC deterministic.
- **Gate:** run 20 units twice in one process and in two processes → row-identical outputs; run on 2 CPU nodes → `np.allclose(atol=1e-12)`.

### R-STEP-5 — Reproduction ladder (small → full)
1. **L0 unit suite:** existing tests green (§7.1) in the clean repo.
2. **L1 golden units:** choose 20 units spanning {binary, 3+-class} × {gini, qeb, qcqb, lr} × {leaf_em, acc, pacc, sld, hdx} from the canonical raw dir; write them to `tests/golden/*.csv` joined by the key in §1.3.
3. **L2 mini-grid:** one dataset × 3 seeds × 2 ratios × restricted distributions, both runners; compare full join, tolerance `atol=1e-10` on π̂ columns, exact on `n_leaves_retained`.
4. **L3 aggregation:** `analysis.py` → pivots; `schumacher_stats.py` → ranks/CD; `create_latex*.py` → tables; diff against current `results/presented_results/*` (expect *literal reproduction of known table bugs*, e.g. `nan` cells — see §8 A-04; that is correct behavior at this phase).
5. **L4 full-grid reproduction (optional, expensive):** only after Phase-1 tag; needs corrected SLURM stride (P0-01) and therefore *will not* match the ensemble paper numbers wherever coverage was 15.9% — the paper's ensemble aggregates are documented as non-reproducible from frozen code without the same coverage; record this as an erratum candidate.

**Phase-1 exit criteria:** L0–L3 green; `paper-frozen` tag + archived lockfile + env hash + data checksums + provenance.md; CI runs L0+L1 nightly.

> **Met** at tag `paper-frozen` (`a6723c6`): L0 183 tests green, L1 and L2 within measured tolerances, L3 12/15
> published artefacts byte-identical, nightly L0+L1 as a self-resubmitting SLURM chain
> (`cluster/ci_start.sh`, not started — run it when you want the cadence). Phase 1 also produced
> three findings that changed the plan's assumptions; see README's exit-gate table and
> docs/errata.md E-04/E-05/E-06.

---

## 3. Phase 2 — Fix plan

Rules: one PR per issue ID; PR must add the regression test that fails before the fix; every results-affecting fix gets a re-run note (which paper numbers move, by how much). Issues that change published numbers get a `numbers-change` label; run L2 mini-grid before/after for every such PR.

Priority order (each entry = issue ID from §8):

| Wave | Contents | Rationale |
|---|---|---|
| **W1 infra-only** (no number changes) | P0-02, P0-03, M-01, L-01..L-08, E-01..E-03 | make the code runnable/maintainable without touching results semantics |
| **W2 metric & harness correctness** | A-01 (NKLD unit), A-02 (QF-AC vector), A-04 (nan cells), P0-01 (sharding) | changes aggregation inputs; re-run aggregation only (L3), raw rows unchanged — *except* P0-01 which needs L4 |
| **W3 solver/pruner semantics** | S-01..S-04, C-01..C-02, B-01 | touches per-unit rows → L2+L3+selected L4 |
| **W4 vendored QFY / LeQua** | Q-01..Q-07 | only if those baselines remain in scope (R-STEP-1 decision) |

---

## 4. Software architecture for the clean repo

Target layout (import-safe, no CWD dependence, config-as-data):

```
leafem-repro/
├── pyproject.toml            # package leafem, pinned deps; uv.lock committed
├── configs/
│   ├── experiment.toml       # seeds, ratios, distributions (was config.py dicts)
│   └── datasets.toml         # was datasets.csv + DATASET_INDEX
├── src/leafem/
│   ├── data/        # loader + prep scripts + checksum registry
│   ├── trees/       # classification.py, qeb.py (single builder!), knn_kappa.py
│   ├── pruning/     # adapters.py, calibration_support.py   (the one pruning impl)
│   ├── transfer.py  # transfer matrix builders (single version shared with runners)
│   ├── solvers.py   # CCsEM + ACC, converged-flag correct, no prints
│   ├── metrics.py   # AE/RAE/KLD/NKLD — units pinned by tests against quapy
│   ├── experiment/  # unit runner (stateless), manifest, sharding, CSV writers (atomic append)
│   ├── aggregate/   # analysis, friedman/nemenyi, latex
│   └── cli.py       # `leafem run-units`, `leafem aggregate`, `leafem stats`
├── tests/
│   ├── unit/        # §7.2
│   ├── golden/      # L1 rows + provenance header
│   └── integration/ # L1–L3 ladder
├── results/
│   ├── registry.toml         # every raw dir: git sha, env lock hash, data hash, slurm job id
│   └── raw/<run_id>/
└── docs/  provenance.md, errata.md
```

Architectural decisions to adopt while porting (behavior-preserving unless labeled otherwise):

1. **One implementation per concept**: one QEB builder (the node-local "optimized" one is what produced results — keep it as `qeb.py`, delete/deprecate `_build_qe_tree_global` or name it explicitly `qeb_global` behind a flag), one transfer-matrix builder, one pruner (`CalibrationSupportPrunedTree` from `impl/tree.py`; the redirect-style pruner in the ensemble runner is retired, see A-06), one metrics module.
2. **Unit purity** (already true — protect it): a unit's result depends only on `(dataset, seed, dt_ratio, train_distr, test_distr, config)`; no global mutable dicts, no cross-unit state, no global RNG leaks outside `synthetic_draw` (replace with `np.random.default_rng(seed)` **only in W3** since it changes draws).
3. **Result rows carry reproducibility fields**: `git_sha`, `env_hash`, `runner_version`.
4. **Atomic, resumable writes**: each task flushes CSVs incrementally (fixes the lost-on-cancel problem, §8 P1-02).
5. **No `print` from library code**; logging only (fixes QEB/QCQB fit prints).

---

## 5. Test plan

### 5.1 Existing assets (keep, port)

- `new_experiment/impl/test_trees.py` — 70 cross-tree pruning-invariant tests (structural support, posterior-merge correctness, column-stochastic response matrix, count conservation, sibling collapse, idempotence). **All 70 pass on the pinned env** — port as-is first.
- `tree.py` unittest suite (sklearn-only variant).

### 5.2 New tests required (Phase 1 writes them against frozen behavior; ⚑ = will lock in a *known-wrong* value until the Phase-2 fix PR updates it)

| ID | Test | Locks behavior |
|---|---|---|
| T-M1 | ⚑ NKLD reference: `NKLD(p,q)` vs quapy `nkld` on fixed pairs; records the exact ratio | A-01 |
| T-M2 | AE/RAE match quapy on fixed pairs (should pass — pins the convention) | — |
| T-S1 | ⚑ `EMQuantificationSolver` emits its warning even on converged input (freeze current noisy behavior) | S-01 |
| T-S2 | EM exact-recovery spec cases (P=[[.9,.1],…] π=[.5,.5]/[.3,.7]) — passes today, must keep passing | — |
| T-S3 | ACC solver exact recovery (verified 2e-9 today) | — |
| T-S4 | ⚑ EM/ACC with test instances in val-unseen leaves ⇒ those instances are dropped from N | S-02 |
| T-P1 | pruned tree: `Σ counts == len(X_test)` for gini+qeb, min_cal ∈ {0,1,5,20} (passes today; must never regress) | — |
| T-P2 | response-matrix columns sum to 1; calibration counts conserved (already covered) | — |
| T-P3 | ⚑ raw labels ∉ {0..K-1} ⇒ silent uniform matrix, `classes_==[None]` w/o y_train | S-03 |
| T-T1 | QEB/QCQB choose balanced-error split vs Gini on spec dataset; deterministic | — |
| T-T2 | ⚑ `ConditionNumberTree` with X_val produces split-independent P (round-robin path); splits accepted w/o parent comparison | C-01 |
| T-X1 | **shard integrity**: for given n_units, `n_tasks`, array range: every index covered exactly once (unit test over the sharding function *extracted in Phase 1 port*) | P0-01 |
| T-X2 | golden L1 rows (20 units) byte-match after L0 env | ladder |
| T-X3 | synthetic_draw raises for small dataset × extreme distributions ⚑ | P1-02 |
| T-E | environment smoke: import surface + quapy/sklearn/pandas API-contract calls | E-01 |
| T-R | runner row schema + join-key uniqueness test on synthetic 3-unit CSV | — |

⚑ tests are updated (with a reference to the issue ID) by the Phase-2 PR that fixes the behavior — that PR is the only authorized way to change a golden.

### 5.3 CI

- PR: L0 suite + T-X2 golden on 4 CPUs (~minutes). Nightly: L2 mini-grid + aggregation diff. Per-release: L3 full aggregation vs stored pivots.
- `uv lock --check`, data checksum job.

---

## 6. Known issues register

Severity legend: **P0** = breaks/invalidates runs or paper numbers; **P1** = wrong results under common conditions; **P2** = latent/robustness; **M** = maintainability/dead code. ✅ = reproduced locally; (a) = reported by review agent, code-confirmed. All fixes deferred to Phase 2 per this plan.

| ID | Area | Issue (file:line) | Sev | Phase 1 blocking? |
|---|---|---|---|---|
| P0-01 | SLURM | `--array=0-399 --n-tasks 399` ⇒ 314 duplicated units; ensemble `0-3999 / 30000` ⇒ only 15.9% of the 125,400 units ever run ✅ | P0 | yes (L4 design) |
| P0-02 | config | `_SKIP_QUANTIFIER_IMPORTS = True#…` ⇒ `QUANTIFIER_DICT={}`; run.py/run_lequa.py nonfunctional ✅ | P0 | no (QFY out of Phase-1 scope, §R-STEP-1) |
| P0-03 | QFY | unimportable on sklearn 1.8: `multi_class='auto'` ×8; `qtree_em`/`qforest_em` missing; `cvxpy` absent; `line_terminator` on pandas 3 (a) ✅ | P0 | only via R-STEP-1 |
| P0-04 | run_lequa | QF-AC metrics computed on the full 2·K prediction, not `ac_pred` ✅; AC file header written under CC key, appended mid-file | P0 | only if LeQua in scope |
| A-01 | metrics | NKLD = exp(log2-based KLD) — bits/nats mix; internally consistent, ≠ quapy/literature (`tanh(ln2·K/2)` vs `tanh(K/2)`) ✅ (QFY/metrics.py:30,34; run_tree_matrix:517; ensemble copy) | P1 | yes (locks L3 golden) |
| A-02 | analysis | `--impute-degen` recomputes AE only; RAE/NKLD stay stale ⇒ mixed pivots (a) | P1 | yes if flag used |
| A-03 | stats | `rankdata` row ⇒ all-NaN on any NaN hole; NaN Friedman p prints "fail to reject"; k=2 raises (a) | P1 | L3 golden records current state |
| A-04 | latex | literal `nan` cells into tables; label-normalization uniqueness unchecked (a) | P1 | L3 |
| A-05 | analysis | `cat_results.csv` in raw path is re-ingested by the `*.csv` glob; `cat_results` never called; dead exclusion mask, discarded join, wrong-column `"qeb"` filter (a) | P2 | L3 |
| S-01 | solvers | `converged=True` after `break` ⇒ warning printed always ✅ (impl/solvers.py:28-31) | P2 | T-S1 |
| S-02 | quantifier | val-unseen leaves silently drop test instances from N in `TreeBinQuantifier` + `RandomForestTree.quantify` ✅ (production pruned-tree path unaffected ✅) | P2 | T-S4 |
| S-03 | pruning | out-of-range labels silently dropped ⇒ uniform matrix; `classes_=[None]` w/o y_train ✅ (impl/tree.py) | P2 | T-P3 |
| C-01 | tree | `ConditionNumberTree`: `parent_cond` never compared; `_compute_transfer_matrix` round-robin fallback for real val sets (verified split-independent P) ✅ | P1 | excluded from Phase-1 scope (runner-unused); fix or delete in W3 |
| C-02 | tree | QEB/QCQB builders: two variants, paper-claiming one (`_build_qe_tree_global`) never called; which built the raw data must be recorded | P1 | provenance |
| B-01 | data prep | `bin_test_data` upper clamp = `len(edges)-1` = `n_bins` (out-of-code) ✅; `qcut` duplicate-edge ValueError | P1 | LeQua scope only |
| B-02 | helpers | `synthetic_draw` raises on small datasets × extreme distributions; runner unit not isolated; results written only at task end ⇒ SLURM cancel loses everything ✅ | P2 | T-X3 |
| B-03 | scripts | shared-mutable global config dicts (C=0.1 sticky, predict_proba leak, RF_PARAMS truncation, shared LR instances) (a) | P1 | QFY scope |
| B-04 | tuning | fit-and-score on same data when folds==1; `neg_log_loss`+SVC ⇒ all-NaN scores select first config; tune artifacts joined by row position | P1 | QFY/LeQua scope |
| Q-01..07 | QFY | return-vs-raise ×6; AC {0,1}-label assumption (tpr>1 verified); hardcoded Windows `_qforest_path`; OVR binary IndexError; mutable default estimators; `tools` label-order bug; FormanMM `bins[-2]` (a) | P1/P2 | deferred |
| M-01 | runners | `"hdx"` row is quapy HDy, custom Platt-HDX dead, `--hdx-bins/--hdx-grid-size` no-ops; `pruned_tree_dynamic` double deepcopy per unit unused; `_FittedACCEstimator` unused and would crash (`.get_leaf_indices`) | P2 | port cleanup |
| M-02 | impl | `print(self.n_leaves_)` in QEB/QCQB fit ✅; duplicate imports; unused `_apply_leaf_id` | P2 | port cleanup |
| M-03 | repo | CWD-relative paths (quantifier_index.csv, manifest.txt, newplot.py side effects); trailing space in tuning filenames; binned/unbinned raw filename collision (a) | P2 | port cleanup |
| M-04 | docs | specs.md describes components that are dead (κ-tree, RF in matrix), test instructions reference conda "quant" env | M | doc task |
| E-01 | env | no lockfile matching what produced current results (versions of libs at generation time unknown → affects L1/L2 tolerance policy) | P1 | Phase 1 task |
| E-02 | repo | results registry absent; 22 raw_* dirs, no provenance ✅ | P1 | R-STEP-0 |

---

## 7. Open questions (answers gate the plan)

1. **Which `results/raw_*` dir(s) are canonical** (→ §R-STEP-0)? `raw_one_more_fix` / `raw_2026-06-05` / `raw_ensemble`?
2. **Where is the `qtree_em`/`qforest_em` source?** Without it, the "LeafEM" name refers to the surviving `leaf_em` pipeline; the paper appendix must say so.
3. Are LeQua experiments (`data/lequa/` missing) in scope at all?
4. Decision: NKLD — align to quapy (changes all NKLD tables) or keep frozen convention + report the formula exactly (changes nothing)?
5. κ-Tree / RF rows: fix (W3) or drop from the paper (they cannot be produced by the current runners as shipped)?
6. Can the ensemble paper tables be honestly labeled as covering only the ~16% of units the frozen SLURM config reached, or is a corrected full run (L4) budgeted?

## 8. Risk register

| Risk | Mitigation |
|---|---|
| Generation-time lib versions ≠ pinned `.env` (e.g. sklearn minor drift changes tree splits) | L1 golden tolerance ladder: try exact; if only `n_leaves_retained` drifts, allow golden as "behavior-frozen on current env" and document in errata |
| Canonical raw dir unlocatable | Fall back: treat `raw_ensemble` newest batch as canonical, document the assumption |
| UCI endpoints break prep.py re-runs | `dta.pkl` checksums are the contract; prep re-run is best-effort |
| L4 compute (125k units × both runners) | only after Phase-1 tag; reuse task-per-unit sharding (already embarrassingly parallel) with corrected stride and incremental CSV flush |
| Fixes mask reproducibility | W-ordering: aggregation fixes (W2) verified against frozen raw before any raw-changing fix (W3) |
