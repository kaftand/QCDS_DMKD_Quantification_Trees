# LeafEM quantification experiments — code, data and results

## The study this reproduces — attribution

This repository ports much of its source from, and reproduces the tables of, the study below.
Please cite it, and this repository, together:

```bibtex
@article{schumacher2025comparative,
  author  = {Tobias Schumacher and Markus Strohmaier and Florian Lemmerich},
  title   = {A Comparative Evaluation of Quantification Methods},
  journal = {Journal of Machine Learning Research},
  year    = {2025},
  volume  = {26},
  number  = {55},
  pages   = {1--54},
  url     = {https://jmlr.org/papers/v26/21-0241.html},
}
```

Full text: <https://jmlr.org/papers/v26/21-0241.html> — code and data:
<https://github.com/tobiasschumacher/quantification_paper>

**Their raw results and their prepared data are not redistributed here.**  The golden tier that
needs their raw directory skips when it is absent (`bash ci.sh` runs everything else), and every
collection under `data/` is rebuilt from its own public source by that directory's `prep.py` and
verified against `results/data_checksums.sha256`.  `data/reference/schumacher_datasets.tex` is a
verbatim transcription of their dataset table (D, non-categorical columns, N, L for the 40
collections they evaluated) and is treated here as the authority for which rows of
`paper/tables/datasets_summary.tex` carry their dagger; `paper/tables/source_ae_binary.tex` and
`source_ae_multiclass.tex` are transcriptions of their printed AE tables, kept beside our own
rather than merged into them.  If you redistribute anything downstream of that study, check the
licence in their repository first.

## Two things, two downloads

Everything needed to regenerate every number, table and figure of the paper, in two parts, because
they are two different things.

**The repository** — code, prepared matrices, paper artefacts — verifies itself without anything
else.  One command:

```bash
uv sync                    # builds .venv from uv.lock: python 3.13 and the pins in pyproject.toml
bash ci.sh                 # test suite, data checksums, LFS integrity, markdown, reproduce.py --verify-only
```

**The measurements** — `results/raw/`, 8 experiment arms, 32,329 chunk files (32,365 files
counting the sidecars), 1.29 GB (2.6 GB on disk: they are mostly small files) — are in no commit of
this history, and never were: result rows are not what a repository of code should carry.  They ride
in the deposit tarball released beside this repository, which also carries every tracked file with
the LFS matrices resolved.  To regenerate the tables, mount the measurements into
a clone first:

```bash
tar -xzf release_upload.tar.gz --strip-components=1 \
    'leafem-quantification-reproduction/results/raw' \
    'leafem-quantification-reproduction/MANIFEST.raw.sha256'
sha256sum -c MANIFEST.raw.sha256               # 32,365 payload files, every one
.venv/bin/python reproduce.py                  # then the pipeline, and the seals, end to end
```

A `reproduce.py` run without `results/raw/` stops with these instructions rather than a traceback or
a quiet skip; `--verify-only` and the test suite pass on the bare clone.

Clone with git-lfs available (`git lfs install`, patterns in `.gitattributes`): the prepared matrices
are LFS objects, and two of them are too large for GitHub to accept as plain git blobs at all.  Get
the clone without git-lfs and the first stage below stops and says so, rather than letting the
dataset-backed tests fail on 133-byte pointer files.  Everything else the repository tracks — code,
configs, paper artefacts — is ordinary git, and no file in its history is larger than a few megabytes.

## From a clean machine, in order

The three archives this release ships are `leafem-reproduction-main.bundle` (the git history),
`leafem-reproduction-lfs-objects.tar.gz` (the 107 prepared matrices, 650 MB of LFS objects) and
`release_upload.tar.gz` (every tracked file with LFS resolved, plus the measurements).  With no
network and no LFS server:

