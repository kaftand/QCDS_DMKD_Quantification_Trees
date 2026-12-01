# Provenance (R-STEP-0)

Everything below was produced by `scripts/audit_provenance.py` /
`scripts/merge_audit.py` / `scripts/determinism_audit.py` / `scripts/ladder.py` on
2026-10-16.  Nothing here is a claim about intent; each row is a measurement, and the
commands to redo them are named.

## 1. The canonical raw directory

> **`quantification_paper/results/raw_2026-06-05/`** (400 files, 6,475,588 rows,
> trees `gini,lr,qeb,qcqb`, estimators `acc,hdx,kdey,leaf_em,leaf_em_dynamic_pruning,pacc,sld,sld_ts`,
> `min_calibration_samples ∈ {0,1,5}`) is the only surviving directory that reproduces a
> published artefact set.

Replaying the frozen aggregation (`df[min_calibration_samples != 1]` → `groupby(dataset,
tree, estimator, min_calibration_samples).AE.mean()`, exactly `write_outputs` in
[analysis.py](../src/leafem/aggregate/analysis.py)) over that directory and joining on
`(dataset, tree, estimator, min_calibration_samples)` against
`results/presented_results/summary{,_binary,_multiclass}.csv` (mtime 2026-06-10 15:02 —
the tables the paper is built from):

| | value |
|---|---|
| reference keys covered | **1317 / 1317** |
| max &#124;Δ AE&#124; | **2.22e-16** (1 ulp; pandas sums the per-file groups in file order) |
| fraction within 1e-9 | 1.000 |
| replay keys not in reference | 228 — `tree=lr` rows and `min_calibration_samples=0` rows, which the published selection dropped |

No other candidate comes close (best 0.85 jaccard, max |Δ AE| ≥ 0.27).  The full table
over all 20 directories is [provenance_audit.md](provenance_audit.md); the machine-readable
version is [provenance_audit.json](provenance_audit.json).

Two consequences worth stating plainly:

* `results/summary{,_binary,_multiclass}.csv` (mtime **2026-07-14 13:14**) — the newest
  regeneration in the tree — matches **no** surviving directory (max |Δ AE| 0.28 for the
  best candidate).  Those files are a later, unreproducible regeneration.  The paper's
  numbers are the 2026-06-10 ones, and the reproduction anchors on those.
* 17,386 rows in `raw` and 32,368 in `raw_2026-06-05` (0.5% each) share a join key with
  another row, concentrated in `tree_matrix_task_0_*` and `tree_matrix_task_399_*` — the
  fingerprint of the off-by-one in `--array=0-399 --n-tasks 399` (issue **P0-01**).  It
  biases the published means slightly, by double-counting ~0.5% of units.

## 2. The code that made the paper's rows **is not in the repository**

`quantification_paper` is at `2385e409b0fdff0800bb846ff797e9838bcc0187` with a **dirty**
working tree, and the pipeline exists in three materially different states:

| state | when | `pacc` / `sld_ts` / `HDy` in the runner | pruned-tree machinery |
|---|---|---|---|
| **working tree** (last run) | files mtime 2026-06-13 **02:28 / 02:31** | 16 / 2 / 2 | 6 mentions |
| `HEAD` = `2385e40` "found another bug with qtree. gotta fix before rerunning" | 2026-06-13 00:50 | 16 / 2 / 2 | 6 mentions |
| `35cef34` "bump val percent" — the commit **in force during the canonical run** | 2026-05-29 15:49 | **0 / 0 / 0** | 1 mention |

The run wrote `raw_2026-06-05/*.csv` between **16:54 and 18:46 on 2026-06-05**. Those files
contain `pacc` and `sld_ts` rows. The code committed at that moment contains those strings
**zero times** — it cannot emit such a row. Those estimators first appear in the *next*
commit, `d6b8b07` ("prior to major bug fix in pruning"), on **2026-06-10, five days after
the run**. Therefore:

> The paper's per-unit rows were produced by an **uncommitted working-tree state that no
> longer exists** — overwritten by `d6b8b07`'s pruning fix and `2385e40`'s QE-tree fix.
> No revision of this repository regenerates them. (Errata **E-04**.)

Two explanations were tested and **rejected**, so the sentence above rests on the code
argument alone and not on a missing-input excuse:

* *environment drift* — impossible: every distribution in `quantification_paper/.env` was
  installed **2026-05-28 13:40** and never touched (numpy 2.4.6, pandas 3.0.3,
  scikit-learn 1.8.0, scipy 1.17.1, quapy 0.2.0, abstention 0.1.3.1, joblib 1.5.3).  That
  is the environment this repo pins, and it reproduces the 2026-06-13 run to the bit (§4).
