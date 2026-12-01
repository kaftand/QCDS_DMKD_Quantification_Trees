# `data/` — the dataset template and what arrived from quapy

## The template (what a directory here must contain)

Every collection is read by `leafem.data.helpers` — a frozen port, so the contract is not
negotiable and is not documented in a docstring:

| artefact | read by | requirement |
|---|---|---|
| `<name>/dta.pkl` | `get_data(load_from_disk=True)` | one DataFrame: feature columns **plus** the target column |
| `<name>/prep.py` | `get_data(load_from_disk=False)` | defines `prep_data(binned=False)` returning that DataFrame |
| a row in a **registry** | `DATASET_INDEX`, `get_xy` | `target` names the label column **by name** (it need not be last), plus `classes`, `size`, `attributes`, `class_labels`, `class_distribution` |

## Two registries, and why there are two

| file | rows | status |
|---|---|---|
| `data_index.csv` | 57 (40 binary, 17 multiclass) | the paper's registry: parity-locked against the source study's `data_index.csv`, regenerated and byte-compared by `scripts/gen_configs.py --check` |
| `data_index_quapy.csv` | 50 | the arrivals (54 ingested, 4 removed as overlapping); same columns; read by `leafem.data.quapy_collections`, not by the frozen loader |

The first version of the ingest appended the arrivals to `data_index.csv`. That is the wrong file to
grow: `scripts/paper_tables.py` derives *"the paper's 40 binary datasets"* by filtering that index
on class count, and after the append it found **70** and asserted — loudly, and only because it
asserts. A design script that had not asserted would have quietly widened the reproduction grid by
~100k trials while still calling itself the paper's design. So the arrivals are reachable only
through `quapy_collections.load_xy`, and `get_xy("qp_yeast")` raising `KeyError` is an asserted
property rather than a limitation: no runner can pick up a new collection by accident.

`quapy_collections.load_xy` returns the same 7-tuple as `get_xy` and mirrors it line for line
(read pickle → drop the named target → `MaxAbsScaler` → count classes), because a divergence
between the two loaders would appear later as a difference between the paper's numbers and new
ones, and would get blamed on the datasets.

Two consequences that only show up at run time:

* `get_xy` does `dta.loc[:, ~dta.columns.isin([target])].values` and then `MaxAbsScaler`, so **every
  feature column must be numeric**. A surviving `object` column is not a load error; it is a
  `TypeError` inside a SLURM task, hundreds of trials in, in code we are not allowed to edit. The
  ingest one-hot encodes categoricals (the convention `bike/prep.py` established) and
  `tests/unit/test_quapy_datasets.py` pushes all of them through the real `get_xy`.
* `MaxAbsScaler` is applied by the runner, so stored features must **not** be pre-standardised.
  quapy's loaders default to `standardize=True`; the ingest passes `standardize=False`.

## The quapy ingest (`scripts/add_quapy_datasets.py`)

quapy 0.2.0 ships 30 binarised UCI collections and 24 multiclass ones, plus text/sentiment, LeQua
and IFCB tasks.  The UCI families are ingested; 54 collections arrived, all of them passing a `get_xy`-shaped
loader, and 50 remain after four overlapping ones were removed (see the overlap bullet below).

* **Names are prefixed `qp_`** and punctuation becomes `_`: `wine.1` → `qp_wine_1`,
  `waveform-v1` → `qp_waveform_v1`.  A prefix is not decoration: quapy's binary `yeast` and our
  4-class `yeast` are different datasets that would otherwise fight over one directory.
* **quapy's own lists collide.** `yeast` appears in the binary list (one-vs-rest) *and* the
  multiclass list (10 classes); both sanitise to `qp_yeast`.  The second now takes `_mc`, and
  `test_quapys_internal_name_collision_is_split_not_overwritten` asserts it on the converter's
  inventory — the two yeasts must get distinct directories — rather than on the files, which were
  later removed; what must not regress is the name assignment.