```bash
git clone leafem-reproduction-main.bundle repo && cd repo && git checkout main
git lfs install --local
mkdir -p .git/lfs                                  # a clone whose smudge never ran has no lfs dir yet
tar -xzf ../leafem-reproduction-lfs-objects.tar.gz -C .git/lfs
git lfs checkout                                   # 107 matrices, restored offline
uv sync                                            # or: python -m unittest discover -s tests -t .
bash ci.sh
tar -xzf ../release_upload.tar.gz --strip-components=1 \
    'leafem-quantification-reproduction/results/raw' \
    'leafem-quantification-reproduction/MANIFEST.raw.sha256'
sha256sum -c MANIFEST.raw.sha256
.venv/bin/python reproduce.py
```

The last command takes the pipeline through its eight stages and finishes by hashing every presented
artefact against `paper/HASHES.txt`, so the last line it prints is either "every table cell, rank,
critical difference and figure in the paper came out of this checkout" or a list of what differs.
About twenty-five minutes on one core, no GPU, no network (measured on the build machine: cells 258 s,
tables 160 s, per-tree 20 s, figures 100 s, panels 620 s, audits 11 s).

## Which arm produced which column

Every cell of every table is read out of the eight arms under `results/raw/` by
`scripts/build_merged_paper_tables.py`, which joins them per column.  No table prints an average
across arms — a column comes from one named arm:

| column of `paper/tables/ae_*.tex` | the rows come from | notes |
|---|---|---|
| ACC, HDy, Leaf EM, PACC, SLD, SLD (TS) — the paper-side tables | `results/raw/paper_val40_2026-11-12` | QuaPy 0.2.0; the arm also emitted a KDEy column, fixed at bandwidth 0.05 — it is **not** the KDEy column that ships |
| **KDEy — the paper-side tables** | `results/raw/paper_val40_bwapp_2026-11-13` | the bandwidth-selected arm: one KDEy column whose bandwidth is chosen per experiment (bagging-MAE selection), joined one-to-one against the fixed arm or the build aborts |
| MS and EDy — the paper-side tables | `results/raw/msdysedy_paper_val40_full_2026-11-29` (binary MS+EDy), `msdysedy_paper_mc_val40_full_2026-11-29` (multiclass EDy) | QuaPy 0.2.3; the 0.2.3 arms may emit ms/dys/edy only (their own `VERSION_SPLIT.md` is the law, asserted at read time); DyS rows are dropped — the author left DyS out of the paper |
| the same columns, quapy-side tables | `qp_prevented_val40_2026-11-11`, `qp_val40_bwapp_2026-11-13`, `msdysedy_qp_val40_full_2026-11-29`, `msdysedy_qp_mc_val40_full_2026-11-29` | same roles, datasets from the QuaPy registry (LEAFEM_INCLUDE_QUAPY=1) |
| merged tables and CD diagrams | paper-side + quapy-side rows of the same estimator, per column | |

MS and EDy were measured under QuaPy 0.2.3 while HDy and KDEy come from the published 0.2.0 arms;
the drift between those two library versions is quantified in each 0.2.3 arm's own
`VERSION_SPLIT.md`, inside the payload.  The *direction* of every EDy claim is outside that drift;
the *size* of margins is not.  Median Sweep is binary-only in QuaPy, so the multiclass table has 7
algorithms and the binary one 9.

The other raw directories of the working tree are not here: exploratory fleets, single-flag probes
and superseded variants — twenty-two of them, none of which feeds a table, figure, rank or claim in
the paper.  Among the ones a reader might ask for by name: the DyS and DyS-bin-selection arms (their
estimator ships in `src/leafem/experiment/dys_bins.py`, but no shipped table reads a DyS cell), the
60/25-vs-60/40 calibration-split probe pair (recorded in `configs/protocol.toml` without their rows,
because the 0.35 figure that file quotes was measured against them), and the source study's own two
result directories, which stay in their repository.

## The recipe, and the flag no record carries

