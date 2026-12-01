# What is here, and why

- **data/<dataset>/dta.pkl** — the prepared matrices for all 107 collections (~670 MB).  They ship because twelve tests load them and the checksum registry in data/ can only be verified against the files it describes; --without-data drops them, in which case each collection's prep.py rebuilds them and ci.sh skips the check.
- **results/raw (the eight arms)** — the eight arms every presented number comes from, copied byte for byte into the plain tarball — and into nothing else: they are not in the git history at any revision (the whole 1.3 GB sat in one layer there, which is what the rebuild removed), and the repository alone still verifies the seals and runs the suite.  Extract the tarball's results/raw/ into a clone to regenerate the tables.
- **results/raw arms omitted** — 22 other directories: exploratory fleets, probes, superseded variants, the determinism ladder. None feeds a table, figure, rank or claim in the paper; PROVENANCE.md names each one.
- **data/<dataset>/prep.py** — the fetch-and-convert script for each collection, so the .pkl matrices are rebuildable rather than trusted (blobs omitted unless --with-data).
- **data/*.csv** — the dataset registries the tables read: sizes, sources, modes, the quapy membership lists.
- **data/reference/schumacher_datasets.tex** — the source study's own dataset table (D, N, L, Non-Categorical, Source for its 40 collections), transcribed verbatim; build_dataset_table.py checks our registries against it and reports rather than overwrites any disagreement.
- **results/*.md (4 reports)** — earlier-phase comparison reports kept because tests/unit/test_md_tables_wellformed.py asserts their table shape; no presented number reads them.
- **ci.sh** — what a reviewer can check without the source study's tree: the L0 suite, the markdown and test-map integrity checks, and reproduce.py --verify-only.  The working repository's own ci.sh also diffs the port against upstream, which needs a tree this release does not contain.
- **.gitattributes** — the prepared matrices are Git LFS pointers in git and real pickles on disk; Git LFS holds those 107 files and nothing else — the measurement rows are not in git either, as plain objects or as LFS objects.
- **paper/HASHES.txt** — sha256 of each presented artefact, recorded after the release's own reproduce.py run.
- **MANIFEST.sha256** — sha256 of every tracked file, and of every tracked file — it is generated from `git ls-files`, so the two sets are the same set by construction; the one listed file it cannot hash is itself.
- **MANIFEST.raw.sha256** — sha256 of each measurement file under results/raw/, in the tarball beside the files it hashes.  The repository's own manifest cannot cover it: the invariant is that everything the manifest hashes is in the tree, and the measurement rows deliberately are not.  `sha256sum -c MANIFEST.raw.sha256` after extracting is the check.

- **paper/tables/ae_binary.csv, ae_multiclass.csv** — the published paper's own printed cells,
  transcribed as data so claims about the reproduction can be checked against the original table
  rather than against prose.  They are inputs, not outputs of this repo.

## The pipeline, in the order reproduce.py runs it

- `scripts/paper_tables.py` — the published recipe as data: row-label maps, exclusions, and the table writer both the wide and the per-tree tables share
- `scripts/load_merged_builder.py` — loads build_merged_paper_tables as a module without running it (it ends in main())
- `scripts/build_merged_paper_tables.py` — the recipe reduced to cells: mean absolute error per dataset x tree x algorithm, plus Friedman/Nemenyi and cd_values.csv
- `scripts/build_percsource_paper_tables.py` — the two per-source appendix grids, rendered by the merged builder's own committed tex_table (the layout is not reimplemented) and checked cell by cell against the merged table
- `scripts/make_split_paper_tables.py` — per-tree grids and the mean-rank summaries (pooled, per source, per shift)
- `scripts/build_shift_split_tables.py` — the same recipe one level down, split by shift magnitude
- `scripts/build_dataset_table.py` — the dataset-summary table, membership read from the cells' own row index
- `scripts/make_per_tree_tables.py` — the eighteen per-tree tables, each asserted to be a cell-for-cell slice of the combined table
- `scripts/build_figure_cells_ms_edy.py` — the rank tables the critical-difference diagrams draw, and the Nemenyi heatmaps
- `scripts/cd_diagrams_repo_style.py` — the diagrams themselves, drawn with autorank's own geometry so they match the style of the published ones
- `scripts/make_panels_paper_style.py` — predicted-vs-actual panels in the paper's style, with the drawn line coordinates captured for comparison
- `scripts/make_panels_frozen_style.py` — the same panels through the frozen analysis code, cross-checked against that capture
- `scripts/count_best_per_dataset.py` — the prose counts: which (tree, algorithm) column is the best on how many datasets
- `scripts/check_figure_arm_coverage.py` — trial-coverage audit: where an arm has fewer trials behind a cell than another

## Known issues that survive into the submission

- MS and EDy were measured under QuaPy 0.2.3 while HDy and KDEy come from the published 0.2.0 arms;
  the drift between those versions is measured in results/raw/*/VERSION_SPLIT.md and quantified in
  docs/errata.md.  Direction of every EDy claim is outside that drift, sizes of margins are not.
