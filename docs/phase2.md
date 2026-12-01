# Phase 2 — Fix plan and protocol

Phase 1 ended at tag [`paper-frozen`](../README.md) (`a6723c6`): a suite that asserts the
**buggy** behaviour, because that is what produced the paper's tables.  Phase 2 changes that
behaviour.  The plan's rule (§3) is *one PR per issue ID, with a regression test that fails
before the fix, and a re-run note for every results-affecting change*.

## Mechanism: fixes are addressable, and the default is frozen

[`src/leafem/fixes.py`](../src/leafem/fixes.py) is the registry.  A fix lives at a *seam* — a
declared rewrite in a ported file that calls into a clean module, consulting `fixes.enabled("A-01")`:

| `LEAFEM_FIXES` / `ladder.py --fixes` | meaning |
|---|---|
| unset or `none` **(default)** | byte-identical to `paper-frozen`; this is what CI runs and what every number in [provenance.md](provenance.md) means |
| `all-implemented` | every fix this checkout implements |
| `A-01,D-02` | exactly one PR's worth, so its number-diff is attributable |

Three refusals are the point of the module:

* an **unknown id** dies (`A‐01` with a unicode dash, `A-1`) rather than silently running frozen;
* an **id registered but not implemented** dies, because the alternative is a run labelled
  "fixed" that is not fixed — the worst kind of result to have to discover later;
* a **rejected** id (decided not to fix) dies, with a pointer to the errata reasoning.

The selection is recorded where results are: `run_manifest.json` carries `"fixes": "none"` or
the id list ([`leafem.provenance.run_manifest`](../src/leafem/provenance.py)), and every ladder
report prints it.  So a table can always be traced back to the switches that made it.

## Per-issue protocol (each row of the queue below is one commit)

1. **Fails-before test first.**  Write the test that asserts the *fixed* behaviour; run it; watch
   it fail against the frozen code.  If the issue has a ⚑ freeze test from Phase 1, that test is
   rewritten into two sides: frozen-with-switch-off and fixed-with-switch-on, both in one file.
2. **Fix at a seam**, declared as a rewrite in `scripts/port_engine.py` with the issue ID in the
   reason string, so `port_engine.py --check` still proves nothing else drifted from upstream.
   Flip the registry status `planned → implemented` in the same commit.
3. **Rung re-run.**  `numbers_change=False` → L0 suffices.  `numbers_change=True` and the fix is
   W2 → L3 before/after (`cluster/aggregate.slurm`).  W3 → L2 mini-grid before/after *and* L3.
4. **Numbers-change note**: a row in the table below — which artefact moved, by how much, and in
   which direction.  "0.0" is a legitimate and informative answer for a fix that only touches
   units that never occur in the grid.
5. **Docs**: errata row gains "fixed by …, default off until W-n promotion", the freeze marker ⚑
   is removed, and the generated test map regenerates.

`W-n promotion` is the moment a wave's fixes become the default (`LEAFEM_FIXES` default flipped
in `fixes.py`), which is a deliberate, separate commit — not something that happens by accident
while a fix is being written.

## Queue

IDs are this repo's ([errata.md](errata.md)); the plan's §6 ID is given where it differs.
"Numbers" = does a published number move.

### W1 — infra only, no number may move

| ID | Fix | Numbers | Notes |
|---|---|---|---|
| ✅ M-02 | `print(self.n_leaves_)` in QEB/QCQB fit; duplicate imports | no | stdout changes, results cannot |
| ✅ M-01 | dead weights: custom Platt-HDX (`_FittedHDXEstimator` never constructed in the matrix runner), `pruned_tree_dynamic` built twice per unit and never used, `--hdx-bins/--hdx-grid-size` no-ops, `_FittedACCEstimator` would crash | no | delete, and invert `test_runner_dead_weights.py` into "the dead code is gone and the live path is unchanged" |
| M-03 | CWD-relative paths (`manifest.txt`, `quantifier_index.csv`), output-name collisions | no | |
| ✅ P1-02 | results written only at task end | no | chunked launcher exists; make it the default |
| ✅ P1-03 | one exception kills the task loop | no | per-unit try/except + a `failed_unit` row |
| ✅ E-05 | record BLAS thread count in the sidecar | no | the measurement already exists (`thread_envelope.json`) |
| ✅ E-06 | declare ensemble-grid coverage in the sidecar | no | |
| P0-02, P0-03 | QFY/`run.py`/`run_lequa.py` importability | — | **not in this queue**: out of scope per R-STEP-1, see [scope.md](scope.md) |