`configs/experiment.toml` carries the *design* (seeds, ratios, prevalence grids, measures) and was
generated from the source study's `data/data_index.csv`; `configs/protocol.toml` carries the
*estimator recipe* each arm actually ran under, which the runner does **not** default to:
`--trees gini qcqb qeb`, `--min-calibration-samples 5`, `--val-fraction 0.40`,
`--qe-weighting inverse_train_prevalence`, `--qe-min-calibration-support 5`.  Replaying four units of
a shipped arm with the runner's own defaults instead — `--val-fraction 0.25`, no QE flags — leaves
`true_prevalence` bit-exact and moves everything else: max |Δ n_leaves| = 165, max |Δ AE| = 0.351,
160 of 168 rows outside tolerance.  Nothing crashes; the numbers are simply not the shipped ones.
That is why `scripts/ladder.py golden` refuses to replay a shipped arm without this recipe.

```bash
.venv/bin/python scripts/protocol.py arms
.venv/bin/python scripts/protocol.py command --arm paper_val40_bwapp_2026-11-13   # exact argv + env
.venv/bin/python scripts/protocol.py show    --arm paper_val40_2026-11-12         # every value, with its source
```

Every value in `protocol.toml` names the file it was read from — an arm's `arm_params.json`, its
`run_manifest.json`, its `OWNER` — and `tests/unit/test_protocol_agrees_with_arms.py` re-parses those
files and fails on drift.  One value cannot be recovered that way: `--em-alpha 1` was passed by the
launcher as a shell default (`${EM_ALPHA:-1}`), so it appears in no arm's records; it equals the
runner's default and is recorded anyway, because a recipe that omits it is a recipe that silently
changes if that default ever moves.  Two other things belong to the environment rather than to the
recipe and are therefore *not* in `protocol.toml`: the BLAS thread pins (`OMP_NUM_THREADS=1
OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1` — they move the last decimals of a solve, not the
estimate, which is what `scripts/thread_probe.py` measured and `results/thread_envelope.json`
records as per-estimator tolerances), and `LEAFEM_INCLUDE_QUAPY`, which decides which *datasets*
exist, not what a tree does.  `scripts/protocol.py command` prints both as part of the block, so a
re-run started by hand cannot silently lose them.  `configs/protocol.toml` also records an open
disagreement inside the bandwidth arm — its sidecar prose says a bag pool of 1000 where the code
that ran used its default 2000 — as a finding, not as a recipe.

## What is known to be wrong, and where that is written down

Phase 1 freezes *semantics*, including the behaviour the published tables were produced with.  The
register is code, not prose: `src/leafem/fixes.py` holds one entry per finding — its id, what is
frozen, whether a fix is implemented or rejected, which `LEAFEM_FIXES` switch would own it, and the
test that locks it:

```bash
.venv/bin/python -c "from leafem.fixes import REGISTRY;\
print('\n'.join(f'{k}  {v[\"title\"][:80]}' for k, v in REGISTRY.items()))"
```

The three that change how a number should be read, before you read any table:

* **A-08** — `ae()` *sums* over classes where QuaPy and QuantIFy average, so the AE column is exactly
  K× the standard one: equal in binary, doubled in 3-class, tripled in 4-class.  Multiclass AE cells
  are not comparable with binary AE cells inside these tables, and none of them are comparable with
  published AE figures.  RAE and NKLD normalise and are unaffected.
* **A-01** — `nkld()` exponentiates a base-2 (bits) divergence with `exp` (nats), so an NKLD column
  here is internally consistent and not comparable with a literature NKLD.
* **C-01/C-02** — `ConditionNumberTree`, the KNN-κ surrogate, is exported and called by no runner, so
  no KNN-κ number in the paper comes from this code; and the QE split criterion exists in two
  runnable states that differ by up to 4× in retained leaves on identical data and seed.  Which
  state produced a row is answered per file by `src/leafem/PORT_MANIFEST.json`, not by memory.

A frozen entry is not a claim that the behaviour is right — it is a claim that a named test will
notice when it changes.  Where an entry says `rejected`, the reason is in its title.

## Layout

