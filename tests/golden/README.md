# `tests/golden/` — L1 golden rows

`L1_golden_units.csv` is **generated**, never hand-edited:

```bash
python scripts/ladder.py golden \
       --raw-dir <the source study's results/raw> \
       --trees qeb qcqb --n 20 --jobs 4 --write
```

**That command cannot be run from this deposit alone.**  `--raw-dir` names the frozen directory
whose rows are being replayed, and the anchor this file was cut from belongs to the source study
(<https://github.com/tobiasschumacher/quantification_paper>); it is not redistributed here, so the
argument is a path only a reader who has cloned that study can supply.  Nothing in the rest of the
suite needs it: `tests/integration/test_l1_golden.py` re-scores the 20 units against **this file**,
which is why the file is committed.  Getting the anchor right matters because it is the only
argument a reader has to check — a golden set cut against the wrong directory reproduces nothing
and looks exactly like a broken port.  The `#` comment header of the CSV records the anchor by
name, the unit list, the tolerance policy, `git_sha` and `env_hash` at generation time; if those do
not match your checkout, regenerate before trusting a failure.

`L1_golden_units.report.json` is the comparison that produced it: per column, whether the
replay was bit-exact, the max absolute difference (overall **and per estimator**), and how
many rows exceeded the tolerance.  Both files are committed precisely so that a failure can
be read without re-running anything.

## Which directory is the anchor, and why it is the source study's `raw/`

The anchor is `raw` (2026-06-13) — the results directory the source study's **working tree**
produced, which is the state this repository ports.  It is recorded in
`configs/protocol.toml` as `[arms.raw_upstream_2026_06_13]`, by name and not by path: those rows
are the source study's, this deposit does not redistribute them, and no script here opens them.
It is the only pairing available with a closed loop: same code, same data, same environment, so
failing to reproduce it means *our* port is wrong rather than *their* run.

Its sibling `raw_2026-06-05` — the paper's own directory — cannot serve this role, and the reason
is recorded as issue E-04 in `src/leafem/fixes.py`: no revision of this tree that could have been
in force during that run emits the `pacc` and `sld_ts` rows the directory contains.  Pointing
`--raw-dir` at it is still a useful experiment for someone holding the source study's results (it
is how the engine divergence was found) but it compares against rows no surviving code can make,
and the ladder says so by failing with max |Δ AE| ≈ 1.9 on ~90% of rows.  Against that directory,
comparison is meaningful only at aggregation level — `python scripts/ladder.py aggregate` — which
is what the `[arms.raw_2026_06_05_upstream]` entry of `configs/protocol.toml` is marked
`role = "L3 anchor only"` for.

## How the golden file is meant to be used

* `LEAFEM_RUN_GOLDEN=1 python -m unittest tests.integration.test_l1_golden` replays the 20
  units and re-scores them against this file.  It is opt-in because it costs minutes of CPU.
  `ci.sh` does not run it — the deposit's entry point checks the repository, not a replay
  against rows it does not carry — which is what a nightly job is for.
* A change that legitimately moves a number regenerates the file, and the diff of
  `L1_golden_units.csv` is then the reviewable statement of what changed.  Regenerating is
  the mechanism; the reason it works is that the file records its own anchor and recipe.
* `n_leaves_retained` and the two prevalence columns are compared **exactly**; AE/RAE/NKLD
  use `ESTIMATOR_ATOL`, in which `kdey` gets 1e-4 rather than 1e-10 because quapy's KDE
  bandwidth search moved between library builds.  The tolerance comes per estimator from
  `results/thread_envelope.json`, so a loosened tolerance is always attributable to one
  named estimator, never global — and never to "floating point".
