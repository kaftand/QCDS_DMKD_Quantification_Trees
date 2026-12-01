# `tests/golden/` — L1 golden rows (plan R-STEP-5.2)

`L1_golden_units.csv` is **generated**, by

```bash
sbatch --export=ALL,ARGS="golden --raw-dir $LEAFEM_UPSTREAM/results/raw_2026-06-05 \
       --trees gini lr qeb qcqb --n 20 --jobs 16 --write" cluster/ladder.slurm
# or in-session, slower:
python scripts/ladder.py golden --raw-dir ../quantification_paper/results/raw_2026-06-05 \
       --trees gini lr qeb qcqb --n 20 --jobs 4 --write
```

and must never be hand-edited.  The `#` comment header records the source directory, the
unit list, the tolerance policy, `git_sha` and `env_hash` at generation time; if those do
not match your checkout, regenerate before trusting a failure.

`L1_golden_units.report.json` is the comparison that produced it: per column, whether the
replay was bit-exact, the max absolute difference (overall **and per estimator**), and how
many rows exceeded the tolerance.

## Which directory is the anchor, and why it is `raw`

`quantification_paper/results/raw/` (2026-06-13 06:45) — the directory the upstream
**working tree** produced, which is the state this repo ports.  It is the only pairing in
the whole tree with a closed loop: same code, same data, same environment, so a failure to
reproduce it means *our* port is wrong.  ([docs/provenance.md](../../docs/provenance.md) §2
proves that `raw_2026-06-05`, the paper's own directory, cannot serve this role: the commit
in force during that run cannot emit the `pacc`/`sld_ts` rows it contains.)

Pointing `--raw-dir` at `raw_2026-06-05` is still a useful experiment — it is how the
engine divergence was found — but it compares against rows no surviving code can make, and
the ladder will say so by failing with max |Δ AE| ≈ 1.9 on 90% of rows.  Aggregation-level
comparison against that directory is what `ladder.py aggregate` (L3) is for.

The file records the anchor in its own header, so a golden set generated against the wrong
directory is visible in the diff.

## How the golden file is meant to be used

* `LEAFEM_RUN_GOLDEN=1 python -m unittest tests.integration.test_l1_golden` replays the
  20 units and re-scores them against this file (nightly job; costs minutes of CPU).
* A Phase-2 PR that legitimately changes a number regenerates the file and the diff of
  `L1_golden_units.csv` becomes the reviewable statement of what changed — that diff is
  the artefact the plan's gate "no golden changes outside a PR that owns it" refers to.
* `n_leaves_retained` and the two prevalence columns are compared exactly; AE/RAE/NKLD use
  `ESTIMATOR_ATOL` (`kdey` gets 1e-4 because quapy's KDE bandwidth search moved between
  library builds — measured, see `docs/provenance.md` §4).  A loosened tolerance is always
  attributable to one named estimator, never global.