* *data drift* — cannot explain the gap either way, but it is real and worth knowing: all
  57 `data/*/dta.pkl` carry mtime **2026-06-12 12:17–12:18**, a week *after* the canonical
  run, while every `prep.py` is mtime 2026-05-28 and tracked-clean.  The pickles were
  rewritten (or re-derived) after the run; `results/data_checksums.sha256` pins what is on
  disk now, which is the only version anyone can run against today.

### What the ladder therefore anchors on

Two directories, each used for the layer where it is authoritative:

| directory | code state | what it proves | result |
|---|---|---|---|
| `results/raw_2026-06-05` | unrecoverable | **L3**: the aggregation layer — replaying `write_outputs` over it yields the published tables | **12 of 15 artefacts byte-identical** (`summary*`, `average_rank*`, `win_matrix*`, `pivot_NKLD*`, max&#124;Δ&#124; = 0.0); the 3 `pivot_AE*` files are stale *in the published set*: 139 rows = a value block + a rank block + a 25-row partial block, where the surviving code emits 57 |
| `results/raw` (2026-06-13 06:45, i.e. ~4 h after those two files were last written) | **working tree** = what is ported | **L1**: the whole ported pipeline, end to end, on the only code state with a closed loop | see `tests/golden/L1_golden_units.report.json`; 552-row run: `n_leaves_retained` and both prevalence vectors **bit-exact**, AE/RAE/NKLD exact except `kdey` (§4) |

This is also why `hdx` in the *published* table is not the same estimator as `hdx` today:
quapy's `HDy` appears in the runner only from `2385e40` (2026-06-13) onward, so the
2026-06-05 `hdx` rows must be the custom Platt/histogram implementation that today sits
behind an unused class (errata **M-01**, **M-06**).

### Consequence for the port

`scripts/port_engine.py` ports **the working tree** — the last-run state — because it is
the state whose own output the ladder reproduces bit-exactly. The committed blob of the QE
builder is ported beside it as `_frozen/tree_variants_head_2385e40.py`, and
`tests/unit/test_pruning_invariants.py` pins the pruning frontier of **both** (identical
data and seed, retained leaves differing up to 4×: `qeb`/binary `[7,7,5,2]` vs
`[25,16,6,2]`), because "which engine made this number?" must never be answerable by
guesswork.  `python scripts/which_engine.py` prints the answer; `--rev 35cef34`
materialises the third state for inspection.

`src/leafem/PORT_MANIFEST.json` records per file: which state it came from, its mtime, the
sha256 of the upstream text and of the ported body, and the declared rewrites.  `--check`
and `tests/unit/test_drift_detectors.py` re-verify both directions (upstream moved / this
checkout hand-edited).


## 3. Reproduction status of each rung

| rung | result |
|---|---|
| **L0** unit tests of the frozen engine | `python -m unittest leafem._frozen.test_trees` → 70 tests OK (3 skipped); `leafem._frozen.tree` → 14 OK (1 skipped); plus this repo's contracts: 161 tests green via `bash scripts/ci.sh` |
| **L1** golden units | 552 rows of `results/raw` replayed (job 28511950): `n_leaves_retained` and `true_prevalence` **bit-exact**, AE/RAE/NKLD exact for every estimator except the three §4 names, `pred_prevalence` 3 string mismatches all inside the measured print budget → **ALL WITHIN ATOL=True**. The same run against `raw_2026-06-05` fails at max|Δ AE|≈1.9 on 90% of rows — not a prevalence error, a code-state error (§2) |
| **L2** mini-grid (single) | `bike`, 4 classes, 36 units × 2 QE trees × 7 estimators = **864 rows** of `results/raw`, **ALL WITHIN ATOL=True** (job 28511949): the numeric columns match inside the measured envelope (`kdey` budget 2.2e-03, `pacc` 9.1e-07, `acc` 3.3e-07), `true_prevalence` bit-exact, and 69 of 864 `pred_prevalence` strings differ — every one inside the measured print budget (§4). Against `raw_2026-06-05` the same grid fails at max&#124;Δ AE&#124;≈1.9, which is how the engine divergence in §2 was found |
| **L2** mini-grid (ensemble) | **informational, not gated** (job 28512251, `adult`, seed 4711, 10 resplits × 4 trees × 7 estimators = 42 rows). The join is perfect — 42/42 rows matched on the full key including `ensemble_splits`, and `true_prevalence` is **bit-exact**, i.e. the sampler and the data are right — while `n_leaves_retained` differs by up to 43 leaves and AE by 0.33, i.e. the *tree* differs. That is the expected signature: `run_tree_matrix_ensemble.py` is untracked upstream (`??`, no history at all) and the pruning fix landed after its run, so no revision is a candidate parent of `raw_ensemble` (errata **E-04**, **E-06**). Gating on it would be measuring the wrong thing; `ladder.py`'s `_verdict` records the numbers and says why it does not fail on them |
| **L3** aggregation replay | `sbatch cluster/aggregate.slurm` over `raw_2026-06-05` → **12 of 15 published artefacts byte-identical**; the 3 that differ are stale in the published set (§2) |
| **R-STEP-4 A** same-process repeat | 3 units × 2 runs, 80 rows: **bit-exact**, worst abs diff 0.0 |
| **R-STEP-4 B** fresh-process repeat | same 3 units: **bit-exact** |
| **R-STEP-4 C** cross-node | `cn-0016` vs `cn-0040`, 52 joined rows: **exact=True**, worst abs diff **0.0** — single-threaded BLAS (`cluster/env.sh`) is what makes this hold, and the probe exists to keep it holding |

Which RNG streams matter (level A/B is what proves this):

* `np.random.seed(seed)` at the top of `run_single_unit` — the only stream the *result*
  depends on; `synthetic_draw` and the QE-tree tie-breaking use the global numpy stream,
  and no unit-run is contaminated by its neighbours because every unit re-seeds first.
* `random_state=seed` handed to sklearn (`ClassificationTree`, `KDEyML`, `LogisticRegression`).
* Python's `random` module: touched by `synthetic_draw` only, and only for the synthetic
  datasets (`helpers.synthetic_*`), which are not in `DATASET_LIST`.
* quapy's internals (`KDEyML(bandwidth=…, random_state=seed)`) — seeded, but see §4.
* Nothing depends on `PYTHONHASHSEED` (no set/dict iteration decides a number).
* BLAS threading is pinned to 1 (`OMP_NUM_THREADS` etc. in `cluster/env.sh`), and the
  level-C probe exists to prove the remaining node-to-node drift is nil.

## 4. Tolerance policy (measured, not assumed)

Plan §8's risk 1 ("library drift forces loose tolerances") is **unrealised** — and the real
cause turned out to be something else, measurable inside a single machine.  With the locked
environment, over 552 rows of `results/raw`:

| estimator | max &#124;Δ AE&#124; | bit-exact here? | verdict |
|---|---|---|---|
| leaf_em, sld, sld_ts, hdx | 0.0 | yes | nothing moves |
| acc | 4.8e-12 | no | 1-ulp, amplified by the `p_k − q_k` denominator of the ACC adjustment |
| pacc | 1.99e-10 | no | same mechanism, larger denominator sensitivity |
| kdey | 1.89e-05 | no | same mechanism plus a density fit on a longer reduction chain |

**Why the drift is not library drift** (errata **E-05**).  `scripts/thread_probe.py` runs one
unit at 1, 2 and 4 BLAS threads *in this environment* and compares both to the stored value:

* every estimator with `spread == 0` (leaf_em, sld, sld_ts) also has `&#124;Δ&#124; == 0` against upstream;
* for every estimator with `spread > 0`, **`&#124;Δ&#124;` equals the spread exactly** — upstream's stored
  digits are the two-thread result of the same arithmetic, not the result of a different library.

Over the 60-unit envelope (`configs/envelope_units.txt`: binary and multiclass, both QE trees,
extreme prevalences included) the maxima are `kdey` 1.12e-03, `pacc` 4.55e-07, `acc` 1.67e-07 —
those, doubled, are the budgets the ladder applies; `leaf_em`, `sld`, `sld_ts` and `hdx` stay at
exactly zero.

Upstream's launcher asks SLURM for `--cpus-per-task=2` and sets no thread variables; this repo
pins one thread (`cluster/env.sh`) because single-threaded BLAS is the only setting in which
the same unit is bit-identical across processes and nodes (R-STEP-4 level C, 52 rows across
cn-0016/cn-0040, worst diff 0.0).  Reproducing upstream's digits exactly would mean
reproducing its thread count and giving up cross-process determinism; the ladder takes the
deterministic side and states the price.

So the tolerances are *derived*: `scripts/thread_probe.py --envelope` measures the spread per
estimator and metric over `configs/envelope_units.txt` into `results/thread_envelope.json`,
and `ladder._row_tol` uses `2 × spread` for the pairs it measured — precedence
**envelope > ESTIMATOR_ATOL > --atol**, with the envelope *replacing* the hand-picked number
rather than taking the max of the two, so an older looser guess cannot mute a newer
measurement.  If the envelope understates the drift, the rung fails and says re-measure.
`test_thread_envelope_drives_the_ladder_tolerances` pins that the ladder really reads the
file, and that the thread-invariant estimators still measure zero.

**The printed prevalences are measured too.** `pred_prevalence` is a `;`-joined `%.6f` print,
so a drifted float is not a bit-exact string (L1: 3 such rows) — and the drift can exceed the
print's own resolution. On the 36-unit multiclass mini-grid the KDEy estimates moved by more
than 1e-6 in a component, i.e. the 6th decimal genuinely changed, which no string comparison
can be asked to accept. The envelope therefore carries a `pred_prevalence` entry per
estimator = max component gap `max_k |p_k − q_k|` between the two thread counts, and the
ladder's vector compare uses it. It cannot be inferred from AE: two prevalence vectors can
share an AE and differ by 0.5 in opposite components (A-08 sums absolute component errors),
which is exactly why it is measured separately.

So the multiclass rung — 36 units × 2 trees × 7 estimators = 864 rows of `bike`, 4 classes —
passes on every numeric column and on the prints, with `leaf_em`, `sld`, `sld_ts`, `hdx`
bit-exact and the other three inside the measured envelope; the same numbers appear on both
sides of the equals sign in §4's table and in `results/thread_envelope.json`.

## 5. Fingerprints

| artefact | how to regenerate | recorded in |
|---|---|---|
| data (57 `dta.pkl` + `data_index.csv`) | `python scripts/checksums.py write` | `results/data_checksums.sha256` (58 entries) |
| environment | `python scripts/checksums.py env` | `docs/env_lock.json` → `env_hash` (see below) |
| port | `python scripts/port_engine.py --check` | `src/leafem/PORT_MANIFEST.json` |
| experiment grid | `python scripts/gen_configs.py --check` | `configs/experiment.toml`, `configs/datasets.toml` |
| thread envelope | `sbatch --export=ALL,ARGS="--units-file configs/envelope_units.txt --threads 1 2" cluster/thread_envelope.slurm` | `results/thread_envelope.json` (what §4's tolerances are made of) |
| **BLAS thread count** | `grep -n NUM_THREADS cluster/env.sh` | **in no hash at all** — `env_hash` covers packages, and this is precisely why §4 needs tolerances (errata **E-05**); `results/thread_envelope.json` is the measured substitute |

```
env_hash      55181e9575e9251f        (python 3.13.13 + numpy 2.4.6 + pandas 3.0.3 +
                                       scikit-learn 1.8.0 + scipy 1.17.1 + quapy 0.2.0 +
                                       abstention 0.1.3.1, uv.lock sha256 42a8469b…)
upstream git  2385e409b0fdff0800bb846ff797e9838bcc0187  (working tree dirty, §2)
threads       1 here (cluster/env.sh)  vs  2 upstream (run_tree_matrix_500seeds.slurm:
              --cpus-per-task=2, no thread variables)  ->  §4 / errata E-05
```

The environment is *not* the upstream conda environment: it is a `uv` project whose
interpreter is that conda interpreter (so the CPython build, and therefore libm and the
numpy wheel ABI, match) with packages reinstalled from PyPI at the frozen versions.  The
level-A/B/C results above are what justify calling that equivalent.

## 6. Commands

```bash
# one task per candidate directory (20 tasks, ~1 min each)
sbatch --array=0-19 cluster/audit_provenance.slurm
python scripts/merge_audit.py                       # -> docs/provenance_audit.{md,json}

python scripts/determinism_audit.py --level same     # A: same interpreter
python scripts/determinism_audit.py --level cross    # B: fresh interpreters
sbatch -p cpu_short cluster/determinism_probe.slurm  # C: node-to-node (run twice)
python scripts/determinism_audit.py --level collect

# L1 — the closed loop: the directory the ported code produced  (§2)
sbatch --export=ALL,ARGS="golden --raw-dir $LEAFEM_UPSTREAM/results/raw --trees qeb qcqb \
       --n 20 --jobs 16 --write" cluster/ladder.slurm

# L3 — the published tables: the directory they were aggregated from  (§2)
sbatch cluster/aggregate.slurm

# and to see for yourself why raw_2026-06-05 cannot serve as the L1 anchor:
git -C ../quantification_paper --no-optional-locks grep -c pacc 35cef34 -- new_experiment/run_tree_matrix.py
```