| path | what it is |
|---|---|
| `reproduce.py` | the single entry point; its docstring lists the eight stages and what each asserts |
| `src/leafem/` | the method: tree builders, pruning, transfer matrices, the CCsEM solver, metrics, aggregation, the frozen Friedman/Nemenyi statistics — and `fixes.py`, the register above |
| `src/leafem/PORT_MANIFEST.json` | per ported file: the source file it came from, the declared rewrites applied, and the sha256 of what is on disk |
| `scripts/` | the pipeline the paper's artefacts come from, run in order by `reproduce.py`; each file's docstring says what it guarantees |
| `configs/` | `experiment.toml` + `datasets.toml` (the design, generated from the source study), `protocol.toml` (the per-arm recipe above) |
| `manifests/` | the design-unit lists the arm launchers consume, named per arm by `configs/protocol.toml` |
| `data/` | one `prep.py` per collection plus the dataset registries; `results/data_checksums.sha256` verifies what they produce; `data/reference/` holds the source study's transcribed dataset table |
| `results/raw/` | the 8 arms, byte for byte — arrives with the deposit archive, is in no commit, and mounts here for table regeneration |
| `results/data_checksums.sha256`, `results/thread_envelope.json` | the dataset checksum registry, and the measured per-estimator tolerance policy |
| `paper/tables`, `paper/figures` | the 75 presented artefacts, one sealed hash each, regenerated by `reproduce.py` and sealed in `paper/HASHES.txt` |
| `paper/README.md` | how the published tables were transcribed, and what makes one of their cells a cell |
| `tests/` | unit, golden and integration tests against the frozen semantics; `tests/golden/README.md` explains the golden tier |
| `ci.sh` | the one command that runs the whole suite plus the integrity checks below |

## What the pipeline guarantees

Each stage asserts rather than assumes.  The cells stage re-derives the published recipe (60/40 split
of the training pool, at least 5 calibration samples per class on both sides of every split
considered, own-tree retention exclusion, inverse-prevalence-weighted trees) and aborts if the
bandwidth-selected KDEy arm does not join the fixed arm one-to-one, or if a QuaPy-0.2.3 arm ever
emitted an HDy or KDEy row.  The per-tree tables must be cell-for-cell slices of the combined table
they come from.  Ranks and critical differences are recomputed from the same cells by frozen code,
including the tie handling that a naive re-derivation gets wrong.  The panels are drawn twice, by the
frozen analysis code and by the paper-style renderer, and their line coordinates are compared.  Every
presented artefact is then hashed twice — raw, and with the PDF date stamps removed — so a re-run on
another day is not reported as a mismatch.  Where a guarantee does not hold, `src/leafem/fixes.py`
says so.

## What this deposit deliberately leaves out

* The measurement rows ride in the tarball only; `git log --all --oneline -- results/raw` is empty,
  by design and permanently.
* `docs/` and `cluster/` are not part of the deposit.  What a reader needs from them is folded into
  this README (recipe, tolerances, register, arm-to-column map) and into `configs/protocol.toml`;
  the launchers that submitted the arms are not here, and their commands are reproduced instead by
  `scripts/protocol.py command`, which is derived from the same records.
* Development-phase comparison reports (a variant arm against the frozen baseline, appendix rank
  tables, a run registry, a CI guide) are not here either.  Nothing in the pipeline reads them; they
  described the working process, not the numbers.  `ci.sh` therefore checks the markdown that *does*
  ship.
* The working repository's own CI additionally diffs the port against the source study's tree and
  re-runs the golden ladder against their raw results; those steps need a tree this release does not
  and must not contain, so `ci.sh` runs everything that does not.

## Getting the matrices

The 107 `data/<dataset>/dta.pkl` files are Git LFS objects; everything else in this repository is
ordinary git.  Pushing it to a remote:

```bash
git lfs install
git remote add origin <your-remote>
git push -u origin main                     # no file in the history exceeds 100 MB any more
git lfs push --all origin main              # 650 MB of objects; check your LFS storage quota first
```

With no server at all, use the two archives above.  A clone made without the git-lfs client has
133-byte pointer files where the matrices should be, and `reproduce.py`'s first stage stops there
and says so rather than letting the dataset tests fail for the wrong reason.

