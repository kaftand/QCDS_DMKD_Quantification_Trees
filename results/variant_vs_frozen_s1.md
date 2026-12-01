# Fit-time degeneracy (support=1) vs frozen make-then-prune

- variant arm `results/raw/variant_s1_2026-11-06`: 1734272 rows; frozen arm `results/raw/L4_full_2026-10-16`: 8935064 rows
- paired on dataset, seed, dt_ratio, train_distribution, test_distribution, tree, estimator, min_calibration_samples (the repo's own JOIN_KEY)
- delta = variant AE − frozen AE, so **negative is the variant doing better**
- win/loss counts and the sign test ignore exact ties

| cells | n | mean AE frozen | mean AE variant | mean Δ | median Δ | win/loss | sign p |
|---|---|---|---|---|---|---|---|
| all gini cells | 1734033 | 0.2640 | 0.2877 | +0.0236 | +0.0000 | 420199/660829 | 0 |
| tree=gini | 1734033 | 0.2640 | 0.2877 | +0.0236 | +0.0000 | 420199/660829 | 0 |
| min_cal=1 | 866624 | 0.2800 | 0.3274 | +0.0474 | +0.0044 | 281543/492755 | 0 |
| min_cal=5 | 867409 | 0.2481 | 0.2480 | -0.0001 | +0.0000 | 138656/168074 | 0 |
| estimator=acc | 250800 | 0.2532 | 0.2633 | +0.0101 | +0.0000 | 58752/72420 | 1.29e-311 |
| estimator=hdx | 230230 | 0.2285 | 0.2515 | +0.0230 | +0.0000 | 41582/68517 | 0 |
| estimator=kdey | 250800 | 0.2249 | 0.2485 | +0.0235 | +0.0000 | 71754/94735 | 0 |
| estimator=leaf_em | 250800 | 0.2333 | 0.2383 | +0.0050 | +0.0000 | 75473/97535 | 0 |
| estimator=pacc | 250800 | 0.2225 | 0.2348 | +0.0123 | +0.0000 | 70334/85297 | 9.45e-315 |
| estimator=sld | 250800 | 0.2607 | 0.2933 | +0.0326 | +0.0006 | 42228/130486 | 0 |
| estimator=sld_ts | 249803 | 0.4229 | 0.4819 | +0.0590 | +0.0000 | 60076/111839 | 0 |
| dt_ratio=0.1/0.9 | 433086 | 0.3792 | 0.3968 | +0.0177 | +0.0000 | 95384/135235 | 0 |
| dt_ratio=0.3/0.7 | 433614 | 0.2617 | 0.2855 | +0.0238 | +0.0000 | 105119/165110 | 0 |
| dt_ratio=0.5/0.5 | 433637 | 0.2172 | 0.2435 | +0.0263 | +0.0000 | 108310/177540 | 0 |
| dt_ratio=0.7/0.3 | 433696 | 0.1982 | 0.2250 | +0.0268 | +0.0000 | 111386/182944 | 0 |

## Mechanism: what the criterion operates on

| stratum | mean leaves retained frozen | mean leaves retained variant | collapse-to-1-leaf rate frozen | variant |
|---|---|---|---|---|
| min_cal=1 | 83.56 | 271.84 | 0.028 | 0.000 |
| min_cal=5 | 19.69 | 21.65 | 0.141 | 0.134 |

## Restricted to cells where the frozen tree collapsed

- min_cal=1: 24194 collapsed cells, mean AE frozen 0.6941 -> variant 0.6676 (-0.0265), win/loss 12070/10876, sign p 3.39e-15; variant keeps 11.40 leaves on average
- min_cal=5: 122633 collapsed cells, mean AE frozen 0.6951 -> variant 0.6866 (-0.0086), win/loss 3406/1894, sign p 1.1e-95; variant keeps 1.12 leaves on average

## Does the cost track how much the frozen arm pruned?

| frozen leaves retained (bin) | n cells | mean Δ AE | median Δ AE | win/loss |
|---|---|---|---|---|
| **min_cal=1** | | | | |
| 1-2 | 79791 | +0.0010 | +0.0000 | 23687/24549 |
| 3-5 | 94442 | +0.0258 | +0.0000 | 36052/44670 |
| 6-10 | 119421 | +0.0342 | +0.0000 | 45870/60101 |
| 11-25 | 169911 | +0.0472 | +0.0062 | 60358/98998 |
| 26-50 | 117210 | +0.0568 | +0.0142 | 38191/72905 |
| 51-100 | 106169 | +0.0649 | +0.0200 | 30979/70149 |
| 101-250 | 104627 | +0.0605 | +0.0157 | 29817/68948 |
| 251-+ | 75053 | +0.0880 | +0.0200 | 16589/52435 |
| **min_cal=5** | | | | |
| 1-2 | 236106 | -0.0052 | +0.0000 | 7878/5870 |
| 3-5 | 166697 | +0.0001 | +0.0000 | 14286/14784 |
| 6-10 | 139228 | +0.0019 | +0.0000 | 21035/23228 |
| 11-25 | 147272 | +0.0028 | +0.0000 | 36670/44898 |
| 26-50 | 85493 | +0.0020 | +0.0000 | 26854/34453 |
| 51-100 | 58342 | +0.0025 | +0.0000 | 20112/27117 |
| 101-250 | 31513 | +0.0032 | +0.0001 | 10854/16270 |
| 251-+ | 2758 | +0.0028 | +0.0001 | 967/1454 |

## Method ordering, on the same cells in both arms

| estimator | mean AE frozen | rank | mean AE variant | rank | rank change |
|---|---|---|---|---|---|
| pacc | 0.2225 | 1 | 0.2348 | 1 | +0 |
| kdey | 0.2249 | 2 | 0.2485 | 3 | +1 |
| hdx | 0.2285 | 3 | 0.2515 | 4 | +1 |
| leaf_em | 0.2333 | 4 | 0.2383 | 2 | -2 |
| acc | 0.2532 | 5 | 0.2633 | 5 | +0 |
| sld | 0.2607 | 6 | 0.2933 | 6 | +0 |
| sld_ts | 0.4229 | 7 | 0.4819 | 7 | +0 |

## Plurality of per-cell wins (unique lowest AE)

| estimator | wins frozen | rank | wins variant | rank | rank change |
|---|---|---|---|---|---|
| acc | 24477 | 6 | 24759 | 7 | -1 |
| hdx | 43584 | 2 | 38947 | 2 | +0 |
| kdey | 24339 | 7 | 25240 | 6 | +1 |
| leaf_em | 33869 | 4 | 38756 | 3 | +1 |
| pacc | 27119 | 5 | 27984 | 5 | +0 |
| sld | 44664 | 1 | 43147 | 1 | +0 |
| sld_ts | 37428 | 3 | 38292 | 4 | -1 |

A cell's minimum can be shared exactly by several estimators (degenerate trees make identical predictions); those cells award no win and are counted below instead of being given to whichever estimator sorts first.

Tie cells awarding no win -- frozen arm: 15320, variant arm: 13675 (of 250800 cells each).

Per-dataset table: `variant_vs_frozen_s1.by_dataset.csv` (7 datasets better under the variant, 49 worse, 1 identical)

