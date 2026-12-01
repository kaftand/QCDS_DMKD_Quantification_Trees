# Fit-time validation degeneracy vs the frozen make-then-prune arm

Two full arms of the experiment, identical in every respect except how the gini tree is built:

| arm | construction | cells paired | config |
|---|---|---|---|
| frozen | sklearn gini fit, then `CalibrationSupportPrunedTree` at min_cal | 1,734,033 | `results/raw/L4_full_2026-10-16` |
| support=1 | `GiniTree` with the criterion: a split whose child would hold < 1 calibration row is credited zero IG | 1,734,033 | `results/raw/variant_s1_2026-11-06` |
| support=5 | same, floor of 5 calibration rows per child | 634,670 (35%, see the coverage note) | `results/raw/variant_s5_2026-11-06` |

Both variant arms ran the full design (125,400 units, gini only, all shared estimators, min_cal 1 and 5),
with zero failed chunks, and 99.99% of their rows paired to a published cell on the repo's own JOIN_KEY.
Detailed tables: [variant_vs_frozen_s1.md](variant_vs_frozen_s1.md) and its
[per-dataset CSV](variant_vs_frozen_s1.by_dataset.csv).

**Verdict, support=1: the construction does exactly what it was designed to do, and it is still the worse
choice at every min_cal the design uses.** The reason is not a defect in the builder -- it is that
calibration support pruning has been doing a second job that nobody had credited it for.

**Verdict, support=5: the same construction with a floor of 5 rows wins** -- overall, at both min_cal
settings, on 44 of 57 datasets, and it moves leaf_em from 4th to 1st in the method ordering. The floor is
the whole finding: a floor of 1 says only "not empty", which is no information about noise, and the arm
loses; a floor of 5 says "enough support to estimate a posterior from", which is what the pruner was
actually doing, and the arm wins.

## The integrity anchors

Read these first, or the numbers below are unfalsifiable:

- running today's flag-off path on probe units and joining to the published arm gives **max |ΔAE| = 0.0**
  with identical retained-leaf counts, after every change made in this session. The frozen path is
  reproducible, not merely believed to be.
- every variant cell carries `tree_source=degeneracy_s1` (or `_s5`) inside the CSV; the frozen cells
  carry `tree_source=ClassificationTree`. Provenance is in the artefact, not in a remembered env var.
- the flag is inert by test, not by reading: passing the fitting rows as the calibration rows makes every
  candidate admissible, and the criterion is then required to produce a bit-identical tree.

## The mechanism fires, completely

| stratum | mean leaves retained, frozen | mean leaves retained, variant | collapse-to-one-leaf rate, frozen | variant |
|---|---|---|---|---|
| min_cal=1 | 83.56 | 271.84 | 2.8% | **0.0%** |
| min_cal=5 | 19.69 | 21.65 | 14.1% | 13.4% |

The degeneracy is not marginal. Counting the frozen tree's leaves *before any pruning*, on real design
units ([measure_built_trees.py](../scripts/measure_built_trees.py)): **50.6% of them would receive no
calibration row at all** -- wine 55%, blog_feedback 53%, spambase 50%, nursery 24-38%, internet_ads 67%.
The criterion removes that by construction, and does: at min_cal=1 no variant tree has a single
calibration-empty leaf.

## The cost is the withdrawal of pruning, not a broken builder

Paired AE, variant minus frozen, so **negative is the variant better**:

| cells | n | mean AE frozen | mean AE variant | mean Δ | win/loss | sign p |
|---|---|---|---|---|---|---|
| all gini cells | 1,734,033 | 0.2640 | 0.2877 | **+0.0236** | 420,199/660,829 | ~0 |
| min_cal=1 | 866,624 | 0.2800 | 0.3274 | +0.0474 | 281,543/492,755 | ~0 |
| min_cal=5 | 867,409 | 0.2481 | 0.2480 | -0.0001 | 138,656/168,074 | ~0 |
| dt_ratio=0.1/0.9 | 433,086 | 0.3792 | 0.3968 | +0.0177 | 95,384/135,235 | ~0 |
| dt_ratio=0.3/0.7 | 433,614 | 0.2617 | 0.2855 | +0.0238 | 105,119/165,110 | ~0 |
| dt_ratio=0.5/0.5 | 433,637 | 0.2172 | 0.2435 | +0.0263 | 108,310/177,540 | ~0 |
| dt_ratio=0.7/0.3 | 433,696 | 0.1982 | 0.2250 | +0.0268 | 111,386/182,944 | ~0 |