* **Overlap: measured, mis-measured once, then removed so the paper lists one collection per source.**
  The order-invariant hash runs over the *feature matrix*, and it first called four collections
  duplicates of ones we already had.  Aligning rows on the features and then comparing targets showed
  only one was:

  | arrival | features | target | really |
  |---|---|---|---|
  | `qp_spambase` | identical | identical, aligned | one dataset under two names |
  | `qp_breast_cancer` | identical | exact polarity flip — 444 positives vs our 239 | different task |
  | `qp_yeast` | identical | different cut — 1055/429 vs 1021/463 | different task |
  | `qp_yeast_mc` | identical | 10 classes vs 2 | different task |

  All four are deleted — an editorial decision, not a deduplication, since a table showing spambase
  and `qp_spambase` reads as duplication regardless of what the targets do.  The one real cost is
  `qp_yeast_mc`, the only 10-class yeast here (our `yeast` is 4-class), though with classes of 5, 20
  and 30 rows it sat exactly on the `min_calibration_samples = 5` floor.  `data/quapy_manifest.csv`
  records each removal against the collection it resembled, with status `removed_duplicate` rather
  than a deleted row, and any of them comes back with
  `python scripts/add_quapy_datasets.py --family uci --names yeast breast-cancer spambase --apply`.
  `exact` in the ledger now requires the **target** to hash as well (`target_hash_of`), because a
  feature-only verdict is what nearly deleted three distinct tasks.
* **Two of them cannot satisfy our protocol.** `qp_abalone` (UCI's class 9 is a single instance)
  and `qp_nursery` have a class with fewer than 5 rows in the *whole dataset*, so no calibration set
  of §Tree Construction's `min_calibration_samples = 5` can be drawn from them.  They are stored and
  loadable; they are not runnable, and the set is pinned in the tests so the design scripts cannot
  pick them up silently.

### Cost, if they are added to the grid

The paper's design is 2,880 trials per binary dataset and 600 per multiclass one, so the runnable
majority (30 binary, 22 multiclass) is **99,600 trials = 0.79× of the whole existing L4 grid
(125,400)**.  Three of the arrivals are data we already had, which is the cheapest kind of new
result: the same protocol over a *different binarisation* of a source we know.

### Two library shims, and why they are ours to carry

quapy 0.2.0 does not import cleanly against this repo's pins, and the failures are silent-ish rather
than loud:

* `np.in1d` was removed in numpy 2 — quapy's multiclass class filter calls it, so **every**
  multiclass fetch raised `AttributeError`.  Shimmed to `np.isin`.
* `read_csv(delim_whitespace=...)` was removed in pandas 3 — quapy's `german` reader still passes
  it.  Shimmed to `sep=r"\s+"`.

Both are installed inside `_quapy()` so they cannot leak into a runner, and
`test_quapy_is_still_the_version_the_ingest_assumed` will fail if quapy is upgraded out from under
them.

## Deferred families, priced rather than assumed

`--family text` (reviews `hp`, `kindle`, `imdb`; twitter `gasp`, `hcr`, `omd`, `sanders`,
`semeval*`, `sst`, `wa`, `wb`), `--family lequa` and IFCB are not registered.  Two reasons, one
measured:

* they come back as a **train/test pair**, not one collection — `fetch_reviews`/`fetch_twitter`
  return a `Dataset` whose `.train`/`.test` sit on a tf-idf basis fitted on their train split.  Our
  template is one collection that the protocol re-splits; merging the pair keeps the basis fixed
  while our own prevalence shift re-splits the rows, which is a deviation worth a paragraph, not a
  silent merge.
* the shape is prohibitive as stored.  **hcr: 2,392 rows × 222,046 columns** in quapy's default
  representation — 2.1 TB as float32 once `MaxAbsScaler` densifies it, for the *smallest* of the
  twitter sets.  The fix is a vocabulary cut (`min_df`), which is my parameter, not quapy's dataset.

Not yet measured: the LeQua 2022/2024 tasks and IFCB — though they were paid for.  A timed-out
attempt left **24 GB** of extracted LeQua 2022 and **3.1 GB** of IFCB in the download cache before
either matrix was constructed (since deleted; the UCI caches, 217 MB, stay because `prep.py`'s
rebuild path uses them).  At the observed throughput — ~90 MB in 40 minutes for one archive — a
first measurement of these families is hours of download, and belongs on a node with a long wall
time, not in a session shell.  They are the plausible remainder — LeQua
ships vector tasks alongside the text ones, and IFCB is a small continuous benchmark — and the
measurement is a 20-line script against the quapy download cache, the directory
`scripts/add_quapy_datasets.py` fills at `results/work/quapy_data/`.  That cache is the working area
of the machine that ran the fetches and is not part of this deposit, so a fresh clone pays the
download first.  Run it on a node, not in a session shell: the imdb download alone is 1.46 GB and
quapy prints a progress line per 0.01 MB to stdout.

If the text family is wanted, the decision to make is explicit: store dense float32 at some
`min_df` (and record in `prep.py` that the vocabulary is ours), or teach a loader to carry sparse
matrices — which the frozen `get_xy` cannot do, since `MaxAbsScaler` densifies by construction.
