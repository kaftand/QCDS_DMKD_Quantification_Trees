# CI — what runs, where, and what a green light means

`scripts/ci.sh` is the single entry point; it is deliberately ordered cheapest-first so a
broken port fails in seconds rather than after a grid run:

| step | what it proves | costs |
|---|---|---|
| `port_engine.py --check` | no ported file drifted from upstream + its declared rewrites | seconds |
| `gen_configs.py --check` | `configs/*.toml` still equal upstream's `config.py` literals | seconds |
| `checksums.py check` | the 57 `dta.pkl` on disk are the ones the registry was built from | ~1 min |
| `unittest discover tests` | **L0**: the frozen engine's own 70+14 tests plus every T-* contract in this repo (165 tests) | ~40 s |
| `ladder.py golden` (opt-in) | **L1**: 20 units replayed against `results/raw`, the directory the ported code produced | minutes |
| `test_protocol_agrees_with_arms.py` (in L0) | `configs/protocol.toml` still says what the arms' own `arm_params.json` / `OWNER` / CSVs say — the estimator recipe is under test, not in a comment | seconds |

```bash
scripts/ci.sh                                  # L0 + integrity
LEAFEM_RUN_GOLDEN=1 scripts/ci.sh              # + L1
LEAFEM_RAW_DIR=/path/to/raw LEAFEM_GOLDEN_N=5 scripts/ci.sh
```

## Why not GitHub Actions

The environment this reproduces is not portable: the interpreter is the upstream conda
build (that is deliberate — it is what fixes libm and the wheel ABI, see
[provenance.md](provenance.md) §5), the data is 449 MB of pickles on a GPFS mount, and L1
has to read the upstream `results/` directory.  A hosted runner could run L0 only, and L0
is 40 seconds of the thing that matters.

So "CI runs L0 + L1 nightly" (plan §6, Phase-1 exit criterion) is a SLURM job:

```bash
cluster/ci_start.sh            # self-resubmitting chain, 24 h apart
cluster/ci_start.sh "now+5m"   # watch it work once
cluster/ci_stop.sh
sacct -n -X -u $USER -n leafem-ci --format=JobName,Submit,Start,End,State,ExitCode | tail
```

The chain resubmits itself rather than depending on a login-node cron, so the history lives
in `sacct` under one job name and there is exactly one artefact to look at.

## The recipe gate: why L1 refuses instead of running

`configs/experiment.toml` is the design — seeds, ratios, prevalence grids — and `gen_configs.py
--check` keeps it equal to upstream.  It says nothing about how a tree was grown or how a
prevalence was estimated, and the runner's own defaults are **not** what the shipped arms used:
they are `--val-fraction 0.25`, `--trees qeb qcqb`, `--min-calibration-samples 1 5`,
`--qe-weighting none`, and `LEAFEM_TREE_CRITERION` unset.  Replaying
`results/raw/paper_val40_2026-11-12` with those defaults gives max |ΔAE| = 0.35 over 168 rows
while `true_prevalence` stays bit-exact — the same 168 design cells, estimated differently, and
nothing in the pipeline notices.  Two things keep that from being a silent failure:

* **`configs/protocol.toml`** records the recipe as data, one comment per value naming the arm
  and file it was read from, and is pinned against those files by an L0 test.  Perturb
  `val_fraction` and the suite fails (`test_perturbation_is_caught`).
* **`scripts/ladder.py golden` resolves the arm behind `--raw-dir` and refuses (exit 2) rather
  than computing** when the protocol is missing, when the directory names no arm it knows, or
  when a caller flag contradicts the arm's recipe.  The two upstream directories it is anchored
  on genuinely ran with the defaults, so they are described that way (`recipe =
  "runner_defaults"`) and the nightly job needs no new flags.

```bash
python scripts/protocol.py arms                                     # what exists, and what it emits
python scripts/protocol.py show     --arm paper_val40_2026-11-12    # recipe vs runner default, per value
python scripts/protocol.py command  --arm paper_val40_2026-11-12    # the exact argv + environment
python scripts/protocol.py check    --arm paper_val40_2026-11-12 --val-fraction 0.25   # exit 2
```

## Tolerances on a machine that has no envelope

L1's per-estimator budgets come from `results/thread_envelope.json` (see
[provenance.md](provenance.md) §4).  If that file is absent the ladder falls back to the
hand-picked `ESTIMATOR_ATOL` — **stricter**, not looser, so a checkout without it can fail on
a `kdey` row that the cluster accepts.  The fix is to measure, not to pass an epsilon:

```bash
sbatch --export=ALL,ARGS="--units-file configs/envelope_units.txt --threads 1 2" \
       cluster/thread_envelope.slurm        # ~4 min on 16 cpus
```

## What a green L1 does *not* mean

It means the port reproduces the run its own code state produced.  It does **not** mean the
paper's per-unit rows were regenerated — no surviving state can do that
([provenance.md](provenance.md) §2, errata **E-04**).  The paper's tables are checked one
layer up, by L3 (`sbatch cluster/aggregate.slurm`), which is not in the nightly job because
it costs an hour and cannot regress without the aggregation port changing.