Per dataset: **7 better, 49 worse, 1 identical** (57 datasets). Every prevalence stratum moves the same
way, so this is not one dataset or one regime dragging a mean.

Two measurements say the loss is the pruning itself, with the sign test doing the argument:

**The cost is monotone in the size of the tree the frozen arm kept** (min_cal=1 bins by retained leaves):

| frozen leaves retained | 1-2 | 3-5 | 6-10 | 11-25 | 26-50 | 51-100 | 101-250 | 251+ |
|---|---|---|---|---|---|---|---|---|
| mean Δ AE | +0.001 | +0.026 | +0.034 | +0.047 | +0.057 | +0.065 | +0.061 | **+0.088** |
| n cells | 79,791 | 94,442 | 119,421 | 169,911 | 117,210 | 106,169 | 104,627 | 75,053 |

**And where pruning actually destroyed the tree, the variant wins.** Restricted to cells where the frozen
tree collapsed to one leaf:

| stratum | n | mean AE frozen | mean AE variant | Δ | win/loss | sign p |
|---|---|---|---|---|---|---|
| min_cal=1 collapsed | 24,194 | 0.6941 | 0.6676 | **-0.0265** | 12,070/10,876 | 3e-15 |
| min_cal=5 collapsed | 122,633 | 0.6951 | 0.6866 | **-0.0086** | 3,406/1,894 | 1e-95 |

So the criterion is a genuine rescue for the cells it was invented for -- 2.8% of cells at min_cal=1,
14.1% at min_cal=5 -- and a genuine cost everywhere else, growing with how many leaves the frozen arm
chose to keep. A leaf with one calibration row in it is a leaf whose posterior is one observation; the
pruner was removing those as variance, not only as degeneracy, and the fit-time rule keeps them.

## Method ordering under the new construction

Unweighted means over the paired cells (a robustness check on the ordering, not a re-derivation of the
published ranking, which uses a different aggregation):

| estimator | mean AE frozen | rank | mean AE variant | rank | Δ rank |
|---|---|---|---|---|---|
| pacc | 0.2225 | 1 | 0.2348 | 1 | +0 |
| kdey | 0.2249 | 2 | 0.2485 | 3 | +1 |
| hdx | 0.2285 | 3 | 0.2515 | 4 | +1 |
| leaf_em | 0.2333 | 4 | 0.2383 | 2 | **-2** |
| acc | 0.2532 | 5 | 0.2633 | 5 | +0 |
| sld | 0.2607 | 6 | 0.2933 | 6 | +0 |
| sld_ts | 0.4229 | 7 | 0.4819 | 7 | +0 |

leaf_em gives up the least of the leaf-posterior methods (+0.0050, against +0.023 for kdey and hdx) and
moves from 4th to 2nd. If anything the paper's method is the one that best tolerates this construction --
which is an observation about relative robustness, not a reason to adopt it.

## Cost

Per fit the numpy builder is ~80x sklearn on small units (0.002s -> 0.180s) -- the overhead is per node
per feature, so it dominates precisely where sklearn's fit is milliseconds. In whole units that is
invisible on internet_ads (+3%, +0.09s) and material on blog_feedback (5.54s -> 11.84s), where trees
reach 450 leaves across 254 features. The full support-1 arm -- 125,400 units, gini only, 8 estimators,
min_cal 1 and 5 -- measured from `sacct`: **135.2 CPU-hours over 1,254 tasks, 1.07 h wall** on ~180
concurrent single-core tasks, zero failed chunks. That total is not compared against the frozen arm's,
which ran three tree types over more cells and is therefore a different quantity.

An early arm-level measurement of mine read this as "+5-8%": it had run the frozen pass first, which
warmed the page cache for the datasets the variant pass then read. Cold-versus-warm, one blog_feedback
unit costs +6.3s. Second time in this project that load order flattered a timing result.

## Support=5 reverses the verdict

The arm completed at full coverage: **1,733,780 paired cells**, the same population as the support-1 arm.
(9,754 duplicate cells arrived because an early submission was cancelled and its tasks resubmitted; the
join key drops them.) Full strata in [variant_vs_frozen_s5.md](variant_vs_frozen_s5.md).