- Median Sweep is binary-only in QuaPy, so the multiclass table has 7 algorithms and the binary one 9.
- DyS rows are present in the shipped arms and used nowhere: they are dropped when an arm is read,
  per the author's decision to leave DyS out of the paper.
- The dataset-summary table is regenerated here in the layout the current script emits: 75 rows,
  8 columns (Dataset, Abbr., D, Non-Cat., N used, L, Source, View), one row per one-vs-rest
  variant.  The copy that went with the submitted paper had 65 rows and 6 columns, with variants
  collapsed onto one line (Cardiotocography as one row, not three) and no Source column; it came
  from an earlier revision of scripts/build_dataset_table.py that is not in this checkout's
  history.  Every collection is listed in both, with the same D/N/L; only the grouping differs.
  If the compact form is wanted for the camera-ready, the emitter has to be restored rather than
  the file kept: a presented table that no shipped code can produce is worse than a changed one.
- docs/errata.md row P-01 was rewritten while building this release.  It named `run_tree_matrix.py`, which is upstream code that only exists in the working repository inside a gitignored snapshot, and `test_double_prune_is_dead_weight`, which was never ported; the registry test passed there by finding the snapshot and would fail here for a reason that says nothing about this code.  The row now names `test_pruning_invariants.py`, which is what this tree pins. The working repository should be fixed the same way rather than continue to lean on scratch.
- The matrices are Git LFS objects (`git lfs install --local`, patterns in .gitattributes). Clone with git-lfs installed; without it you get 133-byte pointer files and twelve tests that cannot read them, which reproduce.py now detects and explains.  LFS holds 666 MB, which is above GitHub's free LFS storage on its own account tier -- check your quota before pushing, or build with --without-data and attach the tarball as a release asset instead.
- Four of the ms/edy arms cite the QuaPy drift reports under `results/_scratch/...`, the working area this deposit excludes.  Those three reports ship under `results/provenance/` instead, so the citations land somewhere; the arms' own text is unchanged.  That omitted arm's one run manifest ships as `results/provenance/L4_full_2026-10-16/run_manifest.json`, because docs/errata.md cites it, the arm itself is one of the 22 deliberately omitted, and nothing under `results/raw/` enters this repository any more -- see PROVENANCE.md.
- The drift reports under results/provenance name the thirteen working-area scripts that produced them (driftgate_*, quapy023_*, probe_quapy023_arms.py, run_quapy_ms_dys.py).  Those are not shipped: each reads inputs under results/_scratch that the deposit excludes, so they would be present and unrunnable.  Nothing the paper presents depends on re-running them.
- `python -m leafem.cli aggregate` still dies on matplotlib 3.10's removal of Axes.xlabel
  (src/leafem/aggregate/analysis.py:341).  The pipeline scripts install their own shim, so the
  paper's figures are unaffected; the fix belongs in scripts/port_engine.py REWRITES.
