# Fit-time degeneracy (support=5) vs frozen make-then-prune

- variant arm `results/raw/variant_s5_2026-11-06`: 1734147 rows; frozen arm `results/raw/L4_full_2026-10-16`: 8935064 rows
- paired on dataset, seed, dt_ratio, train_distribution, test_distribution, tree, estimator, min_calibration_samples (the repo's own JOIN_KEY)
- delta = variant AE − frozen AE, so **negative is the variant doing better**
- win/loss counts and the sign test ignore exact ties

| cells | n | mean AE frozen | mean AE variant | mean Δ | median Δ | win/loss | sign p |
|---|---|---|---|---|---|---|---|
| all gini cells | 1733780 | 0.2639 | 0.2402 | -0.0237 | +0.0000 | 796253/752067 | 3.51e-276 |
| tree=gini | 1733780 | 0.2639 | 0.2402 | -0.0237 | +0.0000 | 796253/752067 | 3.51e-276 |
| min_cal=1 | 866746 | 0.2799 | 0.2402 | -0.0397 | -0.0013 | 457617/335255 | 0 |
| min_cal=5 | 867034 | 0.2479 | 0.2402 | -0.0077 | +0.0000 | 338636/416812 | 0 |
| estimator=acc | 250800 | 0.2532 | 0.2545 | +0.0014 | +0.0000 | 91996/101401 | 1.89e-101 |
| estimator=hdx | 230230 | 0.2285 | 0.2281 | -0.0004 | +0.0000 | 76767/98875 | 0 |
| estimator=kdey | 250800 | 0.2249 | 0.2167 | -0.0082 | +0.0000 | 119096/115447 | 4.97e-14 |
| estimator=leaf_em | 250800 | 0.2333 | 0.2004 | -0.0328 | -0.0002 | 134226/107108 | 0 |
| estimator=pacc | 250800 | 0.2225 | 0.2158 | -0.0067 | +0.0000 | 110385/111492 | 0.0189 |
| estimator=sld | 250800 | 0.2607 | 0.2453 | -0.0154 | +0.0000 | 123145/118292 | 5.37e-23 |
| estimator=sld_ts | 249550 | 0.4223 | 0.3199 | -0.1024 | -0.0023 | 140638/99452 | 0 |
| dt_ratio=0.1/0.9 | 432911 | 0.3789 | 0.3440 | -0.0349 | +0.0000 | 196744/175119 | 2e-275 |
| dt_ratio=0.3/0.7 | 433522 | 0.2617 | 0.2337 | -0.0280 | +0.0000 | 202790/187332 | 3.33e-135 |
| dt_ratio=0.5/0.5 | 433643 | 0.2172 | 0.1993 | -0.0178 | +0.0000 | 198970/193646 | 1.98e-17 |
| dt_ratio=0.7/0.3 | 433704 | 0.1982 | 0.1839 | -0.0143 | +0.0000 | 197749/195970 | 0.0046 |

## Mechanism: what the criterion operates on

| stratum | mean leaves retained frozen | mean leaves retained variant | collapse-to-1-leaf rate frozen | variant |
|---|---|---|---|---|
| min_cal=1 | 83.54 | 96.46 | 0.028 | 0.008 |
| min_cal=5 | 19.70 | 96.17 | 0.141 | 0.008 |

## Restricted to cells where the frozen tree collapsed

- min_cal=1: 24235 collapsed cells, mean AE frozen 0.6947 -> variant 0.5644 (-0.1303), win/loss 11965/7375, sign p 8.63e-239; variant keeps 5.17 leaves on average
- min_cal=5: 122429 collapsed cells, mean AE frozen 0.6946 -> variant 0.4750 (-0.2196), win/loss 70089/33647, sign p 0; variant keeps 6.27 leaves on average

## Does the cost track how much the frozen arm pruned?

| frozen leaves retained (bin) | n cells | mean Δ AE | median Δ AE | win/loss |
|---|---|---|---|---|
| **min_cal=1** | | | | |
| 1-2 | 79834 | -0.0410 | +0.0000 | 27980/22304 |
| 3-5 | 94425 | -0.0316 | -0.0000 | 47661/40630 |
| 6-10 | 119513 | -0.0381 | -0.0000 | 61031/51257 |
| 11-25 | 169915 | -0.0514 | -0.0058 | 94042/67807 |
| 26-50 | 117210 | -0.0531 | -0.0094 | 66790/44885 |
| 51-100 | 106169 | -0.0463 | -0.0090 | 60987/40206 |
| 101-250 | 104627 | -0.0270 | -0.0038 | 58071/40356 |
| 251-+ | 75053 | -0.0125 | -0.0016 | 41055/27810 |
| **min_cal=5** | | | | |
| 1-2 | 235793 | -0.1195 | +0.0000 | 110213/67765 |
| 3-5 | 166655 | +0.0110 | +0.0000 | 69848/74970 |
| 6-10 | 139208 | +0.0281 | +0.0010 | 53742/72781 |
| 11-25 | 147272 | +0.0429 | +0.0116 | 51166/88135 |
| 26-50 | 85493 | +0.0401 | +0.0100 | 27822/53087 |
| 51-100 | 58342 | +0.0471 | +0.0093 | 17806/36486 |
| 101-250 | 31513 | +0.0895 | +0.0159 | 7552/21528 |
| 251-+ | 2758 | +0.1379 | +0.0261 | 487/2060 |

## Method ordering, on the same cells in both arms

| estimator | mean AE frozen | rank | mean AE variant | rank | rank change |
|---|---|---|---|---|---|
| pacc | 0.2225 | 1 | 0.2158 | 2 | +1 |
| kdey | 0.2249 | 2 | 0.2167 | 3 | +1 |
| hdx | 0.2285 | 3 | 0.2281 | 4 | +1 |
| leaf_em | 0.2333 | 4 | 0.2004 | 1 | -3 |
| acc | 0.2532 | 5 | 0.2545 | 6 | +1 |
| sld | 0.2607 | 6 | 0.2453 | 5 | -1 |
| sld_ts | 0.4223 | 7 | 0.3199 | 7 | +0 |

## Plurality of per-cell wins (unique lowest AE)

| estimator | wins frozen | rank | wins variant | rank | rank change |
|---|---|---|---|---|---|
| acc | 24475 | 6 | 29061 | 6 | +0 |
| hdx | 43594 | 2 | 34847 | 4 | -2 |
| kdey | 24340 | 7 | 24199 | 7 | +0 |
| leaf_em | 33887 | 4 | 47763 | 1 | +3 |
| pacc | 27123 | 5 | 30104 | 5 | +0 |
| sld | 44692 | 1 | 38597 | 3 | -2 |
| sld_ts | 37370 | 3 | 39381 | 2 | +1 |

A cell's minimum can be shared exactly by several estimators (degenerate trees make identical predictions); those cells award no win and are counted below instead of being given to whichever estimator sorts first.

Tie cells awarding no win -- frozen arm: 15319, variant arm: 6848 (of 250800 cells each).

Per-dataset table: `variant_vs_frozen_s5.by_dataset.csv` (47 datasets better under the variant, 9 worse, 1 identical)

