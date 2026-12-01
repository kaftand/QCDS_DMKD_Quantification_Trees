# The paper's numbers, as data

Source: *Decision Tree Leaf Binning with Expectation Maximization for Quantification* (Kaftan,
Corliss, Bershteyn, Povinelli), final LaTeX as supplied 2026-10-19.  Everything in this directory
is transcribed **verbatim** from that source — no number here was retyped by hand — and the tests
in [tests/unit/test_paper_tables.py](../tests/unit/test_paper_tables.py) check the transcription
against the paper's own arithmetic rather than against a person's typing.

| file | what it is |
|---|---|
| `tables/source_ae_binary.tex` | Table 1 body rows, copied out of the LaTeX source with its bold and italic spans intact (the macros are visible in the file) |
| `tables/source_ae_multiclass.tex` | Table 2 body rows, same |
| `tables/ae_binary.csv`, `tables/ae_multiclass.csv` | generated: one row per (dataset, tree, estimator) with the printed AE and the two printed mean-rank rows |
| `../scripts/paper_tables.py` | parser, the filter recipe, the rank recomputation, the Nemenyi formula, and the checker |

## What makes a cell of these tables a cell

Four rules from §Methods and §Evaluation Measures.  All four change the numbers, and a comparison
that skips one of them is not comparing the paper's table:

