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

Everything needed to regenerate every number, table and figure of the paper, in two parts, because
they are two different things.

**The repository** — code, prepared matrices, docs, paper artefacts — verifies itself without
anything else.  One command:

```bash
uv sync                    # builds .venv from uv.lock, python 3.13, the pins in pyproject.toml
bash ci.sh                 # test suite, checksum registry, LFS integrity, reproduce.py --verify-only
```

**The measurements** — `results/raw/`, 8 experiment arms, 32,329 chunk files — are not in
any commit of this history, and never were: 1.3 GB of result rows is not what a repository of
code should carry.  They ride in the plain deposit tarball released beside this repository, which
also carries every tracked file with the LFS matrices resolved.  To regenerate the tables, mount the
measurements into a clone first:

```bash
tar -xzf leafem-quantification-reproduction.tar.gz --strip-components=1 \
    'leafem-quantification-reproduction/results/raw' \
    'leafem-quantification-reproduction/MANIFEST.raw.sha256'
sha256sum -c MANIFEST.raw.sha256               # every row file, checksummed
.venv/bin/python reproduce.py                  # then the pipeline, and the seals, end to end
```

A `reproduce.py` run without `results/raw/` stops with these instructions rather than a traceback or
a quiet skip; `--verify-only` and the test suite pass on the bare clone.

Clone with git-lfs available (`git lfs install`, patterns in `.gitattributes`): the prepared matrices
are LFS objects, and two of them are too large for GitHub to accept as plain git blobs at all.  Get the
clone without git-lfs and the first stage below stops and says so, rather than letting twelve tests fail
on 133-byte pointer files.  Everything the repository does track — code, datasets, docs, paper
artefacts — is ordinary git, and no file in its history is larger than a few megabytes.

The full run takes the pipeline through seven stages and finishes by hashing every artefact under
`paper/` against `paper/HASHES.txt`, so the last line it prints is either "every table cell, rank,
critical difference and figure in the paper came out of this checkout" or a list of what differs.
About twenty-five minutes on one core, no GPU, no network (measured on the build machine: cells 258 s,
tables 160 s, figures 100 s, panels 620 s, audits 11 s).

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

The recipe each arm ran under — not the runner defaults, which reproduce the design but not the
numbers — is recorded per arm in `configs/protocol.toml` and replayed by `scripts/protocol.py`:

```bash
.venv/bin/python scripts/protocol.py command --arm paper_val40_bwapp_2026-11-13
```

MS and EDy were measured under QuaPy 0.2.3 while HDy and KDEy come from the published 0.2.0 arms;
the drift between those versions is quantified in the shipped arms' `VERSION_SPLIT.md` and recorded
in `docs/errata.md`.  The direction of every EDy claim is outside that drift; the size of margins
is not.  Median Sweep is binary-only in QuaPy, so the multiclass table has 7 algorithms and the
binary one 9.

## Layout