✅ = landed (code + fails-before test + switch off by default).  `python -m leafem.fixes` prints the live status of every id; the table above is the plan, the registry is the fact.
> **W1 is closed** (2026-10-16): M-01, M-02, P1-02, P1-03, E-05, E-06 implemented; M-03 rejected
> with an enforced invariant.  Nothing in it moved a number — verified by re-running the frozen
> golden rung after each change (rows below) — and one of it made the runner 40% faster.

### W2 — metric & harness correctness (L3 re-run)

| ID | Fix | Numbers | Why it is not free |
|---|---|---|---|
| A-01 | NKLD: `tanh(exp(K_bit)/2)` → `tanh(K_nat/2)` | yes | every NKLD column, all 57 datasets |
| A-08 | AE: sum over classes → mean (quapy convention) | yes | rescales by K; RAE already meant |
| A-02 | `--impute-degen` must recompute RAE/NKLD too | yes | mixed pivots are uninterpretable |
| A-03 | stats: NaN hole poisons a whole `rankdata` row; NaN p prints "fail to reject"; k=2 raises | yes | the paper's ranks/p-values |
| A-04 | literal `nan` cells in LaTeX; label-uniqueness check | no (table text) | |
| A-05 | `cat_results.csv` re-ingested by the `*.csv` glob; dead exclusion mask; wrong-column `qeb` filter | yes | 354 MB of non-result rows in the input |
| D-02 | `synthetic_draw` truncation asymmetry (plan B-02) | yes | changes which units exist at extreme prevalences |
| P0-01 | sharding: derive the array size from the manifest, refuse overlap/gaps | yes | the only W2 item needing L4 |

### W3 — solver / pruner semantics (L2 + L3 re-run)