1. **AE is a sum over classes**, `np.sum(np.abs(p_true - p_hat))` — not a mean, so its range is
   0–2 for every K.  The paper says so; the runner agrees ([runner_matrix.py:424](../src/leafem/experiment/runner_matrix.py#L424)).
2. **`min_calibration_samples == 5`** — §Tree Construction: "pruned post-hoc using a minimum of 5
   samples per leaf".  The grid sweeps 0/1/5, so two thirds of a full-design run is not in these
   tables at all.
3. **A row is dropped if the tree in *that column* was degenerate** (single node,
   `n_leaves_retained <= 1`) — **not** the whole trial.  §Evaluation Measures says "we exclude all
   trials where at least one tree was degenerate", which reads as whole-trial exclusion, and the
   tables were not made that way.  See [the filter erratum](#the-filter-erratum-one-sentence-two-results).
4. **Then average over surviving trials** per (algorithm, dataset) — mean over seeds, train/test
   ratios, and sampled prevalences.

Trees are the splitting criteria: **Gini → `gini`, CEB → `qeb`, CQB → `qcqb`**.  Quantifiers:
ACC→`acc`, HDy→`hdx`, KDEyML→`kdey`, Leaf EM→`leaf_em`, PACC→`pacc`, SLD→`sld`, SLD (TS)→`sld_ts`.
HDy appears only in the binary table (§Quantification Methods: "not implemented for multiclass").

Those four rules choose rows; they do not say how a row was **made**, and the making is part of the
result.  Every cell here was estimated from trees grown with `LEAFEM_TREE_CRITERION=degeneracy
LEAFEM_TREE_SUPPORT=5` on a 60/40 calibration split — the full recipe is `--trees gini qcqb qeb
--min-calibration-samples 5 --val-fraction 0.40 --qe-weighting inverse_train_prevalence
--qe-min-calibration-support 5 --em-alpha 1`, and the runner defaults to none of it.  Replaying an
arm without that recipe reproduces the design cells and not the numbers: measured max |ΔAE| = 0.35
over 168 rows of `paper_val40_2026-11-12`, with `true_prevalence` bit-exact throughout.  The recipe,
plus what genuinely varies between arms (quapy version, which estimators each arm emits, and that
the shipped KDEy column has its bandwidth selected per experiment while these arms fixed it at
0.05), is in [`configs/protocol.toml`](../configs/protocol.toml);
`python scripts/protocol.py command --arm paper_val40_2026-11-12` prints the command line it came
from.

## The label trap, which is the reason this directory exists

The two tables share 17 row labels and those labels denote **different datasets** in each table:
Table 1's `bike` is `bike_binary`; Table 2's `bike` is the 4-class `bike`.  The same holds for
`blog`, `conc`, `contra`, `diam`, `drugs`, `ener`, `fifa`, `news`, `nurse`, `craft`, `cond`,
`thrm`, `turk`, `vgame`, `wine`, `yeast`.  A mapping keyed on the printed label alone — the
obvious implementation, and the one that was written first here — silently compares 17 binary rows
against multiclass results and reports the gap as a failure to reproduce.  Keys here are
`(table, label)`; `test_row_labels_are_unique_only_within_a_table` pins the property.

Second trap, same species: `bc-cat` → `breast_cancer_cont` and `bc-cont` → `breast_cancer_int`.
The pairing that looks natural is the wrong one, so it is positional and asserted, not read.

## Checking a run against the paper

```bash
python scripts/paper_tables.py extract        # source .tex -> tables/ae_*.csv
python scripts/paper_tables.py check-all --raw-dir DIR      # DIR: see below — needs the source study's own run
```

`--raw-dir` has no default, deliberately, and **this second command does not run from this deposit
alone.**  The printed cells can only be checked against a **full-design** run on the runner's own
defaults — all four trees, min-calibration 0 present in the rows, fixed KDEy bandwidth — and none of
the eight arms under `results/raw/` is one: they run the 60/40 recipe at min-calibration 5, which is
what our own tables are built from.  Pointed at a shipped arm the command reports ~6% of cells inside
tolerance, which is the recipe difference and not a transcription error.  The directory that answers
the question is the source study's own `results/raw`, produced by the code and grid it published
(<https://github.com/tobiasschumacher/quantification_paper>); it is not redistributed here, so
`DIR` is a path a reader supplies after cloning that study — the first command, and everything else
in this repository, needs nothing but this checkout.

Writing the check produces `results/paper_check_binary.json` / `results/paper_check_multiclass.json`: per-cell
`|recomputed − printed|`, the worst cell, cells the run is missing, the recomputed mean-rank rows,
the recomputed degenerate-trial rates, and the recomputed Nemenyi critical differences.

Tolerances and why they are what they are:

* **cells**: printed to 3 decimals, so a cell reproduces at `|Δ| ≤ 0.0005 + 1e-3`.
* **mean ranks**: recomputed from a 3-decimal table cannot match exactly — rounding manufactures
  ties the paper's floats did not have (39 of 40 binary rows contain a tied cell, up to 17 tied
  cells in the `nurse` row).  Observed drift is ≤ 0.25 of a rank; the test allows 0.30 and
  separately requires the printed winner and top four to be the recomputed winner and top four.
* **critical differences**: `CD = q_{0.95}(k, ∞)/√2 · √(k(k+1)/6n)` reproduces all four printed
  values (4.9518, 1.4245, 6.3887, 1.8288) to 4 decimals from each caption's own `k` and `n`.  The
  `√2` is load-bearing: without it every CD inflates by 41% and the significance claims in the
  text stop being the paper's claims.

## Where the prose and the tables disagree

Recorded in `TestProseAgainstTables`, in code, because a reproduction report has to say which
number it is quoting and from where — and because quoting whichever side agrees is how a paper
acquires a result it does not have:

| prose | table |
|---|---|
| §Results, binary: "Leaf EM performed best on the Gini tree (mean overall rank: **3.45**)" | the Mean Rank row for Gini/Leaf EM is **4.70** (3.45 is CEB's KDEyML within-tree rank) |
| §Results, multiclass: "SLD applied to the CQB tree (mean rank: **3.94**)" | **2.88** |
| §Results, binary: "ACC … with a mean rank of **6.10–10.60** across all trees" | ACC's overall mean ranks are 13.38 / 15.30 / 16.90 (within-tree: 6.30 / 5.53 / 5.55) |

Everything else checked — the abstract's 4.47 and 2.35, the results section's 4.70, 4.72, 1.65,
1.18, 4.65, and the 8.29–13.47 Leaf EM range — matches the tables as printed.

## The filter erratum: one sentence, two results

The whole-trial reading of §Evaluation Measures was applied first, and it produced a confident
wrong answer: 34.2% of binary cells reproduced, the divergence looked tree-shaped and not
estimator-shaped, and recomputed from that population **SLD-on-CQB falls from mean rank 4.47 and 1st
place to 5.28 and 6th**, which reads as "the paper's headline does not reproduce".  Under the
per-column reading — drop the rows whose *own* tree was single-node — the same run, the same cells,
reproduce the tables at the precision they are printed:

| population averaged over | binary mean \|ΔAE\| | median | max | within 0.0005 (the printed rounding) | within 0.0015 |
|---|---|---|---|---|---|
| **rows whose own tree is not degenerate** | **0.00031** | 0.00028 | 0.0020 | **85.8%** | **99.2%** |
| trials where no tree is degenerate (the sentence as written) | 0.01347 | 0.00457 | 0.2369 | 24.3% | 34.2% |
| no exclusion | 0.09686 | 0.07363 | 0.4602 | 10.8% | 15.7% |

Multiclass, same ordering: own-tree 0.00055 mean (92.5% within 0.0015), whole-trial 0.01187, none
0.02308 — the gaps are smaller because fewer multiclass trials are degenerate (9-10% against
binary's 14-29%).

Consequences worth stating plainly:

* **the tables reproduce.** Mean \|ΔAE\| 0.0003 is the 3-decimal rounding of the printed values, not
  a modelling difference.  Within-tree mean ranks land on the paper's numbers exactly (Gini: Leaf EM
  2.35, SLD 3.12, HDy 3.20, KDEyML 3.38, PACC 3.80, SLD (TS) 5.88, ACC 6.28), the binary overall
  winner is SLD/CQB as printed (Spearman of the 21 mean ranks 0.9974), and the multiclass ordering is
  identical (Spearman 1.0000).
* **the Nemenyi claims reproduce, including the fragile one.** Leaf EM vs PACC on Gini comes out at
  1.45 against a critical difference of 1.4245 — the same 0.03-of-a-rank margin the printed table
  has, which is a real property of the result and not an artefact of either reading.
* **what the sentence would have changed.** Applying it as written moves a different 30% of trials
  out of the average, shifts the mean by 0.013 AE (worst cell 0.24), and rewrites the paper's first
  result.  A reader who follows the §Evaluation Measures text — which is the only description of the
  filter that exists — does not get Table 1.
* **the canonical directory is still a different run.** `raw_2026-06-05` fails under every
  population (0.135-0.148 binary mean \|ΔAE\| own-tree, 0.126% degenerate-trial rate against the
  paper's 30.4%), while the engine-anchor state matches the printed tables the way this run does.
  The printed numbers came from the engine-anchor state, not from that directory.

The code is unambiguous, which is the part worth recording.  Upstream `analysis.py` computes
`degenerate = n_leaves_retained == 1` per row and filters with `results = results[~results['degenerate']]`
(:407) — a row is one trial × tree × estimator, so one tree's single node removes only that column's
entry for that trial.  The trial-level figure the paper reports comes from `degen_any` (:394), a
diagnostic that writes `degenerate_by_tree_v2.csv` and removes nothing.  And the line that *would*
have dropped whole trials, `results.join(degen_trial, ...)` (:369), does not assign its result: a
no-op.  So the §Evaluation Measures sentence describes the intent and the tables follow the code.

Suggested text for §Evaluation Measures, if it is still editable: "we exclude, for each tree type,
the trials in which that tree had a single node" — and the degenerate percentages reported in
§Degenerate Trees are per tree type over all trials (14.1/27.5/27.4), with 30.4% of trials having at
least one degenerate tree, which our rows reproduce (14.5/29.0/28.9, any 31.8%).

## Which source directory reproduces the tables

Three candidate raw directories, the same filter, the same day:

| source | binary cells within 0.0015 | multiclass | degenerate trials (any/Gini/CQB/CEB %) |
|---|---|---|---|
| this checkout's full-design run | **99.2%** | **92.5%** | 31.8 / 14.5 / 29.0 / 28.9 |
| upstream's last-run state (`results/raw`) | 99.2% | 92.4% | 31.8 / 14.5 / 29.0 / 28.9 |
| the canonical paper directory (`raw_2026-06-05`) | 3.0% | 0.0% | 12.6 / 10.7 / 9.7 / 9.0 |
| *the paper says* | — | — | **30.4 / 14.1 / 27.5 / 27.4** |

Two things fall out of that row ordering.  The port reproduces the published tables — which is the
question the whole exercise was asking.  And the directory named as the paper's data is the one
artifact here that did not produce them: its trees are degenerate far less often than the paper
reports, so it is a different run of a different state, and errata E-04's "the canonical directory
came from an uncommitted state" now has a second, sharper form — it did not even produce the tables
it is filed beside.

## Claim by claim, recomputed from this checkout's own run

Same rows, correct filter.  Every line below is recomputed by
[test_paper_tables.py](../tests/unit/test_paper_tables.py) — the ranks, the critical differences, the
degenerate-trial rates — from the cells in this directory; the ledger deliberately keeps the entries
that were *wrong the first time*, with the reading that produced the wrong answer, so the mistake
cannot come back as a finding:

| claim | printed | recomputed | verdict |
|---|---|---|---|
| SLD on CQB is the best tree-quantifier combination overall | 4.47, 1st of 21 | 1st of 21 | **reproduces** |
| Leaf EM is the best quantifier on Gini trees | 2.35 | 2.35 | **reproduces** |
| Leaf EM significantly better than Gini ACC, PACC, SLD (TS) | gaps 3.93 / 1.45 / 3.52 | 3.93 / 1.45 / 3.52 vs CD 1.4245 | **reproduces** — including the PACC half, which clears the critical difference by 0.03 of a rank. It reproduces, and it is fragile; both are true |
| SLD best on CQB and CEB (1.35 within-tree) | 1.35 / 1.35 | 1.35 / 1.35 | **reproduces** |
| Temperature scaling does not help SLD | bottom/second-bottom everywhere | same | **reproduces** |
| ACC among the worst | Gini 6.30, CQB 5.53, CEB 5.55 of 7 | 6.28 / 5.53 / 5.55 | **reproduces** |
| Multiclass: SLD on Gini best | 1.65/1.18, 1st | 1st; Spearman of ranks 1.0000 | **reproduces** |
| Multiclass: Leaf EM poor (8.29-13.47) | — | same ordering | **reproduces** |
| 30.4% of trials had a degenerate tree | 30.4 / 14.1 / 27.5 / 27.4 | 31.8 / 14.5 / 29.0 / 28.9 | **reproduces**, and it is a binary-table figure: multiclass trials give 14.6%, so "overall" cannot mean both tables |
| §Results: "Leaf EM ... mean overall rank: 3.45" on Gini | table says 4.70 | 4.70 | **inconsistent within the paper** (see above) |
| §Results: multiclass CQB SLD "mean rank: 3.94" | table says 2.88 | 2.88 | **inconsistent within the paper** |
| §Results: ACC "mean rank of 6.10-10.60" | table says 13.38/15.30/16.90 | same | **inconsistent within the paper** — those look like within-tree numbers quoted as overall ones |

## The tool's own failures, recorded because they are the same shape every time

* `check-all` printed `wrote <path>` for four cluster jobs that wrote nothing: an edit to the path
  block had deleted the two lines that write. Same numbers in the log, same exit code, same message.
  Writes are now followed by `is_file() and st_size > 0`.
* `--json results/x.json` for two tables meant one table per directory — E-07, in the tool that
  audits E-07.
* `--output=logs/x_$tag_%j.out` expands the empty variable `tag_`, not `tag`: three jobs' logs went
  to a name nobody was watching, which read as "the jobs never ran".
* **The variant that would have caught the filter error reproduced the error.** `--drop own_tree`
  collected the trials containing a degenerate row and dropped those trials — whole trials again,
  because a trial has three trees. It returned 34.2%, identical to the whole-trial reading, and that
  agreement looked like evidence that the sentence's wording did not matter. Two implementations of
  *different* recipes agreeing is not confirmation; it is usually one implementation doing what the
  other does. The attribution script computes all five populations in one pass from the same frame,
  which is the form that cannot hide this: the recipes differ by 0.013 AE mean and 0.24 AE worst
  cell, and the numbers say so.