| cells | n | mean AE frozen | mean AE variant | mean Δ | win/loss | sign p |
|---|---|---|---|---|---|---|
| all gini cells | 1,733,780 | 0.2639 | 0.2402 | **-0.0237** | 796,253/752,067 | 3.5e-276 |
| min_cal=1 | 866,746 | 0.2799 | 0.2402 | -0.0397 | 457,617/335,255 | ~0 |
| min_cal=5 (published setting) | 867,034 | 0.2479 | 0.2402 | -0.0077 | 338,636/**416,812** | ~0 |
| estimator=**leaf_em** | 250,800 | 0.2333 | **0.2004** | **-0.0328** | 134,226/107,108 | ~0 |

Per dataset: **47 better, 9 worse, 1 identical.** Mechanism, at min_cal=5: the frozen arm retains 19.7
leaves and collapses **14.1%** of its trees to a single leaf; the variant retains 96.2 and collapses
**0.8%**.

**The honest reading of the win is a rescue, not a uniform improvement.** Two facts say so:

- At min_cal=5 the variant *loses more cells than it wins* (338,636 / 416,812) while its mean AE
  improves. Medians are ~0 throughout. The mean is carried by a tail of large improvements.
- Binned by the frozen arm's retained leaves at min_cal=5: the 1-2-leaf bin -- the collapses -- gains
  **-0.1195** over 235,793 cells, and every larger bin loses, from +0.011 (3-5) up to **+0.1379** beyond
  250 leaves. Restricted to collapsed cells the effect is **-0.2196** (122,429 cells) at min_cal=5 and
  **-0.1303** (24,235 cells) at min_cal=1.

At min_cal=1 the binned deltas are negative in every bin, which is the one place the variant wins without
a rescue story. So the defensible claim is targeted: a support floor built into the search preserves the
trees that pruning currently destroys, and costs accuracy on the trees pruning leaves alone -- and on
leaf_em, the method the paper is about, the net is strongly positive (-0.0328, first in the ordering).

## Reading for the paper

1. The degeneracy is real and large: half of all built leaves are calibration-empty before pruning, on
   real design units. It is now measured, not inferred.
2. Preventing it is not automatically an improvement. A floor of 1 removes the degeneracy and loses
   (+0.0236 overall, 7 of 57 datasets better), because pruning was also filtering leaves whose posterior
   rests on one observation.
3. The useful quantity is the support *threshold*, not the emptiness test. With the floor at 5 the same
   code wins: -0.0225 overall, -0.0062 at min_cal=5 (the published setting), leaf_em -0.0316 and first in
   the method ordering, 44 of 57 datasets better.
4. Much of the min_cal=5 benefit is still the rescue of collapsed trees rather than a uniform
   improvement, so the claim to make is targeted: a support floor built into the search preserves the
   trees that pruning currently destroys, and costs accuracy in trees it leaves alone.
5. Both variant arms are complete at full design coverage. The support-5 arm absorbed a cancelled and
   resubmitted array, so re-deriving its numbers means dropping duplicates on the join key, which
   `scripts/compare_variant.py` reports rather than hides.

## Caveats

- The gini variant arms ran gini only, so their CQB/CEB cells are the frozen ones. When those arms ran
  (2026-11-06) the support criterion really was gini-only; it reached the QE builders on 2026-11-10, so
  "CQB/CEB are unaffected by this criterion" is a statement about the arm data and no longer about the code.
  The full-design QE arms further down this file measure exactly that effect.
- The variant arms are narrower than the frozen arm in a second way, independent of trees, and the same holds
  for all three of them: 7 estimators × min_cal ∈ {1,5}, i.e. 14 rows per unit in the gini arm and 14 per tree
  in the QE arms, against the frozen arm's 24 per tree (8 estimators, including `leaf_em_dynamic_pruning`, ×
  min_cal ∈ {0,1,5}). The paper's recipe reads only min_cal=5, so nothing in these tables depends on the
  difference — but the min_cal=0 sweep and the dynamic-pruning rows exist in the frozen arm alone, and no
  appendix that needs them can be recomputed on a variant arm.
- What makes lifting frozen cells legitimate is measured, not assumed: the unit sets of all three arms
  (gini variant, QE variant, frozen) are set-identical at 125,400 units, zero differences in either
  direction, so a frozen cell and a variant cell describe the same dataset, seed, ratio and distributions and
  differ only in the builder. The gini arm's on-disk manifest is `manifests/s5_remaining.txt`, a strict
  81,400-unit subset of `full_design.txt`, because that arm was resubmitted over its remainder; the data,
  not the manifest, is what covers the design.
- AE is unweighted across cells in the ordering table; the headline paired numbers are per-cell pairs, so
  datasets with more units carry proportionally more weight in the overall mean. Per-dataset deltas are
  in the CSV rather than hidden inside a pooled number.
- The frozen reference arm predates this session's port regeneration. It matches today's flag-off path
  exactly on probe units, but "identical code modulo two inert env-gated rewrites and one extra column"
  is an argument supported by a spot check, not by a re-run of 1.7M cells.
- `n_leaves_retained` in both arms is post-pruning, so "the variant keeps more leaves" is a statement
  about pruning having nothing to remove, not about the built tree being larger -- the builder itself
  produces *fewer* leaves than sklearn does (blog_feedback: 303 against 450).

## CQB/CEB collapse for a second reason that gini cannot have

Everything above concerns **cause 1, calibration-support pruning**, which is shared: it collapses gini and
QE trees identically, and `min_calibration_support` is the construction-side answer to it. CQB and CEB have a
second, criterion-intrinsic cause, and the two must be counted separately or a fix aimed at one will be
credited with the other.

**Cause 2: no admissible split creates two distinct predictions.** QEB and CEB score a split from FP/FN
*counts of hard branch predictions*, so if a branch and its sibling pick the same majority class, the two
branches reproduce the parent's confusion exactly, per class, and
`gain = ||E_parent||_2 - ||E_children||_2` is **identically zero** — not small, zero. The builder compares
`delta > best_delta` starting from `best_delta = 0.0` and returns a leaf when nothing beats zero, so under
class imbalance — where the minority is too thinly spread for any admissible branch to be minority-majority
— the tree is a stump *at build time*, before pruning has anything to say about it.

Pinned by `tests/unit/test_qe_unique_prediction_stump.py` on a scene engineered for the gap
(30 rows, one feature, minority at every 5th position, `min_samples_leaf=5`):

| check | unweighted | inverse-prevalence weighted |
|---|---|---|
| admissible thresholds | 21 | 21 (same geometry, same raw cardinality rule) |
| thresholds whose branches predict different classes | **0** | 3 |
| best QE gain (QEB and CQB) | exactly 0.0 at every threshold | > 0 |
| fitted tree, no pruning involved | **1 leaf** (`n=30`, predicts the majority) | 4 leaves, one of them class 1 |
| gini on the same data | 5 leaves, minority rows isolated in-leaf | — |

The weighted branch that unlocks it is raw `2 minority vs 9 majority` — hopeless as a count — against a
weighted mass of `6.0 vs 5.4`. So weighting does fix *this* failure mode, and the test proves it in both
builders while also proving the collapse is not a data property (gini splits the same scene).

**Correction — the probe quoted here was invalid, and so was the arm that produced it.** An earlier
version of this paragraph reported that weighting "changed neither AE nor the collapse rate: 0.175 in
both arms, frozen-collapsed subset identical cell for cell". That arm never trained with weights. The
W-01 runner rewrite had inserted the weighted `fit` *above* upstream's unweighted call instead of
replacing it, so the second call overwrote the first and every cell ran unweighted — while
`tree_source` still read `qe_inverse_train_prevalence_…`, because it was derived from a loop-local flag
rather than from the object that had just been refitted. The class-level tests passed; the wiring was the
bug, and the artefact's own provenance column vouched for it. Both defects are now fixed (the fit is
replaced, and provenance reads `raw_tree.weighting_`), and
[`tests/unit/test_runner_qe_flags.py`](../tests/unit/test_runner_qe_flags.py) runs the real
`run_single_unit` and fails if either defect returns — verified by re-injecting the duplicate fit, which
fails 2 of its 5 tests by name. Corrected numbers: [qe_probe_w_only.md](qe_probe_w_only.md) — AE
0.6245 → 0.5892, 75 wins / 57 losses, collapse unchanged. Cause 2 stays real and individually fixable (the
unit tests say so on a scene built for it); what the probe no longer supports is the claim that weighting
is inert.

## Fixing both causes at once: collapse 0.175 → 0.000

Six units (the small datasets used for every QE probe here), both QE trees, both min-cal settings — 160
cells paired cell-for-cell against the frozen arm. Reports:
[qe_probe_w_only.md](qe_probe_w_only.md), [qe_probe_s5_only.md](qe_probe_s5_only.md),
[qe_probe_both.md](qe_probe_both.md).

| arm | what it changes | mean AE (Δ vs frozen) | collapse rate | AE on the 28 frozen-collapsed cells | leaves retained |
|---|---|---|---|---|---|
| frozen | make-then-prune | 0.6245 | 0.175 | 1.2208 | 4.33 |
| W-01 alone | split-objective weighting | 0.5892 (−0.0353) | 0.175 | 1.2208 (±0.0000, 0/0) | 12.59 |
| W-02 alone | fit-time support floor of 5 | 0.5669 (−0.0577) | 0.175 | 1.2208 (±0.0000, 0/0) | 2.30 |
| **both** | weighting **and** floor | **0.4661 (−0.1584)** | **0.000** | **0.2157 (−1.0051, 24 wins / 0 losses)** | 11.51 |

The two causes turn out to be **serial, not additive**: a cell has to clear both to stop being degenerate,
which is why each single-intervention arm leaves the collapse rate exactly where the frozen arm put it.
*(That last clause is a 160-cell claim, and the full-design arms below corrected it: at scale the floor
alone does not leave the rate where the frozen arm put it, it makes it worse. The combined result stands.)*

- **Weighting alone** builds more leaves (12.59 against frozen 4.33) and still loses all 28 collapsed
  cells: the splits it newly admits are precisely the calibration-thin ones, so the pruner removes them.
- **The floor alone** builds *fewer* leaves (2.30) and the same 28 cells stay collapsed. For those cells the
  unweighted objective never found a split at all, and a one-leaf tree satisfies any support floor
  trivially — a criterion that refuses unsupported splits cannot object to a stump reached for the other
  reason.
- **Together**, the search finds a split that is simultaneously two-prediction and calibration-supported:
  no cell in the probe ends at one leaf, and the cells the frozen arm collapsed improve by an order of
  magnitude.

A second reading matters for how this is described. The W-02-only arm has the *same* AE at min_cal=1 and
min_cal=5 (0.5669), and the combined arm likewise (0.4661): a tree built to support 5 calibration rows is
insensitive to the post-hoc threshold. This construction is therefore not a re-tuning of min_cal — it moves
the decision into the search, where the paper's own pruning sweep no longer reaches it.

Still a probe: 6 units × 2 trees × 2 min_cal = 160 cells, on datasets picked for speed rather than
representativeness, and the min_cal=1 gain (−0.2161) exceeds the min_cal=5 gain (−0.1008) for a reason the
design confounds — at min_cal=1 the frozen arm keeps more thin leaves to be angry about. The next step is a
full paired arm of both QE trees, not a stronger claim.

## Full design: QE degeneracy 20.5% → 0.81%, and the floor alone makes it worse

The next step was taken. Three arms, each the whole design — 125,400 units × 2 QE trees × 7 estimators ×
min_cal {1,5} = 3.47M cells — on one manifest, zero failed chunks, and the construction named in every
row's `tree_source`. Full tables: [qe_arms.md](qe_arms.md).

| arm | degeneracy | min_cal=1 | min_cal=5 | mean AE (Δ vs frozen) | AE on frozen-collapsed cells | still collapsed there |
|---|---|---|---|---|---|---|
| frozen (make-then-prune) | 0.2049 | 0.1337 | 0.2760 | 0.3329 | 0.6806 | — |
| W-01 weighting alone | 0.0193 | 0.0043 | 0.0343 | 0.2882 (−0.0448) | 0.5120 (−0.1687) | 0.0886 |
| W-02 floor alone | 0.2407 | 0.2407 | 0.2407 | 0.3166 (−0.0163) | 0.6617 (−0.0190) | 0.9098 |
| **both** | **0.0081** | 0.0081 | 0.0081 | **0.2614 (−0.0715)** | **0.4774 (−0.2033)** | **0.0252** |
| gini support criterion, floor 5 | 0.0083 | 0.0081 | 0.0085 | — | — | — |

- **The target is met**: 0.81% of cells end degenerate, against the 1% bar, and marginally better than the
  gini criterion this construction was modelled on (0.83%).
- The frozen arm's rate at min_cal=5 (0.2760) reproduces the ~27.5% CQB/CEB collapse reported in the
  paper, which is the check that this arm is measuring the paper's quantity and not a private one.
- All three arms' AE gains are sign-test significant at p ≈ 0 with 3.47M paired cells; at this n, that is a
  statement about sampling noise and nothing else, and the effect sizes (−0.07 overall) are what to read.
- **The correction.** On 160 cells the floor alone looked neutral. At 3.47M cells it is *worse than the arm
  it was meant to repair*: 0.2407 against 0.2049. Refusing calibration-thin splits without also fixing the
  objective mostly buys stumps — a cell that could not split for cause-2 reasons is untouched by the floor,
  and a cell that could has a useful split taken away. Same picture in the healthy subset: the floor alone
  newly collapses 6.81% of cells that were fine, the combined arm 0.37%.
- Weighting alone is what rescues the frozen arm's collapsed cells (8.9% still collapsed); the floor is
  what keeps the rescued leaves standing through pruning (2.5% still collapsed once both are on). Both
  numbers are far above the combined arm's overall rate, which is the serial story again: each mechanism
  fixes a different failure and neither substitutes for the other.
- The combined arm is flat across min_cal (0.0081 at 1 and at 5), which is the property the construction
  was designed to have — pruning has nothing left to remove.

### What the remaining 0.81% actually is

[qe_residual_collapse.py](../scripts/qe_residual_collapse.py) rebuilds every one of the **2,042** degenerate
unit/tree combinations exactly as the runner does — same draw, same 75/25 calibration split, same label
map — and builds each cell four ways from one class, so the counterfactual "what would the search have done"
is measured rather than asserted. Verdict: **2,042 of 2,042 support-blocked, 0 cause-2 residual, 0 invariant
violations** (no cell built with several leaves and pruned down to one, which is the guarantee, checked on
production cells). Median calibration split among them: **8 rows**, 98.9% under 10.

They sit in eight datasets — breast_cancer_cont 9.0%, flare 8.2%, theorem_binary 6.3%, breast_cancer_int
5.3%, yeast 5.0%, credit_appl 4.5%, wine 3.3%, concrete 1.7% — all small, and at the design's extreme
`dt_ratio`s their entire calibration split is single-digit rows. With a floor of 5 per branch, two admissible
leaves do not exist for any tree: the stump is arithmetically correct, not missed. The practical reading is
that the floor should be capped by what the calibration split can afford (`min(floor, n_cal // 2)`) — which
would take the min_cal=1 residual to about zero, and cannot touch min_cal=5, where the counting already
decided the answer.

### Caveats on these numbers

- Degeneracy here is measured *before* any paper-style row filter. The published tables drop degenerate rows
  after the fact, so this is not a restatement of a published cell count — it is the prevention rate the
  published filtering was working around.
- The gini reference row is the existing `variant_s5_2026-11-06` arm, not a re-run in this envelope. It came
  from a different submission and git sha; the gini criterion path is untouched by the QE work, and its rows
  carry the same `degeneracy_s5` label, so it is a fair reference — but it is a reference, not a control.
- The headline arm absorbed two mid-flight resizings of its own allocation, so 729,792 duplicate cells were
  dropped on the join key and reported ([analyze_qe_arms.py](../scripts/analyze_qe_arms.py)). The other two
  arms ran once, clean.
- AE deltas are paired and sign-tested, with no correction across the several hypothesis families in this
  file; read effect sizes, not p-values.

## Paper tables with degeneracy prevented: the published binary ranking partly ranked degeneracy tolerance

Generated by [reproduce_qe_prevented_paper_tables.py](../scripts/reproduce_qe_prevented_paper_tables.py) →
[paper_tables_qe_prevented.md](paper_tables_qe_prevented.md). The published recipe is untouched — raw AE,
min_cal=5, drop rows whose own tree kept ≤1 leaf, average to cells, rank within dataset, macro-average the
ranks — and only the builders change: Gini carries the support criterion, CQB/CEB carry weighting plus the
support floor. The frozen baseline is re-derived inside the script and checked against
`replicated_rank_pooled.csv` first; it matches to 0.0e+00, and a mismatch aborts instead of reporting.

First, how much work the paper's own filter was doing at min_cal=5:

| table | Gini | CQB | CEB |
|---|---|---|---|
| binary, published arm | 14.53% discarded | 29.02% | 28.91% |
| binary, prevented arm | 0.86% | 0.83% | 0.83% |
| multiclass, published arm | 8.99% | 9.96% | 9.99% |
| multiclass, prevented arm | 0.66% | 0.59% | 0.59% |

Two of every seven QE trials in the binary table were discarded before ranking, and the discarded ones are
the hard ones — the published CQB mean AE is 0.3107 over all trials and 0.1594 over survivors. So the
published table is not just missing data, it is missing a selected subset of it.

Ranks, three ways. `control` is the decisive column: the prevented builder scored on **exactly the trials
the published filter kept** — same datasets, same seeds, same rows, different tree.

| table | combination | published | prevented (own trials) | control (published trials) | mean AE published → control |
|---|---|---|---|---|---|
| binary | CQB/leaf_em | 15 | 4 | **2** | 0.2083 → 0.1718 |
| binary | CEB/leaf_em | 17 | 6 | **6** | 0.2106 → 0.1764 |
| binary | CQB/sld | 1 | 9 | **8** | 0.1478 → 0.1794 |
| binary | CEB/sld | 3 | 11 | **10** | 0.1491 → 0.1823 |
| binary | Gini/leaf_em | 2 | 1 | **1** | 0.1550 → 0.1533 |
| multiclass | CQB/leaf_em | 12 | 10 | 9.5 | 0.4545 → 0.4171 |
| multiclass | CQB/sld | 2 | 1 | 1 | 0.3262 → 0.3152 |

The mechanism is legible: SLD corrects the classifier's mean prediction using the calibration discrepancy,
so a single-leaf tree still gives it something to correct; LEaF-EM redistributes mass across leaves, so a
single-leaf tree leaves it nothing but the training prevalence. Under make-then-prune the first behaviour is
rewarded twice — by the estimator, and because the trials where it mattered were among the ones kept. Hold
the trials fixed and change only the tree, and the binary table inverts: the QE trees' LEaF-EM combinations
climb from 15th and 17th to 2nd and 6th, and SLD+CQB/CEB give up seven ranks each.

Three things this is not. It is not a general result — multiclass moves little, exactly as its ~10% discard
rate predicts. It is not an AE comparison across views: the published means are averages over easier
survivors, so 0.1478 vs 0.1794 is not a regression, and the only honest AE comparisons are within one view.
And it is not a claim that the published paper is wrong to filter — the filter is a reasonable response to a
tree that has collapsed; what changes is that prevention makes it nearly unnecessary, and once it is nearly
unnecessary the ranking stops being led by combinations that benefited from it.

## The paper's mean-rank rows with nothing filtered: the binary winner was the filter's

Generated by [paper_tables_unfiltered.py](../scripts/paper_tables_unfiltered.py) →
[paper_tables_unfiltered.md](paper_tables_unfiltered.md), CSV in `results/unfiltered_rank.csv`. The rank
statistic is `paper_tables.mean_ranks` called directly, not reimplemented, so these are the paper's own two
rank rows — `Mean Rank` and `Mean Rank (per Tree)` — recomputed with the own-tree drop switched off. Four
views per row: `printed`, `published/filtered` (the identity check against the paper), `published/unfiltered`
(what was asked for), and the two prevented views.

Binary table, `Mean Rank` (21 combinations, lower is better), ordered by the prevented/unfiltered view:

| combination | printed | published filtered | published unfiltered | Δ filter | prevented unfiltered | Δ construction |
|---|---|---|---|---|---|---|
| Gini/leaf_em | 4.70 | 4.70 | 3.08 | −1.62 | 4.38 | +1.30 |
| Gini/pacc | 5.83 | 5.83 | 4.45 | −1.38 | 5.90 | +1.45 |
| Gini/kdey | 5.88 | 5.88 | 4.08 | −1.80 | 6.35 | +2.27 |
| CQB/leaf_em | 13.66 | 13.71 | 11.41 | −2.30 | **7.56** | **−3.85** |
| CEB/leaf_em | 14.76 | 14.71 | 12.14 | −2.58 | **8.71** | **−3.42** |
| CQB/sld | **4.47** | 4.45 | **11.50** | **+7.05** | 10.03 | −1.47 |
| CEB/sld | 4.72 | 4.75 | 11.40 | +6.65 | 10.30 | −1.10 |
| Gini/acc | 13.38 | 13.40 | 8.12 | −5.28 | 11.97 | +3.85 |

The paper's leading combination, SLD+CQB at mean rank 4.47, is at 11.50 with nothing filtered — 13th of 21,
and the furthest any combination moves under the filter. Almost every leaf_em row moves the other way: the
filter was removing the trials those combinations would have lost, and it was removing proportionally more
of the ones the SLD combinations could win. `Δ construction` is the other comparison, the one with the
filter out of the way entirely: with every trial scored by both arms, prevention pulls CQB/LEaF-EM from
11.41 to 7.56 and CEB/LEaF-EM from 12.14 to 8.71, and moves the SLD rows much less.

Two checks that make those numbers safe. `published/filtered` sits on top of `printed` everywhere — max drift
0.0525 pooled and 0.030 within-tree in the binary table, 0.1806 and 0.060 in the multiclass one, the same
tolerances recorded in [paper_tables_replicated.md](paper_tables_replicated.md) — so the unfiltered columns
are the same pipeline with one rule removed, not a different pipeline. And under prevention the filter stops
mattering: the five leading binary rows move ≤0.175 mean ranks between filtered and unfiltered
(Gini/LEaF-EM 4.53 → 4.38, CQB/LEaF-EM 7.61 → 7.56), the largest movement anywhere in that view is 0.40 on
CQB/SLD(TS), which sits at rank 18–21 either way, and the multiclass view moves ≤0.06. Once the builders stop
collapsing the filter has almost nothing left to decide, which is the point of prevention in the paper's own
statistic.

**A bug this found in our own code.** `paper_tables.mean_ranks` computed its within-tree branch by ranking
*down the datasets* instead of across the cells of each dataset row, and by iterating every dataset in the
input rather than the table's own rows. It returned 20.5 where the answer is 1.35 — out of range for a
7-column block, and the same number for every cell in it. Only `check()` consumed it, so the committed
`paper_check_*.json` files carried a wrong `recomputed_per_tree` next to a correct `paper_per_tree`; the
printed-comparison doc computes its own ranks with the right axis and was never affected, and no prose claim
quoted the bad field. The reason the suite missed it is worth keeping: the test file already contains a
comment describing exactly this failure ("a silent, plausible-looking 20.5"), but the test compares the
paper's *printed* rank rows against a reference ranking written inside the test, so the module's own function
was never the thing under test. [test_paper_tables.py](../tests/unit/test_paper_tables.py) now pins
`mean_ranks` to that reference on both axes, asserts the ranks lie in their own legal range, and asserts that
feeding in the other table's datasets changes nothing. The six check artifacts were regenerated.

The multiclass table moves far less and in no coordinated direction (SLD+CQB 2.82 → 4.82, still third),
which is what its ~10% discard rate predicts. Scoring a degenerate trial is not a neutral act either: a
single-leaf tree hands a leaf-based quantifier the training prevalence, which is genuinely what the pipeline
would have output and also a penalty that lands unevenly across quantifiers. So the unfiltered table is not
a truer ranking, it is the answer to a different question — and the paper's question was the filtered one.

**A naming correction that runs through the earlier docs.** The paper has two tables — Table 1 is the binary
results, Table 2 the multiclass results — and *each* carries both rank rows, `Mean Rank` and `Mean Rank (per
Tree)`. [paper_tables_replicated.md](paper_tables_replicated.md),
[paper_tables_variant_s5.md](paper_tables_variant_s5.md) and
[paper_tables_qe_prevented.md](paper_tables_qe_prevented.md) instead call the two rank rows "Table 1
equivalent" and "Table 2 equivalent", which reads as though they were the paper's two tables. The generators
still use those headings; the numbers are right and only the labels mislead. The unfiltered doc above is
written with the paper's own names.