## Getting the measurements

The two manifests divide the checksums honestly: `MANIFEST.sha256` hashes exactly the tracked
content — its paths are `git ls-files` minus the manifest itself, and `sha256sum -c` passes in a
clone — while `MANIFEST.raw.sha256` belongs to the tarball and hashes the payload that no commit
holds.  Nothing in the repository hashes a file the repository does not contain.  Each arm keeps a
`failed_chunks.log` inside the payload, recording the array tasks that did not complete; the tables
are built from the rows that did, and `reproduce.py` reports how many cells each column is missing.

One asymmetry to expect: `sha256sum -c MANIFEST.sha256` passes in a clone, and fails on 25 figure
PDFs after you run `reproduce.py`, because a re-drawn PDF carries a new creation date while its
drawing is the same.  `python reproduce.py --verify-only` is the check that survives that: it stores
each presented artefact twice, raw and with the date stamps removed, and accepts a match on either.
Of the 75 presented artefacts, the 50 tables and CSVs come back byte-identical on another machine;
the 25 PDFs come back identical except for that date.

A naming mismatch to expect, when a measurement record cites a report.  The four QuaPy-0.2.3 arms'
`results/raw/*/VERSION_SPLIT.md` name their drift evidence by the working-directory path it had where
those records were written, and the payload is quoted bytes — sealed by `MANIFEST.raw.sha256`, in no
commit, never rewritten — so that citation cannot be corrected at its end.  The three reports it names
ship here, under `results/provenance/`, with their filenames kept:
`results/provenance/quapy023_driftgate_2026-11-29/REPORT.md`, the `driftgate_report.md` beside it, and
`results/provenance/quapy023_drift_2026-11-29/report.md`.  A sealed record that cites one of those
reports under its working path is citing one of these three files; each carries a note at its top
saying which citation it answers, and their measured numbers are unchanged from the gate that wrote
them.

## Regenerating the things that are locked

| locked | how it is made again |
|---|---|
| `paper/HASHES.txt` (75 artefacts) | `python reproduce.py --seal` |
| `paper/tables/*.tex`, `*.csv` | `python reproduce.py --stage cells,tables,per_tree` |
| `results/data_checksums.sha256` | `python scripts/checksums.py write` (then `check`) |
| `results/env_lock.json` | `python scripts/checksums.py env` — the env hash and package versions actually in use |
| `configs/experiment.toml`, `configs/datasets.toml` | `python scripts/gen_configs.py --upstream <source-study tree>` (`--check` to verify without writing) |
| `tests/golden/L1_golden_units.csv` | `python scripts/ladder.py golden --raw-dir <anchor> --n 20 --write` — see `tests/golden/README.md` |
| `manifests/*.txt` (the design-unit lists `configs/protocol.toml` names per arm) | `python scripts/make_manifest.py --out manifests/<name>.txt [--dry-run]` — enumerates the design from `leafem.config` plus each collection's class count read back from its own matrix, and prints the holes instead of omitting them |
| the published tables vs a run | `python scripts/paper_tables.py extract` then `check-all --raw-dir <arm>` |

## Reproducing from the datasets instead

`reproduce.py --from-datasets` explains the two extra steps and then refuses to run them, because
they are cluster-scale: fetch and verify the collections, then re-run the eight arms (~7 million
experiment rows, CPU-days).  The arms are not worth re-running to check a table — the `results/raw/`
inside the deposit tarball is the same bytes the paper was measured on and the same bytes
`MANIFEST.raw.sha256` checksums.  Every collection is rebuilt from its own public source by
`data/<dataset>/prep.py` and checked against `results/data_checksums.sha256`; the eight arms launch
at the recipe `scripts/protocol.py command --arm <name>` prints for each one, through
`scripts/run_quapy023_arms.py` for the four QuaPy-0.2.3 arms and the frozen runner for the rest.
Then re-run `reproduce.py` without the flag to rebuild the presentation layer on top.
