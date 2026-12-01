# LeafEM quantification experiments — code, data and results

## Source of the code

This repository reproduces, and ports much of its source from, the study it evaluates.
Please cite:

```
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

Full text: https://jmlr.org/papers/v26/21-0241.html - code: https://github.com/tobiasschumacher/quantification_paper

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

## The study this builds on

The protocol below is a port and an extension of the JMLR comparison of quantification methods:

> Tobias Schumacher, Markus Strohmaier, Florian Lemmerich. **A Comparative Evaluation of Quantification
> Methods.** *Journal of Machine Learning Research*, 26(55):1–54, 2025.
> <https://jmlr.org/papers/v26/21-0241.html> -- code and data:
> <https://github.com/tobiasschumacher/quantification_paper>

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

What came from that study, and where you can check each claim inside this tree:

| taken from it | where it is here |
|---|---|
| the 40 collections it evaluated, and its metadata for D, non-categorical columns, N and L | `data/reference/schumacher_datasets.tex`, transcribed verbatim and treated as the authority: `paper/tables/datasets_summary.tex` puts a dagger on exactly those rows, and an assertion in the table builder fails the build if the dagger ever marks anything else |
| its published AE tables | `paper/tables/source_ae_binary.tex` and `source_ae_multiclass.tex`, kept as transcriptions beside our own rather than merged into them |
| the comparator slate the arms run against -- adjusted count, probabilistic adjusted count, HDx, median sweep, energy-distance minimization, the DyS distance family, under the estimator names recorded in every `results/raw/*/` chunk (`acc`, `pacc`, `hdx`, `ms`, `edy`, `dy`, `sld`, `sld_ts`) | the estimator column of the raw arms, at the QuaPy versions each arm's manifest records in `PROVENANCE.md` |
| the raw results the port is tested against | `tests/golden/L1_golden_units.report.json`: 552 rows re-run by this code joined one-to-one against 5,719,829 of their rows, every AE/RAE/NKLD within 1e-10 (not bit-exact: the port differs in the last digit on some rows, and that report says so) |

Their raw results are **not** redistributed here, nor is their prepared data: the golden tier that needs their raw directory skips when it is absent (see `ci.sh`), and every collection under `data/` is rebuilt from its own public source by that directory's `prep.py` and verified against `results/data_checksums.sha256`.  If you redistribute anything downstream of the study above, check the licence in their repository first.

## Layout

| path | what it is |
|---|---|
| `reproduce.py` | the single entry point; `--stage`, `--seal`, `--verify-only`, `--from-datasets` |
| `src/leafem/` | the method: tree builders, pruning, transfer matrices, the CCsEM solver, metrics, aggregation and the frozen Friedman/Nemenyi statistics |
| `scripts/` | the pipeline the paper's artefacts come from — 13 files, listed in `NOTES.md` |
| `configs/` | the experiment design as data (seeds, split ratios, train/test distributions, dataset list) |
| `data/` | one `prep.py` per collection plus the dataset registries; `results/data_checksums.sha256` verifies what they produce |
| `results/raw/` | the 8 arms, byte for byte (516 MB for the largest alone) — arrives with the deposit archive, is in no commit, and mounts here for table regeneration |
| `paper/tables`, `paper/figures` | the 75 presented artefacts, one sealed hash each, regenerated by `reproduce.py` and sealed in `paper/HASHES.txt` |
| `cluster/`, `docs/regenerate_arms.md` | how the arms themselves were run, quoted from the arms' own manifests |
| `tests/` | unit, golden and integration tests against the frozen semantics |
| `PROVENANCE.md`, `NOTES.md`, `docs/errata.md` | where the numbers came from, what is deliberately omitted, what is known-wrong |

## What the pipeline guarantees

Each stage asserts rather than assumes.  The cells stage re-derives the published recipe (60/40 split of
the training pool, at least 5 calibration samples per class on both sides of every split considered,
own-tree retention exclusion, inverse-prevalence-weighted trees, KDEy bandwidth selected per experiment)
and aborts if the bandwidth-selected KDEy arm does not join the fixed arm one-to-one, or if a QuaPy-0.2.3
arm ever emitted an HDy or KDEy row.  The per-tree tables must be cell-for-cell slices of the combined
table they come from.  The panels are drawn twice, by the frozen analysis code and by the paper-style
renderer, and their line coordinates are compared.  `docs/errata.md` records where a guarantee does not
hold.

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
paper was measured on, and the same bytes `MANIFEST.raw.sha256` checksums.