| ID | Fix | Numbers |
|---|---|---|
| S-01 | `converged` set correctly, warning only when it should fire | no |
| S-02 | test instances in val-unseen leaves: count them (and say so) instead of dropping from N | yes |
| S-03 | out-of-range labels: map or raise, never produce a uniform matrix | yes |
| D-01 | `get_xy` must derive classes from the data, not `range(n_classes)` | yes |
| C-01 | `ConditionNumberTree`: compare against the parent, use the real val split — **or delete the class** (it is unreachable from both runners; the paper's κ-Tree row cannot come from it) | no (unreachable) |
| C-02 | choose one QE-tree builder and make the name in the tables mean it | yes |

## Before/after comparison harness

One command, both sides, one diff table — the numbers-change notes below are generated by it,
not typed by hand:

```bash
sbatch --export=ALL,ARGS="before-after --dataset bike --seeds 4711 1337 42 --ratios 0 2 \
       --trees qeb qcqb --fixes A-01 --jobs 16" cluster/ladder.slurm
```

Run the rung twice — `--fixes` unset, then `--fixes <ids>` — and compare the two reports.  Two
cluster gotchas cost real time, so they are recorded here rather than rediscovered:

* SLURM's `--export=ALL,ARGS="…"` splits on **commas**, so `--fixes P1-02,P1-03` arrives as
  `--fixes P1-02` and the run dies in argparse.  Use the semicolon form, which `fixes._parse`
  accepts for exactly this reason: `--fixes P1-02;P1-03`.
* `scripts/ladder.py` calls `run_single_unit` in its workers; it does not run the runner's
  `main()`.  The task-level seams (P1-02's sink, E-05/E-06's sidecar) are therefore *not*
  exercised by a ladder run — they are exercised by `tests/unit/test_resilience.py` and by runs
  launched through `leafem.cli`/SLURM.  A green L1 with the fixes on proves number-neutrality,
  not that the flush path works; that is what the unit tests are for.

## Numbers-change log

| fix | rung | artefact | max &#124;Δ&#124; | direction | note |
|---|---|---|---|---|
| M-02 | L1 | 552 golden rows | **0.0** | — | prints only; `n_leaves_retained` bit-exact with and without (jobs 28513052 / 28513118) |
| M-01 | L1 | 552 golden rows | **0.0** | — | removed the second (dynamic) prune per unit, the "
 Platt-for-HDX LogisticRegression fit per tree×min_cal, `_FittedHDXEstimator`/`_FittedACCEstimator`/`
 hdx_estimate`/`build_score_histograms`, and the stale estimator menu.  Same command, same data: "
 **3:25 → 2:04 wall clock (−40%)**, identical rows and `n_leaves_retained` bit-exact — the dead code "
 was 40% of the runner's time.  (jobs 28513052 vs 28513579) |
| P1-02, P1-03, E-05, E-06 | L1 | 552 golden rows | **0.0** | — | the fixed run reproduces the frozen table exactly; these fixes can only *add* rows in a grid where a unit would have raised or a task would have been cancelled, and change no value |

## Two more cluster facts this run taught the hard way

**A big array starves the verification that is supposed to watch it.**  The 1,000-task L4 array
took the whole per-user CPU cap (`QOSMaxCpuPerUserLimit`) and the golden L1 job sat PENDING behind
it for an hour: the array was occupying the capacity that would have said whether the array was
producing correct numbers.  Fix, in order of preference: submit with a concurrency cap
(`--array=0-999%180`), or throttle mid-flight (`scontrol update JobId=<id> ArrayTaskThrottle=180`,
which leaves running tasks alone and only gates new ones), or raise the job's QOS if the cluster
grants one.  An unthrottled array is not "faster", it is a queue monopolising its own tests.

**Live run output must not be in `git add -A`'s way.**  The first attempt staged a task's
`.partial` file, and `finish_task()` renamed it out from under git between the stat and the copy
(`unable to stat … .partial`).  That is P1-02 working exactly as designed and the repository being
wrong to want the file: `results/raw/` and `manifests/` are now ignored, since both are
regenerable (`scripts/make_manifest.py`, the array itself) and neither is source.

## Cluster lessons from the paper-table comparison (2026-10-19)

* **A tool that prints `wrote <path>` did not necessarily write it.** Four `paper_tables.py`
  jobs reported per-cell results and a successful write and produced no files, because an edit to
  the path block had deleted the two lines that wrote the file. Now every write is followed by
  `is_file() and st_size > 0` and a `SystemExit`; the print reports the byte count the filesystem
  has. Related: `--json results/x.json` for two tables means one table per directory (E-07 again,
  in the tool that audits E-07).
* **`--output=logs/x_$tag_%j.out` expands `$tag_`, not `$tag`.** Bash stops at nothing but a
  non-word character, and `_` is a word character: the logs went to `logs/x_12345.out`, and the
  first read of them came back empty, which read as "the jobs did not run". Write `${tag}_%j`.
* **`groupby` on categorical keys and `pivot_table` default to `observed=False` in spirit.** With
  six categorical columns over 9M rows, an unobserved groupby is a cartesian product waiting to
  happen; `observed=True` is now explicit at every call site in `scripts/paper_tables.py`.
* **Anti-joins via `merge(..., indicator=True)` reset the index**, so the resulting boolean Series
  no longer indexes the frame it came from, and pandas 3.0 refuses it. A set of trial keys cannot
  desynchronise.
