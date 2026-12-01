# Port notes — what moved where, and what deliberately did not

Plan §4 asks for `trees/`, `pruning/`, `solvers.py`, `metrics.py`, `transfer.py`,
`experiment/`, `aggregate/`, `configs/`.  This repo has those names, but two of them are
**facades**, and one thing is **not** merged.  Both deviations are recorded here because
both would otherwise look like sloppiness.

## 1. The engine stays verbatim in `_frozen/`

`src/leafem/_frozen/` holds byte-for-byte copies of the upstream engine:

| ported file | upstream source | origin |
|---|---|---|
| `tree.py` | `new_experiment/impl/tree.py` | `git:HEAD` |
| `tree_variants.py` | `new_experiment/impl/tree_variants.py` | **`worktree`** — the last-run state, mtime 2026-06-13 02:28, the only state whose own output this repo reproduces bit-exactly ([provenance.md](provenance.md) §2) |
| `tree_variants_head_2385e40.py` | same path | `git:HEAD` (committed 00:50 the same morning; grows materially shallower QE-trees — both frontiers are pinned) |
| `solvers.py`, `quantifier.py`, `estimators.py`, `weka_tree.py` | `new_experiment/impl/*` | `git:HEAD` |
| `test_trees.py` | `new_experiment/impl/test_trees.py` | `worktree` (never committed) |

`python scripts/which_engine.py` prints which of those two states a checkout is running,
and every job script calls it before computing anything.

`leafem/trees/__init__.py` and `leafem/pruning/__init__.py` are the plan's §4 layout —
they re-export from `_frozen` instead of physically splitting the files, because splitting
`tree.py` into "tree" and "pruning" parts would rewrite the source of the code whose
bit-exactness the ladder is supposed to certify.  Import sites use the plan's names
(`from leafem.pruning import CalibrationSupportPrunedTree`); the frozen blobs stay
diffable against upstream, which `scripts/port_engine.py --check` re-proves.

## 2. The runners still carry their own copies of metrics and solvers

`runner_matrix.py` / `runner_ensemble.py` each define `_ae`, `_nkld`, `_em_estimate_prevalence`
etc. inline (upstream duplicated them).  The port keeps those inline copies, because the
runners are what produce the golden rows, and routing them through `leafem.metrics` would
be a behaviour-neutral *but unverifiable* change in the same commit that is supposed to be
"the paper, unchanged".

Instead the equivalence is *tested*: `test_metrics_contract.py` and
`test_solver_contract.py` compare the AST of `leafem/metrics.py` / `leafem/solvers.py`
against the runners' inline functions (normalised: private-prefix rename + annotation and
docstring stripping, with the cosmetic residue pinned in `STRICT_MISMATCHES`).  When Phase 2 (W1)
routes the runners through the shared modules, those AST tests are the thing that proves
nothing rode along.

## 3. `transfer.py` documents a divergence instead of hiding it

Upstream has **two** response-matrix builders that are not interchangeable:

* `build_transfer_matrix_from_pruned_tree` (single runner) — counts come from the labels
  the pruner aggregated while choosing its frontier, support is merged structurally;
* `build_transfer_matrix_from_leaf_assignments` (ensemble runner) — counts come from
  re-applying a redirect-style pruner, so redirected samples pile into one leaf.

Both are in `leafem/transfer.py` under those names, with the difference spelled out in the
module docstring.  Merging them is issue **A-06** (Phase-2 PR-C), not a porting decision.

## 4. Config is data, and it is checked against upstream

`configs/experiment.toml` + `configs/datasets.toml` are extracted from upstream's
`config.py` by `scripts/gen_configs.py` (AST-parsed literals, not copied by hand), and
`leafem/config.py` is the only thing that reads them.  `--check` re-derives and compares,
so a grid edit that isn't also in the toml fails CI.  The unit-count assertion
(57 × 10 seeds × 4 ratios × |T|·|S| = **125,400**) lives in
`test_port_and_config_parity.py::test_grid_shapes`.

## 5. Upstream's import-time side effects are gone

`from config import *` (upstream `helpers.py`) becomes `from leafem.config import *`, and
`leafem.config` resolves every path from `REPO_ROOT` with `LEAFEM_DATA_PATH` /
`LEAFEM_RESULTS_PATH` / `LEAFEM_RAW_OUT` overrides (issue **M-03**).  `analysis.py`'s
hard-coded `/gpfs/.../results/average_rank*.csv` writes now go through one module global,
`analysis.RESULTS_DIR`, which the ladder rebinds — the only *structural* change the port
makes to the aggregation code, and the reason L3 can replay into a scratch directory at
all.  The aggregation scripts remain scripts (`test_latex_scripts_compile_but_are_scripts`
says so out loud) rather than pretending to be importable libraries.

## 6. What is *not* ported, and why

| upstream | status |
|---|---|
| `QFY/`, `run.py`, `run_lequa.py`, `run_clf.py`, `tune_clfs.py` | out of scope (R-STEP-1): `qtree_em`/`qforest_em` absent, `sklearn.linear_model.base` gone, `cvxpy` absent, `QUANTIFIER_DICT = {}` |
| `ClassificationQuantificationBalancingTree`'s `jar_path` / WEKA path | ported (`_frozen/weka_tree.py`) but never exercised: no runner passes a jar; java is not on the cluster nodes |
| `ConditionNumberTree`, `RandomForestTree` | ported, unused by any runner (**C-07**) — the paper's KNN-κ row cannot come from this code |
| `TreeBinQuantifier` | ported, unused by the runners (**M-07**); its dropped-instance behaviour is still locked by `T-S4` |
| results, manifests, `.env`, `logs/` | not ported — provenance only; the data itself is in `data/` with a sha256 registry |