| path | what it is |
|---|---|
| `reproduce.py` | the single entry point; its docstring lists the seven stages and what each asserts |
| `src/leafem/` | the method: tree builders, pruning, transfer matrices, the CCsEM solver, metrics, aggregation and the frozen Friedman/Nemenyi statistics |
| `scripts/` | the pipeline the paper's artefacts come from, run in order by `reproduce.py`; the per-file docstrings say what each one guarantees |
| `configs/` | the experiment design as data (`experiment.toml`, `datasets.toml`), the per-arm recipes (`protocol.toml`), the frozen design-unit manifest (`envelope_units.txt`) |
| `data/` | one `prep.py` per collection plus the dataset registries; `results/data_checksums.sha256` verifies what they produce; `data/reference/` holds the source study's transcribed dataset table |
| `results/raw/` | the 8 arms, byte for byte (516 MB for the largest alone) — arrives with the deposit archive, is in no commit, and mounts here for table regeneration |
| `results/*.md`, `results/*.csv` | earlier-phase comparison reports kept because the test suite (`test_md_tables_wellformed.py`) asserts their table shape; no presented number reads them |
| `docs/errata.md`, `docs/provenance.md`, `docs/phase2.md`, `docs/scope.md` | what is known-wrong and where the numbers came from — pinned where it matters by the test suite itself (e.g. `test_paths_are_explicit.py` reads `docs/errata.md`) |
| `configs/protocol.toml`, `scripts/protocol.py` | the estimator recipe each arm ran under, and the tool that prints any arm's exact command line |
| `cluster/` | how the arms themselves were run on SLURM (`env.sh`, `run_units.slurm`, `run_arm_fleet.sh`, the ladder's `ladder.slurm`); each shipped arm's own `OWNER` file and `run_manifest.json` in the deposit archive record the commands verbatim |
| `manifests/` | the design-unit lists the arm launchers consume, named per arm by `configs/protocol.toml` |
| `paper/tables`, `paper/figures` | the 75 presented artefacts, one sealed hash each, regenerated by `reproduce.py` and sealed in `paper/HASHES.txt` |
| `tests/` | unit, golden and integration tests against the frozen semantics |
| `ci.sh` | the one command that runs the whole suite plus the integrity checks below |

## What the pipeline guarantees

Each stage asserts rather than assumes.  The cells stage re-derives the published recipe (60/40 split of
the training pool, at least 5 calibration samples per class on both sides of every split considered,
own-tree retention exclusion, inverse-prevalence-weighted trees) and aborts if the bandwidth-selected
KDEy arm does not join the fixed arm one-to-one, or if a QuaPy-0.2.3 arm ever emitted an HDy or KDEy
row.  The per-tree tables must be cell-for-cell slices of the combined table they come from.  The panels
are drawn twice, by the frozen analysis code and by the paper-style renderer, and their line coordinates
are compared.  `docs/errata.md` records where a guarantee does not hold.

## What this deposit deliberately leaves out

- The measurement rows ride in the tarball only (see "Getting the measurements"); `git log --all
  --oneline -- results/raw` is empty, by design and permanently.  Twenty-two other raw result
  directories from the working tree — exploratory fleets, probes, superseded variants — are in
  neither the repository nor the tarball: none feeds a table, figure, rank or claim in the paper.
- `results/raw/` in your checkout may contain the eight shipped arms; nothing else does.  Each arm
  keeps a `failed_chunks.log` recording the array tasks that did not complete, inside the payload.
- The working repository's own CI additionally diffs the port against the source study's tree and
  re-runs the golden ladder against their raw results; those steps need a tree this release does
  not and must not contain, so `ci.sh` runs everything that does not.

## Getting the matrices

The 107 `data/<dataset>/dta.pkl` files are Git LFS objects; everything else in this repository is
ordinary git.  Pushing it to a remote:

```bash
git lfs install
git remote add origin <your-remote>
git push -u origin main                     # no file in the history exceeds 100 MB any more
git lfs push --all origin main              # 677 MB of objects; check your LFS storage quota first
```

Or, with no server at all, from the two archives that come with this release:

```bash
git clone leafem-reproduction-main.bundle repo && cd repo && git checkout main
git lfs install --local
mkdir -p .git/lfs                                # a clone whose smudge never ran has no lfs dir yet
tar -xzf leafem-reproduction-lfs-objects.tar.gz -C .git/lfs
git lfs checkout                                 # 107 files, 677 MB, restored offline
```

Those two archives restore the repository — everything it tracks, nothing it doesn't.  The
measurements for a full regeneration come from the third one, the deposit tarball, below.

A clone made without the git-lfs client has 133-byte pointer files where the matrices should be, and
`reproduce.py`'s first stage stops there and says so rather than letting twelve dataset tests fail for
the wrong reason.

## Getting the measurements

The 32,329 result rows under `results/raw/` (8 arms, 1.3 GB) are in no commit of this
repository — `git log --all --oneline -- results/raw` is empty, by design and permanently: the
measurements were a 1.3 GB layer of the old history and the release was rebuilt so that no revision
ever carried one.  They arrive in the deposit tarball that this release ships beside the repository,
`release_upload.tar.gz` in the deposit record — which also carries every tracked file with the LFS
matrices resolved, so extracting it alone gives a complete, runnable copy with no git and no LFS
server.  To mount the measurements into a clone — the exact instruction `reproduce.py` prints when
they are missing:

```bash
tar -xzf leafem-quantification-reproduction.tar.gz --strip-components=1 \
    'leafem-quantification-reproduction/results/raw' \
    'leafem-quantification-reproduction/MANIFEST.raw.sha256'
sha256sum -c MANIFEST.raw.sha256      # 32,363 payload files, every one
.venv/bin/python reproduce.py         # then every table, figure and seal, end to end
```

The two manifests divide the checksums honestly: `MANIFEST.sha256` hashes exactly the tracked
content — its paths are `git ls-files` minus the manifest itself, and `sha256sum -c` passes in a
clone — while `MANIFEST.raw.sha256` belongs to the tarball and hashes the payload that no commit
holds.  Nothing in the repository hashes a file the repository does not contain.

## Reproducing from the datasets instead

`reproduce.py --from-datasets` explains the two extra steps (fetch and verify the collections, then
re-run the eight arms on the cluster).  The arms are ~7 million experiment rows and are not worth
re-running to check a table: the `results/raw/` inside the deposit tarball is the same bytes the
paper was measured on, and the same bytes `MANIFEST.raw.sha256` checksums.  Every collection is
rebuilt from its own public source by `data/<dataset>/prep.py` and checked against
`results/data_checksums.sha256`; the eight arms launch through `cluster/run_arm_fleet.sh` and
`scripts/run_quapy023_arms.py` at the recipe `scripts/protocol.py` prints for each one.
